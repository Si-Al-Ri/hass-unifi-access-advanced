"""Platform for event integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import UnifiAccessConfigEntry
from .const import (
    ACCESS_ENTRY_EVENT,
    ACCESS_EXIT_EVENT,
    ACCESS_GENERIC_EVENT,
    DOORBELL_START_EVENT,
    DOORBELL_STOP_EVENT,
    POPUP_KIND_DENIED,
    POPUP_KIND_DOORBELL,
    POPUP_KIND_GRANTED,
)
from .doorbell_popup import PopupNotifier
from .entity import UnifiAccessDoorDeviceMixin
from .hub import DoorState

# Standard "ring" event type for DOORBELL-class event entities.
# ``DoorbellEventType`` is available from HA 2026.4; older cores use the
# literal value "ring".
try:
    from homeassistant.components.event import DoorbellEventType

    RING_EVENT: str = DoorbellEventType.RING
except ImportError:
    RING_EVENT = "ring"

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: UnifiAccessConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add event entity for passed config entry."""
    data = config_entry.runtime_data

    # Every entity on this platform is fed by websocket messages. Polling mode
    # never produces one, so none of them are created there.
    if data.hub.use_polling:
        return

    doors = data.coordinator.data.values()
    async_add_entities(
        entity
        for door in doors
        for entity in (AccessEventEntity(door), DoorbellPressedEventEntity(door))
    )

    # One carrier per door that actually wants a popup. It exists so the
    # frontend can learn about a popup through a state change, which every user
    # may subscribe to — subscribing to a custom bus event needs administrator
    # rights.
    configured = set(data.popups.configured_doors())
    async_add_entities(
        PopupEventEntity(door, data.popups) for door in doors if door.id in configured
    )


class _UnifiAccessEventEntity(UnifiAccessDoorDeviceMixin, EventEntity):
    """Base class for Unifi Access event entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _event_name: str

    def __init__(self, door: DoorState) -> None:
        """Initialize event entity."""
        self.door = door
        self._attr_translation_placeholders = {"door_name": self.door.name}

    def _async_handle_event(self, event: str, event_attributes: dict[str, Any]) -> None:
        """Handle incoming event from hub."""
        event_type = event_attributes.get("type", event)
        self._trigger_event(event_type, event_attributes)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Register event listener with hub."""
        self.door.add_event_listener(self._event_name, self._async_handle_event)

    async def async_will_remove_from_hass(self) -> None:
        """Unregister event listener."""
        await super().async_will_remove_from_hass()
        self.door.remove_event_listener(self._event_name, self._async_handle_event)


class AccessEventEntity(_UnifiAccessEventEntity):
    """Authorized User Event Entity."""

    _attr_event_types = [ACCESS_ENTRY_EVENT, ACCESS_EXIT_EVENT, ACCESS_GENERIC_EVENT]  # noqa: RUF012
    _attr_translation_key = "access_event"
    _event_name = "access"

    def __init__(self, door: DoorState) -> None:
        """Initialize access event entity."""
        super().__init__(door)
        self._attr_unique_id = f"{self.door.id}_access"


class DoorbellPressedEventEntity(_UnifiAccessEventEntity):
    """Doorbell Press Event Entity.

    A doorbell press fires two state updates back to back: the standard
    ``ring`` event, then the ``unifi_access_doorbell_start`` event. Publishing
    the start event last leaves it as the resting event type until the release.
    Release fires ``unifi_access_doorbell_stop``.
    """

    _attr_device_class = EventDeviceClass.DOORBELL
    _attr_event_types = [  # noqa: RUF012
        RING_EVENT,
        DOORBELL_START_EVENT,
        DOORBELL_STOP_EVENT,
    ]
    _attr_translation_key = "doorbell_event"
    _event_name = "doorbell_press"

    def __init__(self, door: DoorState) -> None:
        """Initialize doorbell event entity."""
        super().__init__(door)
        self._attr_unique_id = f"{self.door.id}_doorbell_press"

    def _async_handle_event(self, event: str, event_attributes: dict[str, Any]) -> None:
        """Fire the ``ring`` event before the start event on a press."""
        event_type = event_attributes.get("type", event)
        if event_type == DOORBELL_START_EVENT:
            self._trigger_event(RING_EVENT, event_attributes)
            self.async_write_ha_state()
        self._trigger_event(event_type, event_attributes)
        self.async_write_ha_state()


class PopupEventEntity(UnifiAccessDoorDeviceMixin, EventEntity):
    """Carries a door popup to the frontend.

    Home Assistant only lets an administrator subscribe to a custom bus event
    (`SUBSCRIBE_ALLOWLIST` in the websocket API), so a browser signed in as a
    restricted user never receives one. A state change is readable by every
    user, so the popup travels as one.

    The event types listed here have to cover every value ``event_kind()`` can
    return: ``_trigger_event`` rejects anything else.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "popup_event"
    _attr_event_types = [  # noqa: RUF012
        POPUP_KIND_DOORBELL,
        POPUP_KIND_GRANTED,
        POPUP_KIND_DENIED,
    ]

    def __init__(self, door: DoorState, popups: PopupNotifier) -> None:
        """Initialize the popup carrier for one door."""
        self.door = door
        self._popups = popups
        self._attr_unique_id = f"{door.id}_popup"

    async def async_added_to_hass(self) -> None:
        """Start carrying this door's popups."""
        await super().async_added_to_hass()
        self.async_on_remove(self._popups.add_listener(self.door.id, self._publish))

    def _publish(self, payload: dict[str, Any]) -> None:
        """Publish one popup as a state change."""
        # Marked so the frontend can recognise the carrier without being told
        # which entity ids to watch for.
        self._trigger_event(payload["kind"], {**payload, "unifi_access_popup": True})
        self.async_write_ha_state()
