/*
 * UniFi Access — door event popup
 * Bundled with the hass-unifi-access integration and auto-registered.
 *
 * NOT a Lovelace card. A card only exists in the view it was placed in, so a
 * popup built from one vanishes the moment somebody navigates away. This module
 * is loaded into the Home Assistant app itself and therefore survives every
 * view change — it shows the popup wherever the user happens to be.
 *
 * What is shown, and for which events, is configured per door under
 * Settings → Devices & Services → UniFi Access → Configure → Popup. The
 * integration decides whether an event deserves a popup; this module decides
 * whether *this* browser is one of the intended viewers, because only the
 * browser knows who is logged in.
 *
 * Reaching `hass` means reading the frontend's own root element, which is not
 * a documented API. Every step is therefore guarded: if the structure ever
 * changes, this module does nothing at all rather than breaking the page.
 */

// Marker attribute the carrier entity sets, so no entity ids need configuring.
const MARKER = "unifi_access_popup";
const CAPTURE_URL = "/api/unifi_access/capture/";
const SIGN_TTL = 300;

// The snapshot travels a different path than the access record and can land a
// moment later, so the image is retried instead of given up on.
const IMAGE_TRIES = 8;
const IMAGE_RETRY_MS = 700;

const HASS_TRIES = 60;
const HASS_RETRY_MS = 500;

// How long the live picture may take before the snapshot is left in place.
const LIVE_WAIT_MS = 8000;
const LIVE_POLL_MS = 250;

// Mirrors POPUP_MAX_ENTITIES in const.py. The options flow already refuses more
// than this, so the slice below only guards a hand-edited configuration.
const MAX_BUTTONS = 4;

// ---- translations ------------------------------------------------------
const I18N = {
  de: {
    doorbell: "Es klingelt",
    doorbell_for: "Es klingelt für {name}",
    granted: "Zutritt gewährt",
    denied: "Zutritt abgewiesen",
    who: "Wer",
    method: "Methode",
    reader: "Reader",
    close: "Schließen",
    no_image: "Kein Bild verfügbar",
    failed: "Aktion fehlgeschlagen",
  },
  en: {
    doorbell: "Someone is at the door",
    doorbell_for: "Someone is ringing for {name}",
    granted: "Access granted",
    denied: "Access denied",
    who: "Who",
    method: "Method",
    reader: "Reader",
    close: "Close",
    no_image: "No picture available",
    failed: "Action failed",
  },
  it: {
    doorbell: "Suonano alla porta",
    doorbell_for: "Stanno suonando per {name}",
    granted: "Accesso consentito",
    denied: "Accesso negato",
    who: "Chi",
    method: "Metodo",
    reader: "Lettore",
    close: "Chiudi",
    no_image: "Nessuna immagine disponibile",
    failed: "Azione non riuscita",
  },
  nl: {
    doorbell: "Er wordt aangebeld",
    doorbell_for: "Er wordt gebeld voor {name}",
    granted: "Toegang verleend",
    denied: "Toegang geweigerd",
    who: "Wie",
    method: "Methode",
    reader: "Lezer",
    close: "Sluiten",
    no_image: "Geen afbeelding beschikbaar",
    failed: "Actie mislukt",
  },
  "zh-Hans": {
    doorbell: "有人按门铃",
    doorbell_for: "有人呼叫 {name}",
    granted: "已允许通行",
    denied: "已拒绝通行",
    who: "人员",
    method: "方式",
    reader: "读卡器",
    close: "关闭",
    no_image: "无可用图片",
    failed: "操作失败",
  },
};

// Which service opens a given entity. A door release is the point of the
// popup, so a lock that can be opened is opened rather than merely unlocked.
const ACTIONS = {
  // Written without optional chaining on purpose: a WebView that does not know
  // it fails to parse the whole file, and the popup would silently never run.
  lock: (state) =>
    Number((state && state.attributes && state.attributes.supported_features) || 0) & 1
      ? ["lock", "open"]
      : ["lock", "unlock"],
  switch: () => ["switch", "turn_on"],
  button: () => ["button", "press"],
  input_button: () => ["input_button", "press"],
  script: () => ["script", "turn_on"],
  scene: () => ["scene", "turn_on"],
  cover: () => ["cover", "open_cover"],
  light: () => ["light", "turn_on"],
  automation: () => ["automation", "trigger"],
  input_boolean: () => ["input_boolean", "turn_on"],
};

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Records which of the three media paths was taken, so a device without a
// console can still say why it shows what it shows.
function note(media) {
  if (window.unifiAccessPopup) window.unifiAccessPopup.media = media;
}

function currentHass() {
  // Re-read every time: Home Assistant replaces the object on every update,
  // and a stale one would carry stale states.
  try {
    const root = document.querySelector("home-assistant");
    return (root && root.hass) || null;
  } catch (err) {
    return null;
  }
}

async function waitForHass() {
  for (let i = 0; i < HASS_TRIES; i++) {
    const hass = currentHass();
    if (hass && hass.connection && hass.user) return hass;
    await sleep(HASS_RETRY_MS);
  }
  return null;
}

function translate(key, vars) {
  const hass = currentHass();
  const raw = String(
    (hass && hass.locale && hass.locale.language) || (hass && hass.language) || "en",
  );
  const lang = I18N[raw] ? raw : I18N[raw.split("-")[0]] ? raw.split("-")[0] : "en";
  let text = I18N[lang][key] !== undefined ? I18N[lang][key] : I18N.en[key];
  if (text === undefined) return key;
  if (vars) {
    for (const name of Object.keys(vars)) {
      text = text.split(`{${name}}`).join(vars[name]);
    }
  }
  return text;
}

function esc(value) {
  return String(value).replace(
    /[&<>"]/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch],
  );
}

// ---- the dialog --------------------------------------------------------

let dialog = null;
let styleEl = null;
let closeTimer = null;
let imageToken = 0;
// True once the live picture has real frames and has replaced the snapshot.
let liveShown = false;
// How many of the two media paths are still trying for this popup.
let mediaPending = 0;

function styles() {
  return `
    .unifia-back {
      /* Long-hand rather than inset: 0 — that shorthand is far newer than a
         kiosk WebView can be assumed to be, and without it the overlay would
         have no size at all. */
      position:fixed; top:0; right:0; bottom:0; left:0;
      z-index:2147483000; display:none;
      align-items:center; justify-content:center; background:rgba(0,0,0,.78);
      padding:20px; box-sizing:border-box;
    }
    .unifia-back.unifia-open { display:flex; }
    .unifia-popup {
      /* A column so the picture is the only part that gives way when the
         screen is short — the buttons must never be the thing that gets cut. */
      display:flex; flex-direction:column;
      border-radius:16px; padding:0; max-width:640px; width:100%;
      max-height:100%; overflow:hidden; color:var(--primary-text-color, #eee);
      background:var(--ha-card-background, var(--card-background-color, #1c1c1c));
      border:1px solid var(--divider-color, rgba(255,255,255,.16));
      box-shadow:0 0 0 1px rgba(0,0,0,.35), 0 18px 60px rgba(0,0,0,.7);
      font-family:var(--paper-font-body1_-_font-family, inherit);
    }
    .unifia-popup > * { flex:none; }
    .unifia-head { display:flex; align-items:flex-start; gap:12px; padding:18px 18px 10px; }
    .unifia-head .unifia-grow { flex:1 1 auto; min-width:0; }
    .unifia-title { font-size:19px; font-weight:600; line-height:1.25; }
    .unifia-sub { font-size:13px; color:var(--secondary-text-color, #9e9e9e); margin-top:3px; }
    .unifia-x {
      appearance:none; border:none; background:none; cursor:pointer; font-size:20px;
      line-height:1; padding:2px 4px; color:var(--secondary-text-color, #9e9e9e);
    }
    /* The only part allowed to shrink, so the popup can fill the height on a
       tall screen and still fit everything on a short one. */
    .unifia-img {
      flex:0 1 auto; min-height:0; padding:0 18px;
      display:flex; justify-content:center;
    }
    .unifia-img img {
      max-width:100%; max-height:100%; width:auto; height:auto;
      object-fit:contain; border-radius:10px; display:block; background:#000;
    }
    /* The live view brings its own elements; only their outer box can be sized
       from here, so the surrounding box clips what does not fit. */
    .unifia-img { overflow:hidden; }
    .unifia-img.unifia-live { align-items:center; }
    /* The player has no height until its first frame arrives, and without a
       floor it would sit in a collapsed box. The floor is only applied where
       there is room for it: on a short viewport it would stop the box from
       shrinking, and the buttons below it would be the part that gets cut. */
    @media (min-height: 560px) {
      .unifia-img.unifia-live { min-height:240px; }
    }
    .unifia-img.unifia-live > * {
      display:block; width:100%; max-height:100%;
      border-radius:10px; overflow:hidden; background:#000;
    }
    .unifia-img.unifia-empty {
      display:block; font-size:13px; color:var(--secondary-text-color, #9e9e9e);
      padding:14px 18px; text-align:center;
    }
    .unifia-rows { padding:10px 18px 0; font-size:14px; }
    .unifia-row { display:flex; justify-content:space-between; gap:14px; padding:4px 0; }
    .unifia-row span:first-child { color:var(--secondary-text-color, #9e9e9e); }
    .unifia-row span:last-child { text-align:right; overflow:hidden; text-overflow:ellipsis; }
    .unifia-btns {
      display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr));
      gap:8px; padding:14px 18px 4px;
    }
    .unifia-btn {
      appearance:none; cursor:pointer; font:inherit; font-size:14px; padding:11px 12px;
      border-radius:12px; border:none; text-align:center; white-space:nowrap;
      overflow:hidden; text-overflow:ellipsis;
      background:var(--primary-color, #03a9f4); color:var(--text-primary-color, #fff);
    }
    .unifia-btn.unifia-ghost {
      background:transparent; color:var(--secondary-text-color, #9e9e9e);
      border:1px solid var(--divider-color, #444);
    }
    .unifia-btn:disabled { opacity:.55; cursor:default; }
    .unifia-err { padding:6px 18px 0; font-size:13px; color:var(--error-color, #ef5350); }
    .unifia-bar { height:3px; margin-top:14px; background:var(--divider-color, #333); }
    .unifia-bar i { display:block; height:100%; width:100%; background:var(--primary-color, #03a9f4); }
  `;
}

// The popup has to live *inside* the `home-assistant` element, not next to it
// on the body. Home Assistant hands its connection and API to components
// through Lit context, and a context request only travels **up the DOM tree**:
// a sibling of the root element never reaches the provider, so the camera
// player would find no connection. Being fixed-positioned, the popup covers
// the screen from in there just the same.
function popupRoot() {
  try {
    const root = document.querySelector("home-assistant");
    if (root && root.shadowRoot) return root.shadowRoot;
  } catch (err) {
    /* fall through */
  }
  return document.body;
}

function build() {
  // A plain overlay rather than <dialog>/showModal(): a kiosk WebView cannot be
  // relied on to support the dialog element. A fixed overlay works in every
  // engine.
  const el = document.createElement("div");
  el.className = "unifia-back";
  el.innerHTML = `
    <div class="unifia-popup" role="dialog" aria-modal="true">
      <div class="unifia-head">
        <div class="unifia-grow">
          <div class="unifia-title"></div>
          <div class="unifia-sub"></div>
        </div>
        <button class="unifia-x" type="button">&#10005;</button>
      </div>
      <div class="unifia-img"></div>
      <div class="unifia-rows"></div>
      <div class="unifia-err"></div>
      <div class="unifia-btns"></div>
      <div class="unifia-bar"><i></i></div>
    </div>`;
  el.querySelector(".unifia-x").addEventListener("click", () => close());
  el.addEventListener("click", (ev) => {
    // Only a tap on the backdrop itself closes, not one inside the popup.
    if (ev.target === el) close();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && el.classList.contains("unifia-open")) close();
  });
  return el;
}

// Puts the popup and its stylesheet into the frontend root, and puts them back
// if a re-render of that root has removed them. The two have to travel
// together: a stylesheet only applies inside the tree it sits in, so a dialog
// that returned without it would render as unstyled, unpositioned text in the
// middle of the page.
function mount() {
  const root = popupRoot();
  if (!styleEl || !styleEl.isConnected) {
    styleEl = document.createElement("style");
    styleEl.textContent = styles();
    root.appendChild(styleEl);
  }
  if (!dialog) dialog = build();
  if (!dialog.isConnected) root.appendChild(dialog);
  return dialog;
}

function close() {
  if (closeTimer) clearTimeout(closeTimer);
  closeTimer = null;
  imageToken += 1;
  if (!dialog) return;
  dialog.classList.remove("unifia-open");
  // Emptying the box tears the player down. Without this a WebRTC or MJPEG
  // stream would keep running behind a closed popup, on every device that saw
  // it, consuming bandwidth and battery for a hidden picture.
  const box = dialog.querySelector(".unifia-img");
  if (box) {
    box.textContent = "";
    box.className = "unifia-img unifia-empty";
  }
}

function headings(data) {
  if (data.kind === "doorbell") {
    return data.guard
      ? translate("doorbell_for", { name: data.guard })
      : translate("doorbell");
  }
  return translate(data.kind === "denied" ? "denied" : "granted");
}

function detailRows(data) {
  const rows = [];
  if (data.kind !== "doorbell") {
    if (data.actor) rows.push([translate("who"), data.actor]);
    if (data.method) rows.push([translate("method"), data.method]);
  }
  if (data.reader) rows.push([translate("reader"), data.reader]);
  return rows
    .map(
      ([label, value]) =>
        `<div class="unifia-row"><span>${esc(label)}</span><span>${esc(value)}</span></div>`,
    )
    .join("");
}

async function signedCaptureUrl(hass, captureId) {
  try {
    const res = await hass.callWS({
      type: "auth/sign_path",
      path: CAPTURE_URL + encodeURIComponent(captureId),
      expires: SIGN_TTL,
    });
    return (res && res.path) || "";
  } catch (err) {
    return "";
  }
}

function loads(img, url) {
  return new Promise((resolve) => {
    img.onload = () => resolve(true);
    img.onerror = () => resolve(false);
    img.src = url;
  });
}

// Descends open shadow roots looking for a picture that actually has pixels.
// Home Assistant's player nests a video inside a player inside itself, and
// whether it is really running cannot be told from the outside any other way.
function playing(node, depth) {
  if (!node || depth < 0) return false;
  const media = node.querySelectorAll
    ? node.querySelectorAll("video, img")
    : [];
  for (const el of media) {
    if (el.videoWidth > 0 || el.naturalWidth > 0) return true;
  }
  const children = node.querySelectorAll ? node.querySelectorAll("*") : [];
  for (const child of children) {
    if (child.shadowRoot && playing(child.shadowRoot, depth - 1)) return true;
  }
  return false;
}

// Called when one of the two media paths has finished, successfully or not.
// When the last one is done and nothing ended up in the box, the placeholder
// takes over — an empty frame would look like the popup itself had failed.
function mediaDone(box, token) {
  if (token !== imageToken) return;
  mediaPending -= 1;
  if (mediaPending > 0 || box.children.length) return;
  box.className = "unifia-img unifia-empty";
  box.textContent = translate("no_image");
  note("none");
}

// Home Assistant's own player, which is what chooses WebRTC or HLS. It is only
// used when the frontend has already defined it: creating the element before
// its definition is registered yields a second, permanently broken instance.
async function showLive(box, entityId, token) {
  try {
    const hass = currentHass();
    const state = hass && hass.states ? hass.states[entityId] : null;
    if (!state || !customElements.get("ha-camera-stream")) return;

    let player;
    try {
      player = document.createElement("ha-camera-stream");
      // hass before stateObj, and both before the element is in the document:
      // the player asks the camera for its capabilities the moment stateObj
      // changes, and without hass by then that call throws.
      player.hass = hass;
      player.stateObj = state;
      player.controls = false;
      player.muted = true;
      player.style.width = "100%";
      // Kept out of sight until it has a frame, so a player that never starts
      // cannot leave an empty box where the snapshot would have been.
      player.style.position = "absolute";
      player.style.opacity = "0";
      player.style.pointerEvents = "none";
      box.appendChild(player);
    } catch (err) {
      return;
    }

    for (let waited = 0; waited < LIVE_WAIT_MS; waited += LIVE_POLL_MS) {
      if (token !== imageToken) {
        player.remove();
        return;
      }
      if (playing(player.shadowRoot, 3)) {
        liveShown = true;
        player.style.position = "";
        player.style.opacity = "";
        player.style.pointerEvents = "";
        box.className = "unifia-img unifia-live";
        // Everything else in the box was the snapshot standing in until now.
        for (const other of [...box.children]) {
          if (other !== player) other.remove();
        }
        note("live");
        return;
      }
      await sleep(LIVE_POLL_MS);
    }
    player.remove();
    note("live-failed");
  } finally {
    mediaDone(box, token);
  }
}

// The captured snapshot: always shown first, because it is there in a moment
// and a doorbell must not wait for a stream to negotiate.
async function showSnapshot(box, captureId, token) {
  try {
    const img = document.createElement("img");
    for (let attempt = 0; attempt < IMAGE_TRIES; attempt++) {
      const hass = currentHass();
      if (!hass || token !== imageToken) return;
      // Re-signed on every try: a browser will not re-request a URL whose load
      // just failed, and a fresh signature makes it a different URL.
      const url = await signedCaptureUrl(hass, captureId);
      if (url && (await loads(img, url))) {
        // The live picture may have taken over meanwhile; it wins.
        if (token !== imageToken || liveShown) return;
        box.className = "unifia-img";
        for (const other of [...box.children]) {
          if (other.tagName !== "HA-CAMERA-STREAM") other.remove();
        }
        box.insertBefore(img, box.firstChild);
        note("snapshot");
        return;
      }
      await sleep(IMAGE_RETRY_MS);
    }
  } finally {
    mediaDone(box, token);
  }
}

function fillMedia(box, data) {
  const token = ++imageToken;
  liveShown = false;
  mediaPending = 0;
  box.className = "unifia-img";
  box.textContent = "";

  if (!data.capture_id && !data.camera) {
    box.className = "unifia-img unifia-empty";
    box.textContent = translate("no_image");
    note("none");
    return;
  }

  // Counted before either is started, so a path that gives up straight away
  // cannot bring the count to zero while the other one is still trying.
  if (data.capture_id) mediaPending += 1;
  if (data.camera) mediaPending += 1;

  // Both are started at once. The snapshot is there in a moment and fills the
  // gap; the live picture takes over as soon as it really has one. A doorbell
  // must not wait for a stream to negotiate before showing anything.
  note(data.camera ? "live-pending" : "snapshot-pending");
  if (data.capture_id) showSnapshot(box, data.capture_id, token);
  if (data.camera) showLive(box, data.camera, token);
}

function serviceFor(entityId, state) {
  const domain = String(entityId).split(".")[0];
  const resolve = ACTIONS[domain];
  return resolve ? resolve(state) : ["homeassistant", "turn_on"];
}

function fillButtons(box, errBox, data) {
  box.innerHTML = "";
  errBox.textContent = "";
  const hass = currentHass();

  for (const entityId of (data.entities || []).slice(0, MAX_BUTTONS)) {
    const state = hass && hass.states ? hass.states[entityId] : null;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "unifia-btn";
    button.textContent =
      (state && state.attributes && state.attributes.friendly_name) || entityId;
    button.addEventListener("click", async () => {
      const live = currentHass();
      if (!live) return;
      button.disabled = true;
      const [domain, service] = serviceFor(entityId, live.states[entityId]);
      try {
        await live.callService(domain, service, { entity_id: entityId });
        close();
      } catch (err) {
        errBox.textContent = translate("failed");
        button.disabled = false;
      }
    });
    box.appendChild(button);
  }

  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "unifia-btn unifia-ghost";
  dismiss.textContent = translate("close");
  dismiss.addEventListener("click", () => close());
  box.appendChild(dismiss);
}

function startCountdown(bar, seconds) {
  // Reset without a transition, then run it — otherwise the bar would animate
  // back to full when a second event replaces the first. The second step waits
  // for the next frame: a transition does not run on an element that was not
  // being rendered yet, and the popup has only just been made visible.
  bar.style.transition = "none";
  bar.style.width = "100%";
  void bar.offsetWidth;
  requestAnimationFrame(() => {
    bar.style.transition = `width ${seconds}s linear`;
    bar.style.width = "0%";
  });
}

function show(data) {
  dialog = mount();

  dialog.querySelector(".unifia-title").textContent = headings(data);
  dialog.querySelector(".unifia-sub").textContent = data.door_name || "";
  dialog.querySelector(".unifia-rows").innerHTML = detailRows(data);

  const errBox = dialog.querySelector(".unifia-err");
  fillButtons(dialog.querySelector(".unifia-btns"), errBox, data);
  fillMedia(dialog.querySelector(".unifia-img"), data);

  const seconds = Math.max(5, Number(data.timeout) || 30);
  if (closeTimer) clearTimeout(closeTimer);
  closeTimer = setTimeout(() => close(), seconds * 1000);

  // Made visible first, then the bar started — the other way round the browser
  // has nothing to animate, because the element was still display:none.
  dialog.classList.add("unifia-open");
  startCountdown(dialog.querySelector(".unifia-bar i"), seconds);
}

// ---- wiring ------------------------------------------------------------

function meantForMe(data) {
  const wanted = data.users || [];
  if (!wanted.length) return true;
  const hass = currentHass();
  const me = hass && hass.user ? hass.user.id : null;
  return !!me && wanted.includes(me);
}

// The popup arrives as a state change of a per-door event entity, not as a
// custom bus event: Home Assistant only lets an *administrator* subscribe to a
// custom event, so a browser signed in as a restricted user never receives one.
// Every user may follow state changes, so that is the road taken.
function onStateChanged(event) {
  try {
    const data = (event && event.data) || {};
    const state = data.new_state;
    if (!state || !state.attributes || !state.attributes[MARKER]) return;
    const old = data.old_state;
    // An entity appearing is not a doorbell: the carrier restores its last
    // event whenever Home Assistant starts.
    if (!old) return;
    // Nor is one coming back from a reload of the integration. The carrier is
    // unavailable while it is gone and returns carrying the restored event, so
    // a step out of "unavailable" is a restore and never a new event. Only that
    // one state counts — a door configured a moment ago starts out "unknown",
    // and its first real event has to get through.
    if (old.state === "unavailable") return;
    // Nor is a mere attribute refresh of the same event.
    if (old.state === state.state) return;
    if (!state.attributes.kind || !meantForMe(state.attributes)) return;
    show(state.attributes);
  } catch (err) {
    // A popup must never be able to break the page it lives on.
  }
}

// A small, deliberate diagnostic surface. A kiosk device offers no console, so
// this is the only way to tell "the module never loaded" apart from "it loaded
// but never got a connection".
function report(state, detail) {
  window.unifiAccessPopup = { state, detail: detail || "", marker: MARKER };
}

(async function start() {
  if (window.__unifiAccessPopupLoaded) return;
  window.__unifiAccessPopupLoaded = true;
  report("loaded");

  for (let attempt = 0; attempt < 5; attempt++) {
    const hass = await waitForHass();
    if (!hass) {
      report("no-hass", "frontend root not found");
      return;
    }
    // Self-test for devices without a console: open the dashboard with
    // #uapopup-test appended and a demo popup appears at once. Seeing it means
    // the module loaded, parsed, found Home Assistant and can draw itself.
    if (attempt === 0 && String(location.hash).indexOf("uapopup-test") >= 0) {
      show({
        kind: "doorbell",
        door_name: `Self-test · ${(hass.user && hass.user.name) || "?"}`,
        guard: "",
        timeout: 20,
        entities: [],
        capture_id: "",
      });
    }
    try {
      await hass.connection.subscribeEvents(onStateChanged, "state_changed");
      report("listening");
      return;
    } catch (err) {
      // A connection that is not up yet at load time must not disable the
      // popup for the rest of the session.
      report("retrying", String(err));
      await sleep(2000);
    }
  }
  report("failed", "could not subscribe");
})();
