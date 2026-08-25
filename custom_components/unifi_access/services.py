"""Guest-pass and doorbell actions for the Unifi Access integration."""

from __future__ import annotations

from collections.abc import Iterator
import contextlib
from datetime import datetime
import logging

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import CONF_USER_MANAGEMENT, DOMAIN, ENROLL_IDLE
from .guest_pass import CREDENTIAL_TYPES, GuestPassManager
from .hub import UnifiAccessHub
from .user_manager import UserManager

_LOGGER = logging.getLogger(__name__)

SERVICE_CREATE = "create_guest_pass"
SERVICE_REVOKE = "revoke_guest_pass"
SERVICE_EXTEND = "extend_guest_pass"
SERVICE_LIST = "list_guest_passes"
SERVICE_DELETE = "delete_guest_pass"
SERVICE_ADOPT = "adopt_guest_pass"
SERVICE_DOORBELL = "trigger_doorbell"
SERVICE_LIST_GUARDS = "list_guards"

# User management. Registered only while an entry has it switched on.
SERVICE_LIST_USERS = "list_users"
SERVICE_CREATE_USER = "create_user"
SERVICE_UPDATE_USER = "update_user"
SERVICE_USER_STATUS = "set_user_status"
SERVICE_DELETE_USER = "delete_user"
SERVICE_SET_PIN = "set_user_pin"
SERVICE_REMOVE_PIN = "remove_user_pin"
SERVICE_SET_POLICIES = "set_access_policies"
SERVICE_ENROLL_NFC = "start_nfc_enrollment"
SERVICE_CANCEL_NFC = "cancel_nfc_enrollment"
SERVICE_REMOVE_NFC = "remove_nfc_card"

_USER_SERVICES = (
    SERVICE_LIST_USERS,
    SERVICE_CREATE_USER,
    SERVICE_UPDATE_USER,
    SERVICE_USER_STATUS,
    SERVICE_DELETE_USER,
    SERVICE_SET_PIN,
    SERVICE_REMOVE_PIN,
    SERVICE_SET_POLICIES,
    SERVICE_ENROLL_NFC,
    SERVICE_CANCEL_NFC,
    SERVICE_REMOVE_NFC,
)

_SERVICES = (
    SERVICE_CREATE,
    SERVICE_REVOKE,
    SERVICE_EXTEND,
    SERVICE_LIST,
    SERVICE_DELETE,
    SERVICE_ADOPT,
    SERVICE_DOORBELL,
    SERVICE_LIST_GUARDS,
    *_USER_SERVICES,
)

# Every user-management action may name the controller it addresses; with a
# single controller that is unnecessary.
_ENTRY_SCHEMA = vol.Schema({vol.Optional("entry_id"): cv.string})
_USER_ID_SCHEMA = _ENTRY_SCHEMA.extend({vol.Required("user_id"): cv.string})
_CREATE_USER_SCHEMA = _ENTRY_SCHEMA.extend(
    {
        vol.Required("first_name"): cv.string,
        vol.Required("last_name"): cv.string,
        vol.Optional("email"): cv.string,
        vol.Optional("employee_number"): cv.string,
        vol.Optional("access_policy_ids"): vol.All(cv.ensure_list, [cv.string]),
    }
)
_UPDATE_USER_SCHEMA = _USER_ID_SCHEMA.extend(
    {
        vol.Optional("first_name"): cv.string,
        vol.Optional("last_name"): cv.string,
        vol.Optional("email"): cv.string,
        vol.Optional("employee_number"): cv.string,
    }
)
_USER_STATUS_SCHEMA = _USER_ID_SCHEMA.extend({vol.Required("active"): cv.boolean})
# The PIN is optional: without one the controller generates a valid code, which
# is both safer and guaranteed to have the length the readers expect.
_SET_PIN_SCHEMA = _USER_ID_SCHEMA.extend({vol.Optional("pin"): cv.string})
_POLICIES_SCHEMA = _USER_ID_SCHEMA.extend(
    {vol.Required("access_policy_ids"): vol.All(cv.ensure_list, [cv.string])}
)
_ENROLL_SCHEMA = _USER_ID_SCHEMA.extend(
    {
        vol.Required("device_id"): cv.string,
        vol.Optional("force", default=False): cv.boolean,
    }
)
_REMOVE_NFC_SCHEMA = _USER_ID_SCHEMA.extend({vol.Required("token"): cv.string})

_CREATE_SCHEMA = vol.Schema(
    {
        vol.Required("name"): cv.string,
        # Accepts a single door id or a list — always normalized to a list.
        vol.Required("door_id"): vol.All(
            cv.ensure_list, [cv.string], vol.Length(min=1)
        ),
        vol.Required("valid_from"): cv.datetime,
        vol.Required("valid_until"): cv.datetime,
        vol.Optional("credentials", default=["pin"]): vol.All(
            cv.ensure_list, [vol.In(CREDENTIAL_TYPES)]
        ),
    }
)
# Adopting an existing visitor takes the same fields as creating one, plus the
# visitor it applies to. Doors and credential types cannot be read back from the
# controller, so both have to be given here.
_ADOPT_SCHEMA = _CREATE_SCHEMA.extend({vol.Required("visitor_id"): cv.string})
_REVOKE_SCHEMA = vol.Schema({vol.Required("visitor_id"): cv.string})
_DELETE_SCHEMA = vol.Schema({vol.Required("visitor_id"): cv.string})
_DOORBELL_SCHEMA = vol.Schema(
    {
        # Both accept a single value or a list. ``device_id`` doubles as the
        # target selector, so it may carry Home Assistant device registry ids
        # as well as UniFi device ids.
        vol.Optional("door_id"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("device_id"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("room_name"): cv.string,
        vol.Optional("cancel", default=False): cv.boolean,
    }
)
_EXTEND_SCHEMA = vol.Schema(
    {
        vol.Required("visitor_id"): cv.string,
        vol.Required("valid_from"): cv.datetime,
        vol.Required("valid_until"): cv.datetime,
    }
)


def _to_epoch(value: datetime) -> int:
    """Convert a (possibly naive) datetime to a Unix timestamp.

    A naive datetime is interpreted in Home Assistant's local time zone.
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
    return int(value.timestamp())


def _managers(hass: HomeAssistant) -> Iterator[GuestPassManager]:
    """Yield the GuestPassManager of every loaded config entry."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is not None:
            yield data.guest_passes


def _manager_for_doors(hass: HomeAssistant, door_ids: list[str]) -> GuestPassManager:
    """Return the manager of the controller that owns ``door_ids``.

    All doors must belong to the same controller (a visitor pass cannot span
    controllers).
    """
    for entry in hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is None or not any(d in data.hub.doors for d in door_ids):
            continue
        missing = [d for d in door_ids if d not in data.hub.doors]
        if missing:
            raise ServiceValidationError(
                "All doors must belong to the same UniFi Access controller; "
                f"unknown on this controller: {', '.join(missing)}"
            )
        return data.guest_passes
    raise ServiceValidationError(
        f"No UniFi Access door found for: {', '.join(door_ids)}"
    )


def _manager_for_visitor(hass: HomeAssistant, visitor_id: str) -> GuestPassManager:
    """Return the manager that knows ``visitor_id`` (or the sole controller)."""
    managers = list(_managers(hass))
    for manager in managers:
        if manager.has_pass(visitor_id):
            return manager
    if len(managers) == 1:
        return managers[0]
    raise ServiceValidationError(
        f"Guest pass '{visitor_id}' is not known to any UniFi Access controller"
    )


async def _handle_create(call: ServiceCall) -> ServiceResponse:
    """Handle the create_guest_pass service."""
    door_ids = call.data["door_id"]
    manager = _manager_for_doors(call.hass, door_ids)
    try:
        return await manager.async_create(
            name=call.data["name"],
            door_ids=door_ids,
            valid_from=_to_epoch(call.data["valid_from"]),
            valid_until=_to_epoch(call.data["valid_until"]),
            credentials=call.data["credentials"],
        )
    except (RuntimeError, ValueError) as err:
        raise HomeAssistantError(str(err)) from err


async def _handle_adopt(call: ServiceCall) -> ServiceResponse:
    """Handle the adopt_guest_pass service."""
    door_ids = call.data["door_id"]
    manager = _manager_for_doors(call.hass, door_ids)
    try:
        return await manager.async_adopt(
            visitor_id=call.data["visitor_id"],
            name=call.data["name"],
            door_ids=door_ids,
            valid_from=_to_epoch(call.data["valid_from"]),
            valid_until=_to_epoch(call.data["valid_until"]),
            credentials=call.data["credentials"],
        )
    except (RuntimeError, ValueError) as err:
        raise HomeAssistantError(str(err)) from err


async def _handle_revoke(call: ServiceCall) -> None:
    """Handle the revoke_guest_pass service."""
    manager = _manager_for_visitor(call.hass, call.data["visitor_id"])
    try:
        await manager.async_revoke(call.data["visitor_id"])
    except RuntimeError as err:
        raise HomeAssistantError(str(err)) from err


async def _handle_delete(call: ServiceCall) -> None:
    """Handle the delete_guest_pass service."""
    manager = _manager_for_visitor(call.hass, call.data["visitor_id"])
    try:
        await manager.async_delete(call.data["visitor_id"])
    except RuntimeError as err:
        raise HomeAssistantError(str(err)) from err


async def _handle_extend(call: ServiceCall) -> ServiceResponse:
    """Handle the extend_guest_pass service."""
    manager = _manager_for_visitor(call.hass, call.data["visitor_id"])
    try:
        return await manager.async_extend(
            call.data["visitor_id"],
            _to_epoch(call.data["valid_from"]),
            _to_epoch(call.data["valid_until"]),
        )
    except RuntimeError as err:
        raise HomeAssistantError(str(err)) from err


async def _handle_list(call: ServiceCall) -> ServiceResponse:
    """Return the available doors and all registered guest passes."""
    doors: list[dict[str, str]] = []
    passes: list[dict] = []
    seen: set[str] = set()
    for entry in call.hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is None:
            continue
        for door_id, door in data.hub.doors.items():
            if door_id not in seen:
                seen.add(door_id)
                doors.append({"id": door_id, "name": door.name})
        passes.extend(await data.guest_passes.async_list())
    return {"doors": doors, "passes": passes}


def _unifi_ids_from_registry(hass: HomeAssistant, raw_id: str) -> list[str]:
    """Translate a Home Assistant device registry id to UniFi identifiers.

    Returns the given id unchanged when it is not a registry id, so UniFi
    door and device ids can be passed directly.
    """
    device = dr.async_get(hass).async_get(raw_id)
    if device is None:
        return [raw_id]
    return [ident for domain, ident in device.identifiers if domain == DOMAIN]


def _doorbell_targets(call: ServiceCall) -> list[str]:
    """Return the unique UniFi door/device ids addressed by a service call."""
    raw_targets = [*call.data.get("door_id", []), *call.data.get("device_id", [])]
    if not raw_targets:
        raise ServiceValidationError(
            "Select a device, or provide a door_id or device_id"
        )
    targets: list[str] = []
    for raw in raw_targets:
        for resolved in _unifi_ids_from_registry(call.hass, raw):
            if resolved not in targets:
                targets.append(resolved)
    return targets


def _doorbell_device_for(
    hass: HomeAssistant, target: str
) -> tuple[UnifiAccessHub, str]:
    """Return the hub and the device that should ring for a target id."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is None:
            continue
        hub = data.hub
        if target in hub.doors:
            readers = hub.doorbell_devices_for_door(target)
            if not readers:
                raise ServiceValidationError(
                    f"No reader found for door '{target}' to ring the doorbell on"
                )
            return hub, readers[0].device_id
        if target in hub.readers or target in hub.devices:
            return hub, target
    raise ServiceValidationError(f"No UniFi Access door or device found for: {target}")


async def _handle_doorbell(call: ServiceCall) -> None:
    """Ring (or cancel) the doorbell on an intercom or reader."""
    for target in _doorbell_targets(call):
        hub, device_id = _doorbell_device_for(call.hass, target)
        try:
            await hub.async_trigger_doorbell(
                device_id,
                room_name=call.data.get("room_name"),
                cancel=call.data["cancel"],
            )
        except RuntimeError as err:
            raise HomeAssistantError(str(err)) from err


async def _handle_list_guards(call: ServiceCall) -> ServiceResponse:
    """Return the doorbell recipients that can be picked in the card editor.

    The controller names each door's guards over the websocket, so the actual
    recipients are known without the permission that reading users needs, and
    a deleted user drops out of the list on its own. Only a controller that has
    not sent a guard list yet falls back to offering all users.
    """
    guards: list[dict] = []
    seen: set[str] = set()
    for entry in call.hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is None:
            continue
        known = data.hub.guard_choices()
        for guard in known:
            if guard["id"] in seen:
                continue
            seen.add(guard["id"])
            guards.append({**guard, "rings_here": True})
        if known:
            continue
        try:
            fetched = await data.hub.async_fetch_users()
        except RuntimeError as err:
            # One unreachable controller must not empty the whole choice —
            # the other controllers are still useful.
            _LOGGER.warning("Could not list users for %s: %s", entry.title, err)
            continue
        for user in fetched:
            if user["id"] in seen:
                continue
            seen.add(user["id"])
            guards.append({**user, "rings_here": False})
    guards.sort(key=lambda g: (not g["rings_here"], g["name"].lower()))
    return {"guards": guards}


def _user_managers(hass: HomeAssistant) -> list[tuple[str, UserManager]]:
    """Return the (entry_id, manager) pairs allowed to manage users."""
    managers: list[tuple[str, UserManager]] = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if data is not None and entry.options.get(CONF_USER_MANAGEMENT, False):
            managers.append((entry.entry_id, data.users))
    return managers


def _user_manager(call: ServiceCall) -> UserManager:
    """Return the manager a call addresses.

    With a single controller the entry may be omitted; with several it has to
    be named, because guessing which controller a user belongs to would mean
    changing the wrong system.
    """
    managers = _user_managers(call.hass)
    if not managers:
        raise ServiceValidationError(
            "User management is switched off. Enable it under "
            "Settings → Devices & Services → UniFi Access → Configure."
        )
    entry_id = call.data.get("entry_id")
    if entry_id:
        for candidate, manager in managers:
            if candidate == entry_id:
                return manager
        raise ServiceValidationError(
            f"No UniFi Access entry with user management enabled: {entry_id}"
        )
    if len(managers) > 1:
        raise ServiceValidationError(
            "Several UniFi Access controllers manage users; name one via entry_id"
        )
    return managers[0][1]


def _reraise(err: Exception) -> None:
    """Turn a manager error into the matching Home Assistant error."""
    if isinstance(err, ValueError):
        raise ServiceValidationError(str(err)) from err
    raise HomeAssistantError(str(err)) from err


async def _handle_list_users(call: ServiceCall) -> ServiceResponse:
    """Return everything the management card needs in a single call."""
    users: list[dict] = []
    policies: list[dict] = []
    readers: list[dict] = []
    enrollment: dict = {}
    pin_length: int | None = None

    for entry_id, manager in _user_managers(call.hass):
        try:
            entry_users = await manager.async_list_users()
        except RuntimeError as err:
            # One unreachable controller must not blank the whole card.
            _LOGGER.warning("Could not list users for %s: %s", entry_id, err)
            continue
        users.extend({**user, "entry_id": entry_id} for user in entry_users)
        with contextlib.suppress(RuntimeError):
            policies.extend(
                {**policy, "entry_id": entry_id}
                for policy in await manager.async_list_policies()
            )
        readers.extend(
            {**reader, "entry_id": entry_id} for reader in manager.enrollment_readers()
        )
        if pin_length is None:
            pin_length = await manager.async_pin_length()
        if manager.enrollment_state != ENROLL_IDLE and not enrollment:
            enrollment = {
                "entry_id": entry_id,
                "state": manager.enrollment_state,
                **manager.enrollment_detail,
            }

    return {
        "users": users,
        "policies": policies,
        "readers": readers,
        "pin_length": pin_length,
        "enrollment": enrollment,
    }


async def _handle_create_user(call: ServiceCall) -> ServiceResponse:
    """Create a UniFi Access user."""
    manager = _user_manager(call)
    try:
        return await manager.async_create_user(
            first_name=call.data["first_name"],
            last_name=call.data["last_name"],
            email=call.data.get("email"),
            employee_number=call.data.get("employee_number"),
            access_policy_ids=call.data.get("access_policy_ids"),
        )
    except (RuntimeError, ValueError) as err:
        _reraise(err)
        return None


async def _handle_update_user(call: ServiceCall) -> None:
    """Change a user's details."""
    manager = _user_manager(call)
    fields = {
        api_key: call.data[key]
        for key, api_key in (
            ("first_name", "first_name"),
            ("last_name", "last_name"),
            ("email", "user_email"),
            ("employee_number", "employee_number"),
        )
        if key in call.data
    }
    if not fields:
        raise ServiceValidationError("Nothing to change")
    try:
        await manager.async_update_user(call.data["user_id"], fields)
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_set_user_status(call: ServiceCall) -> None:
    """Activate or deactivate a user."""
    manager = _user_manager(call)
    try:
        await manager.async_set_status(call.data["user_id"], call.data["active"])
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_delete_user(call: ServiceCall) -> None:
    """Delete a user that has already been deactivated."""
    manager = _user_manager(call)
    try:
        await manager.async_delete_user(call.data["user_id"])
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_set_user_pin(call: ServiceCall) -> ServiceResponse:
    """Set a user's PIN, generating one when none is given."""
    manager = _user_manager(call)
    try:
        pin = await manager.async_set_pin(call.data["user_id"], call.data.get("pin"))
    except (RuntimeError, ValueError) as err:
        _reraise(err)
        return None
    return {"pin": pin}


async def _handle_remove_user_pin(call: ServiceCall) -> None:
    """Remove a user's PIN."""
    manager = _user_manager(call)
    try:
        await manager.async_remove_pin(call.data["user_id"])
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_assign_policies(call: ServiceCall) -> None:
    """Replace a user's access policies."""
    manager = _user_manager(call)
    try:
        await manager.async_set_policies(
            call.data["user_id"], call.data["access_policy_ids"]
        )
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_start_enrollment(call: ServiceCall) -> None:
    """Arm a reader to learn an NFC card for a user."""
    manager = _user_manager(call)
    try:
        await manager.async_start_enrollment(
            user_id=call.data["user_id"],
            device_id=call.data["device_id"],
            force=call.data["force"],
        )
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_cancel_enrollment(call: ServiceCall) -> None:
    """Stop a running enrollment and release the reader."""
    manager = _user_manager(call)
    try:
        await manager.async_cancel_enrollment()
    except (RuntimeError, ValueError) as err:
        _reraise(err)


async def _handle_remove_nfc_card(call: ServiceCall) -> None:
    """Unassign an NFC card from a user."""
    manager = _user_manager(call)
    try:
        await manager.async_remove_card(call.data["user_id"], call.data["token"])
    except (RuntimeError, ValueError) as err:
        _reraise(err)


def async_sync_user_services(hass: HomeAssistant) -> None:
    """Register or remove the user-management actions.

    They exist only while at least one entry has user management switched on —
    an action that can grant door access should not sit there unused.
    """
    wanted = bool(_user_managers(hass))
    present = hass.services.has_service(DOMAIN, SERVICE_LIST_USERS)
    if wanted == present:
        return
    if not wanted:
        for service in _USER_SERVICES:
            if hass.services.has_service(DOMAIN, service):
                hass.services.async_remove(DOMAIN, service)
        return

    for service, handler, schema, response in (
        (SERVICE_LIST_USERS, _handle_list_users, None, SupportsResponse.ONLY),
        (
            SERVICE_CREATE_USER,
            _handle_create_user,
            _CREATE_USER_SCHEMA,
            SupportsResponse.OPTIONAL,
        ),
        (SERVICE_UPDATE_USER, _handle_update_user, _UPDATE_USER_SCHEMA, None),
        (SERVICE_USER_STATUS, _handle_set_user_status, _USER_STATUS_SCHEMA, None),
        (SERVICE_DELETE_USER, _handle_delete_user, _USER_ID_SCHEMA, None),
        (
            SERVICE_SET_PIN,
            _handle_set_user_pin,
            _SET_PIN_SCHEMA,
            SupportsResponse.OPTIONAL,
        ),
        (SERVICE_REMOVE_PIN, _handle_remove_user_pin, _USER_ID_SCHEMA, None),
        (SERVICE_SET_POLICIES, _handle_assign_policies, _POLICIES_SCHEMA, None),
        (SERVICE_ENROLL_NFC, _handle_start_enrollment, _ENROLL_SCHEMA, None),
        (SERVICE_CANCEL_NFC, _handle_cancel_enrollment, _ENTRY_SCHEMA, None),
        (SERVICE_REMOVE_NFC, _handle_remove_nfc_card, _REMOVE_NFC_SCHEMA, None),
    ):
        kwargs: dict = {"schema": schema} if schema is not None else {}
        if response is not None:
            kwargs["supports_response"] = response
        hass.services.async_register(DOMAIN, service, handler, **kwargs)


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the guest-pass and doorbell services (once per integration)."""
    if hass.services.has_service(DOMAIN, SERVICE_CREATE):
        return
    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE,
        _handle_create,
        schema=_CREATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADOPT,
        _handle_adopt,
        schema=_ADOPT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REVOKE,
        _handle_revoke,
        schema=_REVOKE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE,
        _handle_delete,
        schema=_DELETE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_EXTEND,
        _handle_extend,
        schema=_EXTEND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LIST,
        _handle_list,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DOORBELL,
        _handle_doorbell,
        schema=_DOORBELL_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LIST_GUARDS,
        _handle_list_guards,
        supports_response=SupportsResponse.ONLY,
    )


def async_unload_services(hass: HomeAssistant) -> None:
    """Remove the registered services."""
    for service in _SERVICES:
        if hass.services.has_service(DOMAIN, service):
            hass.services.async_remove(DOMAIN, service)
