/*
 * UniFi Access — Guest Pass card
 * Bundled with the hass-unifi-access integration and auto-registered.
 * Lovelace type: custom:unifi-access-guest-card
 *
 * The UI follows Home Assistant's language (hass.locale.language) — de, en,
 * it, nl and zh-Hans are bundled; unknown languages fall back to English.
 */

const DOMAIN = "unifi_access";

// ---- translations ------------------------------------------------------
const I18N = {
  de: {
    header: "UniFi Access · Gastzugänge",
    header_short: "Gastzugänge",
    loading: "Lädt…",
    empty: "Noch keine Gastzugänge.",
    error_prefix: "Fehler: ",
    new_pass: "+ Neuer Gastzugang",
    f_name_label: "Name des Gasts",
    f_name_ph: "Max Mustermann",
    f_doors: "Türen (mind. eine)",
    all_doors: "Alle Türen",
    f_from: "Gültig ab",
    f_until: "Gültig bis",
    f_cred_label: "Zugangsart (mind. eine)",
    cred_pin: "PIN-Code",
    cred_qr: "QR-Code",
    btn_cancel: "Abbrechen",
    btn_create: "Erstellen",
    btn_extend: "Verlängern",
    ct_inactive: "Zugangsdaten nur bei aktivem Pass verfügbar",
    act_extend: "Verlängern",
    act_revoke: "Widerrufen",
    act_delete: "Löschen",
    btn_adopt: "Übernehmen",
    act_adopt: "In HA übernehmen",
    ct_unmanaged: "In Home Assistant nicht verwaltet. Beim Übernehmen werden Türen und Zugangsart neu festgelegt; ein vorhandener PIN wird dabei ersetzt.",
    pin_present: "PIN vorhanden, hier nicht bekannt",
    confirm_delete: "Gastzugang „{name}“ endgültig löschen? Dies kann nicht rückgängig gemacht werden.",
    delete_failed: "Löschen fehlgeschlagen: ",
    until_prefix: "bis ",
    arrived_prefix: "Angekommen ",
    confirm_revoke: "Gastzugang „{name}“ widerrufen?",
    revoke_failed: "Widerrufen fehlgeschlagen: ",
    err_period: "Bitte Zeitraum angeben.",
    err_order: "„Gültig bis“ muss nach „Gültig ab“ liegen.",
    err_name: "Bitte einen Namen eingeben.",
    err_cred: "Bitte mindestens eine Zugangsart wählen.",
    err_door: "Bitte mindestens eine Tür wählen.",
    status_active: "Aktiv",
    status_expired: "Abgelaufen",
    status_revoked: "Widerrufen",
  },
  en: {
    header: "UniFi Access · Guest Passes",
    header_short: "Guest Passes",
    loading: "Loading…",
    empty: "No guest passes yet.",
    error_prefix: "Error: ",
    new_pass: "+ New guest pass",
    f_name_label: "Guest name",
    f_name_ph: "Jane Doe",
    f_doors: "Doors (at least one)",
    all_doors: "All doors",
    f_from: "Valid from",
    f_until: "Valid until",
    f_cred_label: "Access type (at least one)",
    cred_pin: "PIN code",
    cred_qr: "QR code",
    btn_cancel: "Cancel",
    btn_create: "Create",
    btn_extend: "Extend",
    ct_inactive: "Credentials are only available while the pass is active",
    act_extend: "Extend",
    act_revoke: "Revoke",
    act_delete: "Delete",
    btn_adopt: "Adopt",
    act_adopt: "Adopt into HA",
    ct_unmanaged: "Not managed in Home Assistant. Adopting sets the doors and the credential type anew; an existing PIN is replaced.",
    pin_present: "PIN exists, not known here",
    confirm_delete: "Permanently delete guest pass “{name}”? This cannot be undone.",
    delete_failed: "Delete failed: ",
    until_prefix: "until ",
    arrived_prefix: "Arrived ",
    confirm_revoke: "Revoke guest pass “{name}”?",
    revoke_failed: "Revoke failed: ",
    err_period: "Please specify a time period.",
    err_order: "“Valid until” must be after “Valid from”.",
    err_name: "Please enter a name.",
    err_cred: "Please choose at least one access type.",
    err_door: "Please choose at least one door.",
    status_active: "Active",
    status_expired: "Expired",
    status_revoked: "Revoked",
  },
  it: {
    header: "UniFi Access · Pass ospiti",
    header_short: "Pass ospiti",
    loading: "Caricamento…",
    empty: "Nessun pass ospite.",
    error_prefix: "Errore: ",
    new_pass: "+ Nuovo pass ospite",
    f_name_label: "Nome dell'ospite",
    f_name_ph: "Mario Rossi",
    f_doors: "Porte (almeno una)",
    all_doors: "Tutte le porte",
    f_from: "Valido dal",
    f_until: "Valido fino al",
    f_cred_label: "Tipo di accesso (almeno uno)",
    cred_pin: "Codice PIN",
    cred_qr: "Codice QR",
    btn_cancel: "Annulla",
    btn_create: "Crea",
    btn_extend: "Estendi",
    ct_inactive: "Le credenziali sono disponibili solo quando il pass è attivo",
    act_extend: "Estendi",
    act_revoke: "Revoca",
    act_delete: "Elimina",
    btn_adopt: "Acquisisci",
    act_adopt: "Acquisisci in HA",
    ct_unmanaged: "Non gestito in Home Assistant. Con l'acquisizione porte e tipo di credenziale vengono impostati di nuovo; un PIN esistente viene sostituito.",
    pin_present: "PIN presente, qui non noto",
    confirm_delete: "Eliminare definitivamente il pass ospite “{name}”? L'operazione non è reversibile.",
    delete_failed: "Eliminazione non riuscita: ",
    until_prefix: "fino al ",
    arrived_prefix: "Arrivato il ",
    confirm_revoke: "Revocare il pass ospite “{name}”?",
    revoke_failed: "Revoca non riuscita: ",
    err_period: "Specificare un periodo di tempo.",
    err_order: "“Valido fino al” deve essere successivo a “Valido dal”.",
    err_name: "Inserire un nome.",
    err_cred: "Scegliere almeno un tipo di accesso.",
    err_door: "Scegliere almeno una porta.",
    status_active: "Attivo",
    status_expired: "Scaduto",
    status_revoked: "Revocato",
  },
  nl: {
    header: "UniFi Access · Gastpassen",
    header_short: "Gastpassen",
    loading: "Laden…",
    empty: "Nog geen gastpassen.",
    error_prefix: "Fout: ",
    new_pass: "+ Nieuwe gastpas",
    f_name_label: "Naam van de gast",
    f_name_ph: "Jan Jansen",
    f_doors: "Deuren (minstens één)",
    all_doors: "Alle deuren",
    f_from: "Geldig vanaf",
    f_until: "Geldig tot",
    f_cred_label: "Toegangstype (minstens één)",
    cred_pin: "Pincode",
    cred_qr: "QR-code",
    btn_cancel: "Annuleren",
    btn_create: "Aanmaken",
    btn_extend: "Verlengen",
    ct_inactive: "Inloggegevens zijn alleen beschikbaar zolang de pas actief is",
    act_extend: "Verlengen",
    act_revoke: "Intrekken",
    act_delete: "Verwijderen",
    btn_adopt: "Overnemen",
    act_adopt: "Overnemen in HA",
    ct_unmanaged: "Niet beheerd in Home Assistant. Bij het overnemen worden deuren en soort toegangsbewijs opnieuw ingesteld; een bestaande pincode wordt vervangen.",
    pin_present: "Pincode aanwezig, hier niet bekend",
    confirm_delete: "Gastpas “{name}” definitief verwijderen? Dit kan niet ongedaan worden gemaakt.",
    delete_failed: "Verwijderen mislukt: ",
    until_prefix: "tot ",
    arrived_prefix: "Aangekomen ",
    confirm_revoke: "Gastpas “{name}” intrekken?",
    revoke_failed: "Intrekken mislukt: ",
    err_period: "Geef een tijdsperiode op.",
    err_order: "“Geldig tot” moet na “Geldig vanaf” liggen.",
    err_name: "Voer een naam in.",
    err_cred: "Kies minstens één toegangstype.",
    err_door: "Kies minstens één deur.",
    status_active: "Actief",
    status_expired: "Verlopen",
    status_revoked: "Ingetrokken",
  },
  "zh-Hans": {
    header: "UniFi Access · 访客通行证",
    header_short: "访客通行证",
    loading: "加载中…",
    empty: "暂无访客通行证。",
    error_prefix: "错误：",
    new_pass: "+ 新建访客通行证",
    f_name_label: "访客姓名",
    f_name_ph: "张三",
    f_doors: "门（至少一扇）",
    all_doors: "所有门",
    f_from: "生效时间",
    f_until: "失效时间",
    f_cred_label: "访问方式（至少一种）",
    cred_pin: "PIN 码",
    cred_qr: "二维码",
    btn_cancel: "取消",
    btn_create: "创建",
    btn_extend: "延长",
    ct_inactive: "仅在通行证有效期内可查看凭据",
    act_extend: "延长",
    act_revoke: "撤销",
    act_delete: "删除",
    btn_adopt: "接管",
    act_adopt: "接管到 HA",
    ct_unmanaged: "未在 Home Assistant 中管理。接管时将重新设置门和凭据类型；已有的 PIN 码会被替换。",
    pin_present: "存在 PIN 码，此处未知",
    confirm_delete: "确定要永久删除访客通行证“{name}”吗？此操作无法撤销。",
    delete_failed: "删除失败：",
    until_prefix: "至 ",
    arrived_prefix: "已到达 ",
    confirm_revoke: "撤销访客通行证“{name}”？",
    revoke_failed: "撤销失败：",
    err_period: "请指定时间段。",
    err_order: "“失效时间”必须晚于“生效时间”。",
    err_name: "请输入姓名。",
    err_cred: "请至少选择一种访问方式。",
    err_door: "请至少选择一扇门。",
    status_active: "有效",
    status_expired: "已过期",
    status_revoked: "已撤销",
  },
};

// Maps a pass status to its translation key and colour class. The badge shows
// three states (active / expired / revoked); upcoming and arrived both map to
// active.
const STATUS = {
  upcoming: { key: "status_active", cls: "active" },
  arrived: { key: "status_active", cls: "active" },
  expired: { key: "status_expired", cls: "expired" },
  revoked: { key: "status_revoked", cls: "revoked" },
};

class UnifiAccessGuestCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._built = false;
    this._loaded = false;
    this._busy = false;
    this._lang = "en";
    this._doors = [];
    this._passes = [];
    this._error = null;
    this._mode = "create"; // "create" | "extend" | "adopt"
    this._extendId = null;
    // The visitor being taken over from UniFi, while the form is in adopt mode.
    this._adoptId = null;
    this._creds = new Set(["pin"]);
    this._selDoors = new Set();
    this._expanded = new Set();
    // Subscription handle for the `unifi_access_guest_arrived` HA bus event.
    this._sub = false;
    this._unsub = null;
    // Incremented on every disconnect so a subscription that resolves after
    // the card is gone can be recognised and dropped instead of leaking.
    this._gen = 0;
  }

  setConfig(config) {
    this._config = config || {};
    // Set by a card that draws its own frame around this one: the chrome and
    // the long title are then left out, because both already exist outside.
    this._embedded = !!this._config.embedded;
  }

  set hass(hass) {
    this._hass = hass;
    this._lang = this._resolveLang(hass);
    if (!this._built) this._build();
    if (!this._sub) this._subscribe();
    if (!this._loaded) {
      this._loaded = true;
      this._loadData();
    }
  }

  getCardSize() {
    return 6;
  }

  static getStubConfig() {
    return {};
  }

  // ---- live refresh -----------------------------------------------------
  // The card's data comes from the list_guest_passes action (not entity
  // states), so it cannot subscribe to state_changed like the last-access
  // card. Instead it re-fetches on (re)connect, when the tab becomes visible
  // again, and on a periodic poll — so externally-made changes (new/expired/
  // revoked passes, status transitions) appear without a manual reload.

  connectedCallback() {
    if (this._loaded) this._refresh();
    if (!this._sub) this._subscribe();
    if (this._poll) clearInterval(this._poll);
    this._poll = setInterval(() => this._refresh(), 60000);
    this._onVisible = () => {
      if (document.visibilityState === "visible") this._refresh();
    };
    document.addEventListener("visibilitychange", this._onVisible);
  }

  disconnectedCallback() {
    this._gen += 1;
    if (this._poll) clearInterval(this._poll);
    this._poll = null;
    if (this._onVisible) {
      document.removeEventListener("visibilitychange", this._onVisible);
    }
    this._onVisible = null;
    if (typeof this._unsub === "function") this._dropSubscription(this._unsub);
    this._unsub = null;
    this._sub = false;
  }

  // Unsubscribing returns a promise that rejects once the connection is gone;
  // swallow it so a closed connection does not surface as an unhandled error.
  _dropSubscription(unsub) {
    try {
      const result = unsub();
      if (result && typeof result.then === "function") result.catch(() => {});
    } catch (err) {
      /* connection already closed */
    }
  }

  // Subscribe to the `unifi_access_guest_arrived` HA bus event so the card
  // refreshes when a guest pass is first used, without waiting for the poll.
  _subscribe() {
    if (this._sub || !this._hass || !this._hass.connection) return;
    this._sub = true;
    const gen = this._gen;
    this._hass.connection
      .subscribeEvents(() => this._refresh(), "unifi_access_guest_arrived")
      .then((unsub) => {
        // The card was disconnected while subscribing — drop it right away,
        // otherwise it would stay active with nothing holding its handle.
        if (gen !== this._gen) {
          this._dropSubscription(unsub);
          return;
        }
        this._unsub = unsub;
      })
      .catch(() => {
        if (gen === this._gen) this._sub = false;
      });
  }

  _refresh() {
    // Skip while a service call runs or the form is open — a reload would
    // discard in-progress form input and the door selection.
    if (!this._hass || this._busy) return;
    if (this._el && !this._el.form.classList.contains("hidden")) return;
    this._loadData();
  }

  // ---- i18n -------------------------------------------------------------

  _resolveLang(hass) {
    const raw = String(
      (hass && hass.locale && hass.locale.language) ||
        (hass && hass.language) ||
        "en",
    );
    if (I18N[raw]) return raw;
    const base = raw.split("-")[0];
    return I18N[base] ? base : "en";
  }

  _t(key, vars) {
    const dict = I18N[this._lang] || I18N.en;
    let s = dict[key] !== undefined ? dict[key] : I18N.en[key];
    if (s === undefined) return key;
    if (vars) {
      for (const k of Object.keys(vars)) s = s.replace(`{${k}}`, vars[k]);
    }
    return s;
  }

  // ---- service helpers --------------------------------------------------

  async _call(service, data, withResponse) {
    const res = await this._hass.callService(
      DOMAIN,
      service,
      data || {},
      undefined,
      false,
      !!withResponse,
    );
    return res ? res.response : undefined;
  }

  async _loadData() {
    if (this._loadingData) return;
    this._loadingData = true;
    try {
      const resp = await this._call("list_guest_passes", {}, true);
      this._doors = (resp && resp.doors) || [];
      this._passes = (resp && resp.passes) || [];
      this._error = null;
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
    } finally {
      this._loadingData = false;
    }
    // The form (incl. the door selection) may have opened while the fetch was
    // in flight — don't rebuild the door list underneath it.
    if (this._el && this._el.form.classList.contains("hidden")) {
      this._fillDoors();
    }
    this._renderList();
  }

  // ---- build (once) -----------------------------------------------------

  _build() {
    this._built = true;
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 0; }
        .head {
          display:flex; align-items:center; gap:10px;
          padding:16px 18px 12px; font-size:18px; font-weight:500;
        }
        .head svg { width:22px; height:22px; fill: var(--primary-color); }
        /* Embedded in another card, the outer card already provides frame and
           padding; a second set of both would nest two frames. */
        .embedded { background:none; border:none; box-shadow:none; }
        .embedded .head { padding:2px 0 10px; }
        .embedded .section { padding:0; }
        .section { padding: 4px 14px 14px; }
        .divider { height:1px; background: var(--divider-color); }
        .muted { color: var(--secondary-text-color); font-size: 13px; padding: 10px 4px; }
        .err { color: var(--error-color); font-size: 13px; padding: 8px 4px; }

        /* ---- pass list ---- */
        .pass {
          border-radius: var(--ua-entry-radius,12px);
          margin-top: var(--ua-entry-gap,8px);
          background: var(--ua-entry-background, var(--secondary-background-color));
          border: var(--ua-entry-border, none);
        }
        .pass:first-child { margin-top:2px; }
        .phead {
          display:flex; align-items:center; gap:11px; padding:10px 12px; cursor:pointer;
        }
        .av {
          width:34px; height:34px; border-radius:9px; flex:0 0 auto;
          display:flex; align-items:center; justify-content:center;
          color:#fff; font-size:13px; font-weight:600;
        }
        .pinfo { flex:1; min-width:0; }
        .pinfo b { font-size:14px; font-weight:500; display:block;
          white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .pinfo span { font-size:12px; color: var(--secondary-text-color); }
        .badge {
          font-size:11px; padding:3px 9px; border-radius:20px; white-space:nowrap; font-weight:600;
        }
        .badge.active   { background: rgba(3,169,244,.18); color:#4fc3f7; }
        .badge.expired  { background: var(--divider-color); color: var(--secondary-text-color); }
        .badge.revoked  { background: rgba(255,167,38,.18); color:#ffa726; }
        .pdetail { padding:4px 14px 14px; border-top:1px solid var(--divider-color); text-align:center; }
        .ct { font-size:11px; text-transform:uppercase; letter-spacing:.5px;
          color: var(--secondary-text-color); margin:12px 0 6px; }
        .pin {
          font-family: ui-monospace, Menlo, Consolas, monospace;
          font-size:30px; font-weight:600; letter-spacing:6px;
          padding:12px; border-radius:9px; background: var(--card-background-color);
          color: var(--primary-text-color);
        }
        .pdetail img { width:170px; height:170px; border-radius:9px; background:#fff; padding:8px; }
        .actions { display:flex; gap:8px; }
        .lnk {
          background:none; border:none; cursor:pointer; font-family:inherit;
          color: var(--primary-color); font-size:13px; padding:6px 4px;
        }
        .lnk.danger { color: var(--error-color); }
        .lnk:hover { text-decoration:underline; }
        /* A pass that only exists in UniFi offers two icons instead of the
           three links: it can be adopted or deleted, nothing else. */
        .iconbar { justify-content:center; gap:22px; margin-top:12px; }
        .iconbtn {
          background:none; border:none; cursor:pointer; padding:6px;
          color: var(--primary-color); --mdc-icon-size:26px; line-height:0;
        }
        .iconbtn.danger { color: var(--error-color); }

        /* ---- form ---- */
        .toggle {
          width:100%; margin-top:10px; padding:12px; border-radius:11px;
          border:1px dashed var(--primary-color); color: var(--primary-color);
          background:none; cursor:pointer; font-size:14px; font-family:inherit;
        }
        .form { margin-top:8px; }
        /* The extend form sits inside the guest's own block, so it inherits
           the centred detail layout and has to be reset to a normal form. */
        .pdetail .form {
          text-align:left; margin-top:14px; padding-top:12px;
          border-top:1px solid var(--divider-color);
        }
        .field { margin-bottom:12px; }
        .field label { display:block; font-size:12px; color: var(--secondary-text-color); margin-bottom:5px; }
        .field input, .field select {
          width:100%; box-sizing:border-box; padding:10px 11px; font-size:14px; font-family:inherit;
          border:1px solid var(--divider-color); border-radius:9px;
          background: var(--card-background-color); color: var(--primary-text-color);
        }
        .row { display:flex; gap:10px; }
        .row .field { flex:1; }
        .doorlist {
          display:flex; flex-direction:column;
          border:1px solid var(--divider-color); border-radius:9px; overflow:hidden;
        }
        .dchk {
          display:flex; align-items:center; gap:10px; padding:9px 11px;
          cursor:pointer; font-size:13.5px; color: var(--primary-text-color);
        }
        .dchk:hover { background: var(--card-background-color); }
        .dchk input { width:17px; height:17px; margin:0; accent-color: var(--primary-color); }
        .dchk.dall { font-weight:600; border-bottom:1px solid var(--divider-color); }
        .seg { display:flex; gap:8px; }
        .seg button {
          flex:1; padding:10px; border-radius:9px; font-size:13px; cursor:pointer; font-family:inherit;
          border:1px solid var(--divider-color); background: var(--card-background-color);
          color: var(--secondary-text-color);
        }
        .seg button.on { background: var(--primary-color); color:#fff; border-color: var(--primary-color); }
        .formact { display:flex; gap:10px; margin-top:4px; }
        .btn {
          flex:1; padding:12px; border-radius:10px; font-size:14px; font-weight:500;
          cursor:pointer; font-family:inherit; border:none;
        }
        .btn.primary { background: var(--primary-color); color:#fff; }
        .btn.ghost { background:none; border:1px solid var(--divider-color); color: var(--primary-text-color); }
        .btn[disabled] { opacity:.5; cursor:default; }
        .ferr { color: var(--error-color); font-size:12.5px; margin-bottom:8px; }
        .hidden { display:none !important; }
      </style>
      <ha-card class="${this._embedded ? "embedded" : ""}">
        <div class="head">
          <svg viewBox="0 0 24 24"><path d="M12 1 3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4Z"/></svg>
          ${this._esc(this._t(this._embedded ? "header_short" : "header"))}
        </div>
        <div class="section">
          <div id="list" class="muted">${this._esc(this._t("loading"))}</div>
          <button id="toggle" class="toggle">${this._esc(this._t("new_pass"))}</button>
          <div id="form" class="form hidden">
            <div class="field">
              <label>${this._esc(this._t("f_name_label"))}</label>
              <input id="f-name" type="text" placeholder="${this._esc(this._t("f_name_ph"))}" />
            </div>
            <div class="field" id="f-doorwrap">
              <label>${this._esc(this._t("f_doors"))}</label>
              <div id="f-doors" class="doorlist"></div>
            </div>
            <div class="row">
              <div class="field"><label>${this._esc(this._t("f_from"))}</label>
                <input id="f-from" type="datetime-local" /></div>
              <div class="field"><label>${this._esc(this._t("f_until"))}</label>
                <input id="f-until" type="datetime-local" /></div>
            </div>
            <div class="field" id="f-credwrap">
              <label>${this._esc(this._t("f_cred_label"))}</label>
              <div class="seg">
                <button id="c-pin" type="button">${this._esc(this._t("cred_pin"))}</button>
                <button id="c-qr" type="button">${this._esc(this._t("cred_qr"))}</button>
              </div>
            </div>
            <div id="f-err" class="ferr hidden"></div>
            <div class="formact">
              <button id="f-cancel" class="btn ghost">${this._esc(this._t("btn_cancel"))}</button>
              <button id="f-submit" class="btn primary">${this._esc(this._t("btn_create"))}</button>
            </div>
          </div>
        </div>
      </ha-card>
    `;
    const $ = (id) => this.shadowRoot.getElementById(id);
    this._el = {
      list: $("list"), toggle: $("toggle"), form: $("form"),
      name: $("f-name"), doorwrap: $("f-doorwrap"), doors: $("f-doors"),
      from: $("f-from"), until: $("f-until"), credwrap: $("f-credwrap"),
      cPin: $("c-pin"), cQr: $("c-qr"), err: $("f-err"),
      submit: $("f-submit"), cancel: $("f-cancel"),
    };
    // Where the form lives when creating a pass. Extending moves it into the
    // guest's own block instead, so it is obvious who is being extended.
    this._formHome = this._el.form.parentElement;
    this._el.toggle.addEventListener("click", () => this._startCreate());
    this._el.cancel.addEventListener("click", () => this._hideForm());
    this._el.submit.addEventListener("click", () => this._submit());
    this._el.cPin.addEventListener("click", () => this._toggleCred("pin"));
    this._el.cQr.addEventListener("click", () => this._toggleCred("qr"));
  }

  // ---- form helpers -----------------------------------------------------

  _toggleCred(c) {
    if (this._creds.has(c)) this._creds.delete(c);
    else this._creds.add(c);
    this._el.cPin.classList.toggle("on", this._creds.has("pin"));
    this._el.cQr.classList.toggle("on", this._creds.has("qr"));
  }

  // Render the door checkbox list (an "All doors" master toggle + one row
  // per door), reflecting the current selection.
  _fillDoors() {
    if (!this._el) return;
    const total = this._doors.length;
    const allOn = total > 0 && this._selDoors.size === total;
    let html = `
      <label class="dchk dall">
        <input type="checkbox" id="d-all" ${allOn ? "checked" : ""} />
        <span>${this._esc(this._t("all_doors"))}</span>
      </label>`;
    html += this._doors
      .map(
        (d) => `
      <label class="dchk">
        <input type="checkbox" data-door="${this._esc(d.id)}" ${
          this._selDoors.has(d.id) ? "checked" : ""
        } />
        <span>${this._esc(d.name)}</span>
      </label>`,
      )
      .join("");
    this._el.doors.innerHTML = html;

    this._el.doors.querySelectorAll("input[data-door]").forEach((cb) => {
      cb.addEventListener("change", () => {
        if (cb.checked) this._selDoors.add(cb.dataset.door);
        else this._selDoors.delete(cb.dataset.door);
        const all = this.shadowRoot.getElementById("d-all");
        if (all) {
          all.checked =
            this._doors.length > 0 &&
            this._selDoors.size === this._doors.length;
        }
      });
    });
    const allCb = this.shadowRoot.getElementById("d-all");
    if (allCb) {
      allCb.addEventListener("change", () => {
        this._selDoors = new Set(
          allCb.checked ? this._doors.map((d) => d.id) : [],
        );
        this._fillDoors();
      });
    }
  }

  _fmtInput(date) {
    const p = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}`
      + `T${p(date.getHours())}:${p(date.getMinutes())}`;
  }

  _defaultTimes() {
    const now = new Date();
    const later = new Date(now.getTime() + 2 * 3600 * 1000);
    this._el.from.value = this._fmtInput(now);
    this._el.until.value = this._fmtInput(later);
  }

  _startCreate() {
    this._mode = "create";
    this._extendId = null;
    this._formHome.appendChild(this._el.form);
    this._el.name.value = "";
    this._el.name.disabled = false;
    this._el.doorwrap.classList.remove("hidden");
    this._selDoors = new Set();
    this._fillDoors();
    this._el.credwrap.classList.remove("hidden");
    this._creds = new Set(["pin"]);
    this._el.cPin.classList.add("on");
    this._el.cQr.classList.remove("on");
    this._defaultTimes();
    this._el.submit.textContent = this._t("btn_create");
    this._showForm();
  }

  // Taking a UniFi visitor over uses the create form, not the extend form:
  // doors and credential type cannot be read back from the controller, so both
  // have to be chosen again. The name and the window are prefilled.
  _startAdopt(pass) {
    this._mode = "adopt";
    this._adoptId = pass.visitor_id;
    this._el.name.value = pass.name || "";
    this._el.name.disabled = false;
    this._el.doorwrap.classList.remove("hidden");
    this._selDoors = new Set();
    this._fillDoors();
    this._el.credwrap.classList.remove("hidden");
    this._creds = new Set(["pin"]);
    this._el.cPin.classList.add("on");
    this._el.cQr.classList.remove("on");
    // The same window every other mode offers. The visitor's own window is
    // deliberately not reused: the controller rejects an update that would put
    // the visit entirely in the past, which is exactly the case for the expired
    // passes this mode exists for.
    this._defaultTimes();
    this._el.submit.textContent = this._t("btn_adopt");
    this._showForm();
    // Re-render so the form is placed inside this visitor's block.
    this._expanded.add(pass.visitor_id);
    this._renderList();
  }

  _startExtend(pass) {
    this._mode = "extend";
    this._extendId = pass.visitor_id;
    this._el.name.value = pass.name || "";
    this._el.name.disabled = true;
    // Doors cannot be changed on extend — the visitor keeps its resources.
    this._el.doorwrap.classList.add("hidden");
    this._el.credwrap.classList.add("hidden");
    this._defaultTimes();
    this._el.submit.textContent = this._t("btn_extend");
    this._showForm();
    // Re-render so the form is placed inside this guest's block.
    this._expanded.add(pass.visitor_id);
    this._renderList();
  }

  _showForm() {
    this._el.err.classList.add("hidden");
    this._el.form.classList.remove("hidden");
    this._el.toggle.classList.add("hidden");
  }

  _hideForm() {
    this._el.form.classList.add("hidden");
    this._el.toggle.classList.remove("hidden");
    // Back out of the guest's block, so creating a pass opens it at the bottom
    // again and a list re-render cannot leave it orphaned.
    this._formHome.appendChild(this._el.form);
    this._mode = "create";
    this._extendId = null;
    this._adoptId = null;
  }

  // True while the form belongs inside this pass's expanded block — which is
  // the case for extending and for adopting, but not for creating.
  _formInside(visitorId) {
    if (this._el.form.classList.contains("hidden")) return false;
    if (this._mode === "extend") return this._extendId === visitorId;
    if (this._mode === "adopt") return this._adoptId === visitorId;
    return false;
  }

  _formError(msg) {
    this._el.err.textContent = msg;
    this._el.err.classList.remove("hidden");
  }

  async _submit() {
    if (this._busy) return;
    const from = this._el.from.value;
    const until = this._el.until.value;
    if (!from || !until) return this._formError(this._t("err_period"));
    if (until <= from) return this._formError(this._t("err_order"));

    let data;
    let service;
    if (this._mode === "extend") {
      service = "extend_guest_pass";
      data = { visitor_id: this._extendId, valid_from: from, valid_until: until };
    } else {
      const name = this._el.name.value.trim();
      if (!name) return this._formError(this._t("err_name"));
      if (!this._selDoors.size) return this._formError(this._t("err_door"));
      if (!this._creds.size) return this._formError(this._t("err_cred"));
      // Adopting takes the same fields as creating; only the visitor it
      // applies to comes on top.
      const adopt = this._mode === "adopt";
      service = adopt ? "adopt_guest_pass" : "create_guest_pass";
      data = {
        name,
        door_id: [...this._selDoors],
        valid_from: from,
        valid_until: until,
        credentials: [...this._creds],
      };
      if (adopt) data.visitor_id = this._adoptId;
    }

    this._busy = true;
    this._el.submit.disabled = true;
    this._el.err.classList.add("hidden");
    try {
      const result = await this._call(service, data, true);
      if (result && result.visitor_id) this._expanded.add(result.visitor_id);
      this._hideForm();
      await this._loadData();
    } catch (err) {
      this._formError(err && err.message ? err.message : String(err));
    } finally {
      this._busy = false;
      this._el.submit.disabled = false;
    }
  }

  async _revoke(pass) {
    if (this._busy) return;
    if (!confirm(this._t("confirm_revoke", { name: pass.name }))) return;
    this._busy = true;
    try {
      await this._call("revoke_guest_pass", { visitor_id: pass.visitor_id });
      await this._loadData();
    } catch (err) {
      alert(
        this._t("revoke_failed") + (err && err.message ? err.message : err),
      );
    } finally {
      this._busy = false;
    }
  }

  async _delete(pass) {
    if (this._busy) return;
    if (!confirm(this._t("confirm_delete", { name: pass.name }))) return;
    this._busy = true;
    try {
      await this._call("delete_guest_pass", { visitor_id: pass.visitor_id });
      this._expanded.delete(pass.visitor_id);
      await this._loadData();
    } catch (err) {
      alert(
        this._t("delete_failed") + (err && err.message ? err.message : err),
      );
    } finally {
      this._busy = false;
    }
  }

  // ---- list rendering ---------------------------------------------------

  _renderList() {
    if (!this._el) return;
    const list = this._el.list;
    if (this._error) {
      list.className = "err";
      list.textContent = this._t("error_prefix") + this._error;
      return;
    }
    if (!this._passes.length) {
      list.className = "muted";
      list.textContent = this._t("empty");
      return;
    }
    list.className = "";
    list.innerHTML = "";
    this._passes.forEach((p) => list.appendChild(this._renderPass(p)));
  }

  _renderPass(p) {
    const st = STATUS[p.status] || STATUS.expired;
    const expanded = this._expanded.has(p.visitor_id);
    const until = new Date((p.valid_until || 0) * 1000).toLocaleString();
    // A pass the registry does not hold: it exists in UniFi, but its doors and
    // its PIN cannot be read back from the controller. An older backend that
    // does not send the flag at all is treated as managed, as before.
    const managed = p.managed !== false;
    const creds = managed
      ? (p.credentials || []).map((c) => (c === "qr" ? "QR" : "PIN")).join(" + ")
      : p.has_pin
        ? "PIN"
        : "";

    // Show "Angekommen <time>" in green only while the pass is active
    // (arrived) or expired; otherwise show the validity end time.
    const showArrived =
      p.arrived_at && (p.status === "arrived" || p.status === "expired");
    let tail;
    if (showArrived) {
      const arrived = new Date(p.arrived_at * 1000).toLocaleString();
      tail =
        `<span style="color:#66bb6a">` +
        `${this._esc(this._t("arrived_prefix"))}${this._esc(arrived)}` +
        `</span>`;
    } else {
      tail = `${this._esc(this._t("until_prefix"))}${this._esc(until)}`;
    }

    const wrap = document.createElement("div");
    wrap.className = "pass";

    const head = document.createElement("div");
    head.className = "phead";
    head.innerHTML = `
      <div class="av" style="background:${this._color(p.name)}">${this._esc(
        this._initials(p.name),
      )}</div>
      <div class="pinfo">
        <b>${this._esc(p.name || "—")}</b>
        <span>${[this._esc(p.door_name || ""), this._esc(creds), tail]
          .filter(Boolean)
          .join(" · ")}</span>
      </div>
      <span class="badge ${st.cls}">${this._esc(this._t(st.key))}</span>`;
    head.addEventListener("click", () => {
      if (expanded) {
        // Collapsing the guest whose form is open cancels the extension —
        // otherwise the form would be left with nowhere to go.
        if (this._formInside(p.visitor_id)) this._hideForm();
        this._expanded.delete(p.visitor_id);
      } else {
        this._expanded.add(p.visitor_id);
      }
      this._renderList();
    });
    wrap.appendChild(head);

    if (expanded) {
      const det = document.createElement("div");
      det.className = "pdetail";
      let inner = "";
      if (!managed) {
        inner += `<div class="ct">${this._esc(this._t("ct_unmanaged"))}</div>`;
        if (p.has_pin) {
          inner += `<div class="ct">${this._esc(this._t("pin_present"))}</div>`;
        }
      } else {
        if (p.pin) {
          inner += `<div class="ct">${this._esc(this._t("cred_pin"))}</div><div class="pin">${this._esc(p.pin)}</div>`;
        }
        if (p.qr_image) {
          inner += `<div class="ct">${this._esc(this._t("cred_qr"))}</div><div><img src="${p.qr_image}" alt="QR"/></div>`;
        }
        if (!p.pin && !p.qr_image) {
          inner += `<div class="ct">${this._esc(this._t("ct_inactive"))}</div>`;
        }
      }
      det.innerHTML = inner;
      const act = document.createElement("div");
      if (managed) {
        act.className = "actions";
        act.style.cssText = "justify-content:center;margin-top:12px";
        const ext = document.createElement("button");
        ext.className = "lnk";
        ext.textContent = this._t("act_extend");
        ext.addEventListener("click", () => this._startExtend(p));
        const rev = document.createElement("button");
        rev.className = "lnk danger";
        rev.textContent = this._t("act_revoke");
        rev.addEventListener("click", () => this._revoke(p));
        const del = document.createElement("button");
        del.className = "lnk danger";
        del.textContent = this._t("act_delete");
        del.addEventListener("click", () => this._delete(p));
        act.appendChild(ext);
        act.appendChild(rev);
        act.appendChild(del);
      } else {
        act.className = "actions iconbar";
        act.appendChild(
          this._iconButton("mdi:check", this._t("act_adopt"), "", () =>
            this._startAdopt(p),
          ),
        );
        act.appendChild(
          this._iconButton("mdi:close", this._t("act_delete"), "danger", () =>
            this._delete(p),
          ),
        );
      }
      det.appendChild(act);
      if (this._formInside(p.visitor_id)) det.appendChild(this._el.form);
      wrap.appendChild(det);
    }
    return wrap;
  }

  // ---- small helpers ----------------------------------------------------

  // The icon name is a literal from this file, never a value from the backend.
  _iconButton(icon, label, cls, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `iconbtn${cls ? " " + cls : ""}`;
    button.title = label;
    button.setAttribute("aria-label", label);
    button.innerHTML = `<ha-icon icon="${icon}"></ha-icon>`;
    button.addEventListener("click", handler);
    return button;
  }

  _initials(name) {
    const parts = String(name || "?").trim().split(/\s+/).slice(0, 2);
    return parts.map((w) => w[0] || "").join("").toUpperCase() || "?";
  }

  _color(name) {
    let h = 0;
    for (const ch of String(name || "")) h = (h * 31 + ch.charCodeAt(0)) % 360;
    return `hsl(${h},42%,46%)`;
  }

  _esc(s) {
    return String(s).replace(/[&<>"]/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c],
    );
  }
}

if (!customElements.get("unifi-access-guest-card")) {
  customElements.define("unifi-access-guest-card", UnifiAccessGuestCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "unifi-access-guest-card")) {
  window.customCards.push({
    type: "unifi-access-guest-card",
    name: "UniFi Access Guest Pass",
    description: "Create and manage time-limited guest passes (PIN/QR).",
  });
}
