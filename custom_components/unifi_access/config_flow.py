"""Config flow for Unifi Access integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import ssl
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import ssl as ssl_util
from unifi_access_api import (
    ApiAuthError,
    ApiConnectionError,
    ApiSSLError,
    UnifiAccessApiClient,
)
import voluptuous as vol

from .const import (
    CONF_POPUPS,
    CONF_USER_MANAGEMENT,
    DOMAIN,
    POPUP_CAMERA,
    POPUP_ENTITIES,
    POPUP_GUARDS,
    POPUP_MAX_ENTITIES,
    POPUP_ON_DENIED,
    POPUP_ON_DOORBELL,
    POPUP_ON_GRANTED,
    POPUP_TIMEOUT,
    POPUP_TIMEOUT_DEFAULT,
    POPUP_TIMEOUT_MAX,
    POPUP_TIMEOUT_MIN,
    POPUP_USERS,
)

# An options flow of this class makes Home Assistant reload the entry itself
# once the flow ends with changed options. An entry that reloads that way must
# not also carry an update listener: the two together reload twice and can race,
# which Home Assistant rejects outright from 2026.12. ``OPTIONS_FLOW_RELOADS``
# tells the setup which of the two mechanisms applies; the class exists from
# HA 2025.8, and older cores keep the listener.
try:
    from homeassistant.config_entries import OptionsFlowWithReload

    _OPTIONS_FLOW_BASE: type[OptionsFlow] = OptionsFlowWithReload
    OPTIONS_FLOW_RELOADS = True
except ImportError:
    _OPTIONS_FLOW_BASE = OptionsFlow
    OPTIONS_FLOW_RELOADS = False

_LOGGER = logging.getLogger(__name__)

# The API token opens every door this controller knows, so it is entered and
# re-displayed as a password rather than as readable text.
API_TOKEN_SELECTOR = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off")
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required("host"): str,
        vol.Required("api_token"): API_TOKEN_SELECTOR,
        vol.Required("verify_ssl", default=False): bool,
        vol.Required("use_polling", default=False): bool,
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect."""
    session = async_get_clientsession(hass, verify_ssl=data["verify_ssl"])
    # ``False`` rather than ``None``: given no context the client builds its own,
    # and that loads the certificate store from disk on the event loop. The same
    # value is used when the entry is set up.
    ssl_context: ssl.SSLContext | bool = False
    if data["verify_ssl"]:
        # Building the context loads certificates from disk, which must not
        # block the event loop.
        ssl_context = await hass.async_add_executor_job(ssl_util.client_context)
    client = UnifiAccessApiClient(
        host=data["host"],
        api_token=data["api_token"],
        session=session,
        verify_ssl=data["verify_ssl"],
        ssl_context=ssl_context,
    )
    try:
        await client.authenticate()
    except ApiAuthError as err:
        raise InvalidApiKeyError from err
    except ApiSSLError as err:
        raise SSLVerificationError from err
    except ApiConnectionError as err:
        raise CannotConnectError from err

    return {"title": "Unifi Access Doors"}


class UnifiAccessOptionsFlow(_OPTIONS_FLOW_BASE):
    """Options for an existing Unifi Access entry.

    User management lives here rather than in the setup step: it is a decision
    about what this installation may do, not about how to reach the controller,
    and flipping it must not mean re-entering the API token.

    Popups are configured **per door**, behind a door picker. A single global
    setting would be useless on a site with more than one door hub, where an
    event at one door has no business appearing on a tablet next to another.
    """

    def __init__(self) -> None:
        """Initialize the flow."""
        self._door_id: str = ""

    def _doors(self) -> dict[str, str]:
        """Return the doors of this entry as ``{id: name}``."""
        data = getattr(self.config_entry, "runtime_data", None)
        if data is None:
            return {}
        return {door.id: door.name for door in data.hub.doors.values()}

    def _stored(self, key: str, default: Any) -> Any:
        """Return a stored option."""
        return self.config_entry.options.get(key, default)

    def _save(self, changed: dict[str, Any]) -> ConfigFlowResult:
        """Store the changed options, keeping everything else untouched.

        ``async_create_entry`` replaces the whole options mapping, so the other
        settings have to be carried over explicitly.
        """
        return self.async_create_entry(data={**self.config_entry.options, **changed})

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer the two topics."""
        return self.async_show_menu(step_id="init", menu_options=["general", "popup"])

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Settings that apply to the whole controller."""
        if user_input is not None:
            return self._save({CONF_USER_MANAGEMENT: user_input[CONF_USER_MANAGEMENT]})

        return self.async_show_form(
            step_id="general",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USER_MANAGEMENT,
                        default=self._stored(CONF_USER_MANAGEMENT, False),
                    ): bool,
                }
            ),
        )

    async def async_step_popup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the door whose popup is being configured."""
        doors = self._doors()
        if not doors:
            return self.async_abort(reason="no_doors")

        if user_input is not None:
            self._door_id = user_input["door"]
            return await self.async_step_popup_door()

        return self.async_show_form(
            step_id="popup",
            data_schema=vol.Schema(
                {
                    vol.Required("door"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=door_id, label=name)
                                for door_id, name in sorted(
                                    doors.items(), key=lambda item: item[1].lower()
                                )
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
        )

    async def async_step_popup_door(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure the popup of the door picked in the previous step."""
        doors = self._doors()
        popups = dict(self._stored(CONF_POPUPS, {}))
        current: dict[str, Any] = dict(popups.get(self._door_id) or {})
        errors: dict[str, str] = {}

        if user_input is not None:
            entities = user_input.get(POPUP_ENTITIES) or []
            if len(entities) > POPUP_MAX_ENTITIES:
                errors[POPUP_ENTITIES] = "too_many_entities"
            else:
                popups[self._door_id] = {
                    POPUP_ON_DOORBELL: user_input[POPUP_ON_DOORBELL],
                    POPUP_ON_DENIED: user_input[POPUP_ON_DENIED],
                    POPUP_ON_GRANTED: user_input[POPUP_ON_GRANTED],
                    # A field the form did not offer — no recipients reported
                    # yet, say — must not silently clear what was stored.
                    POPUP_GUARDS: user_input.get(
                        POPUP_GUARDS, current.get(POPUP_GUARDS, [])
                    ),
                    POPUP_USERS: user_input.get(
                        POPUP_USERS, current.get(POPUP_USERS, [])
                    ),
                    POPUP_CAMERA: user_input.get(POPUP_CAMERA, ""),
                    POPUP_ENTITIES: entities,
                    POPUP_TIMEOUT: int(user_input[POPUP_TIMEOUT]),
                }
                # Doors that no longer exist must not keep a configuration
                # nobody can reach any more.
                return self._save(
                    {
                        CONF_POPUPS: {
                            door_id: config
                            for door_id, config in popups.items()
                            if door_id in doors
                        }
                    }
                )
            current = dict(user_input)

        return self.async_show_form(
            step_id="popup_door",
            data_schema=await self._popup_schema(current),
            errors=errors,
            description_placeholders={"door": doors.get(self._door_id, self._door_id)},
        )

    async def _popup_schema(self, current: dict[str, Any]) -> vol.Schema:
        """Build the popup form for the selected door.

        The recipient and user choices are filled at runtime — Home Assistant
        has no selector for its own users, and the doorbell recipients are only
        known once the controller has reported them.
        """
        fields: dict[Any, Any] = {
            vol.Required(
                POPUP_ON_DOORBELL, default=current.get(POPUP_ON_DOORBELL, False)
            ): bool,
            vol.Required(
                POPUP_ON_DENIED, default=current.get(POPUP_ON_DENIED, False)
            ): bool,
            vol.Required(
                POPUP_ON_GRANTED, default=current.get(POPUP_ON_GRANTED, False)
            ): bool,
        }

        guards = self._guard_options()
        if guards:
            fields[
                vol.Optional(POPUP_GUARDS, default=current.get(POPUP_GUARDS, []))
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=guards, multiple=True, mode=SelectSelectorMode.LIST
                )
            )

        users = await self._user_options()
        if users:
            fields[vol.Optional(POPUP_USERS, default=current.get(POPUP_USERS, []))] = (
                SelectSelector(
                    SelectSelectorConfig(
                        options=users, multiple=True, mode=SelectSelectorMode.LIST
                    )
                )
            )

        # A live camera replaces the captured snapshot. Left empty, the popup
        # shows the snapshot the reader took, as before. Offered as a suggested
        # value rather than a default: an entity picker cannot be pre-filled
        # with an empty string, that is not a valid entity id.
        fields[
            vol.Optional(
                POPUP_CAMERA,
                description={"suggested_value": current.get(POPUP_CAMERA) or None},
            )
        ] = EntitySelector(EntitySelectorConfig(domain="camera"))
        fields[
            vol.Optional(POPUP_ENTITIES, default=current.get(POPUP_ENTITIES, []))
        ] = EntitySelector(EntitySelectorConfig(multiple=True))
        fields[
            vol.Required(
                POPUP_TIMEOUT,
                default=current.get(POPUP_TIMEOUT, POPUP_TIMEOUT_DEFAULT),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=POPUP_TIMEOUT_MIN,
                max=POPUP_TIMEOUT_MAX,
                step=5,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
        return vol.Schema(fields)

    def _guard_options(self) -> list[SelectOptionDict]:
        """Return the doorbell recipients this door reports."""
        data = getattr(self.config_entry, "runtime_data", None)
        if data is None:
            return []
        hub = data.hub
        return [
            SelectOptionDict(value=guard_id, label=hub.guard_name(guard_id) or guard_id)
            for guard_id in hub.door_guards.get(self._door_id, [])
        ]

    async def _user_options(self) -> list[SelectOptionDict]:
        """Return the Home Assistant accounts a popup can be limited to."""
        users = await self.hass.auth.async_get_users()
        return [
            SelectOptionDict(value=user.id, label=user.name or user.id)
            for user in sorted(users, key=lambda item: (item.name or "").lower())
            if user.is_active and not user.system_generated
        ]


class UnifiAccessConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Unifi Access."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> UnifiAccessOptionsFlow:
        """Return the options flow for this entry."""
        return UnifiAccessOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input["host"])
            self._abort_if_unique_id_configured()
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidApiKeyError:
                errors["base"] = "invalid_api_key"
            except SSLVerificationError:
                errors["base"] = "ssl_error"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when the API token is invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm re-authentication with a new API token."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            data = {**reauth_entry.data, "api_token": user_input["api_token"]}
            try:
                await validate_input(self.hass, data)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidApiKeyError:
                errors["base"] = "invalid_api_key"
            except SSLVerificationError:
                errors["base"] = "ssl_error"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(reauth_entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required("api_token"): API_TOKEN_SELECTOR}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the integration."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            data = {**reconfigure_entry.data, **user_input}
            try:
                await validate_input(self.hass, data)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidApiKeyError:
                errors["base"] = "invalid_api_key"
            except SSLVerificationError:
                errors["base"] = "ssl_error"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(reconfigure_entry, data=data)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required("host", default=reconfigure_entry.data["host"]): str,
                    vol.Required(
                        "api_token", default=reconfigure_entry.data["api_token"]
                    ): API_TOKEN_SELECTOR,
                    vol.Required(
                        "verify_ssl",
                        default=reconfigure_entry.data["verify_ssl"],
                    ): bool,
                    vol.Required(
                        "use_polling",
                        default=reconfigure_entry.data["use_polling"],
                    ): bool,
                }
            ),
            errors=errors,
        )


class CannotConnectError(HomeAssistantError):
    """Error to indicate we cannot connect."""


class SSLVerificationError(HomeAssistantError):
    """Error to indicate there is failed SSL certificate verification."""


class InvalidApiKeyError(HomeAssistantError):
    """Error to indicate there is invalid auth."""
