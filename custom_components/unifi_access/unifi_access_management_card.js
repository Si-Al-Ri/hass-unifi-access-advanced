/*
 * UniFi Access — Management card
 * Bundled with the hass-unifi-access integration and auto-registered.
 * Lovelace type: custom:unifi-access-management-card
 *
 * Two tabs in one card: UniFi Access users (create, activate/deactivate,
 * delete, PIN codes, NFC cards, names and access policies) and guest passes.
 * The guest tab embeds the existing guest-pass card rather than reimplementing
 * it, so that card stays the single source of truth for guest passes.
 *
 * Edits to a user are collected in a draft and only sent when Save is pressed;
 * the button appears once something differs. A stray tap must not silently
 * change who may open a door.
 *
 * Everything on the user tab needs user management enabled for the config
 * entry (Settings → Devices & Services → UniFi Access → Configure). Whoever
 * can operate the users tab can grant somebody access to a door — put it on a
 * dashboard only authorised people can see or operate.
 *
 * The UI follows Home Assistant's language (hass.locale.language) — de, en,
 * it, nl and zh-Hans are bundled; unknown languages fall back to English.
 *
 * YAML config:
 *   type: custom:unifi-access-management-card
 *   tabs: [users, guests]   # which tabs, in which order — the first one opens
 *   default_tab: users      # optional: open a tab other than the first
 *   users:
 *     allow_create: true
 *     allow_delete: false   # deleting is opt-in
 *     allow_pin: true
 *     allow_nfc: true
 *     show_policies: true
 *   guests: {}              # passed through to the guest-pass card
 */

const DOMAIN = "unifi_access";
const GUEST_CARD = "unifi-access-guest-card";
const TABS = ["users", "guests"];

// ---- translations ------------------------------------------------------
const I18N = {
  de: {
    header: "UniFi Access · Verwaltung",
    head_users: "Benutzerverwaltung",
    tab_users: "Benutzer",
    tab_guests: "Gäste",
    loading: "Lädt…",
    error_prefix: "Fehler: ",
    empty: "Keine Benutzer vorhanden.",
    disabled:
      "Die Benutzerverwaltung ist ausgeschaltet. Einstellungen → Geräte & Dienste → UniFi Access → Konfigurieren.",
    guest_card_missing: "Die Gästekarte konnte nicht geladen werden.",
    acct_local: "Lokales Konto",
    acct_cloud: "Cloud-Konto",
    st_active: "Aktiv",
    st_deactivated: "Deaktiviert",
    new_user: "+ Neuer Benutzer",
    f_first: "Vorname",
    f_last: "Nachname",
    f_email: "E-Mail (optional)",
    f_policies: "Zugangsberechtigungen",
    btn_create: "Anlegen",
    btn_cancel: "Abbrechen",
    btn_save: "Speichern",
    err_name: "Vor- und Nachname werden gebraucht.",
    d_pin: "PIN",
    pin_set: "gesetzt",
    pin_none: "keine",
    btn_pin_new: "PIN erzeugen",
    btn_pin_own: "Eigene PIN",
    btn_pin_remove: "PIN entfernen",
    pin_prompt: "Neue PIN ({n} Stellen):",
    pin_result: "Neue PIN für {name}: {pin}",
    pin_once: "Notiere sie jetzt — sie lässt sich später nicht mehr anzeigen.",
    d_cards: "NFC-Karten",
    cards_none: "keine",
    btn_enroll: "Karte anlernen",
    enroll_at: "Am Leser:",
    enroll_wait: "Karte an „{reader}“ halten… {n} s",
    enroll_warn: "Dieser Leser gewährt währenddessen keinen Zutritt.",
    enroll_ok: "Karte {card} zugewiesen.",
    enroll_timeout: "Zeit abgelaufen — keine Karte erkannt.",
    enroll_cancelled: "Abgebrochen.",
    enroll_failed: "Anlernen fehlgeschlagen: {err}",
    enroll_conflict: "Diese Karte ist bereits {name} zugewiesen.",
    btn_takeover: "Trotzdem übertragen",
    btn_deactivate: "Deaktivieren",
    btn_activate: "Aktivieren",
    btn_delete: "Löschen",
    confirm_delete:
      "„{name}“ endgültig löschen? Das lässt sich nicht rückgängig machen.",
    confirm_deactivate:
      "„{name}“ deaktivieren? Die Person kann dann keine Tür mehr öffnen.",
    confirm_takeover:
      "Karte wirklich von {name} auf {target} übertragen? {name} kann damit dann nicht mehr öffnen.",
    delete_needs_deactivate: "Erst deaktivieren, dann löschen.",
    no_readers: "Kein Leser kann Karten anlernen.",
    cfg_tabs: "Tabs und Reihenfolge",
    cfg_l_ug: "Benutzer, Gäste",
    cfg_l_gu: "Gäste, Benutzer",
    cfg_l_u: "Nur Benutzer",
    cfg_l_g: "Nur Gäste",
    cfg_allow_create: "Benutzer anlegen erlauben",
    cfg_allow_delete: "Benutzer löschen erlauben",
    cfg_allow_pin: "PIN-Verwaltung erlauben",
    cfg_allow_nfc: "NFC-Karten verwalten erlauben",
    cfg_show_policies: "Zugangsberechtigungen anzeigen",
    cfg_users: "Benutzer-Tab",
    cfg_note:
      "Wer die Benutzer-Karte bedienen kann, kann Zutritt gewähren. Lege sie auf ein Dashboard, das nur von autorisierten Personen gesehen oder bedient werden kann.",
  },
  en: {
    header: "UniFi Access · Management",
    head_users: "User management",
    tab_users: "Users",
    tab_guests: "Guests",
    loading: "Loading…",
    error_prefix: "Error: ",
    empty: "No users yet.",
    disabled:
      "User management is switched off. Settings → Devices & Services → UniFi Access → Configure.",
    guest_card_missing: "The guest-pass card could not be loaded.",
    acct_local: "Local account",
    acct_cloud: "Cloud account",
    st_active: "Active",
    st_deactivated: "Deactivated",
    new_user: "+ New user",
    f_first: "First name",
    f_last: "Last name",
    f_email: "Email (optional)",
    f_policies: "Access policies",
    btn_create: "Create",
    btn_cancel: "Cancel",
    btn_save: "Save",
    err_name: "First and last name are required.",
    d_pin: "PIN",
    pin_set: "set",
    pin_none: "none",
    btn_pin_new: "Generate PIN",
    btn_pin_own: "Own PIN",
    btn_pin_remove: "Remove PIN",
    pin_prompt: "New PIN ({n} digits):",
    pin_result: "New PIN for {name}: {pin}",
    pin_once: "Write it down now — it cannot be shown again.",
    d_cards: "NFC cards",
    cards_none: "none",
    btn_enroll: "Learn card",
    enroll_at: "At reader:",
    enroll_wait: "Hold the card to “{reader}”… {n} s",
    enroll_warn: "This reader grants no access while it is waiting.",
    enroll_ok: "Card {card} assigned.",
    enroll_timeout: "Timed out — no card detected.",
    enroll_cancelled: "Cancelled.",
    enroll_failed: "Enrollment failed: {err}",
    enroll_conflict: "This card already belongs to {name}.",
    btn_takeover: "Transfer anyway",
    btn_deactivate: "Deactivate",
    btn_activate: "Activate",
    btn_delete: "Delete",
    confirm_delete: "Permanently delete “{name}”? This cannot be undone.",
    confirm_deactivate:
      "Deactivate “{name}”? They will no longer be able to open any door.",
    confirm_takeover:
      "Really move this card from {name} to {target}? {name} will no longer be able to use it.",
    delete_needs_deactivate: "Deactivate first, then delete.",
    no_readers: "No reader can enroll cards.",
    cfg_tabs: "Tabs and order",
    cfg_l_ug: "Users, guests",
    cfg_l_gu: "Guests, users",
    cfg_l_u: "Users only",
    cfg_l_g: "Guests only",
    cfg_allow_create: "Allow creating users",
    cfg_allow_delete: "Allow deleting users",
    cfg_allow_pin: "Allow managing PINs",
    cfg_allow_nfc: "Allow managing NFC cards",
    cfg_show_policies: "Show access policies",
    cfg_users: "Users tab",
    cfg_note:
      "Anyone who can operate the users card can grant access. Put it on a dashboard only authorised people can see or operate.",
  },
  it: {
    header: "UniFi Access · Gestione",
    head_users: "Gestione utenti",
    tab_users: "Utenti",
    tab_guests: "Ospiti",
    loading: "Caricamento…",
    error_prefix: "Errore: ",
    empty: "Nessun utente.",
    disabled:
      "La gestione utenti è disattivata. Impostazioni → Dispositivi e servizi → UniFi Access → Configura.",
    guest_card_missing: "Impossibile caricare la scheda ospiti.",
    acct_local: "Account locale",
    acct_cloud: "Account cloud",
    st_active: "Attivo",
    st_deactivated: "Disattivato",
    new_user: "+ Nuovo utente",
    f_first: "Nome",
    f_last: "Cognome",
    f_email: "Email (facoltativa)",
    f_policies: "Criteri di accesso",
    btn_create: "Crea",
    btn_cancel: "Annulla",
    btn_save: "Salva",
    err_name: "Nome e cognome sono obbligatori.",
    d_pin: "PIN",
    pin_set: "impostato",
    pin_none: "nessuno",
    btn_pin_new: "Genera PIN",
    btn_pin_own: "PIN personale",
    btn_pin_remove: "Rimuovi PIN",
    pin_prompt: "Nuovo PIN ({n} cifre):",
    pin_result: "Nuovo PIN per {name}: {pin}",
    pin_once: "Annotalo subito — non potrà essere mostrato di nuovo.",
    d_cards: "Tessere NFC",
    cards_none: "nessuna",
    btn_enroll: "Registra tessera",
    enroll_at: "Sul lettore:",
    enroll_wait: "Avvicina la tessera a «{reader}»… {n} s",
    enroll_warn: "Questo lettore non consente accessi durante l'attesa.",
    enroll_ok: "Tessera {card} assegnata.",
    enroll_timeout: "Tempo scaduto — nessuna tessera rilevata.",
    enroll_cancelled: "Annullato.",
    enroll_failed: "Registrazione non riuscita: {err}",
    enroll_conflict: "Questa tessera appartiene già a {name}.",
    btn_takeover: "Trasferisci comunque",
    btn_deactivate: "Disattiva",
    btn_activate: "Attiva",
    btn_delete: "Elimina",
    confirm_delete:
      "Eliminare definitivamente «{name}»? L'operazione è irreversibile.",
    confirm_deactivate:
      "Disattivare «{name}»? Non potrà più aprire alcuna porta.",
    confirm_takeover:
      "Spostare davvero questa tessera da {name} a {target}? {name} non potrà più usarla.",
    delete_needs_deactivate: "Prima disattiva, poi elimina.",
    no_readers: "Nessun lettore può registrare tessere.",
    cfg_tabs: "Schede e ordine",
    cfg_l_ug: "Utenti, ospiti",
    cfg_l_gu: "Ospiti, utenti",
    cfg_l_u: "Solo utenti",
    cfg_l_g: "Solo ospiti",
    cfg_allow_create: "Consenti creazione utenti",
    cfg_allow_delete: "Consenti eliminazione utenti",
    cfg_allow_pin: "Consenti gestione PIN",
    cfg_allow_nfc: "Consenti gestione tessere NFC",
    cfg_show_policies: "Mostra criteri di accesso",
    cfg_users: "Scheda utenti",
    cfg_note:
      "Chi può usare la scheda utenti può concedere l'accesso. Mettila su una dashboard visibile e utilizzabile solo da persone autorizzate.",
  },
  nl: {
    header: "UniFi Access · Beheer",
    head_users: "Gebruikersbeheer",
    tab_users: "Gebruikers",
    tab_guests: "Gasten",
    loading: "Laden…",
    error_prefix: "Fout: ",
    empty: "Nog geen gebruikers.",
    disabled:
      "Gebruikersbeheer staat uit. Instellingen → Apparaten en diensten → UniFi Access → Configureren.",
    guest_card_missing: "De gastenkaart kon niet worden geladen.",
    acct_local: "Lokaal account",
    acct_cloud: "Cloud-account",
    st_active: "Actief",
    st_deactivated: "Gedeactiveerd",
    new_user: "+ Nieuwe gebruiker",
    f_first: "Voornaam",
    f_last: "Achternaam",
    f_email: "E-mail (optioneel)",
    f_policies: "Toegangsbeleid",
    btn_create: "Aanmaken",
    btn_cancel: "Annuleren",
    btn_save: "Opslaan",
    err_name: "Voor- en achternaam zijn verplicht.",
    d_pin: "Pincode",
    pin_set: "ingesteld",
    pin_none: "geen",
    btn_pin_new: "Pincode genereren",
    btn_pin_own: "Eigen pincode",
    btn_pin_remove: "Pincode verwijderen",
    pin_prompt: "Nieuwe pincode ({n} cijfers):",
    pin_result: "Nieuwe pincode voor {name}: {pin}",
    pin_once: "Noteer hem nu — hij kan later niet meer worden getoond.",
    d_cards: "NFC-kaarten",
    cards_none: "geen",
    btn_enroll: "Kaart aanleren",
    enroll_at: "Bij lezer:",
    enroll_wait: "Houd de kaart bij “{reader}”… {n} s",
    enroll_warn: "Deze lezer verleent ondertussen geen toegang.",
    enroll_ok: "Kaart {card} toegewezen.",
    enroll_timeout: "Tijd verstreken — geen kaart gedetecteerd.",
    enroll_cancelled: "Geannuleerd.",
    enroll_failed: "Aanleren mislukt: {err}",
    enroll_conflict: "Deze kaart hoort al bij {name}.",
    btn_takeover: "Toch overzetten",
    btn_deactivate: "Deactiveren",
    btn_activate: "Activeren",
    btn_delete: "Verwijderen",
    confirm_delete:
      "“{name}” definitief verwijderen? Dit kan niet ongedaan worden gemaakt.",
    confirm_deactivate:
      "“{name}” deactiveren? Deze persoon kan dan geen deur meer openen.",
    confirm_takeover:
      "Deze kaart echt van {name} naar {target} verplaatsen? {name} kan hem dan niet meer gebruiken.",
    delete_needs_deactivate: "Eerst deactiveren, dan verwijderen.",
    no_readers: "Geen enkele lezer kan kaarten aanleren.",
    cfg_tabs: "Tabbladen en volgorde",
    cfg_l_ug: "Gebruikers, gasten",
    cfg_l_gu: "Gasten, gebruikers",
    cfg_l_u: "Alleen gebruikers",
    cfg_l_g: "Alleen gasten",
    cfg_allow_create: "Gebruikers aanmaken toestaan",
    cfg_allow_delete: "Gebruikers verwijderen toestaan",
    cfg_allow_pin: "Pincodebeheer toestaan",
    cfg_allow_nfc: "NFC-kaartbeheer toestaan",
    cfg_show_policies: "Toegangsbeleid tonen",
    cfg_users: "Tabblad Gebruikers",
    cfg_note:
      "Wie de gebruikerskaart kan bedienen, kan toegang verlenen. Zet hem op een dashboard dat alleen door geautoriseerde personen kan worden bekeken of bediend.",
  },
  "zh-Hans": {
    header: "UniFi Access · 管理",
    head_users: "用户管理",
    tab_users: "用户",
    tab_guests: "访客",
    loading: "加载中…",
    error_prefix: "错误：",
    empty: "暂无用户。",
    disabled:
      "用户管理已关闭。设置 → 设备与服务 → UniFi Access → 配置。",
    guest_card_missing: "无法加载访客卡片。",
    acct_local: "本地账户",
    acct_cloud: "云账户",
    st_active: "已启用",
    st_deactivated: "已停用",
    new_user: "+ 新建用户",
    f_first: "名",
    f_last: "姓",
    f_email: "电子邮件（可选）",
    f_policies: "门禁策略",
    btn_create: "创建",
    btn_cancel: "取消",
    btn_save: "保存",
    err_name: "必须填写姓和名。",
    d_pin: "PIN 码",
    pin_set: "已设置",
    pin_none: "无",
    btn_pin_new: "生成 PIN",
    btn_pin_own: "自定义 PIN",
    btn_pin_remove: "删除 PIN",
    pin_prompt: "新 PIN（{n} 位）：",
    pin_result: "{name} 的新 PIN：{pin}",
    pin_once: "请立即记录 — 之后无法再次显示。",
    d_cards: "NFC 卡",
    cards_none: "无",
    btn_enroll: "录入卡片",
    enroll_at: "读卡器：",
    enroll_wait: "请将卡片靠近“{reader}”… {n} 秒",
    enroll_warn: "等待期间该读卡器不会放行。",
    enroll_ok: "已分配卡片 {card}。",
    enroll_timeout: "已超时 — 未检测到卡片。",
    enroll_cancelled: "已取消。",
    enroll_failed: "录入失败：{err}",
    enroll_conflict: "该卡片已属于 {name}。",
    btn_takeover: "仍然转移",
    btn_deactivate: "停用",
    btn_activate: "启用",
    btn_delete: "删除",
    confirm_delete: "确定永久删除“{name}”？此操作无法撤销。",
    confirm_deactivate: "停用“{name}”？该用户将无法再开启任何门。",
    confirm_takeover:
      "确定将该卡片从 {name} 转移给 {target}？{name} 将无法再使用。",
    delete_needs_deactivate: "请先停用，再删除。",
    no_readers: "没有读卡器可以录入卡片。",
    cfg_tabs: "标签页与顺序",
    cfg_l_ug: "用户、访客",
    cfg_l_gu: "访客、用户",
    cfg_l_u: "仅用户",
    cfg_l_g: "仅访客",
    cfg_allow_create: "允许创建用户",
    cfg_allow_delete: "允许删除用户",
    cfg_allow_pin: "允许管理 PIN",
    cfg_allow_nfc: "允许管理 NFC 卡",
    cfg_show_policies: "显示门禁策略",
    cfg_users: "用户标签页",
    cfg_note:
      "能操作用户卡片的人即可授予门禁权限。请将其放在仅限授权人员查看和操作的仪表板上。",
  },
};

const USER_DEFAULTS = {
  allow_create: true,
  allow_delete: false,
  allow_pin: true,
  allow_nfc: true,
  show_policies: true,
};

class UnifiAccessManagementCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._built = false;
    this._loaded = false;
    this._busy = false;
    this._lang = "en";
    this._tab = "users";
    this._users = [];
    this._policies = [];
    this._readers = [];
    this._pinLength = null;
    this._enroll = null;
    this._error = null;
    this._expanded = new Set();
    // Unsaved edits per user id, so a re-render does not discard them.
    this._drafts = new Map();
    this._guestEl = null;
    this._sub = false;
    this._unsub = null;
    this._gen = 0;
  }

  setConfig(config) {
    this._config = config || {};
    const tabs = (this._config.tabs || TABS).filter((t) => TABS.includes(t));
    this._tabs = tabs.length ? tabs : TABS.slice();
    this._tab = this._tabs.includes(this._config.default_tab)
      ? this._config.default_tab
      : this._tabs[0];
    this._opts = { ...USER_DEFAULTS, ...(this._config.users || {}) };
    if (this._built) this._renderAll();
  }

  set hass(hass) {
    this._hass = hass;
    this._lang = this._resolveLang(hass);
    if (this._guestEl) this._guestEl.hass = hass;
    if (!this._built) this._build();
    if (!this._sub) this._subscribe();
    if (!this._loaded && this._tabs.includes("users") && this._available()) {
      this._loaded = true;
      this._loadData();
    }
    this._mountGuestCard();
  }

  // The actions only exist while user management is enabled for the config
  // entry, so their absence is the precise signal — not a failed call.
  _available() {
    const services = this._hass && this._hass.services;
    return !!(services && services[DOMAIN] && services[DOMAIN].list_users);
  }

  getCardSize() {
    return 8;
  }

  static getStubConfig() {
    return { tabs: ["users", "guests"] };
  }

  static getConfigElement() {
    return document.createElement("unifi-access-management-card-editor");
  }

  connectedCallback() {
    if (this._loaded) this._refresh();
    if (!this._sub) this._subscribe();
    if (this._poll) clearInterval(this._poll);
    this._poll = setInterval(() => this._refresh(), 60000);
  }

  disconnectedCallback() {
    this._gen += 1;
    if (this._poll) clearInterval(this._poll);
    this._poll = null;
    if (this._clearTimer) clearTimeout(this._clearTimer);
    this._clearTimer = null;
    this._stopTicker();
    if (typeof this._unsub === "function") this._dropSubscription(this._unsub);
    this._unsub = null;
    this._sub = false;
  }

  _dropSubscription(unsub) {
    try {
      const result = unsub();
      if (result && typeof result.then === "function") result.catch(() => {});
    } catch (err) {
      /* connection already closed */
    }
  }

  // The enrollment runs in the backend and reports every step on the bus, so
  // the card follows it live instead of polling a reader that is meanwhile out
  // of service.
  _subscribe() {
    if (this._sub || !this._hass || !this._hass.connection) return;
    this._sub = true;
    const gen = this._gen;
    this._hass.connection
      .subscribeEvents((ev) => this._onEnrollment(ev.data), `${DOMAIN}_nfc_enrollment`)
      .then((unsub) => {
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

  _onEnrollment(data) {
    this._enroll = data && data.state !== "idle" ? data : null;
    if (this._enroll && this._enroll.state === "waiting") {
      this._startTicker();
    } else {
      this._stopTicker();
      // A finished enrollment changed the user's cards.
      if (data && data.state === "assigned") this._refresh();
      this._clearLater();
    }
    this._renderEnroll();
  }

  _startTicker(seconds) {
    this._left = seconds === undefined ? 60 : Math.max(0, Number(seconds) || 0);
    if (this._ticker) return;
    this._ticker = setInterval(() => {
      this._left = Math.max(0, this._left - 1);
      this._renderEnroll();
      if (!this._left) this._stopTicker();
    }, 1000);
  }

  _stopTicker() {
    if (this._ticker) clearInterval(this._ticker);
    this._ticker = null;
  }

  // A result banner should not sit there forever once it has been read.
  _clearLater() {
    if (this._clearTimer) clearTimeout(this._clearTimer);
    this._clearTimer = setTimeout(() => {
      this._enroll = null;
      this._renderEnroll();
    }, 20000);
  }

  _refresh() {
    if (!this._hass || this._busy) return;
    if (this._el && !this._el.form.classList.contains("hidden")) return;
    // A poll must not overwrite edits that have not been saved yet.
    if (this._hasUnsaved()) return;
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
      for (const k of Object.keys(vars)) s = s.split(`{${k}}`).join(vars[k]);
    }
    return s;
  }

  // ---- data -------------------------------------------------------------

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
      const resp = await this._call("list_users", {}, true);
      this._users = (resp && resp.users) || [];
      this._policies = (resp && resp.policies) || [];
      this._readers = (resp && resp.readers) || [];
      this._pinLength = (resp && resp.pin_length) || null;
      const running = resp && resp.enrollment;
      if (running && running.state) {
        this._enroll = running;
        if (running.state === "waiting") this._startTicker(running.seconds_left);
      } else if (this._enroll && this._enroll.state === "waiting") {
        // The backend is the authority: nothing is running any more.
        this._enroll = null;
        this._stopTicker();
      }
      this._error = null;
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
    } finally {
      this._loadingData = false;
    }
    this._renderUsers();
    this._renderEnroll();
  }

  async _act(fn) {
    this._busy = true;
    try {
      await fn();
      await this._loadData();
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
      this._renderUsers();
    } finally {
      this._busy = false;
    }
  }

  // ---- build ------------------------------------------------------------

  _build() {
    this._built = true;
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 0; }
        .head {
          display:flex; align-items:center; gap:10px;
          padding:16px 18px 10px; font-size:18px; font-weight:500;
        }
        .head svg { width:22px; height:22px; fill: var(--primary-color); }
        .head ha-icon { --mdc-icon-size:22px; color: var(--primary-color); }
        /* The heading of a pane sits inside the pane's own padding, so it
           carries none of its own on the sides. */
        .head.pane-head { padding:2px 0 10px; }
        .tabs {
          display:flex; gap:4px; padding:0 14px;
          border-bottom:1px solid var(--divider-color,#e0e0e0);
        }
        .tab {
          appearance:none; background:none; border:none; cursor:pointer;
          padding:10px 14px; font-size:14px; font-weight:500;
          color: var(--secondary-text-color); border-bottom:2px solid transparent;
        }
        .tab.on { color: var(--primary-color); border-bottom-color: var(--primary-color); }
        /* The blocks around a user and around a guest pass share these
           values. Custom properties cross the shadow boundary, so the
           embedded guest card picks them up; standing alone it falls back to
           its own. */
        .pane {
          padding: 10px 14px 16px;
          --ua-entry-background: var(--ha-card-background, var(--card-background-color));
          --ua-entry-border: var(--ha-card-border-width,1px) solid
                             var(--ha-card-border-color, var(--divider-color));
          --ua-entry-radius: 12px;
          --ua-entry-gap: 8px;
        }
        .pane.hidden, .hidden { display:none; }
        .muted { color: var(--secondary-text-color); font-size:14px; padding:8px 4px; }
        .note {
          margin:8px 4px; padding:10px 12px; border-radius:8px; font-size:13px;
          background: var(--warning-color,#ffa726); color:#222;
        }
        .note.err { background: var(--error-color,#db4437); color:#fff; }
        .note.ok { background: var(--success-color,#43a047); color:#fff; }
        .entry {
          border-radius: var(--ua-entry-radius,12px);
          margin-top: var(--ua-entry-gap,8px);
          background: var(--ua-entry-background, var(--secondary-background-color));
          border: var(--ua-entry-border, none);
        }
        .entry:first-child { margin-top:2px; }
        .row {
          display:flex; align-items:center; gap:12px; padding:10px 12px;
          cursor:pointer;
        }
        .av {
          width:34px; height:34px; border-radius:50%; flex:0 0 auto;
          display:flex; align-items:center; justify-content:center;
          color:#fff; font-size:13px; font-weight:600;
        }
        .grow { flex:1 1 auto; min-width:0; }
        .name { font-size:15px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .sub { font-size:12px; color: var(--secondary-text-color); }
        .badge {
          font-size:11px; padding:2px 8px; border-radius:10px; white-space:nowrap;
          background: var(--success-color,#43a047); color:#fff;
        }
        .badge.off { background: var(--secondary-text-color,#888); }
        .acct {
          --mdc-icon-size:18px; flex:0 0 auto;
          color: var(--secondary-text-color);
        }
        .detail {
          padding:10px 12px 14px; font-size:14px;
          border-top:1px solid var(--divider-color,#e0e0e0);
        }
        .drow { display:flex; gap:8px; padding:3px 0; align-items:baseline; }
        .dlabel { color: var(--secondary-text-color); min-width:120px; flex:0 0 auto; }
        .chips { display:flex; flex-wrap:wrap; gap:6px; }
        .chip {
          display:inline-flex; align-items:center; gap:6px; font-size:12px;
          padding:3px 8px; border-radius:12px;
          background: var(--secondary-background-color,#f1f1f1);
        }
        .chip button {
          appearance:none; border:none; background:none; cursor:pointer;
          color: var(--error-color,#db4437); font-size:14px; line-height:1; padding:0;
        }
        .btns { display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }
        /* The per-user actions line up in equal columns instead of ragged
           rows of text-width buttons. */
        .btns.grid {
          display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
        }
        .btn {
          appearance:none; cursor:pointer; font-size:13px; padding:6px 12px;
          border-radius:16px; border:1px solid var(--divider-color,#ddd);
          background: var(--card-background-color); color: var(--primary-text-color);
          text-align:center; white-space:nowrap;
        }
        .btn.primary { background: var(--primary-color); color:#fff; border-color:transparent; }
        .btn.danger { color: var(--error-color,#db4437); border-color: currentColor; }
        .btn:disabled { opacity:.5; cursor:default; }
        /* Same shape as the guest card's create button, at a third of the
           width. */
        .toggle {
          width:34%; min-width:170px; max-width:100%; padding:12px;
          border-radius:11px; border:1px dashed var(--primary-color);
          background:none; color: var(--primary-color);
          font:inherit; font-size:14px; cursor:pointer;
        }
        /* Inner inset of a form control: its border plus its left padding.
           The label is indented by the same amount so its text starts exactly
           where the text in the field does. */
        .field { --inset: 9px; }
        select, input {
          font:inherit; padding:6px 8px; border-radius:6px;
          border:1px solid var(--divider-color,#ddd);
          background: var(--card-background-color); color: var(--primary-text-color);
          /* Browsers give form controls a margin of their own. */
          margin:0;
        }
        .field { display:flex; flex-direction:column; gap:1px; margin-bottom:10px; }
        .field label {
          font-size:12px; color: var(--secondary-text-color);
          margin:0; padding:0 0 0 var(--inset); line-height:1.15;
        }
        .form { padding:8px 6px 4px; }
        .edit {
          display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
          gap:10px; margin-bottom:6px;
        }
        .edit .field { margin-bottom:0; }
        .edit input { width:100%; box-sizing:border-box; display:block; }
        .pol { display:flex; flex-wrap:wrap; gap:10px; }
        .pol label { display:flex; align-items:center; gap:5px; font-size:13px; }
      </style>
      <ha-card>
        <div class="head">
          <ha-icon icon="mdi:cog-outline"></ha-icon>
          <span id="title"></span>
        </div>
        <div class="tabs" id="tabs"></div>
        <div class="pane" id="pane-users">
          <div class="head pane-head">
            <svg viewBox="0 0 24 24"><path d="M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10Zm0 2c-4 0-9 2-9 5v3h18v-3c0-3-5-5-9-5Z"/></svg>
            <span id="head-users"></span>
          </div>
          <div id="enroll"></div>
          <div id="notice"></div>
          <div id="list" class="muted"></div>
          <div class="btns" id="actions"></div>
          <div class="form hidden" id="form">
            <div class="field"><label id="l-first"></label><input id="f-first" type="text" /></div>
            <div class="field"><label id="l-last"></label><input id="f-last" type="text" /></div>
            <div class="field"><label id="l-email"></label><input id="f-email" type="email" /></div>
            <div class="field" id="f-pol-wrap">
              <label id="l-pol"></label><div class="pol" id="f-pol"></div>
            </div>
            <div class="btns">
              <button class="btn" id="f-cancel"></button>
              <button class="btn primary" id="f-submit"></button>
            </div>
          </div>
        </div>
        <div class="pane hidden" id="pane-guests"></div>
      </ha-card>`;

    const $ = (id) => this.shadowRoot.getElementById(id);
    this._el = {
      title: $("title"),
      headUsers: $("head-users"),
      tabs: $("tabs"),
      panes: { users: $("pane-users"), guests: $("pane-guests") },
      enroll: $("enroll"),
      notice: $("notice"),
      list: $("list"),
      actions: $("actions"),
      form: $("form"),
      lFirst: $("l-first"),
      lLast: $("l-last"),
      lEmail: $("l-email"),
      lPol: $("l-pol"),
      polWrap: $("f-pol-wrap"),
      first: $("f-first"),
      last: $("f-last"),
      email: $("f-email"),
      pol: $("f-pol"),
      cancel: $("f-cancel"),
      submit: $("f-submit"),
    };
    this._el.cancel.addEventListener("click", () => this._closeForm());
    this._el.submit.addEventListener("click", () => this._createUser());
    this._renderAll();
  }

  _renderAll() {
    if (!this._el) return;
    this._el.title.textContent = this._t("header");
    this._el.headUsers.textContent = this._t("head_users");
    this._renderTabs();
    this._renderUsers();
    this._renderEnroll();
    this._el.lFirst.textContent = this._t("f_first");
    this._el.lLast.textContent = this._t("f_last");
    this._el.lEmail.textContent = this._t("f_email");
    this._el.lPol.textContent = this._t("f_policies");
    this._el.cancel.textContent = this._t("btn_cancel");
    this._el.submit.textContent = this._t("btn_create");
  }

  _renderTabs() {
    const bar = this._el.tabs;
    bar.innerHTML = "";
    // One tab is no tab bar — the card then simply is a users or guests card.
    bar.classList.toggle("hidden", this._tabs.length < 2);
    for (const tab of this._tabs) {
      const btn = document.createElement("button");
      btn.className = `tab${tab === this._tab ? " on" : ""}`;
      btn.textContent = this._t(tab === "users" ? "tab_users" : "tab_guests");
      btn.addEventListener("click", () => {
        this._tab = tab;
        this._renderTabs();
        this._showPane();
        if (tab === "users" && !this._loaded) {
          this._loaded = true;
          this._loadData();
        }
      });
      bar.appendChild(btn);
    }
    this._showPane();
  }

  _showPane() {
    for (const [name, pane] of Object.entries(this._el.panes)) {
      pane.classList.toggle(
        "hidden",
        name !== this._tab || !this._tabs.includes(name),
      );
    }
    this._mountGuestCard();
  }

  // The guest tab reuses the existing guest-pass card instead of a second
  // implementation, so both stay in step by construction.
  _mountGuestCard() {
    if (!this._el || !this._hass || !this._tabs.includes("guests")) return;
    const pane = this._el.panes.guests;
    if (this._guestEl) return;
    if (!customElements.get(GUEST_CARD)) {
      pane.innerHTML = `<div class="muted">${this._esc(this._t("guest_card_missing"))}</div>`;
      // Retry once the module has loaded — but only wait for it once.
      if (!this._guestPending) {
        this._guestPending = true;
        customElements.whenDefined(GUEST_CARD).then(() => {
          this._guestPending = false;
          pane.innerHTML = "";
          this._mountGuestCard();
        });
      }
      return;
    }
    pane.innerHTML = "";
    const card = document.createElement(GUEST_CARD);
    if (typeof card.setConfig === "function") {
      card.setConfig({
        type: "custom:unifi-access-guest-card",
        ...(this._config.guests || {}),
        embedded: true,
      });
    }
    card.hass = this._hass;
    pane.appendChild(card);
    this._guestEl = card;
  }

  // ---- users ------------------------------------------------------------

  _renderUsers() {
    if (!this._el) return;
    const list = this._el.list;
    this._el.notice.innerHTML = this._error
      ? `<div class="note err">${this._esc(this._t("error_prefix") + this._error)}</div>`
      : "";
    this._renderActions();

    if (this._hass && !this._available()) {
      list.className = "muted";
      list.textContent = this._t("disabled");
      return;
    }
    if (!this._loaded && !this._users.length) {
      list.className = "muted";
      list.textContent = this._t("loading");
      return;
    }
    if (!this._users.length) {
      list.className = "muted";
      list.textContent = this._t("empty");
      return;
    }
    list.className = "";
    list.innerHTML = "";
    for (const user of this._users) list.appendChild(this._userRow(user));
  }

  _renderActions() {
    const box = this._el.actions;
    box.innerHTML = "";
    if (!this._opts.allow_create) return;
    const btn = document.createElement("button");
    btn.className = "toggle";
    btn.textContent = this._t("new_user");
    btn.addEventListener("click", () => this._openForm());
    box.appendChild(btn);
  }

  _userRow(user) {
    const wrap = document.createElement("div");
    wrap.className = "entry";
    const active = String(user.status || "").toUpperCase() !== "DEACTIVATED";
    const local = user.account === "local";
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = `
      <div class="av" style="background:${this._color(user.name)}">${this._esc(this._initials(user.name))}</div>
      <div class="grow">
        <div class="name">${this._esc(user.name)}</div>
        <div class="sub">${this._esc(this._userSub(user))}</div>
      </div>
      <ha-icon class="acct" icon="${local ? "mdi:lan-connect" : "mdi:cloud-outline"}"
               title="${this._esc(this._t(local ? "acct_local" : "acct_cloud"))}"></ha-icon>
      <span class="badge ${active ? "" : "off"}">${this._esc(
        this._t(active ? "st_active" : "st_deactivated"),
      )}</span>`;
    row.addEventListener("click", () => {
      if (this._expanded.has(user.id)) {
        this._expanded.delete(user.id);
        // Closing the row discards what was not saved.
        this._drafts.delete(user.id);
      } else {
        this._expanded.add(user.id);
      }
      this._renderUsers();
    });
    wrap.appendChild(row);
    if (this._expanded.has(user.id)) wrap.appendChild(this._userDetail(user, active));
    return wrap;
  }

  _userSub(user) {
    const bits = [];
    if (this._opts.allow_pin) {
      bits.push(`${this._t("d_pin")}: ${this._t(user.has_pin ? "pin_set" : "pin_none")}`);
    }
    if (this._opts.allow_nfc) {
      const cards = (user.nfc_cards || []).length;
      bits.push(`${this._t("d_cards")}: ${cards || this._t("cards_none")}`);
    }
    return bits.join(" · ");
  }

  _userDetail(user, active) {
    const box = document.createElement("div");
    box.className = "detail";
    const draft = this._draftFor(user);
    // Filled in once the buttons exist; every edit only toggles that one
    // button instead of re-rendering, which would eat the keystroke.
    const marks = [];
    const touched = () => marks.forEach((fn) => fn());

    const edit = document.createElement("div");
    edit.className = "edit";
    for (const [key, label, type] of [
      ["first", "f_first", "text"],
      ["last", "f_last", "text"],
      ["email", "f_email", "email"],
    ]) {
      const field = document.createElement("div");
      field.className = "field";
      const cap = document.createElement("label");
      cap.textContent = this._t(label);
      const input = document.createElement("input");
      input.type = type;
      input.value = draft[key];
      input.addEventListener("input", () => {
        draft[key] = input.value;
        touched();
      });
      field.append(cap, input);
      edit.appendChild(field);
    }
    box.appendChild(edit);

    if (this._opts.show_policies && this._policies.length) {
      const row = document.createElement("div");
      row.className = "drow";
      row.innerHTML = `<span class="dlabel">${this._esc(this._t("f_policies"))}</span>`;
      const pol = document.createElement("div");
      pol.className = "pol";
      for (const policy of this._policies) {
        const label = document.createElement("label");
        const tick = document.createElement("input");
        tick.type = "checkbox";
        tick.checked = draft.policies.has(policy.id);
        tick.addEventListener("change", () => {
          if (tick.checked) draft.policies.add(policy.id);
          else draft.policies.delete(policy.id);
          touched();
        });
        label.appendChild(tick);
        label.appendChild(document.createTextNode(policy.name));
        pol.appendChild(label);
      }
      row.appendChild(pol);
      box.appendChild(row);
    }

    if (this._opts.allow_nfc) {
      const row = document.createElement("div");
      row.className = "drow";
      row.innerHTML = `<span class="dlabel">${this._esc(this._t("d_cards"))}</span>`;
      const chips = document.createElement("div");
      chips.className = "chips";
      for (const card of user.nfc_cards || []) {
        const chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = card.id || "—";
        const del = document.createElement("button");
        del.textContent = "✕";
        del.addEventListener("click", () =>
          this._act(() =>
            this._call("remove_nfc_card", {
              user_id: user.id,
              token: card.token,
              entry_id: user.entry_id,
            }),
          ),
        );
        chip.appendChild(del);
        chips.appendChild(chip);
      }
      if (!(user.nfc_cards || []).length) {
        chips.innerHTML = `<span class="sub">${this._esc(this._t("cards_none"))}</span>`;
      }
      row.appendChild(chips);
      box.appendChild(row);
    }

    box.appendChild(this._userButtons(user, active, marks));
    touched();
    return box;
  }

  _userButtons(user, active, marks) {
    const btns = document.createElement("div");
    btns.className = "btns grid";
    const add = (label, cls, handler, disabled) => {
      const btn = document.createElement("button");
      btn.className = `btn${cls ? " " + cls : ""}`;
      btn.textContent = label;
      btn.disabled = !!disabled;
      btn.addEventListener("click", handler);
      btns.appendChild(btn);
      return btn;
    };

    if (this._opts.allow_pin) {
      add(this._t("btn_pin_new"), "", () => this._setPin(user, null));
      add(this._t("btn_pin_own"), "", () => this._setPin(user, "ask"));
      if (user.has_pin) {
        add(this._t("btn_pin_remove"), "", () =>
          this._act(() =>
            this._call("remove_user_pin", {
              user_id: user.id,
              entry_id: user.entry_id,
            }),
          ),
        );
      }
    }

    if (this._opts.allow_nfc) {
      const enrolling = !!this._enroll && this._enroll.state === "waiting";
      add(this._t("btn_enroll"), "", () => this._enrollCard(user), enrolling);
    }

    add(
      this._t(active ? "btn_deactivate" : "btn_activate"),
      "",
      () => this._toggleStatus(user, active),
    );

    if (this._opts.allow_delete) {
      add(this._t("btn_delete"), "danger", () => this._deleteUser(user, active));
    }

    // Last, and only once something was actually changed: a stray tap must not
    // already have altered anybody's access.
    const save = add(this._t("btn_save"), "primary", () => this._saveUser(user));
    save.classList.add("hidden");
    marks.push(() => save.classList.toggle("hidden", !this._isDirty(user)));
    return btns;
  }

  // ---- pending edits ----------------------------------------------------

  _draftFor(user) {
    let draft = this._drafts.get(user.id);
    if (!draft) {
      draft = {
        first: user.first_name || "",
        last: user.last_name || "",
        email: user.email || "",
        policies: new Set(user.policy_ids || []),
      };
      this._drafts.set(user.id, draft);
    }
    return draft;
  }

  _isDirty(user) {
    const draft = this._drafts.get(user.id);
    if (!draft) return false;
    const saved = new Set(user.policy_ids || []);
    return (
      draft.first !== (user.first_name || "") ||
      draft.last !== (user.last_name || "") ||
      draft.email !== (user.email || "") ||
      draft.policies.size !== saved.size ||
      [...draft.policies].some((id) => !saved.has(id))
    );
  }

  _hasUnsaved() {
    return this._users.some((user) => this._isDirty(user));
  }

  _saveUser(user) {
    const draft = this._drafts.get(user.id);
    if (!draft) return;
    if (!draft.first.trim() || !draft.last.trim()) {
      this._flash("err", this._t("err_name"));
      return;
    }
    const fields = {};
    if (draft.first !== (user.first_name || "")) fields.first_name = draft.first.trim();
    if (draft.last !== (user.last_name || "")) fields.last_name = draft.last.trim();
    if (draft.email !== (user.email || "")) fields.email = draft.email.trim();
    const saved = new Set(user.policy_ids || []);
    const policiesChanged =
      draft.policies.size !== saved.size ||
      [...draft.policies].some((id) => !saved.has(id));

    // Returned so the save is awaitable: the draft is only dropped once the
    // change actually landed, and nothing may interleave with that.
    return this._act(async () => {
      if (Object.keys(fields).length) {
        await this._call("update_user", {
          user_id: user.id,
          entry_id: user.entry_id,
          ...fields,
        });
      }
      if (policiesChanged) {
        await this._call("set_access_policies", {
          user_id: user.id,
          access_policy_ids: [...draft.policies],
          entry_id: user.entry_id,
        });
      }
      this._drafts.delete(user.id);
    });
  }

  // ---- actions ----------------------------------------------------------

  async _setPin(user, mode) {
    let pin = null;
    if (mode === "ask") {
      const answer = window.prompt(
        this._t("pin_prompt", { n: this._pinLength || "?" }),
      );
      if (!answer) return;
      pin = answer.trim();
    }
    this._busy = true;
    try {
      const data = { user_id: user.id, entry_id: user.entry_id };
      if (pin) data.pin = pin;
      const resp = await this._call("set_user_pin", data, true);
      const value = resp && resp.pin;
      this._flash(
        "ok",
        `${this._t("pin_result", { name: user.name, pin: value })} — ${this._t("pin_once")}`,
      );
      await this._loadData();
    } catch (err) {
      this._flash("err", err && err.message ? err.message : String(err));
    } finally {
      this._busy = false;
    }
  }

  _toggleStatus(user, active) {
    if (active && !window.confirm(this._t("confirm_deactivate", { name: user.name }))) {
      return;
    }
    this._act(() =>
      this._call("set_user_status", {
        user_id: user.id,
        active: !active,
        entry_id: user.entry_id,
      }),
    );
  }

  _deleteUser(user, active) {
    // The controller answers a delete on an active user with a bare system
    // error, so the two-step rule is spelled out here instead.
    if (active) {
      this._flash("err", this._t("delete_needs_deactivate"));
      return;
    }
    if (!window.confirm(this._t("confirm_delete", { name: user.name }))) return;
    this._act(() =>
      this._call("delete_user", { user_id: user.id, entry_id: user.entry_id }),
    );
  }

  _enrollCard(user) {
    const readers = this._readers.filter(
      (r) => !user.entry_id || !r.entry_id || r.entry_id === user.entry_id,
    );
    if (!readers.length) {
      this._flash("err", this._t("no_readers"));
      return;
    }
    this._pendingUser = user;
    this._renderEnroll(readers, user);
  }

  _startEnrollment(user, deviceId, force) {
    this._act(() =>
      this._call("start_nfc_enrollment", {
        user_id: user.id,
        device_id: deviceId,
        force: !!force,
        entry_id: user.entry_id,
      }),
    );
  }

  _cancelEnrollment() {
    this._act(() =>
      this._call("cancel_nfc_enrollment", {
        entry_id: this._enroll && this._enroll.entry_id,
      }),
    );
  }

  // ---- enrollment banner ------------------------------------------------

  _renderEnroll(pickReaders, pickUser) {
    if (!this._el) return;
    const box = this._el.enroll;
    box.innerHTML = "";

    if (pickReaders && pickUser) {
      const note = document.createElement("div");
      note.className = "note";
      note.innerHTML = `<div>${this._esc(this._t("enroll_warn"))}</div>`;
      const line = document.createElement("div");
      line.className = "btns";
      const select = document.createElement("select");
      for (const reader of pickReaders) {
        const opt = document.createElement("option");
        opt.value = reader.id;
        opt.textContent = reader.name;
        select.appendChild(opt);
      }
      const go = document.createElement("button");
      go.className = "btn primary";
      go.textContent = this._t("btn_enroll");
      go.addEventListener("click", () =>
        this._startEnrollment(pickUser, select.value, false),
      );
      const cancel = document.createElement("button");
      cancel.className = "btn";
      cancel.textContent = this._t("btn_cancel");
      cancel.addEventListener("click", () => this._renderEnroll());
      line.append(select, go, cancel);
      note.appendChild(line);
      box.appendChild(note);
      return;
    }

    const state = this._enroll && this._enroll.state;
    if (!state || state === "idle") return;

    const note = document.createElement("div");
    note.className = "note";
    const name = this._enroll.reader_name || this._enroll.reader_id || "";
    if (state === "waiting") {
      note.innerHTML =
        `<div>${this._esc(this._t("enroll_wait", { reader: name, n: this._left }))}</div>` +
        `<div class="sub">${this._esc(this._t("enroll_warn"))}</div>`;
      const btns = document.createElement("div");
      btns.className = "btns";
      const cancel = document.createElement("button");
      cancel.className = "btn";
      cancel.textContent = this._t("btn_cancel");
      cancel.addEventListener("click", () => this._cancelEnrollment());
      btns.appendChild(cancel);
      note.appendChild(btns);
    } else if (state === "assigned") {
      note.className = "note ok";
      note.textContent = this._t("enroll_ok", { card: this._enroll.card_id || "" });
    } else if (state === "conflict") {
      note.className = "note err";
      note.innerHTML = `<div>${this._esc(
        this._t("enroll_conflict", { name: this._enroll.owner_name || "?" }),
      )}</div>`;
      const user = this._pendingUser;
      if (user) {
        const btns = document.createElement("div");
        btns.className = "btns";
        const take = document.createElement("button");
        take.className = "btn";
        take.textContent = this._t("btn_takeover");
        take.addEventListener("click", () => {
          const ok = window.confirm(
            this._t("confirm_takeover", {
              name: this._enroll.owner_name || "?",
              target: user.name,
            }),
          );
          if (ok) this._startEnrollment(user, this._enroll.reader_id, true);
        });
        btns.appendChild(take);
        note.appendChild(btns);
      }
    } else if (state === "timeout") {
      note.textContent = this._t("enroll_timeout");
    } else if (state === "cancelled") {
      note.textContent = this._t("enroll_cancelled");
    } else {
      note.className = "note err";
      note.textContent = this._t("enroll_failed", { err: this._enroll.error || "" });
    }
    box.appendChild(note);
  }

  _flash(kind, text) {
    if (!this._el) return;
    this._el.notice.innerHTML = `<div class="note ${kind}">${this._esc(text)}</div>`;
  }

  // ---- create form ------------------------------------------------------

  _openForm() {
    this._el.form.classList.remove("hidden");
    this._el.first.value = "";
    this._el.last.value = "";
    this._el.email.value = "";
    this._el.polWrap.classList.toggle(
      "hidden",
      !this._opts.show_policies || !this._policies.length,
    );
    this._el.pol.innerHTML = "";
    for (const policy of this._policies) {
      const label = document.createElement("label");
      const box = document.createElement("input");
      box.type = "checkbox";
      box.value = policy.id;
      label.appendChild(box);
      label.appendChild(document.createTextNode(policy.name));
      this._el.pol.appendChild(label);
    }
  }

  _closeForm() {
    this._el.form.classList.add("hidden");
  }

  _createUser() {
    const first = this._el.first.value.trim();
    const last = this._el.last.value.trim();
    if (!first || !last) {
      this._flash("err", this._t("err_name"));
      return;
    }
    const policies = [...this._el.pol.querySelectorAll("input:checked")].map(
      (box) => box.value,
    );
    const data = { first_name: first, last_name: last };
    const email = this._el.email.value.trim();
    if (email) data.email = email;
    if (policies.length) data.access_policy_ids = policies;
    this._closeForm();
    this._act(() => this._call("create_user", data, true));
  }

  // ---- helpers ----------------------------------------------------------

  _initials(name) {
    return String(name || "?")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
  }

  _color(name) {
    let h = 0;
    for (const ch of String(name || "")) h = (h * 31 + ch.charCodeAt(0)) % 360;
    return `hsl(${h},42%,46%)`;
  }

  _esc(s) {
    return String(s).replace(
      /[&<>"]/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c],
    );
  }
}

if (!customElements.get("unifi-access-management-card")) {
  customElements.define("unifi-access-management-card", UnifiAccessManagementCard);
}

/*
 * Visual editor. The tab selection decides which panes exist at all, and the
 * per-action switches decide what this particular dashboard may do — one card
 * can show users while being unable to change anything.
 */
class UnifiAccessManagementCardEditor extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._lang = "en";
    this._form = null;
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._lang = UnifiAccessManagementCard.prototype._resolveLang.call(this, hass);
    this._render();
  }

  connectedCallback() {
    this._render();
  }

  _t(key, vars) {
    return UnifiAccessManagementCard.prototype._t.call(this, key, vars);
  }

  async _ensureForm() {
    if (customElements.get("ha-form")) return true;
    try {
      const helpers = await window.loadCardHelpers();
      const card = await helpers.createCardElement({ type: "entities", entities: [] });
      if (card && card.constructor.getConfigElement) {
        await card.constructor.getConfigElement();
      }
      await customElements.whenDefined("ha-form");
      return true;
    } catch (err) {
      return !!customElements.get("ha-form");
    }
  }

  // Which tabs exist and in which order is one decision, so it is one control:
  // a multi-select cannot express an order, it always returns schema order.
  _schema() {
    return [
      {
        name: "layout",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "users,guests", label: this._t("cfg_l_ug") },
              { value: "guests,users", label: this._t("cfg_l_gu") },
              { value: "users", label: this._t("cfg_l_u") },
              { value: "guests", label: this._t("cfg_l_g") },
            ],
          },
        },
      },
      {
        name: "users",
        type: "expandable",
        schema: [
          { name: "allow_create", selector: { boolean: {} } },
          { name: "allow_pin", selector: { boolean: {} } },
          { name: "allow_nfc", selector: { boolean: {} } },
          { name: "show_policies", selector: { boolean: {} } },
          { name: "allow_delete", selector: { boolean: {} } },
        ],
      },
    ];
  }

  async _render() {
    if (!this._hass) return;
    if (!(await this._ensureForm())) return;
    if (!this._form) {
      this.innerHTML = "";
      const note = document.createElement("div");
      note.style.cssText =
        "margin:0 0 12px;padding:10px 12px;border-radius:8px;font-size:13px;" +
        "background:var(--warning-color,#ffa726);color:#222;";
      note.textContent = this._t("cfg_note");
      this.appendChild(note);
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (schema) => this._label(schema.name);
      this._form.addEventListener("value-changed", (ev) => this._changed(ev));
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = this._schema();
    const tabs = (this._config.tabs || TABS).filter((t) => TABS.includes(t));
    this._form.data = {
      layout: (tabs.length ? tabs : TABS).join(","),
      users: { ...USER_DEFAULTS, ...(this._config.users || {}) },
    };
  }

  _label(name) {
    return this._t(
      {
        layout: "cfg_tabs",
        users: "cfg_users",
        allow_create: "cfg_allow_create",
        allow_delete: "cfg_allow_delete",
        allow_pin: "cfg_allow_pin",
        allow_nfc: "cfg_allow_nfc",
        show_policies: "cfg_show_policies",
      }[name] || name,
    );
  }

  _changed(ev) {
    ev.stopPropagation();
    const value = { ...ev.detail.value };
    if (value.layout) {
      value.tabs = String(value.layout).split(",");
      // The first tab is the one that opens; a separate setting for that would
      // only be a second, contradictable answer to the same question.
      delete value.default_tab;
    }
    delete value.layout;
    if (Array.isArray(value.tabs) && !value.tabs.length) delete value.tabs;
    // Only keep what differs from the defaults, so the stored configuration
    // stays readable and follows later default changes.
    if (value.users) {
      const users = {};
      for (const [key, fallback] of Object.entries(USER_DEFAULTS)) {
        if (value.users[key] !== undefined && value.users[key] !== fallback) {
          users[key] = value.users[key];
        }
      }
      if (Object.keys(users).length) value.users = users;
      else delete value.users;
    }
    if (this._config.guests !== undefined) value.guests = this._config.guests;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: { type: this._config.type, ...value } },
        bubbles: true,
        composed: true,
      }),
    );
  }
}

if (!customElements.get("unifi-access-management-card-editor")) {
  customElements.define(
    "unifi-access-management-card-editor",
    UnifiAccessManagementCardEditor,
  );
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "unifi-access-management-card")) {
  window.customCards.push({
    type: "unifi-access-management-card",
    name: "UniFi Access Management",
    description:
      "Manage UniFi Access users, PIN codes, NFC cards and guest passes.",
    preview: false,
    documentationURL:
      "https://github.com/Si-Al-Ri/hass-unifi-access-advanced#user-management",
  });
}
