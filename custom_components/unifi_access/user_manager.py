"""User management for the Unifi Access integration.

Wraps the user, credential and access-policy endpoints, and owns the NFC
enrollment session — the one part of user management that is stateful and
genuinely dangerous to get wrong: an open session takes its reader out of
service for normal access until the session is closed.

Nothing here is reachable unless the config entry has user management switched
on; these calls can grant somebody access to a door.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from itertools import pairwise
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    ENROLL_ASSIGNED,
    ENROLL_CANCELLED,
    ENROLL_CONFLICT,
    ENROLL_FAILED,
    ENROLL_IDLE,
    ENROLL_STORAGE_KEY,
    ENROLL_STORAGE_VERSION,
    ENROLL_TIMEOUT,
    ENROLL_WAITING,
    EVENT_NFC_ENROLLMENT,
    NFC_CARD_ASSIGNED_CODE,
    NFC_ENROLL_TIMEOUT,
    NFC_POLL_INTERVAL,
    PIN_MAX_LENGTH,
    PIN_MIN_LENGTH,
    USER_STATUS_ACTIVE,
    USER_STATUS_DEACTIVATED,
)
from .hub import ApiCodeError, UnifiAccessHub, user_display_name

_LOGGER = logging.getLogger(__name__)

# How many per-user policy requests may be in flight at once.
_POLICY_FETCH_LIMIT = 8


def validate_pin(pin: str, expected_length: int | None = None) -> None:
    """Raise ValueError unless ``pin`` is a PIN worth handing out.

    The controller validates nothing at all — it accepted 4, 6 and 8 digits
    alike — and a PIN whose length does not match the reader's configuration is
    simply never accepted at the door. ``expected_length`` therefore comes from
    a PIN the controller generated itself, which follows that configuration.
    """
    if not pin or not pin.isdigit():
        raise ValueError("A PIN must consist of digits only")
    if expected_length and len(pin) != expected_length:
        raise ValueError(
            f"This system uses {expected_length}-digit PINs; got {len(pin)} digits"
        )
    if not PIN_MIN_LENGTH <= len(pin) <= PIN_MAX_LENGTH:
        raise ValueError(
            f"A PIN must be between {PIN_MIN_LENGTH} and {PIN_MAX_LENGTH} digits"
        )
    if len(set(pin)) == 1:
        raise ValueError("A PIN of one repeated digit is not accepted")
    digits = [int(char) for char in pin]
    steps = {later - earlier for earlier, later in pairwise(digits)}
    if steps in ({1}, {-1}):
        raise ValueError("A PIN of consecutive digits is not accepted")


class UserManager:
    """Manages UniFi Access users, their credentials and NFC enrollment."""

    def __init__(self, hass: HomeAssistant, hub: UnifiAccessHub, entry_id: str) -> None:
        """Initialize the manager."""
        self._hass = hass
        self._hub = hub
        self._entry_id = entry_id
        self._store: Store[dict[str, Any]] = Store(
            hass, ENROLL_STORAGE_VERSION, f"{ENROLL_STORAGE_KEY}_{entry_id}"
        )
        # The running enrollment, if any. Persisted while open.
        self._session: dict[str, Any] | None = None
        self._task: asyncio.Task | None = None
        self._state: str = ENROLL_IDLE
        self._detail: dict[str, Any] = {}
        self._deadline: float = 0.0
        # Length of a PIN this controller issues, learned from a generated one.
        self._pin_length: int | None = None
        self._listeners: list[Callable[[], None]] = []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def async_load(self) -> None:
        """Close an enrollment session a restart left behind.

        A session survives a Home Assistant restart on the controller side and
        keeps its reader out of service. Nothing lists open sessions, so the id
        written down when the session opened is the only way back to it.
        """
        stored = await self._store.async_load()
        session_id = (stored or {}).get("session_id")
        if not session_id:
            return
        _LOGGER.warning(
            "Closing an NFC enrollment session left open by a restart (%s)",
            session_id,
        )
        try:
            await self._hub.async_close_nfc_session(str(session_id))
        except RuntimeError as err:
            # Already gone, or the controller is unreachable. Dropping the
            # record is still right: retrying forever helps nobody, and a stale
            # id would be closed again on every start.
            _LOGGER.debug("Could not close leftover session: %s", err)
        await self._store.async_remove()

    def async_stop(self) -> None:
        """Cancel a running enrollment when the entry unloads."""
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register a callback fired whenever the enrollment state changes."""
        self._listeners.append(listener)

        def _remove() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(listener)

        return _remove

    # ------------------------------------------------------------------
    # Enrollment state
    # ------------------------------------------------------------------

    @property
    def enrollment_state(self) -> str:
        """Return the current enrollment state."""
        return self._state

    @property
    def enrollment_detail(self) -> dict[str, Any]:
        """Return the attributes describing the current enrollment state."""
        detail = dict(self._detail)
        if self._state == ENROLL_WAITING:
            detail["seconds_left"] = max(0, round(self._deadline - time.monotonic()))
        return detail

    def _publish(self, state: str, detail: dict[str, Any] | None = None) -> None:
        """Record a new enrollment state and tell everyone watching."""
        self._state = state
        self._detail = {
            key: value
            for key, value in (detail or {}).items()
            if value not in (None, "")
        }
        self._hass.bus.async_fire(
            EVENT_NFC_ENROLLMENT,
            {"entry_id": self._entry_id, "state": state, **self._detail},
        )
        for listener in list(self._listeners):
            with contextlib.suppress(Exception):
                listener()

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    async def _async_policies_by_user(
        self, user_ids: list[str]
    ) -> dict[str, list[str]]:
        """Return each user's directly assigned policy ids.

        One request per user — the list endpoint does not carry them — but
        bounded, so a large installation does not fire off hundreds at once.
        """
        limit = asyncio.Semaphore(_POLICY_FETCH_LIMIT)

        async def _one(user_id: str) -> tuple[str, list[str]]:
            async with limit:
                try:
                    return user_id, await self._hub.async_fetch_user_policies(user_id)
                except RuntimeError as err:
                    # One unreadable user must not blank everybody's policies.
                    _LOGGER.debug("Could not read policies of %s: %s", user_id, err)
                    return user_id, []

        return dict(await asyncio.gather(*(_one(uid) for uid in user_ids)))

    async def async_list_users(self) -> list[dict[str, Any]]:
        """Return every user with the details the card shows."""
        users: list[dict[str, Any]] = []
        records = await self._hub.async_fetch_user_records()
        policies = await self._async_policies_by_user(
            [str(record["id"]) for record in records if record.get("id")]
        )
        for record in records:
            cards = [
                {"id": str(card.get("id") or ""), "token": str(card.get("token") or "")}
                for card in (record.get("nfc_cards") or [])
                if isinstance(card, dict) and card.get("token")
            ]
            users.append(
                {
                    "id": str(record["id"]),
                    "name": user_display_name(record) or str(record["id"]),
                    "first_name": str(record.get("first_name") or ""),
                    "last_name": str(record.get("last_name") or ""),
                    "email": str(record.get("user_email") or ""),
                    "employee_number": str(record.get("employee_number") or ""),
                    "status": str(record.get("status") or ""),
                    # A local UniFi OS account has a user name; a cloud account
                    # is identified by its mail address and has none. The name
                    # itself is a login and stays on the controller.
                    "account": "local"
                    if str(record.get("username") or "").strip()
                    else "cloud",
                    "has_pin": bool((record.get("pin_code") or {}).get("token")),
                    "nfc_cards": cards,
                    "policy_ids": policies.get(str(record["id"]), []),
                }
            )
        users.sort(key=lambda user: user["name"].lower())
        return users

    async def async_create_user(
        self,
        *,
        first_name: str,
        last_name: str,
        email: str | None = None,
        employee_number: str | None = None,
        access_policy_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a user and optionally give them their access policies."""
        user = await self._hub.async_create_user(
            first_name=first_name,
            last_name=last_name,
            email=email,
            employee_number=employee_number,
        )
        user_id = str(user["id"])
        if access_policy_ids:
            await self._hub.async_assign_access_policies(user_id, access_policy_ids)
        return {
            "user_id": user_id,
            "name": user_display_name(user) or f"{first_name} {last_name}".strip(),
        }

    async def async_update_user(self, user_id: str, fields: dict[str, Any]) -> None:
        """Change a user's details. Only the given fields are sent."""
        await self._hub.async_update_user(user_id, fields)

    async def async_delete_user(self, user_id: str) -> None:
        """Delete a user, insisting they were deactivated first.

        The controller rejects deleting an active user with a bare "Server
        system error", so the state is checked here to give a usable message —
        and because deactivating first should be a deliberate step, not
        something that happens silently behind a delete button.
        """
        user = await self._hub.async_get_user(user_id)
        if user is None:
            raise RuntimeError(f"No UniFi Access user with id {user_id}")
        if str(user.get("status") or "").upper() != USER_STATUS_DEACTIVATED:
            raise RuntimeError(
                f"'{user_display_name(user) or user_id}' must be deactivated "
                "before it can be deleted"
            )
        await self._hub.async_delete_user(user_id)

    # ------------------------------------------------------------------
    # PIN codes
    # ------------------------------------------------------------------

    async def async_pin_length(self) -> int | None:
        """Return how many digits a PIN has on this controller.

        Read from a PIN the controller generates, because the length is
        configured per reader and appears in no API response.
        """
        if self._pin_length is None:
            with contextlib.suppress(RuntimeError):
                self._pin_length = len(await self._hub.async_generate_pin())
        return self._pin_length

    async def async_set_pin(self, user_id: str, pin: str | None = None) -> str:
        """Set a user's PIN, generating one when none is given.

        Returns the PIN in plain text — the only moment it is knowable, since
        the user record holds nothing but a hash afterwards.
        """
        if pin is None:
            pin = await self._hub.async_generate_pin()
            self._pin_length = len(pin)
        else:
            validate_pin(pin, await self.async_pin_length())
        await self._hub.async_assign_user_pin(user_id, pin)
        return pin

    # ------------------------------------------------------------------
    # NFC enrollment
    # ------------------------------------------------------------------

    async def async_start_enrollment(
        self, *, user_id: str, device_id: str, force: bool = False
    ) -> None:
        """Open an enrollment session and watch it in the background.

        Returns as soon as the reader is armed; the result arrives through the
        enrollment state and the ``unifi_access_nfc_enrollment`` bus event.
        """
        if self._task is not None and not self._task.done():
            raise RuntimeError("An NFC enrollment is already running")

        user = await self._hub.async_get_user(user_id)
        if user is None:
            raise RuntimeError(f"No UniFi Access user with id {user_id}")
        reader = self._hub.readers.get(device_id)
        reader_name = reader.name if reader is not None else device_id

        session_id = await self._hub.async_start_nfc_session(device_id)
        self._session = {
            "session_id": session_id,
            "device_id": device_id,
            "user_id": user_id,
        }
        # Written down before the session is used: from here on the reader is
        # out of service, and only this record can release it after a restart.
        await self._store.async_save(self._session)

        self._deadline = time.monotonic() + NFC_ENROLL_TIMEOUT
        self._publish(
            ENROLL_WAITING,
            {
                "user_id": user_id,
                "user_name": user_display_name(user) or user_id,
                "reader_id": device_id,
                "reader_name": reader_name,
            },
        )
        # A background task of the config entry: it may run for a minute, and a
        # plain task would hold up a Home Assistant shutdown for that long.
        coro = self._async_run_enrollment(user_id, force)
        factory = self._hub.create_task
        self._task = (
            factory(coro)
            if factory is not None
            else self._hass.async_create_task(
                coro, f"unifi_access_nfc_enrollment_{self._entry_id}"
            )
        )

    async def async_cancel_enrollment(self) -> None:
        """Stop a running enrollment and release the reader."""
        if self._task is None or self._task.done():
            raise RuntimeError("No NFC enrollment is running")
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task

    async def _async_run_enrollment(self, user_id: str, force: bool) -> None:
        """Poll the session until a card appears, then assign it."""
        session_id = str((self._session or {}).get("session_id") or "")
        started = dict(self._detail)
        try:
            card = await self._async_await_card(session_id)
            if card is None:
                self._publish(ENROLL_TIMEOUT, started)
                return
            await self._async_assign_card(user_id, card, force)
        except asyncio.CancelledError:
            self._publish(ENROLL_CANCELLED, started)
            raise
        except Exception as err:
            # Whatever went wrong, the state has to reach the card and the
            # reader has to be released — so nothing escapes this handler.
            _LOGGER.exception("NFC enrollment failed")
            self._publish(ENROLL_FAILED, {**started, "error": str(err)})
        finally:
            await self._async_release_session(session_id)

    async def _async_await_card(self, session_id: str) -> dict[str, str] | None:
        """Poll for a card until one is presented or the time runs out."""
        while time.monotonic() < self._deadline:
            card = await self._hub.async_poll_nfc_session(session_id)
            if card is not None:
                return card
            await asyncio.sleep(NFC_POLL_INTERVAL)
        return None

    async def _async_assign_card(
        self, user_id: str, card: dict[str, str], force: bool
    ) -> None:
        """Assign a freshly read card, reporting a conflict by owner name."""
        token = card["token"]
        detail = {**self._detail, "card_id": card.get("card_id") or ""}

        existing = await self._hub.async_get_nfc_card(token)
        owner_id = str((existing or {}).get("user_id") or "")
        owner_name = user_display_name((existing or {}).get("user")) or owner_id
        # The token stays out of the published detail: taking the card over
        # re-reads it at the reader, so nothing needs it — and it would end up
        # on the event bus and in the recorder for nothing.
        conflict = {**detail, "owner_name": owner_name}
        if owner_id and owner_id == user_id:
            self._publish(ENROLL_ASSIGNED, detail)
            return
        if owner_id and not force:
            self._publish(ENROLL_CONFLICT, conflict)
            return

        try:
            await self._hub.async_assign_user_nfc(user_id, token, force=force)
        except ApiCodeError as err:
            if err.code == NFC_CARD_ASSIGNED_CODE:
                # The lookup missed it, or somebody assigned it in between.
                self._publish(ENROLL_CONFLICT, conflict)
                return
            raise
        self._publish(ENROLL_ASSIGNED, detail)

    async def _async_release_session(self, session_id: str) -> None:
        """Close the session so the reader serves the door again.

        The stored record is only dropped once the close actually succeeded —
        otherwise the next start has to try again, which is the whole point of
        writing it down.
        """
        self._session = None
        if not session_id:
            return
        try:
            await self._hub.async_close_nfc_session(session_id)
        except RuntimeError as err:
            _LOGGER.warning(
                "Could not close NFC enrollment session %s: %s", session_id, err
            )
            return
        # A cancellation here (shutdown) deliberately propagates with the record
        # still stored, so the next start releases the reader.
        await self._store.async_remove()

    # ------------------------------------------------------------------
    # Status, credentials, policies
    # ------------------------------------------------------------------

    async def async_set_status(self, user_id: str, active: bool) -> None:
        """Activate or deactivate a user."""
        await self._hub.async_set_user_status(
            user_id, USER_STATUS_ACTIVE if active else USER_STATUS_DEACTIVATED
        )

    async def async_remove_pin(self, user_id: str) -> None:
        """Remove a user's PIN code."""
        await self._hub.async_remove_user_pin(user_id)

    async def async_remove_card(self, user_id: str, token: str) -> None:
        """Unassign an NFC card from a user."""
        await self._hub.async_remove_user_nfc(user_id, token)

    async def async_list_policies(self) -> list[dict[str, Any]]:
        """Return the assignable access policies."""
        return await self._hub.async_fetch_access_policies()

    async def async_set_policies(self, user_id: str, policy_ids: list[str]) -> None:
        """Replace a user's access policies."""
        await self._hub.async_assign_access_policies(user_id, policy_ids)

    def enrollment_readers(self) -> list[dict[str, str]]:
        """Return the readers that can enroll a card."""
        return self._hub.enrollment_readers()
