"""Popup notifications for door events.

A Lovelace card only exists in the view it was placed in, so a popup built from
one disappears the moment somebody navigates away. This raises the event a
frontend module listens for instead — that module is loaded into the Home
Assistant app itself, not into a dashboard, and therefore survives every view
change.

Deciding *whether* a popup is due happens here, per door: which of the three
event kinds are wanted, and for a ring, which recipients count. Deciding *who
sees it* happens in the browser, which is the only place that knows the logged
in user.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
import contextlib
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant

from .const import (
    CONF_POPUPS,
    EVENT_POPUP,
    POPUP_CAMERA,
    POPUP_ENTITIES,
    POPUP_GUARDS,
    POPUP_KIND_DENIED,
    POPUP_KIND_DOORBELL,
    POPUP_KIND_GRANTED,
    POPUP_ON_DENIED,
    POPUP_ON_DOORBELL,
    POPUP_ON_GRANTED,
    POPUP_TIMEOUT,
    POPUP_TIMEOUT_DEFAULT,
    POPUP_USERS,
)
from .hub import DoorState

_LOGGER = logging.getLogger(__name__)

# The controller has no single word for either outcome: the documented values
# are "Access Granted" and "BLOCKED" (API ref 9.2), and firmware versions vary
# in wording. Refusal is matched first and explicitly, because the words that
# mean it are distinctive, while "access" appears in both outcomes. Anything
# neither expression recognises counts as a refusal — announcing an unknown
# result as an entry would be the worse mistake of the two.
#
# The last-access card carries these two expressions verbatim, so card and popup
# can never disagree about the same event; a test compares the two sources.
_DENIED_PATTERN = (
    r"block|den(?:y|ied)|reject|refus|fail|invalid|expire|"
    r"abgewiesen|verweigert|abgelehnt"
)
_GRANTED_PATTERN = r"^(?:access|ok)$|grant|allow|success|erfolg|gew(?:ä|ae)hrt"

_DENIED_RE = re.compile(_DENIED_PATTERN, re.IGNORECASE)
_GRANTED_RE = re.compile(_GRANTED_PATTERN, re.IGNORECASE)

# Which switch in the door's configuration governs which kind of event.
_SWITCH_FOR_KIND = {
    POPUP_KIND_DOORBELL: POPUP_ON_DOORBELL,
    POPUP_KIND_GRANTED: POPUP_ON_GRANTED,
    POPUP_KIND_DENIED: POPUP_ON_DENIED,
}


def access_granted(result: str) -> bool:
    """Return whether a controller result string means the door was opened."""
    text = result.strip()
    if _DENIED_RE.search(text):
        return False
    return bool(_GRANTED_RE.search(text))


def event_kind(attributes: dict[str, Any]) -> str | None:
    """Return which kind of popup event this access is, or None.

    A ring carries no result at all, and an access always carries one; an entry
    with neither cannot be classified and is left alone rather than guessed at.
    """
    if attributes.get("kind") == POPUP_KIND_DOORBELL:
        return POPUP_KIND_DOORBELL
    result = str(attributes.get("result") or "").strip()
    if not result:
        return None
    return POPUP_KIND_GRANTED if access_granted(result) else POPUP_KIND_DENIED


def wanted_by(config: dict[str, Any], kind: str, attributes: dict[str, Any]) -> bool:
    """Return whether this door's configuration asks for a popup here.

    The recipient filter only applies to a ring: an access has an actor, not
    somebody it was meant for. A ring the controller could not attribute stays
    visible even when a filter is set — hiding what cannot be checked would
    silently drop the very events a popup exists for.
    """
    if not config.get(_SWITCH_FOR_KIND[kind], False):
        return False
    if kind != POPUP_KIND_DOORBELL:
        return True

    wanted = config.get(POPUP_GUARDS) or []
    if not wanted:
        return True
    reported = [
        guard_id
        for guard_id in str(attributes.get("guard_id") or "").split(",")
        if guard_id
    ]
    if not reported:
        return True
    return bool(set(reported) & set(wanted))


class PopupNotifier:
    """Raises the popup event for the doors that ask for one."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, popups: dict[str, dict[str, Any]]
    ) -> None:
        """Initialize the notifier with the per-door configuration."""
        self._hass = hass
        self._entry_id = entry_id
        self._popups = popups
        self._unsubs: list[Callable[[], None]] = []
        self._listeners: dict[str, list[Callable[[dict[str, Any]], None]]] = {}

    def configured_doors(self) -> list[str]:
        """Return the door ids that have a popup configured."""
        return list(self._popups)

    def add_listener(
        self, door_id: str, listener: Callable[[dict[str, Any]], None]
    ) -> Callable[[], None]:
        """Register a callback for one door's popups.

        The event entity carrying the popup to the frontend registers here: a
        bus event alone cannot reach a browser that is signed in as a
        non-administrator.
        """
        self._listeners.setdefault(door_id, []).append(listener)

        def _remove() -> None:
            with contextlib.suppress(ValueError, KeyError):
                self._listeners[door_id].remove(listener)

        return _remove

    def async_start(self, doors: Iterable[DoorState]) -> None:
        """Listen to the doors that have a popup configured.

        Only those doors are hooked, so a door nobody configured costs nothing.
        """
        for door in doors:
            if door.id not in self._popups:
                continue
            door.add_event_listener("last_access", self._on_access)

            def _unsub(state: DoorState = door) -> None:
                state.remove_event_listener("last_access", self._on_access)

            self._unsubs.append(_unsub)

    def async_stop(self) -> None:
        """Remove all listeners (entry unload)."""
        for unsub in self._unsubs:
            try:
                unsub()
            except Exception:
                _LOGGER.exception("Removing a popup door listener failed")
        self._unsubs.clear()

    def _on_access(self, event: str, attributes: dict[str, Any]) -> None:
        """Raise the popup event when this door's configuration asks for it."""
        door_id = str(attributes.get("door_id") or "")
        config = self._popups.get(door_id)
        if config is None:
            return
        kind = event_kind(attributes)
        if kind is None or not wanted_by(config, kind, attributes):
            return

        # The browser filters on the user list, because only it knows who is
        # logged in. That puts entity ids and user ids in the payload, which any
        # logged-in user can read — neither is a secret, and the alternative
        # would be a round trip per popup.
        payload = {
            "entry_id": self._entry_id,
            "door_id": door_id,
            "door_name": attributes.get("door_name") or "",
            "kind": kind,
            "actor": attributes.get("actor") or "",
            "method": attributes.get("method") or "",
            "reader": attributes.get("reader") or "",
            "result": attributes.get("result") or "",
            "guard": attributes.get("guard") or "",
            "capture_id": attributes.get("capture_id") or "",
            # A live camera replaces the snapshot when one is configured.
            "camera": str(config.get(POPUP_CAMERA) or ""),
            "users": list(config.get(POPUP_USERS) or []),
            "entities": list(config.get(POPUP_ENTITIES) or []),
            "timeout": int(config.get(POPUP_TIMEOUT) or POPUP_TIMEOUT_DEFAULT),
        }

        # Two ways out, on purpose. The bus event is what automations listen to,
        # but only an administrator may subscribe to a custom event over the
        # websocket API. The listeners below carry the same payload as a state
        # change, which every user may see.
        self._hass.bus.async_fire(EVENT_POPUP, payload)
        for listener in list(self._listeners.get(door_id, ())):
            try:
                listener(payload)
            except Exception:
                # One broken carrier must not swallow the popup for the others.
                _LOGGER.exception("Delivering a popup for door %s failed", door_id)


def popups_from_options(options: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the per-door popup configuration held in the entry options."""
    stored = options.get(CONF_POPUPS)
    if not isinstance(stored, dict):
        return {}
    return {
        str(door_id): config
        for door_id, config in stored.items()
        if door_id and isinstance(config, dict)
    }
