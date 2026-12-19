"""Unifi Access Hub.

Manages door state, websocket event handling, and update notifications
for the Home Assistant integration.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import UTC, datetime
import hashlib
import logging
import ssl
import time
from typing import TYPE_CHECKING, Any
import unicodedata
from urllib.parse import urlparse

import aiohttp
from unifi_access_api import (
    ApiError,
    ApiNotFoundError,
    BaseInfo,
    DeviceUpdate,
    Door,
    DoorLockRelayStatus,
    DoorLockRule,
    DoorLockRuleType,
    DoorPositionStatus,
    EmergencyStatus,
    HwDoorbell,
    InsightsAdd,
    LocationUpdateLegacy,
    LocationUpdateV2,
    LogAdd,
    RemoteUnlock,
    RemoteView,
    RemoteViewChange,
    SettingUpdate,
    UnifiAccessApiClient,
    V2DeviceUpdate,
    V2LocationUpdate,
    WsMessageHandler,
)
from unifi_access_api.models.websocket import WebsocketMessage

from .const import (
    ACCESS_ENTRY_EVENT,
    ACCESS_EXIT_EVENT,
    ACCESS_GENERIC_EVENT,
    ACCESS_METHOD_CAPABILITY_TOKENS,
    ANTI_SPOOFING_COMBOS,
    ANTI_SPOOFING_OPTION_BY_PAIR,
    CAPABILITY_REGISTER_CARD,
    DOOR_TYPE_LOCK,
    DOORBELL_START_EVENT,
    DOORBELL_STOP_EVENT,
    GATE_CONTROL_COMMANDS,
    GATE_MODE_MOMENTARY,
    GUARD_NAME_TTL,
    NFC_POLL_EMPTY_CODE,
    USER_STATUSES,
)

if TYPE_CHECKING:
    from .capture import CaptureStore

_LOGGER = logging.getLogger(__name__)


# Port the UniFi Access developer API listens on when the configured host does
# not name one.
_DEVELOPER_API_PORT = 12445


def _normalize_name(name: str) -> str:
    """Normalize a door name using NFC normalization."""
    if not name:
        return ""
    return unicodedata.normalize("NFC", name.strip())


def _developer_api_base(host: str) -> str:
    """Return the developer API base URL for a configured host.

    The host is resolved the same way the API client resolves it, so requests
    sent directly and requests sent through the client reach the same address:
    a scheme is optional, an explicit port wins over the default, and an IPv6
    literal keeps its brackets. An unparsable host is passed through so the
    resulting request fails with a clear connection error.
    """
    candidate = host if "://" in host else f"https://{host}"
    try:
        parsed = urlparse(candidate)
        hostname = parsed.hostname
        port = parsed.port or _DEVELOPER_API_PORT
    except ValueError:
        return f"https://{host}"
    if not hostname:
        return f"https://{host}"
    if ":" in hostname:
        hostname = f"[{hostname}]"
    return f"https://{hostname}:{port}"


def user_display_name(entry: Any) -> str:
    """Return the name to show for a user record, or an empty string.

    The endpoints disagree on the field: a user record carries ``full_name``,
    while the owner embedded in an NFC card carries ``name``.
    """
    if not isinstance(entry, dict):
        return ""
    name = entry.get("full_name") or entry.get("name") or entry.get("alias") or ""
    if not str(name).strip():
        name = " ".join(
            part for part in (entry.get("first_name"), entry.get("last_name")) if part
        )
    return str(name).strip()


class ApiCodeError(RuntimeError):
    """The developer API answered with a non-SUCCESS code.

    Subclasses ``RuntimeError`` so every existing caller keeps working; the
    ``code`` is only needed where a specific one has to be told apart, such as
    an NFC card that already belongs to somebody else.
    """

    def __init__(self, code: str, message: str) -> None:
        """Store the controller's code alongside the message."""
        super().__init__(message)
        self.code = code


EventListener = Callable[[str, dict[str, Any]], None]


@dataclass
class DoorState:
    """Mutable runtime state for a single door."""

    door: Door
    hub_id: str | None = None
    hub_type: str | None = None
    # HA entity type (lock / garage / gate); selectable for UGT doors.
    entity_type: str = DOOR_TYPE_LOCK
    lock_rule: str = ""
    lock_rule_ended_time: int = 0
    lock_rule_interval: int = 10
    # Cover (garage/gate) travel timing + obstruction flag.
    open_time: int = 0
    close_time: int = 0
    obstruction_detected: bool = False
    # How the gate is driven; see GATE_MODES. Defaults to the pulse that every
    # gate accepts, so the behaviour only changes when explicitly selected.
    gate_mode: str = GATE_MODE_MOMENTARY
    doorbell_request_id: str | None = None
    thumbnail: bytes | None = None
    thumbnail_last_updated: datetime | None = None

    _event_listeners: dict[str, list[EventListener]] = field(
        default_factory=dict, repr=False
    )

    @property
    def id(self) -> str:
        """Return the door id."""
        return str(self.door.id)

    @property
    def name(self) -> str:
        """Return the door name."""
        return str(self.door.name)

    @property
    def door_position_status(self) -> DoorPositionStatus:
        """Return the door position status."""
        return self.door.door_position_status

    @property
    def door_lock_relay_status(self) -> DoorLockRelayStatus:
        """Return the door lock relay status."""
        return self.door.door_lock_relay_status

    @property
    def is_locked(self) -> bool:
        """Return whether the door is locked."""
        return bool(self.door.door_lock_relay_status == DoorLockRelayStatus.LOCK)

    @property
    def is_open(self) -> bool:
        """Return whether the door is open."""
        return bool(self.door.door_position_status == DoorPositionStatus.OPEN)

    @property
    def doorbell_pressed(self) -> bool:
        """Return whether the doorbell is currently pressed."""
        return self.doorbell_request_id is not None

    def add_event_listener(self, event: str, listener: EventListener) -> None:
        """Add an event listener."""
        self._event_listeners.setdefault(event, []).append(listener)

    def remove_event_listener(self, event: str, listener: EventListener) -> None:
        """Remove an event listener."""
        listeners = self._event_listeners.get(event)
        if listeners and listener in listeners:
            listeners.remove(listener)

    def trigger_event(self, event: str, attributes: dict[str, Any]) -> None:
        """Trigger all listeners for a given event."""
        for listener in self._event_listeners.get(event, []):
            listener(event, attributes)


_FACE_UNLOCK_CAPABILITIES = frozenset({"support_face", "identity_face_unlock"})
# Capabilities that identify an access reader (intercom / reader). Only readers
# host access methods — the door hub does not.
_READER_CAPABILITIES = frozenset({"is_reader", "identity_is_reader"})
# Capabilities that identify a hub / controller (UAH, UGT, …). Used to map a
# door's hub type/id at setup instead of waiting for a WS device update.
_HUB_CAPABILITIES = frozenset({"is_hub", "identity_is_hub"})

# Upper bound on the pages fetched when listing users for the card editor, so a
# very large installation cannot stall the call.
_MAX_USER_PAGES = 20

# The same bound for the visitor list, which the guest card reads on every
# refresh.
_MAX_VISITOR_PAGES = 20

# Time window (seconds) for collapsing the same physical access arriving via
# both insights.add and logs.add.
_ACCESS_DEDUP_WINDOW = 3.0

# Time window (seconds) in which a door thumbnail published after an access or
# doorbell ring is stored as that event's capture image.
_CAPTURE_WINDOW = 15.0

# Time window (seconds) for the reverse order: a thumbnail that arrived just
# before its event is claimed retroactively. The controller publishes the
# snapshot and the access record on independent paths, so a denied access
# often reaches the integration after its own snapshot.
_CAPTURE_BACKFILL_WINDOW = 10.0

# Resolves an event's recording resource to the paths of its clip and its
# still (API ref 9.4). The still is then served among the static resources.
_LOG_RESOURCE_PATH = "/api/v1/developer/system/logs/resource/"

# The recording an access references does not exist yet when the event arrives:
# the resource answers 404 for roughly the first half second, and the first
# result it does return is already the final one. The still is therefore fetched
# after a pause, and retried while the resource is still missing. The pause is
# kept short because the card fetches an event's picture once, when the entry is
# expanded, and drops the row when there is nothing yet.
_SNAPSHOT_DELAY = 1.0
_SNAPSHOT_RETRIES = 6
_SNAPSHOT_RETRY_INTERVAL = 0.5

# First bytes of the image formats a console serves. A path that does not exist
# can be answered with a login page under a 200, which must never end up stored
# as a snapshot.
_IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF8", b"RIFF")


def _is_image(data: bytes) -> bool:
    """Return whether a payload really is an image."""
    return any(data.startswith(magic) for magic in _IMAGE_MAGIC)


def _event_resource_id(metadata: Any) -> str:
    """Return the id of the recording made for this access, or "".

    An access references the recording the camera made for it. Reading the
    still from there ties the picture to the event itself, rather than to the
    door preview, which only travels with a location update and therefore
    misses every event that changes no door state — a refused entry above all,
    and the preview only refreshes about once a minute anyway.

    Both lists are read defensively: a controller that reports neither leaves
    the preview association in charge, exactly as before.
    """
    for source in ("camera_capture", "reader_capture"):
        for entry in getattr(metadata, source, None) or []:
            resource_id = str(getattr(entry, "id", "") or "")
            if resource_id:
                _LOGGER.debug(
                    "Event recording referenced by %s: %s", source, resource_id
                )
                return resource_id
    return ""


@dataclass
class ReaderState:
    """Mutable runtime state for a single access reader (intercom / reader)."""

    device_id: str
    door_id: str
    info: dict  # raw device dict from /api/v1/developer/devices
    access_methods: dict | None = None
    # Sticky anti-spoofing combo (option key from ANTI_SPOOFING_COMBOS): the
    # last value seen while face unlock was enabled, or the last explicit
    # selection. Kept stable when face unlock is off (UniFi reports a default).
    last_anti_spoofing_combo: str | None = None

    @property
    def capabilities(self) -> list[str]:
        """Return the reader's capability strings."""
        return self.info.get("capabilities") or []

    @property
    def alias(self) -> str:
        """Return the reader alias (falls back to name / id)."""
        return self.info.get("alias") or self.info.get("name") or self.device_id

    @property
    def model(self) -> str | None:
        """Return the reader model / device type."""
        return self.info.get("type")

    @property
    def name(self) -> str:
        """Return the HA device name (alias + model)."""
        model = self.model
        return f"{self.alias} ({model})" if model else self.alias

    @property
    def supports_face(self) -> bool:
        """Return whether the reader hardware supports face unlock."""
        return bool(set(self.capabilities) & _FACE_UNLOCK_CAPABILITIES)

    def supports_method(self, method: str) -> bool:
        """Return whether the reader hardware supports an access method.

        The settings endpoint reports some methods even when the hardware
        cannot use them; the capability array is authoritative. If the device
        exposes no capabilities, or the method is unmapped, no filtering is
        applied.
        """
        capabilities = self.capabilities
        if not capabilities:
            return True
        tokens = ACCESS_METHOD_CAPABILITY_TOKENS.get(method)
        if not tokens:
            return True
        return any(
            token in capability for token in tokens for capability in capabilities
        )


class UnifiAccessHub:
    """Manages door state and websocket events on top of the async API client."""

    def __init__(
        self,
        client: UnifiAccessApiClient,
        *,
        use_polling: bool = False,
        session: aiohttp.ClientSession | None = None,
        host: str = "",
        api_token: str = "",
        verify_ssl: bool = False,
        ssl_context: ssl.SSLContext | bool = False,
    ) -> None:
        """Initialize the hub."""
        self.client = client
        self.use_polling = use_polling
        self.doors: dict[str, DoorState] = {}
        self.evacuation: bool = False
        self.lockdown: bool = False
        self.supports_door_lock_rules: bool = True

        # Access reader support (intercoms / readers and their access methods).
        self._session = session
        self._host = host
        self._api_token = api_token
        self._ssl_context: ssl.SSLContext | bool = ssl_context
        self.devices: dict[str, dict] = {}  # device_id → raw device data
        self.readers: dict[str, ReaderState] = {}  # device_id → reader state

        # Callbacks registered by switch/select platforms to add reader
        # entities once a reader's access-method settings are first known.
        # _discovered_readers is a permanent record so late-registering
        # platforms still get notified of earlier discoveries.
        self._reader_callbacks: list[Callable[[str], None]] = []
        self._discovered_readers: set[str] = set()

        # Dedup: track last insights.add timestamp per door to suppress
        # redundant logs.add events when a hub sends both.
        self._last_insight_time: dict[str, float] = {}

        # Dedup state for the "access" and "last_access" events: canonical
        # door id → (monotonic ts, signature). The same physical access can
        # arrive via both insights.add and logs.add. Separate dicts are used
        # because both events fire in the same handler.
        self._access_event_dedup: dict[str, tuple[float, str]] = {}
        self._last_access_dedup: dict[str, tuple[float, str]] = {}

        # Cached index from any WS-reported door identifier (door UUID, bound
        # hub id, or reader device id) to the canonical door id. Populated on
        # first resolution; a cached entry for a removed door is re-resolved.
        self._door_id_index: dict[str, str] = {}

        # device id (MAC) → door UUID, built from the raw /devices list in
        # ``async_fetch_devices``. An extra resolution class for WS access
        # events that report a device/hub MAC instead of the door UUID.
        self._device_door_map: dict[str, str] = {}

        # Door id → the guard ids the controller reports for that door. The
        # reported list is complete, so it is the authority on who currently
        # exists — a deleted user simply stops appearing in it.
        self.door_guards: dict[str, list[str]] = {}

        # Door-guard user id → display name, restored from the Store. Read on
        # the doorbell path, refreshed in the background.
        self.guard_names: dict[str, str] = {}
        self.save_guard_names: Callable[[], Coroutine[Any, Any, None]] | None = None
        # Guard id → monotonic timestamp of the last successful lookup.
        self._guard_name_checked: dict[str, float] = {}
        # User id → name, preloaded at setup so even the first ring can show a
        # name. Memory only: only people who actually ring are persisted, so a
        # large installation never writes its whole user list to disk.
        self._user_names: dict[str, str] = {}

        # Per-reader settings restored from the Store, keyed by device id.
        # Seeded into each ReaderState as the reader is discovered.
        self.restored_reader_settings: dict[str, dict] = {}

        # Set by __init__.py to persist the reader settings that the controller
        # does not report reliably.
        self.save_reader_settings: Callable[[], Coroutine[Any, Any, None]] | None = None

        # Capture images: door id → (capture id, monotonic ts, only a preview
        # that differs) awaiting the preview the controller publishes shortly
        # after the event. An access already holds its own still, so a preview
        # only replaces it when it is genuinely a different picture.
        self._pending_capture: dict[str, tuple[str, float, bool]] = {}

        # Reverse direction: door id → (image, monotonic ts) of the most recent
        # preview that no event had claimed yet.
        self._recent_thumbnail: dict[str, tuple[bytes, float, int | None]] = {}

        # Door id → the stamp the controller put on the preview last stored as
        # an event's picture. The preview only refreshes about once a minute, so
        # without this an event would keep being given the previous event's
        # picture. The stamp is what tells the two apart: the same picture is
        # served in more than one resolution, carrying the same stamp and
        # different bytes, so comparing the image data alone lets the re-encoded
        # copy through.
        self._preview_stamp: dict[str, int] = {}

        # The same, as a digest of the image data. Used where a message carries
        # no stamp.
        self._preview_used: dict[str, bytes] = {}

        # Door id → the capture id that preview was stored under. A still that
        # finishes afterwards must not trade the whole frame for a small square.
        self._preview_capture: dict[str, str] = {}

        # Set by __init__.py — shared store holding the capture images.
        self.captures: CaptureStore | None = None

        # Set by __init__.py after coordinator creation to push WS updates.
        self.on_doors_updated: Callable[[], None] | None = None
        self.on_emergency_updated: Callable[[], None] | None = None
        self.create_task: Callable[[Coroutine[Any, Any, None]], Any] | None = None

    def _notify_doors_updated(self) -> None:
        """Notify that door state changed (triggers coordinator update)."""
        if self.on_doors_updated:
            self.on_doors_updated()

    def _notify_emergency_updated(self) -> None:
        """Notify that emergency state changed (triggers coordinator update)."""
        if self.on_emergency_updated:
            self.on_emergency_updated()

    def _notify_reader_ready(self, device_id: str) -> None:
        """Notify (once) that a reader's access methods have been fetched."""
        if device_id in self._discovered_readers:
            return
        self._discovered_readers.add(device_id)
        for cb in self._reader_callbacks:
            cb(device_id)

    def register_reader_callback(self, callback: Callable[[str], None]) -> None:
        """Register a callback fired once a reader's settings are first known.

        Called immediately for every reader already discovered so
        late-registering platforms don't miss earlier discoveries.
        """
        self._reader_callbacks.append(callback)
        for device_id in self._discovered_readers:
            callback(device_id)

    # ------------------------------------------------------------------
    # Device API helpers
    # ------------------------------------------------------------------

    def _device_api_url(self, path: str) -> str:
        """Build a full URL for the developer API."""
        return f"{_developer_api_base(self._host)}{path}"

    def _api_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_token}"}

    async def async_fetch_devices(self) -> dict[str, ReaderState]:
        """Fetch all devices and build reader states linked to their doors.

        A device is treated as a reader (and gets access-method entities) when
        it exposes a reader capability and its ``location_id`` matches a known
        door. The door hub itself is skipped.
        """
        if self._session is None:
            _LOGGER.warning("unifi_access: async_fetch_devices — no HTTP session")
            return {}
        url = self._device_api_url("/api/v1/developer/devices")
        _LOGGER.debug("unifi_access: fetching devices from %s", url)
        try:
            async with self._session.get(
                url, headers=self._api_headers(), ssl=self._ssl_context
            ) as resp:
                data = await resp.json()
        except Exception as err:
            _LOGGER.warning("unifi_access: failed to fetch devices: %s", err)
            return {}

        if data.get("code") != "SUCCESS":
            _LOGGER.warning(
                "unifi_access: device list returned code=%s", data.get("code")
            )
            return {}

        for device in self._flatten_device_list(data.get("data", [])):
            self._register_device(device)

        self._map_hub_types()
        _LOGGER.debug("unifi_access: %d reader(s) discovered", len(self.readers))
        return self.readers

    def _map_hub_types(self) -> None:
        """Map each door's hub type/id from the raw device list.

        Runs once after device discovery so ``door.hub_type`` (used as the HA
        device model and to detect UGT gate hubs) is known at setup instead of
        only after a later WS device update. Also builds ``_device_door_map``
        (device MAC → door UUID) used as an extra WS door-resolution class.

        Only fills a door whose ``hub_id`` is still unset, so a value already
        learned from a WS event is never overwritten.
        """
        hub_types: dict[str, str | None] = {}
        for dev in self.devices.values():
            dev_id = dev.get("id")
            if dev_id and set(dev.get("capabilities") or []) & _HUB_CAPABILITIES:
                hub_types[dev_id] = dev.get("type")

        for dev in self.devices.values():
            location_id = dev.get("location_id")
            if not location_id or location_id not in self.doors:
                continue
            # device MAC → door map (all devices on a known door)
            dev_id = dev.get("id")
            if dev_id:
                self._device_door_map[dev_id] = location_id

            state = self.doors[location_id]
            if state.hub_id is not None:
                continue
            capabilities = set(dev.get("capabilities") or [])
            if capabilities & _HUB_CAPABILITIES:
                state.hub_type = dev.get("type")
                state.hub_id = dev.get("id")
            elif dev.get("connected_uah_id") in hub_types:
                connected_id = dev["connected_uah_id"]
                state.hub_type = hub_types[connected_id]
                state.hub_id = connected_id

    @staticmethod
    def _flatten_device_list(raw: list) -> list[dict]:
        """Flatten the device list.

        The API wraps devices in an outer list with one inner list per door /
        console: ``[[dev, dev], [dev, dev], ...]``. Every inner list must be
        flattened so multi-door sites are fully discovered (not just the first
        group). A flat list of device dicts is also accepted.
        """
        devices: list[dict] = []
        for entry in raw:
            if isinstance(entry, list):
                devices.extend(d for d in entry if isinstance(d, dict))
            elif isinstance(entry, dict):
                devices.append(entry)
        return devices

    def _register_device(self, device: dict) -> None:
        """Cache a device; if it is a reader on a known door, register it.

        Only readers (intercoms / readers) host access methods — the door hub
        is skipped. A reader is linked to its door via ``location_id`` == door id.
        """
        device_id = device.get("id")
        if not device_id:
            return
        self.devices[device_id] = device

        capabilities = set(device.get("capabilities") or [])
        if not capabilities & _READER_CAPABILITIES:
            return  # not a reader (e.g. the door hub) → no access methods

        door_id = device.get("location_id")
        if not door_id or door_id not in self.doors:
            _LOGGER.debug(
                "unifi_access: reader %s has no matching door (location_id=%s)",
                device_id,
                door_id,
            )
            return

        if device_id in self.readers:
            # Keep the raw info fresh (capabilities / alias may change).
            self.readers[device_id].info = device
        else:
            restored = self.restored_reader_settings.get(device_id)
            combo = (
                restored.get("anti_spoofing_combo")
                if isinstance(restored, dict)
                else None
            )
            self.readers[device_id] = ReaderState(
                device_id=device_id,
                door_id=door_id,
                info=device,
                last_anti_spoofing_combo=(
                    combo if combo in ANTI_SPOOFING_COMBOS else None
                ),
            )
            _LOGGER.debug(
                "unifi_access: discovered reader %s (%s) on door %s",
                device.get("alias") or device.get("name"),
                device_id,
                door_id,
            )

    def reader_settings_snapshot(self) -> dict[str, dict[str, str]]:
        """Return the per-reader settings to persist, keyed by device id.

        Restored entries for readers that are not currently discovered are
        carried over, so a reader that is offline or undiscovered at startup
        keeps its stored setting instead of being dropped on the next write.
        """
        snapshot: dict[str, dict[str, str]] = {}
        for device_id, settings in self.restored_reader_settings.items():
            if device_id in self.readers or not isinstance(settings, dict):
                continue
            combo = settings.get("anti_spoofing_combo")
            if combo in ANTI_SPOOFING_COMBOS:
                snapshot[device_id] = {"anti_spoofing_combo": combo}
        for device_id, reader in self.readers.items():
            if reader.last_anti_spoofing_combo:
                snapshot[device_id] = {
                    "anti_spoofing_combo": reader.last_anti_spoofing_combo
                }
        return snapshot

    async def async_persist_reader_settings(self) -> None:
        """Write the per-reader settings to the Store, if one is configured."""
        if self.save_reader_settings is not None:
            await self.save_reader_settings()

    async def async_refresh_all_readers(self) -> None:
        """Fetch access-method settings for every discovered reader."""
        for device_id in list(self.readers):
            await self.async_refresh_reader_settings(device_id)

    async def async_refresh_reader_settings(self, device_id: str) -> None:
        """Fetch a reader's access-method settings and update its state."""
        reader = self.readers.get(device_id)
        if reader is None:
            return
        if self._session is None:
            _LOGGER.warning(
                "unifi_access: no HTTP session for reader %s settings", device_id
            )
            return
        url = self._device_api_url(f"/api/v1/developer/devices/{device_id}/settings")
        try:
            async with self._session.get(
                url, headers=self._api_headers(), ssl=self._ssl_context
            ) as resp:
                data = await resp.json()
        except Exception as err:
            _LOGGER.warning(
                "unifi_access: failed to fetch settings for reader %s: %s",
                device_id,
                err,
            )
            return

        if data.get("code") != "SUCCESS":
            _LOGGER.warning(
                "unifi_access: settings fetch for reader %s returned code=%s",
                device_id,
                data.get("code"),
            )
            return

        raw = data.get("data")
        if isinstance(raw, list):
            raw = raw[0] if raw else {}
        if not isinstance(raw, dict):
            _LOGGER.warning(
                "unifi_access: unexpected settings data for reader %s: %s",
                device_id,
                data,
            )
            return

        access_methods = raw.get("access_methods") or raw.get("settings", {}).get(
            "access_methods"
        )
        if access_methods is None:
            _LOGGER.warning(
                "unifi_access: no access_methods in settings for reader %s: %s",
                device_id,
                raw,
            )
            return
        reader.access_methods = access_methods
        _LOGGER.debug(
            "unifi_access: reader %s (%s) access_methods: %s",
            reader.alias,
            device_id,
            access_methods,
        )

        # Sticky anti-spoofing combo: the reported pair is only meaningful while
        # face unlock is enabled (API ref 8.3). With it disabled the controller
        # reports a placeholder, so the configured value is kept instead. The
        # value is only seeded from a report when nothing is known yet.
        face = access_methods.get("face", {})
        enabled = face.get("enabled") == "yes"
        combo = ANTI_SPOOFING_OPTION_BY_PAIR.get(
            (face.get("anti_spoofing_level"), face.get("detect_distance"))
        )
        if combo and (enabled or reader.last_anti_spoofing_combo is None):
            changed = combo != reader.last_anti_spoofing_combo
            reader.last_anti_spoofing_combo = combo
            # Only a value reported while face unlock is on reflects the real
            # device setting and is worth persisting.
            if changed and enabled:
                await self.async_persist_reader_settings()

        self._notify_reader_ready(device_id)
        self._notify_doors_updated()

    async def async_update_reader_settings(self, device_id: str, payload: dict) -> None:
        """Write access-method settings for a reader."""
        if device_id not in self.readers:
            raise RuntimeError(f"Unknown reader {device_id}")
        if self._session is None:
            raise RuntimeError("No HTTP session available")
        url = self._device_api_url(f"/api/v1/developer/devices/{device_id}/settings")
        try:
            async with self._session.put(
                url,
                headers={
                    **self._api_headers(),
                    "Content-Type": "application/json",
                },
                json=payload,
                ssl=self._ssl_context,
            ) as resp:
                data = await resp.json()
        except Exception as err:
            raise RuntimeError(
                f"Failed to update settings for reader {device_id}"
            ) from err

        if data.get("code") != "SUCCESS":
            raise RuntimeError(
                f"Reader settings update failed: {data.get('msg') or data.get('code')}"
            )

    # ------------------------------------------------------------------
    # Visitor / guest-pass API (developer API, direct aiohttp)
    # ------------------------------------------------------------------

    async def _developer_api(
        self,
        method: str,
        path: str,
        *,
        json_body: dict | None = None,
        params: dict[str, str] | None = None,
        allow_codes: tuple[str, ...] = (),
    ) -> dict:
        """Call the UniFi Access developer API and return the parsed JSON.

        Raises RuntimeError on a transport error, and ``ApiCodeError`` on a
        non-SUCCESS response. Codes listed in ``allow_codes`` are returned to
        the caller instead — the NFC enrollment poll reports "no card yet" as
        an error code, which is a normal state and not a failure.
        """
        if self._session is None:
            raise RuntimeError("No HTTP session available")
        headers = self._api_headers()
        if json_body is not None:
            headers["Content-Type"] = "application/json"
        try:
            async with self._session.request(
                method,
                self._device_api_url(path),
                headers=headers,
                json=json_body,
                params=params,
                ssl=self._ssl_context,
            ) as resp:
                data = await resp.json()
        except Exception as err:
            raise RuntimeError(f"{method} {path} failed: {err}") from err
        code = str(data.get("code") or "")
        if code != "SUCCESS" and code not in allow_codes:
            raise ApiCodeError(code, f"{method} {path}: {data.get('msg') or code}")
        return data

    async def async_unlock_door(
        self, door_id: str, *, control_cmd: str | None = None
    ) -> None:
        """Unlock a door, optionally as a UA Hub Gate directional command.

        Without ``control_cmd`` this is the plain unlock pulse every door
        accepts. With one, the request carries the ``open`` / ``close`` /
        ``stop`` command that only a UA Hub Gate in three-button mode honours
        (API ref 7.9).
        """
        if control_cmd is None:
            await self.client.unlock_door(door_id)
            return
        if control_cmd not in GATE_CONTROL_COMMANDS:
            raise ValueError(f"Unsupported gate control command: {control_cmd}")
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/doors/{door_id}/unlock",
            params={"control_cmd": control_cmd},
        )

    async def async_fetch_user_name(self, user_id: str) -> str | None:
        """Return a user's display name, or None when it cannot be resolved."""
        try:
            data = await self._developer_api(
                "GET", f"/api/v1/developer/users/{user_id}"
            )
        except RuntimeError as err:
            _LOGGER.debug("Could not resolve user %s: %s", user_id, err)
            return None
        user = data.get("data")
        if not isinstance(user, dict):
            return None
        return user_display_name(user) or None

    async def async_fetch_user_records(
        self, *, page_size: int = 100
    ) -> list[dict[str, Any]]:
        """Return every user record, following pagination.

        Stops at ``_MAX_USER_PAGES`` so a very large installation cannot stall
        the call.
        """
        records: list[dict[str, Any]] = []
        seen: set[str] = set()
        for page in range(1, _MAX_USER_PAGES + 1):
            data = await self._developer_api(
                "GET",
                "/api/v1/developer/users",
                params={"page_num": str(page), "page_size": str(page_size)},
            )
            entries = data.get("data")
            if not isinstance(entries, list) or not entries:
                break
            added = 0
            for entry in entries:
                user_id = entry.get("id") if isinstance(entry, dict) else None
                if not user_id or str(user_id) in seen:
                    continue
                seen.add(str(user_id))
                records.append(entry)
                added += 1
            # A short page ends the walk; a page of nothing new means the
            # controller ignored the page number, so walking on is pointless.
            if len(entries) < page_size or not added:
                break
        return records

    async def async_fetch_users(self, *, page_size: int = 100) -> list[dict[str, str]]:
        """Return every user as ``{"id": …, "name": …}``.

        The fallback for the card editor's choice, used only until the
        controller has reported a door's own guards.
        """
        return [
            {
                "id": str(entry["id"]),
                # Never empty: an unnamed user still has to be selectable.
                "name": user_display_name(entry) or str(entry["id"]),
            }
            for entry in await self.async_fetch_user_records(page_size=page_size)
        ]

    async def async_prime_user_names(self) -> None:
        """Preload the user names so the very first ring can already show one.

        Runs as a background task, so a slow or unreachable controller cannot
        delay setup. Failure is not fatal: the per-ring lookup still fills the
        cache, one ring later.
        """
        try:
            users = await self.async_fetch_users()
        except RuntimeError as err:
            _LOGGER.debug("Could not preload user names: %s", err)
            return
        self._user_names = {user["id"]: user["name"] for user in users}
        _LOGGER.debug("Preloaded %d user names", len(self._user_names))

    def adopt_user_names(self, names: dict[str, str]) -> None:
        """Seed the looked-up name cache from an earlier cache file."""
        self._user_names.update(names)

    async def _learn_guards(self, door_id: str, guards: Any) -> None:
        """Adopt the doorbell recipients a location update reports for a door.

        The controller sends the door's complete guard list with names, so the
        recipients are known without querying the user API — which needs a
        permission the integration otherwise does not require. Because the list
        is complete, it also decides who no longer exists: a name that appears
        in no door's list any more is dropped, so deleted users do not linger.

        A location update without a ``guard`` field says nothing about the
        recipients and must not be read as "there are none".
        """
        if not isinstance(guards, list):
            return

        roster: list[str] = []
        names: dict[str, str] = {}
        for guard in guards:
            if not isinstance(guard, dict):
                continue
            guard_id = str(guard.get("id") or "")
            if not guard_id:
                continue
            name = (
                str(guard.get("name") or "").strip()
                or " ".join(
                    part
                    for part in (guard.get("first_name"), guard.get("last_name"))
                    if part
                ).strip()
            )
            roster.append(guard_id)
            if name:
                names[guard_id] = name

        changed = self.door_guards.get(door_id) != roster
        self.door_guards[door_id] = roster
        for guard_id, name in names.items():
            if self.guard_names.get(guard_id) != name:
                self.guard_names[guard_id] = name
                changed = True

        # Only the reported names are cleaned up here: a name no door names any
        # more belongs to a user that was removed in UniFi.
        known = {guard_id for ids in self.door_guards.values() for guard_id in ids}
        for stale in [g for g in self.guard_names if g not in known]:
            del self.guard_names[stale]
            self._guard_name_checked.pop(stale, None)
            changed = True

        if changed and self.save_guard_names is not None:
            await self.save_guard_names()

    def guard_choices(self) -> list[dict[str, str]]:
        """Return the doorbell recipients that can be picked, newest names."""
        choices: list[dict[str, str]] = []
        seen: set[str] = set()
        for guard_ids in self.door_guards.values():
            for guard_id in guard_ids:
                if guard_id in seen:
                    continue
                seen.add(guard_id)
                choices.append(
                    {"id": guard_id, "name": self.guard_name(guard_id) or guard_id}
                )
        return choices

    def guard_name(self, guard_id: str) -> str:
        """Return a known name for a guard id, or an empty string.

        What the controller reported for the door wins over what was read from
        the user API, because it is what this door currently rings.
        """
        return self.guard_names.get(guard_id) or self._user_names.get(guard_id, "")

    def guard_display_name(self, guard_ids: list[str]) -> str:
        """Return the known names for guard ids, joined for display."""
        names = [name for gid in guard_ids if (name := self.guard_name(gid))]
        return ", ".join(names)

    def refresh_guard_names(self, guard_ids: list[str]) -> None:
        """Resolve guard names in the background, off the doorbell path.

        Only needed for a controller that does not report its guard lists: a
        reported guard already carries a current name, so looking it up would
        be a pointless call for a permission the token may not even have.
        Unknown ids are looked up at once; known ones only after
        ``GUARD_NAME_TTL`` so repeated ringing does not hammer the controller.
        """
        now = time.monotonic()
        reported = {guard for ids in self.door_guards.values() for guard in ids}
        pending = [
            guard_id
            for guard_id in guard_ids
            if guard_id not in reported
            and (
                not self.guard_name(guard_id)
                or now - self._guard_name_checked.get(guard_id, 0.0) > GUARD_NAME_TTL
            )
        ]
        if pending and self.create_task:
            self.create_task(self._async_resolve_guard_names(pending))

    async def _async_resolve_guard_names(self, guard_ids: list[str]) -> None:
        """Look up guard names the controller did not report itself.

        Kept apart from the reported names, which are the ones cleaned up
        against the guard lists — a looked-up name has no list to check it
        against and would be thrown away on the next update.
        """
        for guard_id in guard_ids:
            name = await self.async_fetch_user_name(guard_id)
            self._guard_name_checked[guard_id] = time.monotonic()
            if name:
                self._user_names[guard_id] = name

    # ------------------------------------------------------------------
    # User management
    # ------------------------------------------------------------------

    async def async_get_user(self, user_id: str) -> dict[str, Any] | None:
        """Fetch one user record, or None when it holds nothing usable.

        A deleted user still answers with SUCCESS and an empty payload, so the
        response body decides, not the status code.
        """
        try:
            data = await self._developer_api(
                "GET", f"/api/v1/developer/users/{user_id}"
            )
        except RuntimeError as err:
            _LOGGER.debug("Could not fetch user %s: %s", user_id, err)
            return None
        user = data.get("data")
        if not isinstance(user, dict) or not user.get("id"):
            return None
        return user

    async def async_create_user(
        self,
        *,
        first_name: str,
        last_name: str,
        email: str | None = None,
        employee_number: str | None = None,
    ) -> dict[str, Any]:
        """Create a user and return the created record."""
        payload: dict[str, Any] = {
            "first_name": first_name,
            "last_name": last_name,
        }
        if email:
            payload["user_email"] = email
        if employee_number:
            payload["employee_number"] = employee_number
        data = await self._developer_api(
            "POST", "/api/v1/developer/users", json_body=payload
        )
        user = data.get("data")
        if not isinstance(user, dict) or not user.get("id"):
            raise RuntimeError("User creation returned no user id")
        return user

    async def async_update_user(self, user_id: str, fields: dict[str, Any]) -> None:
        """Update a user's details. Only the given fields are sent."""
        if not fields:
            return
        await self._developer_api(
            "PUT", f"/api/v1/developer/users/{user_id}", json_body=fields
        )

    async def async_set_user_status(self, user_id: str, status: str) -> None:
        """Activate or deactivate a user."""
        if status not in USER_STATUSES:
            raise ValueError(f"Unsupported user status: {status}")
        await self.async_update_user(user_id, {"status": status})

    async def async_delete_user(self, user_id: str) -> None:
        """Permanently delete a user.

        The controller only deletes a deactivated user, and answers an attempt
        on an active one with a bare "Server system error" — so the caller has
        to deactivate first; this does not paper over that.
        """
        await self._developer_api("DELETE", f"/api/v1/developer/users/{user_id}")

    async def async_assign_user_pin(self, user_id: str, pin: str) -> None:
        """Assign a PIN code to a user, replacing any previous one."""
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/users/{user_id}/pin_codes",
            json_body={"pin_code": pin},
        )

    async def async_remove_user_pin(self, user_id: str) -> None:
        """Remove a user's PIN code."""
        await self._developer_api(
            "DELETE", f"/api/v1/developer/users/{user_id}/pin_codes"
        )

    async def async_assign_user_nfc(
        self, user_id: str, token: str, *, force: bool = False
    ) -> None:
        """Assign an NFC card to a user.

        Without ``force`` the controller refuses a card that belongs to someone
        else — which is the safety net that keeps an enrollment from quietly
        taking a card away from its owner.
        """
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/users/{user_id}/nfc_cards",
            json_body={"token": token, "force_add": force},
        )

    async def async_remove_user_nfc(self, user_id: str, token: str) -> None:
        """Unassign an NFC card from a user."""
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/users/{user_id}/nfc_cards/delete",
            json_body={"token": token},
        )

    async def async_get_nfc_card(self, token: str) -> dict[str, Any] | None:
        """Fetch an NFC card by token, or None when it is unknown.

        Used before assigning so a card that is already taken can be reported
        with its owner's name instead of a bare error code.
        """
        try:
            data = await self._developer_api(
                "GET", f"/api/v1/developer/credentials/nfc_cards/tokens/{token}"
            )
        except RuntimeError as err:
            _LOGGER.debug("Could not look up NFC card: %s", err)
            return None
        card = data.get("data")
        return card if isinstance(card, dict) else None

    async def async_start_nfc_session(
        self, device_id: str, *, reset_ua_card: bool = False
    ) -> str:
        """Open an NFC enrollment session on a reader and return its id.

        The reader stops granting normal access for as long as the session is
        open, so the caller must make sure it is closed again.
        """
        data = await self._developer_api(
            "POST",
            "/api/v1/developer/credentials/nfc_cards/sessions",
            json_body={"device_id": device_id, "reset_ua_card": reset_ua_card},
        )
        session_id = (data.get("data") or {}).get("session_id")
        if not session_id:
            raise RuntimeError("NFC enrollment returned no session id")
        return str(session_id)

    async def async_poll_nfc_session(self, session_id: str) -> dict[str, str] | None:
        """Return the card read in a session, or None while none is present.

        "No card yet" arrives as a non-SUCCESS code, so it is allowed through
        rather than raised. The card number comes back as ``id``, not
        ``card_id`` as the API reference claims.
        """
        data = await self._developer_api(
            "GET",
            f"/api/v1/developer/credentials/nfc_cards/sessions/{session_id}",
            allow_codes=(NFC_POLL_EMPTY_CODE,),
        )
        if str(data.get("code")) != "SUCCESS":
            return None
        card = data.get("data")
        if not isinstance(card, dict) or not card.get("token"):
            return None
        return {
            "token": str(card["token"]),
            "card_id": str(card.get("id") or card.get("card_id") or ""),
        }

    async def async_close_nfc_session(self, session_id: str) -> None:
        """Close an enrollment session so the reader works normally again."""
        await self._developer_api(
            "DELETE", f"/api/v1/developer/credentials/nfc_cards/sessions/{session_id}"
        )

    async def async_fetch_access_policies(self) -> list[dict[str, Any]]:
        """Return the access policies that can be assigned to a user."""
        data = await self._developer_api("GET", "/api/v1/developer/access_policies")
        entries = data.get("data")
        if not isinstance(entries, list):
            return []
        return [
            {
                "id": str(entry["id"]),
                "name": str(entry.get("name") or entry["id"]),
                "resources": len(entry.get("resources") or []),
            }
            for entry in entries
            if isinstance(entry, dict) and entry.get("id")
        ]

    async def async_fetch_user_policies(self, user_id: str) -> list[str]:
        """Return the ids of the policies assigned directly to a user.

        The user list carries no policies at all, so they have to be read per
        user. Policies inherited from a user group are deliberately excluded:
        the per-user assignment cannot remove them, so showing them as the
        user's own would offer a change that silently does nothing.
        """
        data = await self._developer_api(
            "GET",
            f"/api/v1/developer/users/{user_id}/access_policies",
            params={"only_user_policies": "true"},
        )
        entries = data.get("data")
        if not isinstance(entries, list):
            return []
        return [
            str(entry["id"])
            for entry in entries
            if isinstance(entry, dict) and entry.get("id")
        ]

    async def async_assign_access_policies(
        self, user_id: str, policy_ids: list[str]
    ) -> None:
        """Replace a user's access policies. An empty list removes them all."""
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/users/{user_id}/access_policies",
            json_body={"access_policy_ids": policy_ids},
        )

    def enrollment_readers(self) -> list[dict[str, str]]:
        """Return the readers that can enroll an NFC card.

        Filtered on the reported capability rather than on model names, so
        hardware this integration does not know by name still works.
        """
        return [
            {"id": reader.device_id, "name": reader.name}
            for reader in self.readers.values()
            if any(
                CAPABILITY_REGISTER_CARD in capability
                for capability in reader.capabilities
            )
        ]

    async def async_generate_pin(self) -> str:
        """Generate a fresh PIN code.

        The plaintext PIN is only obtainable here — a later visitor fetch
        returns just a hashed token.
        """
        data = await self._developer_api(
            "POST", "/api/v1/developer/credentials/pin_codes"
        )
        pin = data.get("data")
        if not isinstance(pin, str) or not pin:
            raise RuntimeError("PIN generation returned no code")
        return pin

    async def async_create_visitor(
        self,
        *,
        first_name: str,
        last_name: str,
        start_time: int,
        end_time: int,
        door_ids: list[str],
        visit_reason: str = "Others",
    ) -> dict:
        """Create a one-time visitor for one or more doors.

        Returns the visitor object.
        """
        if not door_ids:
            raise RuntimeError("At least one door is required")
        payload = {
            "first_name": first_name,
            "last_name": last_name,
            "start_time": int(start_time),
            "end_time": int(end_time),
            "visit_reason": visit_reason,
            "resources": [{"id": door_id, "type": "door"} for door_id in door_ids],
        }
        data = await self._developer_api(
            "POST", "/api/v1/developer/visitors", json_body=payload
        )
        visitor = data.get("data")
        if not isinstance(visitor, dict) or not visitor.get("id"):
            raise RuntimeError("Visitor creation returned no visitor id")
        return visitor

    async def async_assign_visitor_pin(self, visitor_id: str, pin: str) -> None:
        """Assign a generated PIN code to a visitor."""
        await self._developer_api(
            "PUT",
            f"/api/v1/developer/visitors/{visitor_id}/pin_codes",
            json_body={"pin_code": pin},
        )

    async def async_remove_visitor_pin(self, visitor_id: str) -> None:
        """Remove a visitor's PIN code (API ref 4.10).

        The controller rejects assigning a PIN while one is already set, so a
        replacement has to remove the old one first.
        """
        await self._developer_api(
            "DELETE", f"/api/v1/developer/visitors/{visitor_id}/pin_codes"
        )

    async def async_assign_visitor_qr(self, visitor_id: str) -> None:
        """Assign a QR code to a visitor (UniFi Access 3.3.10+)."""
        await self._developer_api(
            "PUT", f"/api/v1/developer/visitors/{visitor_id}/qr_codes"
        )

    async def async_update_visitor(self, visitor_id: str, fields: dict) -> dict:
        """Update a visitor; only the given fields are sent (API ref 4.5).

        A field the request omits keeps its current value, which is what allows
        the doors of an existing visitor to be replaced without touching the
        rest of the record.
        """
        data = await self._developer_api(
            "PUT", f"/api/v1/developer/visitors/{visitor_id}", json_body=fields
        )
        return data.get("data") or {}

    async def async_update_visitor_window(
        self, visitor_id: str, start_time: int, end_time: int
    ) -> dict:
        """Update a visitor's validity window (reactivate / extend)."""
        return await self.async_update_visitor(
            visitor_id,
            {"start_time": int(start_time), "end_time": int(end_time)},
        )

    async def async_cancel_visitor(self, visitor_id: str) -> None:
        """Cancel a visitor (soft delete — UniFi sets the status to CANCELLED)."""
        await self._developer_api("DELETE", f"/api/v1/developer/visitors/{visitor_id}")

    async def async_delete_visitor(self, visitor_id: str) -> None:
        """Permanently remove a visitor from UniFi Access."""
        await self._developer_api(
            "DELETE",
            f"/api/v1/developer/visitors/{visitor_id}",
            params={"is_force": "true"},
        )

    async def async_get_visitor(self, visitor_id: str) -> dict | None:
        """Fetch a visitor. Returns None if it no longer exists in UniFi."""
        try:
            data = await self._developer_api(
                "GET", f"/api/v1/developer/visitors/{visitor_id}"
            )
        except RuntimeError as err:
            if "not found" in str(err).lower():
                return None
            raise
        visitor = data.get("data")
        return visitor if isinstance(visitor, dict) else None

    async def async_fetch_visitors(self, *, page_size: int = 100) -> list[dict]:
        """Return every visitor the controller knows, following pagination.

        Stops at ``_MAX_VISITOR_PAGES`` so a very large installation cannot
        stall the call.
        """
        visitors: list[dict] = []
        seen: set[str] = set()
        for page in range(1, _MAX_VISITOR_PAGES + 1):
            data = await self._developer_api(
                "GET",
                "/api/v1/developer/visitors",
                params={"page_num": str(page), "page_size": str(page_size)},
            )
            entries = data.get("data")
            if not isinstance(entries, list) or not entries:
                break
            added = 0
            for entry in entries:
                visitor_id = entry.get("id") if isinstance(entry, dict) else None
                if not visitor_id or str(visitor_id) in seen:
                    continue
                seen.add(str(visitor_id))
                visitors.append(entry)
                added += 1
            # A short page ends the walk; a page of nothing new means the
            # controller ignored the page number, so walking on is pointless.
            if len(entries) < page_size or not added:
                break
        return visitors

    async def async_download_visitor_qr(self, visitor_id: str) -> bytes:
        """Download a visitor's QR code as PNG image bytes."""
        if self._session is None:
            raise RuntimeError("No HTTP session available")
        path = f"/api/v1/developer/credentials/qr_codes/download/{visitor_id}"
        try:
            async with self._session.get(
                self._device_api_url(path),
                headers=self._api_headers(),
                ssl=self._ssl_context,
            ) as resp:
                content = await resp.read()
        except Exception as err:
            raise RuntimeError(
                f"QR download for visitor {visitor_id} failed: {err}"
            ) from err
        if content[:4] != b"\x89PNG":
            raise RuntimeError(
                f"QR download for visitor {visitor_id} did not return a PNG image"
            )
        return content

    async def async_trigger_doorbell(
        self,
        device_id: str,
        *,
        room_name: str | None = None,
        cancel: bool = False,
    ) -> None:
        """Ring the doorbell on an intercom or reader (UniFi Access 4.0.10+).

        ``room_name`` targets a specific entry of an intercom's directory;
        ``cancel`` stops a doorbell that is still ringing.
        """
        payload: dict[str, Any] = {"cancel": cancel}
        if room_name:
            payload["room_name"] = room_name
        await self._developer_api(
            "POST",
            f"/api/v1/developer/devices/{device_id}/doorbell",
            json_body=payload,
        )

    def doorbell_devices_for_door(self, door_id: str) -> list[ReaderState]:
        """Return the readers of a door, intercoms first."""
        readers = [r for r in self.readers.values() if r.door_id == door_id]
        readers.sort(key=lambda r: "intercom" not in str(r.model or "").lower())
        return readers

    # ------------------------------------------------------------------
    # Data fetching
    # ------------------------------------------------------------------

    async def async_update(self) -> dict[str, DoorState]:
        """Fetch all doors and return the door state dict (for coordinator)."""
        api_doors = await self.client.get_doors()
        for api_door in api_doors:
            if api_door.id in self.doors:
                self.doors[api_door.id].door = api_door
            else:
                self.doors[api_door.id] = DoorState(door=api_door)
        # Fetch lock rules for each door
        for door_id, state in self.doors.items():
            try:
                rule_status = await self.client.get_door_lock_rule(door_id)
                state.lock_rule = rule_status.type.value
                state.lock_rule_ended_time = rule_status.ended_time
            except ApiNotFoundError:
                _LOGGER.debug("Door lock rules not supported for door %s", door_id)
                self.supports_door_lock_rules = False
                break
        return self.doors

    async def async_get_emergency_status(self) -> EmergencyStatus:
        """Fetch the current emergency status."""
        status = await self.client.get_emergency_status()
        self.evacuation = status.evacuation
        self.lockdown = status.lockdown
        return status

    async def async_set_emergency_status(
        self, *, evacuation: bool | None = None, lockdown: bool | None = None
    ) -> None:
        """Set the emergency status."""
        current = await self.client.get_emergency_status()
        new_status = EmergencyStatus(
            evacuation=evacuation if evacuation is not None else current.evacuation,
            lockdown=lockdown if lockdown is not None else current.lockdown,
        )
        await self.client.set_emergency_status(new_status)
        self.evacuation = new_status.evacuation
        self.lockdown = new_status.lockdown
        self._notify_emergency_updated()

    async def async_set_lock_rule(self, door_id: str, rule_type: str) -> None:
        """Set a door lock rule."""
        if not rule_type:
            return

        state = self.doors.get(door_id)
        interval = state.lock_rule_interval if state else 0

        try:
            door_lock_rule_type = DoorLockRuleType(rule_type)
        except ValueError:
            _LOGGER.warning(
                "Unsupported door lock rule type '%s' for door %s",
                rule_type,
                door_id,
            )
            return

        rule = DoorLockRule(type=door_lock_rule_type, interval=interval)
        await self.client.set_door_lock_rule(door_id, rule)

        if state is not None:
            state.lock_rule = rule_type
            self._notify_doors_updated()

    # ------------------------------------------------------------------
    # WebSocket
    # ------------------------------------------------------------------

    def start_websocket(
        self,
        on_connect: Callable[[], Any] | None = None,
        on_disconnect: Callable[[], Any] | None = None,
    ) -> None:
        """Start the websocket connection with all event handlers."""
        handlers: dict[str, WsMessageHandler] = {
            "access.data.device.location_update_v2": self._handle_location_update,
            "access.data.v2.location.update": self._handle_v2_location_update,
            "access.data.location.update": self._handle_location_update_legacy,
            "access.data.v2.device.update": self._handle_v2_device_update,
            "access.logs.insights.add": self._handle_insights_add,
            "access.base.info": self._handle_base_info,
            "access.remote_view": self._handle_remote_view,
            "access.remote_view.change": self._handle_remote_view_change,
            "access.data.device.update": self._handle_device_update,
            "access.logs.add": self._handle_logs_add,
            "access.hw.door_bell": self._handle_hw_door_bell,
            "access.data.setting.update": self._handle_settings_update,
            "access.data.device.remote_unlock": self._handle_remote_unlock,
        }
        self.client.start_websocket(
            handlers,
            on_connect=on_connect,
            on_disconnect=on_disconnect,
        )

    async def async_close(self) -> None:
        """Close the API client (stops websocket)."""
        await self.client.close()

    # ------------------------------------------------------------------
    # WebSocket helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _apply_lock_dps(
        state: DoorState, *, dps: DoorPositionStatus, lock: str
    ) -> None:
        """Apply lock relay and door position updates to a door state."""
        updates: dict[str, DoorPositionStatus | DoorLockRelayStatus] = {
            "door_position_status": dps,
        }
        if lock == "locked":
            updates["door_lock_relay_status"] = DoorLockRelayStatus.LOCK
        elif lock == "unlocked":
            updates["door_lock_relay_status"] = DoorLockRelayStatus.UNLOCK
        state.door = state.door.with_updates(**updates)

    # ------------------------------------------------------------------
    # WebSocket handlers
    # ------------------------------------------------------------------

    async def _handle_location_update(self, msg: WebsocketMessage) -> None:
        """Handle location_update_v2 messages."""
        update: LocationUpdateV2 = msg  # type: ignore[assignment]
        door_id = update.data.id

        state = self.doors.get(door_id)
        if state is None:
            return

        # Update door with fields from the websocket
        ws_state = update.data.state
        if ws_state is not None:
            self._apply_lock_dps(state, dps=ws_state.dps, lock=ws_state.lock)

            state.lock_rule = ""
            state.lock_rule_ended_time = 0
            if ws_state.remain_lock is not None:
                state.lock_rule = ws_state.remain_lock.type.value
                state.lock_rule_ended_time = ws_state.remain_lock.until
            elif ws_state.remain_unlock is not None:
                state.lock_rule = ws_state.remain_unlock.type.value
                state.lock_rule_ended_time = ws_state.remain_unlock.until

        # Handle thumbnail
        if update.data.thumbnail is not None:
            await self._update_thumbnail(
                state,
                update.data.thumbnail.url,
                update.data.thumbnail.door_thumbnail_last_update,
            )

        _LOGGER.info(
            "Location update V2 door %s (%s): locked=%s dps=%s rule=%s",
            state.name,
            state.id,
            state.door_lock_relay_status,
            state.door_position_status,
            state.lock_rule,
        )
        self._notify_doors_updated()

    @staticmethod
    def _reported_guard_ids(data: Any) -> list[str]:
        """Return the guard ids a doorbell payload reports, if any.

        Only the remote-view payload declares the field, so it is read
        defensively; a value of an unexpected type is ignored rather than
        breaking the doorbell handler.
        """
        guard_ids = getattr(data, "door_guard_ids", None)
        if isinstance(guard_ids, (list, tuple)):
            return [str(guard_id) for guard_id in guard_ids if guard_id]
        return []

    def _doorbell_start_attributes(self, state: DoorState, data: Any) -> dict[str, Any]:
        """Build the attributes published for a doorbell press.

        ``guard_ids`` names the users the controller notifies for this ring;
        ``guard_names`` resolves them for humans. ``room_id`` identifies the
        intercom room the press came from. All three stay out of the attributes
        unless the controller reports something, so doors without an intercom
        are unaffected. Names come from the cache only — a lookup must
        never delay a ring — and unknown ids are resolved in the background.
        """
        attributes: dict[str, Any] = {
            "door_name": state.name,
            "door_id": state.id,
            "type": DOORBELL_START_EVENT,
        }
        room_id = getattr(data, "room_id", "")
        if isinstance(room_id, str) and room_id:
            attributes["room_id"] = room_id
        guard_ids = self._reported_guard_ids(data)
        if guard_ids:
            attributes["guard_ids"] = guard_ids
            names = [
                name for guard_id in guard_ids if (name := self.guard_name(guard_id))
            ]
            if names:
                attributes["guard_names"] = names
            self.refresh_guard_names(guard_ids)
        return attributes

    async def _handle_remote_view(self, msg: WebsocketMessage) -> None:
        """Handle remote_view (doorbell press start) messages."""
        update: RemoteView = msg  # type: ignore[assignment]
        door_name = update.data.door_name
        normalized = _normalize_name(door_name)

        state = next(
            (s for s in self.doors.values() if _normalize_name(s.name) == normalized),
            None,
        )
        if state is None:
            _LOGGER.warning("Could not find door with name '%s'", door_name)
            return

        state.doorbell_request_id = update.data.request_id
        event_attributes = self._doorbell_start_attributes(state, update.data)
        _LOGGER.info(
            "Doorbell press on %s request id %s",
            door_name,
            update.data.request_id,
        )
        self._notify_doors_updated()
        state.trigger_event("doorbell_press", event_attributes)
        # Emit a "last_access" event of kind "doorbell" for the ring.
        await self._emit_last_access(
            state,
            actor="",
            method="",
            direction="",
            result="",
            reader="",
            kind="doorbell",
            guard_ids=event_attributes.get("guard_ids"),
        )

    async def _handle_remote_view_change(self, msg: WebsocketMessage) -> None:
        """Handle remote_view.change (doorbell press stop) messages."""
        update: RemoteViewChange = msg  # type: ignore[assignment]
        request_id = update.data.remote_call_request_id

        state = next(
            (s for s in self.doors.values() if s.doorbell_request_id == request_id),
            None,
        )
        if state is None:
            return

        state.doorbell_request_id = None
        event_attributes = {
            "door_name": state.name,
            "door_id": state.id,
            "type": DOORBELL_STOP_EVENT,
        }
        _LOGGER.info("Doorbell press stopped on %s", state.name)
        self._notify_doors_updated()
        state.trigger_event("doorbell_press", event_attributes)

    async def _handle_device_update(self, msg: WebsocketMessage) -> None:
        """Handle device update messages."""
        update: DeviceUpdate = msg  # type: ignore[assignment]
        device_id = update.data.unique_id
        device_type = update.data.device_type
        door_id = update.data.door.unique_id if update.data.door else None

        if door_id and door_id in self.doors:
            state = self.doors[door_id]
            if state.hub_id is None:
                state.hub_type = device_type
                state.hub_id = device_id
                _LOGGER.debug(
                    "Door %s (%s) associated with hub %s (%s)",
                    state.name,
                    state.id,
                    device_type,
                    device_id,
                )
                self._notify_doors_updated()

        # If this is a known reader, refresh its access-method settings so
        # external UniFi UI changes are picked up.
        if device_id in self.readers and self.create_task:
            self.create_task(self.async_refresh_reader_settings(device_id))

    def _resolve_door_state(
        self, reported_id: str, msg: WebsocketMessage | None = None
    ) -> DoorState | None:
        """Resolve a :class:`DoorState` from any WS-reported door identifier.

        UniFi reports one of several legitimate identifier classes in the same
        field, depending on the door's hardware pairing and the API version:

        - **Door UUID** — standalone UA-G2-* doors hit ``self.doors`` directly.
        - **Server-resolved ``msg.door_id``** — newer API versions carry the
          canonical door UUID on the WebSocket message itself.
        - **Bound UAH hub id** — hub-attached doors; each ``DoorState`` records
          this in ``hub_id`` (populated at setup by ``_map_hub_types`` and by
          ``_handle_device_update`` / ``_handle_v2_device_update``).
        - **Reader device id** — UA-Intercom doors, where the reader *is* the
          access device. The reader→door mapping is populated from the
          ``/devices`` discovery (``self.readers[device_id].door_id``).
        - **Any device MAC on a known door** — ``_device_door_map`` (built from
          the raw ``/devices`` list) catches remaining device/hub MACs.

        Resolutions are cached in ``self._door_id_index`` so subsequent lookups
        for the same identifier are O(1). A cached entry pointing to a
        since-removed door is re-resolved on the next lookup.
        """
        canonical = self._door_id_index.get(reported_id)
        if canonical is not None:
            state = self.doors.get(canonical)
            if state is not None:
                return state
            # Cached door has been removed — drop the stale entry and re-resolve.
            del self._door_id_index[reported_id]

        state, via = self._resolve_door_state_uncached(reported_id, msg)
        if state is not None:
            self._door_id_index[reported_id] = state.id
            _LOGGER.debug(
                "Resolved door %s (%s) from WS-reported id %s via %s",
                state.name,
                state.id,
                reported_id,
                via,
            )
        return state

    def _resolve_door_state_uncached(
        self, reported_id: str, msg: WebsocketMessage | None = None
    ) -> tuple[DoorState | None, str]:
        """Try each identifier class once. Returns ``(state, via)`` or ``(None, "")``."""
        state = self.doors.get(reported_id)
        if state is not None:
            return state, "door-id"
        # Server-resolved door id carried on the message (newer API).
        msg_door_id = getattr(msg, "door_id", "") if msg is not None else ""
        if isinstance(msg_door_id, str) and msg_door_id:
            state = self.doors.get(msg_door_id)
            if state is not None:
                return state, "msg-door-id"
        state = next(
            (
                door
                for door in self.doors.values()
                if getattr(door, "hub_id", None) == reported_id
            ),
            None,
        )
        if state is not None:
            return state, "hub-id"
        reader = self.readers.get(reported_id)
        if reader is not None:
            state = self.doors.get(reader.door_id)
            if state is not None:
                return state, "reader-device-id"
        mapped_door_id = self._device_door_map.get(reported_id)
        if mapped_door_id:
            state = self.doors.get(mapped_door_id)
            if state is not None:
                return state, "device-door-map"
        return None, ""

    def _resolve_reader_name(self, reader_id: str | None, fallback: str | None) -> str:
        """Return a friendly reader name.

        Prefers the discovered :class:`ReaderState` (so the name matches the
        reader device shown in HA), falling back to the name reported in the
        WebSocket payload.
        """
        if reader_id and reader_id in self.readers:
            return self.readers[reader_id].name
        return fallback or ""

    def _is_duplicate_access(
        self,
        dedup: dict[str, tuple[float, str]],
        door_id: str,
        signature_values: tuple,
    ) -> bool:
        """Return whether this access duplicates a recent one for the door.

        The same physical access can arrive via both ``insights.add`` and
        ``logs.add``. A non-duplicate records its signature; a matching
        signature within ``_ACCESS_DEDUP_WINDOW`` is a duplicate.

        The signature omits the access method / authentication field, which the
        two sources report differently for the same access (insights: the
        opened-method display name; logs: the credential provider).
        """
        signature = "|".join(str(value) for value in signature_values)
        now = time.monotonic()
        previous = dedup.get(door_id)
        if (
            previous is not None
            and previous[1] == signature
            and now - previous[0] < _ACCESS_DEDUP_WINDOW
        ):
            return True
        dedup[door_id] = (now, signature)
        return False

    async def _emit_last_access(
        self,
        state: DoorState,
        *,
        actor: str,
        method: str,
        direction: str,
        result: str,
        reader: str,
        kind: str = "",
        guard_ids: list[str] | None = None,
        resource_id: str = "",
    ) -> None:
        """Fire the additive "last_access" event for a door, deduplicated.

        ``kind`` is an optional discriminator (empty for a normal access,
        ``"doorbell"`` for a doorbell ring). It is part of the dedup signature
        so a doorbell at a given door doesn't collide with an unknown-actor
        access at the same door within the dedup window.

        ``resource_id`` references the recording the camera made for this
        event, where the controller reports one.
        """
        if self._is_duplicate_access(
            self._last_access_dedup, state.id, (actor, direction, result, kind)
        ):
            return
        state.trigger_event(
            "last_access",
            {
                "door_name": state.name,
                "door_id": state.id,
                "actor": actor,
                "method": method,
                "direction": direction,
                "result": result,
                "reader": reader,
                "kind": kind,
                "capture_id": await self._capture_for_event(state.id, resource_id),
                # Joined for the sensor history, which stores plain strings:
                # the names are shown, the ids let a card filter by recipient.
                "guard": self.guard_display_name(guard_ids or []),
                "guard_id": ",".join(guard_ids or []),
            },
        )

    async def _capture_for_event(self, door_id: str, resource_id: str = "") -> str:
        """Return the capture id identifying an event's snapshot image.

        The door preview is the better picture where one is to be had: it shows
        the whole frame, while the still an access carries is a small square.
        The preview only refreshes about once a minute though, so it is used
        only while it differs from the one an event was last given — and an
        access falls back to its own still, which is always available.

        Returns an empty string when no capture store is configured, in which
        case no image is recorded.
        """
        if self.captures is None:
            return ""

        capture_id = self.captures.new_id(door_id)
        if not resource_id or self.create_task is None:
            await self._associate_preview(door_id, capture_id)
            return capture_id

        # The door preview is the picture this integration has always used: it
        # shows the whole frame, at the camera's own resolution. A preview that
        # arrived moments before the event counts as much as one arriving after
        # it — the controller publishes the preview and the access record on
        # independent paths, and either may come first.
        if await self._claim_preview(door_id, capture_id, only_if_new=True):
            return capture_id

        # Only where no preview is to be had does the event's own still fill
        # in. It is a small square crop and stays the fallback.
        self._pending_capture[door_id] = (capture_id, time.monotonic(), True)
        self.create_task(
            self._async_store_event_capture(door_id, capture_id, resource_id)
        )
        return capture_id

    async def _async_store_event_capture(
        self, door_id: str, capture_id: str, resource_id: str
    ) -> None:
        """Store the picture the controller recorded for one event.

        A reference that yields nothing hands the event back to the preview
        association, so this can only add images, never remove any.
        """
        if self.captures is None:
            return
        image = await self._async_event_snapshot_when_ready(resource_id)
        if image:
            # A preview claimed this id while the still was being fetched. It
            # shows the whole frame and was published for this event, so it
            # stays.
            if self._preview_capture.get(door_id) == capture_id:
                _LOGGER.debug(
                    "Capture %s already holds a preview; its still is discarded",
                    capture_id,
                )
                return
            await self.captures.async_save(capture_id, image)
            _LOGGER.debug(
                "Event still stored for capture %s on door %s (%d bytes)",
                capture_id,
                door_id,
                len(image),
            )
            return
        # Only this event's own reservation may be withdrawn: by now a later
        # event at the same door may hold it, and withdrawing that one would
        # hand its preview to the wrong picture.
        pending = self._pending_capture.get(door_id)
        if pending is not None and pending[0] == capture_id:
            del self._pending_capture[door_id]
            # An access whose still never arrives may only take a preview that
            # has not been handed out yet. An already used one is the previous
            # event's picture, and a wrong picture is worse than none.
            await self._associate_preview(door_id, capture_id, only_if_new=True)

    async def _async_event_snapshot_when_ready(self, resource_id: str) -> bytes:
        """Fetch an event's still once the controller has its recording.

        The resource does not exist in the first moments after the event, so
        the first attempt waits and further attempts follow while it is still
        missing. Returns empty bytes once the attempts are used up; the caller
        falls back to the door preview.
        """
        await asyncio.sleep(_SNAPSHOT_DELAY)
        for attempt in range(_SNAPSHOT_RETRIES):
            image = await self._async_event_snapshot(resource_id)
            if image:
                return image
            if attempt + 1 < _SNAPSHOT_RETRIES:
                await asyncio.sleep(_SNAPSHOT_RETRY_INTERVAL)
        return b""

    async def _store_preview(
        self, door_id: str, capture_id: str, image: bytes, last_update: int | None
    ) -> None:
        """Store a preview as an event's picture and remember which one it was."""
        if self.captures is None:
            return
        if last_update is not None:
            self._preview_stamp[door_id] = last_update
        self._preview_used[door_id] = hashlib.sha256(image).digest()
        self._preview_capture[door_id] = capture_id
        await self.captures.async_save(capture_id, image)
        _LOGGER.debug(
            "Preview stored for capture %s on door %s (%d bytes)",
            capture_id,
            door_id,
            len(image),
        )

    def _preview_is_new(
        self, door_id: str, image: bytes, last_update: int | None
    ) -> bool:
        """Return whether this preview differs from the one last handed out.

        The controller stamps each preview with the moment it was taken, and
        serves that one picture in more than one resolution. Two messages can
        therefore carry different bytes and mean the same picture, which is why
        the stamp decides wherever there is one.
        """
        if last_update is not None:
            return self._preview_stamp.get(door_id) != last_update
        return self._preview_used.get(door_id) != hashlib.sha256(image).digest()

    async def _claim_preview(
        self, door_id: str, capture_id: str, *, only_if_new: bool
    ) -> bool:
        """Give an event the preview that is already waiting, if there is one."""
        recent = self._recent_thumbnail.get(door_id)
        if recent is None or time.monotonic() - recent[1] > _CAPTURE_BACKFILL_WINDOW:
            return False
        image, _, last_update = recent
        if only_if_new and not self._preview_is_new(door_id, image, last_update):
            return False
        self._recent_thumbnail.pop(door_id, None)
        _LOGGER.debug("Claiming preceding snapshot for door %s", door_id)
        await self._store_preview(door_id, capture_id, image, last_update)
        return True

    async def _async_event_snapshot(self, resource_id: str) -> bytes:
        """Fetch the still of an event's recording, or no bytes when none exists.

        Two steps, as the API splits them: the recording resource resolves to
        the path of its still (API ref 9.4), and that path is served among the
        static resources (9.5). Every failure answers with empty bytes — the
        caller falls back to the door preview, and a snapshot is never worth
        raising for.

        The path arrives with a size in its query, which the console ignores:
        it answers 270 by 270 whatever is asked for. The path is therefore used
        exactly as reported — rewriting the size only costs a request.
        """
        try:
            answer = await self._developer_api(
                "GET", f"{_LOG_RESOURCE_PATH}{resource_id}"
            )
        except RuntimeError as err:
            _LOGGER.debug("Event recording %s unresolved: %s", resource_id, err)
            return b""

        path = str((answer.get("data") or {}).get("video_record_thumbnail") or "")
        if not path:
            _LOGGER.debug("Event recording %s holds no still", resource_id)
            return b""

        image = await self._async_fetch_still(path)
        if image:
            _LOGGER.debug("Fetched the event's own snapshot from %s", path)
        return image

    async def _async_fetch_still(self, path: str) -> bytes:
        """Fetch one still, or no bytes when it cannot be had."""
        try:
            image = await self.client.get_thumbnail(path)
        except (ApiError, TimeoutError, ValueError) as err:
            _LOGGER.debug("Event snapshot %s failed: %s", path, err)
            return b""
        if not _is_image(image):
            _LOGGER.debug("Event snapshot %s is not an image", path)
            return b""
        return image

    async def _associate_preview(
        self, door_id: str, capture_id: str, *, only_if_new: bool = False
    ) -> None:
        """Tie an event to the door preview, whichever of the two arrives first.

        The controller publishes the preview and the access record on
        independent paths. A preview that landed moments ago is stored right
        away; otherwise the id is held open for the one still to come.

        ``only_if_new`` refuses a preview that has already been handed out. A
        doorbell ring leaves it off, because it has no still of its own and the
        preview is its only source.
        """
        if self.captures is None:
            return
        if not await self._claim_preview(door_id, capture_id, only_if_new=only_if_new):
            self._pending_capture[door_id] = (
                capture_id,
                time.monotonic(),
                only_if_new,
            )

    async def _update_thumbnail(
        self, state: DoorState, url: str, last_update: int | None
    ) -> bool:
        """Fetch a door thumbnail and keep it as an event's capture image.

        A thumbnail claimed by a preceding event is stored under that event's
        id; an unclaimed one is held briefly so an event arriving right after
        it can still claim it. Returns whether the thumbnail was fetched.
        """
        try:
            image = await self.client.get_thumbnail(url)
        except (ApiError, TimeoutError, ValueError):
            _LOGGER.debug("Failed to fetch thumbnail for door %s", state.id)
            return False

        state.thumbnail = image
        if last_update is not None:
            try:
                state.thumbnail_last_updated = datetime.fromtimestamp(
                    last_update, tz=UTC
                )
            except (OSError, OverflowError, ValueError):
                _LOGGER.debug(
                    "Unusable thumbnail timestamp %s for door %s",
                    last_update,
                    state.id,
                )

        if self.captures is None:
            return True

        now = time.monotonic()
        self._forget_stale_thumbnails(now)
        pending = self._pending_capture.get(state.id)
        if pending is not None and now - pending[1] <= _CAPTURE_WINDOW:
            capture_id, _, only_if_new = pending
            # An access already has its own still under that id. Replacing it
            # with the very preview a previous event was given would trade a
            # correct small picture for a wrong large one.
            if not only_if_new or self._preview_is_new(state.id, image, last_update):
                self._pending_capture.pop(state.id, None)
                await self._store_preview(state.id, capture_id, image, last_update)
                return True
            _LOGGER.debug(
                "Preview unchanged; capture %s keeps its own still on door %s",
                capture_id,
                state.id,
            )
        self._recent_thumbnail[state.id] = (image, now, last_update)
        return True

    def _forget_stale_thumbnails(self, now: float) -> None:
        """Release held thumbnails that no event can claim any more.

        Each entry holds the image bytes, so an unclaimed thumbnail is dropped
        once it falls outside the backfill window instead of being kept for the
        lifetime of the integration.
        """
        for door_id in [
            door_id
            for door_id, (_, seen, _stamp) in self._recent_thumbnail.items()
            if now - seen > _CAPTURE_BACKFILL_WINDOW
        ]:
            del self._recent_thumbnail[door_id]

    async def _handle_logs_add(self, msg: WebsocketMessage) -> None:
        """Handle access log messages.

        Fires access events as a fallback for hubs that send ``logs.add``
        but not ``insights.add``.
        """
        update: LogAdd = msg  # type: ignore[assignment]
        source = update.data.source

        door_target = next((t for t in source.target if t.type == "door"), None)
        if door_target is None:
            return

        _LOGGER.debug(
            "Log add for door %s: %s by %s (%s)",
            door_target.id,
            source.event.result,
            source.actor.display_name,
            source.authentication.credential_provider,
        )

        # Resolve to the canonical door id so the insights/logs dedup keys on
        # the same id; the reported id may be a hub/reader/device MAC.
        state = self._resolve_door_state(door_target.id, msg)
        if state is None:
            _LOGGER.warning(
                "Could not find door for log event with reported id %s "
                "(tried door UUID, msg door id, hub id, reader device id, "
                "device map)",
                door_target.id,
            )
            return

        # Fire access events from logs.add as fallback — but skip if
        # insights.add already fired for this door recently.
        last_insight = self._last_insight_time.get(state.id, 0.0)
        if time.monotonic() - last_insight < 5.0:
            return

        device_config = source.device_config
        if device_config is None:
            return

        access_type = device_config.display_name.lower()
        if access_type == "entry":
            event_type = ACCESS_ENTRY_EVENT
        elif access_type == "exit":
            event_type = ACCESS_EXIT_EVENT
        else:
            event_type = ACCESS_GENERIC_EVENT

        event_attributes = {
            "door_name": state.name,
            "door_id": state.id,
            "actor": source.actor.display_name,
            "authentication": source.authentication.credential_provider,
            "type": event_type,
            "result": source.event.result,
        }
        if not self._is_duplicate_access(
            self._access_event_dedup,
            state.id,
            (source.actor.display_name, event_type, source.event.result),
        ):
            state.trigger_event("access", event_attributes)

        # Fire a separate "last_access" event carrying the reader.
        reader_target = next(
            (
                t
                for t in source.target
                if str(getattr(t, "type", "")).startswith("UA-")
                and not str(getattr(t, "type", "")).startswith("UA-Hub")
            ),
            None,
        )
        reader_name = ""
        if reader_target is not None:
            reader_name = self._resolve_reader_name(
                getattr(reader_target, "id", None),
                getattr(reader_target, "name", None)
                or getattr(reader_target, "display_name", None)
                or getattr(reader_target, "type", None),
            )
        await self._emit_last_access(
            state,
            actor=source.actor.display_name,
            method=source.authentication.credential_provider,
            direction=access_type if access_type in ("entry", "exit") else "",
            result=source.event.result,
            reader=reader_name,
        )

    async def _handle_hw_door_bell(self, msg: WebsocketMessage) -> None:
        """Handle hardware doorbell press messages."""
        update: HwDoorbell = msg  # type: ignore[assignment]
        door_id = update.data.door_id
        door_name = update.data.door_name

        state = self.doors.get(door_id)
        if state is None:
            return

        state.doorbell_request_id = update.data.request_id
        event_attributes = self._doorbell_start_attributes(state, update.data)
        _LOGGER.info("Hardware doorbell press on %s (%s)", door_name, door_id)
        self._notify_doors_updated()
        state.trigger_event("doorbell_press", event_attributes)
        # Emit a "last_access" event of kind "doorbell" for the ring.
        await self._emit_last_access(
            state,
            actor="",
            method="",
            direction="",
            result="",
            reader="",
            kind="doorbell",
            guard_ids=event_attributes.get("guard_ids"),
        )

        # Schedule automatic stop after 2 seconds
        captured_request_id = update.data.request_id

        async def _auto_stop() -> None:
            await asyncio.sleep(2)
            if state.doorbell_request_id != captured_request_id:
                return
            state.doorbell_request_id = None
            stop_attrs = {
                "door_name": state.name,
                "door_id": state.id,
                "type": DOORBELL_STOP_EVENT,
            }
            self._notify_doors_updated()
            state.trigger_event("doorbell_press", stop_attrs)

        if self.create_task:
            self.create_task(_auto_stop())
        else:
            _LOGGER.warning("Cannot schedule doorbell auto-stop: create_task not set")

    async def _handle_insights_add(self, msg: WebsocketMessage) -> None:
        """Handle insights add (access entry/exit) events."""
        update: InsightsAdd = msg  # type: ignore[assignment]
        door_entries = update.data.metadata.door
        if not door_entries:
            _LOGGER.debug("Ignoring insights event without door metadata: %s", update)
            return
        reported_door_id = door_entries[0].id
        state = self._resolve_door_state(reported_door_id, msg)
        if state is None:
            _LOGGER.warning(
                "Could not find door for insights event with reported id %s "
                "(tried door UUID, msg door id, hub id, reader device id, "
                "device map)",
                reported_door_id,
            )
            return

        canonical_door_id = state.id

        direction_entries = update.data.metadata.opened_direction
        direction = (
            direction_entries[0].display_name.lower() if direction_entries else ""
        )
        if direction == "entry":
            event_type = ACCESS_ENTRY_EVENT
        elif direction == "exit":
            event_type = ACCESS_EXIT_EVENT
        else:
            event_type = ACCESS_GENERIC_EVENT

        method_entries = update.data.metadata.opened_method
        method = method_entries[0].display_name if method_entries else ""

        event_attributes = {
            "door_name": state.name,
            "door_id": state.id,
            "actor": update.data.metadata.actor.display_name,
            "authentication": update.data.metadata.authentication.display_name,
            "type": event_type,
            "method": method,
            "result": update.data.result,
        }
        _LOGGER.info(
            "Insight: %s on %s (%s) by %s via %s: %s",
            update.data.event_type,
            state.name,
            state.id,
            update.data.metadata.actor.display_name,
            update.data.metadata.authentication.display_name,
            update.data.result,
        )
        self._last_insight_time[canonical_door_id] = time.monotonic()
        if not self._is_duplicate_access(
            self._access_event_dedup,
            state.id,
            (update.data.metadata.actor.display_name, event_type, update.data.result),
        ):
            state.trigger_event("access", event_attributes)

        # Fire a separate "last_access" event carrying the reader. The reader
        # identity is in the ``device_ua_reader`` metadata key
        # (``{id, type, display_name}``).
        reader = getattr(update.data.metadata, "device_ua_reader", None)
        reader_name = ""
        if reader is not None:
            if isinstance(reader, dict):
                reader_id = reader.get("id")
                reader_fallback = reader.get("display_name") or reader.get("type")
            else:
                reader_id = getattr(reader, "id", None)
                reader_fallback = getattr(reader, "display_name", None) or getattr(
                    reader, "type", None
                )
            reader_name = self._resolve_reader_name(reader_id, reader_fallback)
        await self._emit_last_access(
            state,
            actor=update.data.metadata.actor.display_name,
            method=method,
            direction=direction if direction in ("entry", "exit") else "",
            result=update.data.result,
            reader=reader_name,
            resource_id=_event_resource_id(update.data.metadata),
        )

    async def _handle_v2_location_update(self, msg: WebsocketMessage) -> None:
        """Handle V2 location update messages."""
        update: V2LocationUpdate = msg  # type: ignore[assignment]
        door_id = update.data.id

        state = self.doors.get(door_id)
        if state is None:
            return

        await self._learn_guards(door_id, getattr(update.data, "guard", None))

        ws_state = update.data.state
        if ws_state is not None:
            self._apply_lock_dps(state, dps=ws_state.dps, lock=ws_state.lock)

            # Lock rules
            state.lock_rule = ""
            state.lock_rule_ended_time = 0
            if ws_state.remain_lock is not None:
                state.lock_rule = ws_state.remain_lock.type.value
                state.lock_rule_ended_time = ws_state.remain_lock.until
            elif ws_state.remain_unlock is not None:
                state.lock_rule = ws_state.remain_unlock.type.value
                state.lock_rule_ended_time = ws_state.remain_unlock.until

        # Handle thumbnail
        if update.data.thumbnail is not None:
            await self._update_thumbnail(
                state,
                update.data.thumbnail.url,
                update.data.thumbnail.door_thumbnail_last_update,
            )

        _LOGGER.info(
            "V2 location update door %s (%s): locked=%s dps=%s rule=%s",
            state.name,
            state.id,
            state.door_lock_relay_status,
            state.door_position_status,
            state.lock_rule,
        )
        self._notify_doors_updated()

    async def _handle_v2_device_update(self, msg: WebsocketMessage) -> None:
        """Handle V2 device update messages."""
        update: V2DeviceUpdate = msg  # type: ignore[assignment]
        device_id = update.data.id
        device_type = update.data.device_type

        updated = False
        for loc_state in update.data.location_states:
            door_id = loc_state.location_id
            state = self.doors.get(door_id)
            if state is None:
                continue

            if state.hub_id is None:
                state.hub_type = device_type
                state.hub_id = device_id

            self._apply_lock_dps(state, dps=loc_state.dps, lock=loc_state.lock)

            # Lock rules
            state.lock_rule = ""
            state.lock_rule_ended_time = 0
            if loc_state.remain_lock is not None:
                state.lock_rule = loc_state.remain_lock.type.value
                state.lock_rule_ended_time = loc_state.remain_lock.until
            elif loc_state.remain_unlock is not None:
                state.lock_rule = loc_state.remain_unlock.type.value
                state.lock_rule_ended_time = loc_state.remain_unlock.until

            updated = True

        _LOGGER.debug(
            "V2 device update %s (%s): online=%s firmware=%s",
            update.data.alias or update.data.name,
            device_id,
            update.data.online,
            update.data.firmware,
        )

        # If this is a known reader, refresh its access-method settings.
        if device_id in self.readers and self.create_task:
            self.create_task(self.async_refresh_reader_settings(device_id))

        if updated:
            self._notify_doors_updated()

    async def _handle_location_update_legacy(self, msg: WebsocketMessage) -> None:
        """Handle legacy (V1) location update messages."""
        update: LocationUpdateLegacy = msg  # type: ignore[assignment]
        door_id = update.data.unique_id

        state = self.doors.get(door_id)
        if state is None:
            return

        updated = False
        extras = update.data.extras
        if extras is not None:
            thumb_url = extras.get("door_thumbnail")
            thumb_ts = extras.get("door_thumbnail_last_update")
            if thumb_url and isinstance(thumb_url, str):
                try:
                    stamp = None if thumb_ts is None else int(thumb_ts)
                except (TypeError, ValueError):
                    stamp = None
                updated = await self._update_thumbnail(state, thumb_url, stamp)

        _LOGGER.debug(
            "Legacy location update door %s (%s)",
            state.name,
            state.id,
        )
        if updated:
            self._notify_doors_updated()

    async def _handle_base_info(self, msg: WebsocketMessage) -> None:
        """Handle base info (log counter) messages."""
        update: BaseInfo = msg  # type: ignore[assignment]
        _LOGGER.debug("Base info: top_log_count=%s", update.data.top_log_count)

    async def _handle_settings_update(self, msg: WebsocketMessage) -> None:
        """Handle settings update (evacuation/lockdown + device access-methods) messages."""
        update: SettingUpdate = msg  # type: ignore[assignment]
        self.evacuation = update.data.evacuation
        self.lockdown = update.data.lockdown
        _LOGGER.info(
            "Settings updated: evacuation=%s lockdown=%s",
            self.evacuation,
            self.lockdown,
        )
        self._notify_emergency_updated()

        # Also refresh every reader's access-method settings — this event may
        # be fired when access methods are changed in the UniFi UI.
        if self.create_task:
            for device_id in self.readers:
                self.create_task(self.async_refresh_reader_settings(device_id))

    async def _handle_remote_unlock(self, msg: WebsocketMessage) -> None:
        """Handle remote door unlock messages."""
        update: RemoteUnlock = msg  # type: ignore[assignment]
        door_id = update.data.unique_id

        state = self.doors.get(door_id)
        if state is None:
            return

        state.door = state.door.with_updates(
            door_lock_relay_status=DoorLockRelayStatus.UNLOCK
        )
        _LOGGER.info("Remote unlock on %s (%s)", state.name, state.id)
        self._notify_doors_updated()
