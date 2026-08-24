"""Constants for the Unifi Access integration."""

DOMAIN = "unifi_access"


# Door entity types — controls which HA platform a door appears as. UA Hub Gate
# (UGT) doors can be exposed as a garage-door / gate cover instead of a lock.
DOOR_TYPE_LOCK = "lock"
DOOR_TYPE_GARAGE = "garage"
DOOR_TYPE_GATE = "gate"
DOOR_TYPES = [DOOR_TYPE_LOCK, DOOR_TYPE_GARAGE, DOOR_TYPE_GATE]

# How a UA Hub Gate door is driven. "momentary" pulses the unlock trigger, which
# is what every gate accepts. "three_button" sends the directional open / close /
# stop commands, which the controller only honours on a UA Hub Gate running in
# three-button mode (API ref 7.9) — and that mode is not reported by the API, so
# it cannot be detected and has to be selected.
GATE_MODE_MOMENTARY = "momentary"
GATE_MODE_THREE_BUTTON = "three_button"
GATE_MODES = [GATE_MODE_MOMENTARY, GATE_MODE_THREE_BUTTON]
GATE_CONTROL_COMMANDS = ("open", "close", "stop")

# Persistent storage for the per-door entity-type selection.
STORAGE_KEY = "unifi_access_entity_types"
STORAGE_VERSION = 1

# Persistent storage for the per-door gate control mode. Kept in its own store
# and loaded before the platforms are set up, because the cover entity needs
# the mode when it first publishes its supported features.
GATE_STORAGE_KEY = "unifi_access_gate_modes"
GATE_STORAGE_VERSION = 1

# Persistent storage for per-reader settings the controller does not report
# reliably. The anti-spoofing combination only takes effect while Face Unlock
# is enabled (API ref 8.3); with it disabled the controller reports a
# placeholder, so the configured value is kept here across restarts.
READER_STORAGE_KEY = "unifi_access_reader_settings"
READER_STORAGE_VERSION = 1

# Persistent cache of the door-guard names shown for a doorbell ring. Resolving
# a name costs an API call, which must never delay a ring, so known names are
# served from here and refreshed in the background.
GUARD_STORAGE_KEY = "unifi_access_guard_names"
GUARD_STORAGE_VERSION = 1

# How long a cached guard name is trusted before it is looked up again. A
# rename in UniFi therefore takes effect one ring later.
GUARD_NAME_TTL = 3600.0

# Persistent record of a running NFC enrollment session. A session blocks its
# reader for normal access until it is closed, and the API offers no way to list
# open sessions — so the id is written down before the session is used and
# closed on the next start if a restart interrupted it.
ENROLL_STORAGE_KEY = "unifi_access_nfc_session"
ENROLL_STORAGE_VERSION = 1

# Option that enables the user-management actions. Off by default: they can
# grant door access, so they are only registered when explicitly switched on.
CONF_USER_MANAGEMENT = "enable_user_management"

# Managing users needs endpoints the rest of the integration never touches.
USER_STATUS_ACTIVE = "ACTIVE"
USER_STATUS_DEACTIVATED = "DEACTIVATED"
USER_STATUSES = [USER_STATUS_ACTIVE, USER_STATUS_DEACTIVATED]

# Capability a reader advertises when it can enroll NFC cards.
CAPABILITY_REGISTER_CARD = "support_register_card"

# NFC enrollment. The reader is unavailable for normal access for the whole
# session, so the timeout is enforced here and never left to the frontend.
NFC_ENROLL_TIMEOUT = 60.0
NFC_POLL_INTERVAL = 1.0

# Controller codes the enrollment path has to recognise rather than treat as a
# plain failure (both verified against a live controller).
NFC_POLL_EMPTY_CODE = "CODE_CREDS_NFC_READ_POLL_TOKEN_EMPTY"
NFC_CARD_ASSIGNED_CODE = "CODE_CREDS_NFC_HAS_BIND_USER"

# States of the NFC enrollment sensor.
ENROLL_IDLE = "idle"
ENROLL_WAITING = "waiting"
ENROLL_ASSIGNED = "assigned"
ENROLL_CONFLICT = "conflict"
ENROLL_TIMEOUT = "timeout"
ENROLL_FAILED = "failed"
ENROLL_CANCELLED = "cancelled"
ENROLL_STATES = [
    ENROLL_IDLE,
    ENROLL_WAITING,
    ENROLL_ASSIGNED,
    ENROLL_CONFLICT,
    ENROLL_TIMEOUT,
    ENROLL_FAILED,
    ENROLL_CANCELLED,
]

# HA bus event fired whenever the enrollment state changes. Payload:
# {"entry_id": <id>, "state": <one of ENROLL_STATES>, …}. The management card
# subscribes to it so the progress is live without polling.
EVENT_NFC_ENROLLMENT = f"{DOMAIN}_nfc_enrollment"

# A PIN the controller accepts but nobody should be able to set. The API itself
# validates nothing at all — not even the length — so this is enforced here.
PIN_MIN_LENGTH = 4
PIN_MAX_LENGTH = 8


DOORBELL_EVENT = "doorbell_press"
DOORBELL_START_EVENT = "unifi_access_doorbell_start"
DOORBELL_STOP_EVENT = "unifi_access_doorbell_stop"
ACCESS_ENTRY_EVENT = "unifi_access_entry"
ACCESS_EXIT_EVENT = "unifi_access_exit"
ACCESS_GENERIC_EVENT = "unifi_access_access"

# HA bus event fired when a guest pass is first used. Payload:
# {"visitor_id": <id>}. The guest-pass card subscribes to it to refresh.
EVENT_GUEST_ARRIVED = f"{DOMAIN}_guest_arrived"

# Valid (anti_spoofing_level, detect_distance) combinations accepted by the
# UniFi Access API (API ref 8.3). Any other pairing is silently ignored by the
# controller. These four map 1:1 to the Face Unlock slider in the UniFi UI,
# ordered from most sensitive to most secure.
ANTI_SPOOFING_COMBOS: dict[str, tuple[str, str]] = {
    "no_far": ("no", "far"),
    "no_medium": ("no", "medium"),
    "medium_near": ("medium", "near"),
    "high_near": ("high", "near"),
}

# Reverse lookup: (anti_spoofing_level, detect_distance) → combo option key.
ANTI_SPOOFING_OPTION_BY_PAIR: dict[tuple[str, str], str] = {
    pair: option for option, pair in ANTI_SPOOFING_COMBOS.items()
}

# Capability tokens (substring-matched against a device's `capabilities` array
# from /api/v1/developer/devices) that indicate the hardware actually supports
# a given access method. The settings endpoint returns some methods even when
# the hardware cannot use them (e.g. touch_pass on a UA-Intercom), so the
# capabilities array is the authoritative support signal. A method counts as
# supported when any token is found in any capability string.
ACCESS_METHOD_CAPABILITY_TOKENS: dict[str, tuple[str, ...]] = {
    "nfc": ("nfc",),
    "bt_button": ("mobile_unlock",),
    "bt_tap": ("mobile_unlock",),
    "pin_code": ("pin_code",),
    "wave": ("hand_wave",),
    "qr_code": ("qr_code",),
    "touch_pass": ("touch_pass",),
}
