"""The Unifi Access integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import ssl

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import ssl as ssl_util
from unifi_access_api import ApiConnectionError, EmergencyStatus, UnifiAccessApiClient

from .capture import async_remove_captures, async_setup_captures
from .config_flow import OPTIONS_FLOW_RELOADS
from .const import (
    CONF_USER_MANAGEMENT,
    DOMAIN,
    DOOR_TYPES,
    ENROLL_STORAGE_KEY,
    ENROLL_STORAGE_VERSION,
    GATE_MODES,
    GATE_STORAGE_KEY,
    GATE_STORAGE_VERSION,
    GUARD_STORAGE_KEY,
    GUARD_STORAGE_VERSION,
    GUEST_STORAGE_KEY,
    GUEST_STORAGE_VERSION,
    READER_STORAGE_KEY,
    READER_STORAGE_VERSION,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .coordinator import UnifiAccessCoordinator
from .doorbell_popup import PopupNotifier, popups_from_options
from .frontend import async_register_card
from .guest_pass import GuestPassManager
from .hub import DoorState, UnifiAccessHub
from .services import (
    async_setup_services,
    async_sync_user_services,
    async_unload_services,
)
from .user_manager import UserManager

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.COVER,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.LOCK,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


@dataclass
class UnifiAccessData:
    """Runtime data for the Unifi Access integration."""

    hub: UnifiAccessHub
    coordinator: UnifiAccessCoordinator[dict[str, DoorState]]
    emergency_coordinator: UnifiAccessCoordinator[EmergencyStatus]
    guest_passes: GuestPassManager
    users: UserManager
    popups: PopupNotifier
    store: Store
    gate_store: Store


type UnifiAccessConfigEntry = ConfigEntry[UnifiAccessData]


async def _async_setup_reader_store(
    hass: HomeAssistant, entry_id: str, hub: UnifiAccessHub
) -> None:
    """Restore per-reader settings and let the hub persist later changes.

    The anti-spoofing combination only takes effect while Face Unlock is
    enabled; with it disabled the controller reports a placeholder instead of
    the configured value, so it is kept here across restarts.

    Keyed per config entry: a shared store cannot be written safely by two
    controllers, because each one only knows its own readers. Readers are not
    discovered yet at this point, so the pre-3.2.6 shared file is adopted whole;
    entries belonging to another controller are simply never matched.
    """
    store: Store = Store(
        hass, READER_STORAGE_VERSION, f"{READER_STORAGE_KEY}_{entry_id}"
    )
    stored = await store.async_load()
    if stored is None:
        legacy = await Store(
            hass, READER_STORAGE_VERSION, READER_STORAGE_KEY
        ).async_load()
        stored = legacy if isinstance(legacy, dict) else {}
        if stored:
            await store.async_save(stored)
    hub.restored_reader_settings = stored if isinstance(stored, dict) else {}

    async def _save() -> None:
        await store.async_save(hub.reader_settings_snapshot())

    hub.save_reader_settings = _save


def _string_map(value: object) -> dict[str, str]:
    """Return the string-to-string pairs of a stored mapping."""
    if not isinstance(value, dict):
        return {}
    return {
        str(key): entry
        for key, entry in value.items()
        if key and entry and isinstance(entry, str)
    }


async def _async_setup_guard_store(
    hass: HomeAssistant, entry_id: str, hub: UnifiAccessHub
) -> None:
    """Restore the cached door guards and let the hub persist new ones.

    A ring must not wait for a name lookup, so a ring shows what is cached and
    the hub keeps the cache current from the guard lists the controller sends.
    Caching them also means the first ring after a restart already has a name.
    """
    store: Store = Store(hass, GUARD_STORAGE_VERSION, f"{GUARD_STORAGE_KEY}_{entry_id}")
    stored = await store.async_load()
    if isinstance(stored, dict):
        doors = stored.get("doors")
        if isinstance(doors, dict):
            hub.guard_names = _string_map(stored.get("names"))
            hub.door_guards = {
                str(door_id): [str(guard_id) for guard_id in guard_ids if guard_id]
                for door_id, guard_ids in doors.items()
                if door_id and isinstance(guard_ids, list)
            }
        else:
            # Before the guard lists were cached, the file held a plain
            # id-to-name mapping read from the user API. Those names have no
            # list to be checked against, so they are kept as the looked-up
            # ones and never cleaned up here.
            hub.adopt_user_names(_string_map(stored))

    # Doors that no longer exist must not keep their guards alive. Only prune
    # once the doors are actually known, or a failed refresh would wipe them.
    if hub.doors:
        for door_id in [d for d in hub.door_guards if d not in hub.doors]:
            del hub.door_guards[door_id]
        listed = {guard_id for ids in hub.door_guards.values() for guard_id in ids}
        for guard_id in [g for g in hub.guard_names if g not in listed]:
            del hub.guard_names[guard_id]

    async def _save() -> None:
        await store.async_save({"names": hub.guard_names, "doors": hub.door_guards})

    hub.save_guard_names = _save


def _apply_door_setting(
    doors: dict[str, DoorState], stored: object, attribute: str, allowed: list[str]
) -> None:
    """Apply a stored per-door setting, skipping unknown doors and values."""
    if not isinstance(stored, dict):
        return
    for door_id, value in stored.items():
        door = doors.get(door_id)
        if door is not None and value in allowed:
            setattr(door, attribute, value)


async def _async_migrate_entity_types(
    hass: HomeAssistant, doors: dict[str, DoorState]
) -> dict[str, str]:
    """Return this controller's entries from the shared pre-3.2.6 store.

    Entity types used to live in one store shared by every config entry, where
    each entry overwrote the other entries' doors on save. The store is now per
    entry; this reads the old file once so an existing installation keeps its
    garage/gate doors. The old file is left in place because another config
    entry may still have to migrate from it.
    """
    legacy = await Store(hass, STORAGE_VERSION, STORAGE_KEY).async_load()
    if isinstance(legacy, dict) and isinstance(legacy.get("entity_types"), dict):
        legacy = legacy["entity_types"]  # even older nested format
    if not isinstance(legacy, dict):
        return {}
    return {
        door_id: value
        for door_id, value in legacy.items()
        if door_id in doors and value in DOOR_TYPES
    }


async def _async_restore_entity_types(
    hass: HomeAssistant, entry_id: str, doors: dict[str, DoorState]
) -> Store:
    """Restore the per-door entity type and return its store."""
    store: Store = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}_{entry_id}")
    stored = await store.async_load()
    if stored is None:
        stored = await _async_migrate_entity_types(hass, doors)
        if stored:
            await store.async_save(stored)
    _apply_door_setting(doors, stored, "entity_type", DOOR_TYPES)
    return store


async def _async_restore_gate_modes(
    hass: HomeAssistant, entry_id: str, doors: dict[str, DoorState]
) -> Store:
    """Restore the per-door gate control mode and return its store.

    Must run before the platforms are set up: the cover entity publishes its
    supported features when it is added, and stop is only offered in
    three-button mode. Doors without an entry keep the momentary default.
    """
    store: Store = Store(hass, GATE_STORAGE_VERSION, f"{GATE_STORAGE_KEY}_{entry_id}")
    _apply_door_setting(doors, await store.async_load(), "gate_mode", GATE_MODES)
    return store


def _setup_popups(
    hass: HomeAssistant, entry: UnifiAccessConfigEntry, hub: UnifiAccessHub
) -> PopupNotifier:
    """Raise popup events for the doors that ask for one.

    Hooked into the same per-door ``last_access`` events the guest manager
    listens to, so a ring, a granted and a denied access all arrive on one path.
    """
    popups = PopupNotifier(
        hass, entry.entry_id, popups_from_options(dict(entry.options))
    )
    popups.async_start(hub.doors.values())
    return popups


def _watch_options(entry: UnifiAccessConfigEntry) -> None:
    """Make changed options take effect on cores that need help with it.

    Switching user management on or off changes which actions exist, and a
    popup needs its carrier entity, so the entry has to be reloaded. Newer
    cores do that from the options flow itself; adding a listener on top would
    reload twice and race, which Home Assistant rejects from 2026.12.
    """
    if not OPTIONS_FLOW_RELOADS:
        entry.async_on_unload(entry.add_update_listener(_async_options_updated))


async def async_setup_entry(hass: HomeAssistant, entry: UnifiAccessConfigEntry) -> bool:
    """Set up Unifi Access from a config entry."""
    session = async_get_clientsession(hass, verify_ssl=entry.data["verify_ssl"])

    ssl_context: ssl.SSLContext | bool = False
    if entry.data["verify_ssl"]:
        # SSL context creation may call into blocking cert-loading functions.
        ssl_context = await hass.async_add_executor_job(ssl_util.client_context)

    client_kwargs = {
        "host": entry.data["host"],
        "api_token": entry.data["api_token"],
        "session": session,
        "verify_ssl": entry.data["verify_ssl"],
        "ssl_context": ssl_context,
    }

    client = UnifiAccessApiClient(**client_kwargs)

    hub = UnifiAccessHub(
        client,
        use_polling=entry.data["use_polling"],
        session=session,
        host=entry.data["host"],
        api_token=entry.data["api_token"],
        verify_ssl=entry.data["verify_ssl"],
        ssl_context=ssl_context,
    )

    try:
        await hub.client.authenticate()
    except ApiConnectionError as err:
        raise ConfigEntryNotReady("Unable to connect to UniFi Access") from err

    coordinator: UnifiAccessCoordinator[dict[str, DoorState]] = UnifiAccessCoordinator(
        hass,
        entry,
        hub,
        name="Unifi Access Coordinator",
        update_method=hub.async_update,
        always_update=True,
    )
    await coordinator.async_config_entry_first_refresh()

    emergency_coordinator: UnifiAccessCoordinator[EmergencyStatus] = (
        UnifiAccessCoordinator(
            hass,
            entry,
            hub,
            name="Unifi Access Emergency Coordinator",
            update_method=hub.async_get_emergency_status,
        )
    )
    await emergency_coordinator.async_config_entry_first_refresh()

    # Must run before discovery so each reader is created with its stored
    # anti-spoofing combination already in place.
    await _async_setup_reader_store(hass, entry.entry_id, hub)
    await _async_setup_guard_store(hass, entry.entry_id, hub)

    # Discover access readers and fetch their access-method settings
    # (non-fatal if the API calls fail). Also maps each door's hub type/id.
    try:
        await hub.async_fetch_devices()
        await hub.async_refresh_all_readers()
    except Exception as err:
        _LOGGER.warning("Reader discovery failed: %s", err)

    # Restore the persisted per-door settings. Both stores are keyed per config
    # entry, so a second controller cannot overwrite this one's doors.
    store = await _async_restore_entity_types(hass, entry.entry_id, coordinator.data)
    gate_store = await _async_restore_gate_modes(hass, entry.entry_id, coordinator.data)

    # Wire WebSocket push → coordinator updates
    hub.on_doors_updated = lambda: coordinator.async_set_updated_data(hub.doors)
    hub.on_emergency_updated = lambda: emergency_coordinator.async_set_updated_data(
        EmergencyStatus(evacuation=hub.evacuation, lockdown=hub.lockdown)
    )

    # Store and serve the snapshot images shown in the last-access card
    # (non-fatal if it fails — access events are recorded without images).
    try:
        hub.captures = await async_setup_captures(hass)
    except Exception as err:
        _LOGGER.warning("Capture image storage unavailable: %s", err)

    users = UserManager(hass, hub, entry.entry_id)
    # Releases a reader that an interrupted enrollment left blocked. Runs even
    # when user management is switched off — the session outlives the option.
    await users.async_load()

    popups = _setup_popups(hass, entry, hub)

    guest_passes = GuestPassManager(hass, hub, entry.entry_id)
    await guest_passes.async_load()
    # Hook into per-door last_access events so the manager can stamp
    # arrived_at instantly when a guest uses their credential — without
    # waiting for the next list_guest_passes poll.
    guest_passes.async_start(hub.doors.values())

    entry.runtime_data = UnifiAccessData(
        hub=hub,
        coordinator=coordinator,
        emergency_coordinator=emergency_coordinator,
        guest_passes=guest_passes,
        users=users,
        popups=popups,
        store=store,
        gate_store=gate_store,
    )

    async_setup_services(hass)
    async_sync_user_services(hass)
    _watch_options(entry)

    # Auto-register the bundled Lovelace card (non-fatal if it fails).
    try:
        await async_register_card(hass)
    except Exception as err:
        _LOGGER.warning("Guest-pass card registration failed: %s", err)

    hub.create_task = lambda coro: entry.async_create_background_task(
        hass, coro, "unifi_access_background_task"
    )

    # Preload the user names in the background so even the first doorbell ring
    # can name its recipient. Never awaited: a ring must not wait on the API,
    # and setup must not wait on this.
    hub.create_task(hub.async_prime_user_names())

    if not hub.use_polling:
        hub.start_websocket()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: UnifiAccessConfigEntry
) -> None:
    """Reload the entry so a changed option takes effect."""
    await hass.config_entries.async_reload(entry.entry_id)


def user_management_enabled(entry: ConfigEntry) -> bool:
    """Return whether this entry may manage users."""
    return bool(entry.options.get(CONF_USER_MANAGEMENT, False))


async def async_unload_entry(
    hass: HomeAssistant, entry: UnifiAccessConfigEntry
) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        entry.runtime_data.guest_passes.async_stop()
        entry.runtime_data.users.async_stop()
        entry.runtime_data.popups.async_stop()
        await entry.runtime_data.hub.async_close()
        if len(hass.config_entries.async_entries(DOMAIN)) <= 1:
            async_unload_services(hass)

    return unload_ok


async def async_remove_entry(
    hass: HomeAssistant, entry: UnifiAccessConfigEntry
) -> None:
    """Delete the data stored for a removed entry."""
    for version, key in (
        (STORAGE_VERSION, f"{STORAGE_KEY}_{entry.entry_id}"),
        (GATE_STORAGE_VERSION, f"{GATE_STORAGE_KEY}_{entry.entry_id}"),
        (READER_STORAGE_VERSION, f"{READER_STORAGE_KEY}_{entry.entry_id}"),
        (GUARD_STORAGE_VERSION, f"{GUARD_STORAGE_KEY}_{entry.entry_id}"),
        (ENROLL_STORAGE_VERSION, f"{ENROLL_STORAGE_KEY}_{entry.entry_id}"),
        # Holds the guest names and their plaintext PINs, so it must not
        # outlive the entry it belongs to.
        (GUEST_STORAGE_VERSION, f"{GUEST_STORAGE_KEY}_{entry.entry_id}"),
    ):
        await Store(hass, version, key).async_remove()
    # Capture images are shared by all entries, so they only go with the last.
    if not hass.config_entries.async_entries(DOMAIN):
        await async_remove_captures(hass)


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: UnifiAccessConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow removal of devices that are no longer present."""
    # Home Assistant drops ``runtime_data`` when an entry is unloaded but keeps
    # offering device removal, so this is reachable while the controller is
    # unreachable. Which doors exist is unknown then, and answering "the device
    # is gone" would delete the history of a door that is merely offline.
    data = getattr(config_entry, "runtime_data", None)
    if data is None:
        return False
    hub = data.hub
    return not any(
        identifier
        for identifier in device_entry.identifiers
        if identifier[0] == DOMAIN and identifier[1] in hub.doors
    )
