"""Config flow for the Luckfox PicoKVM integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlparse

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import PicoKVMClient, normalize_base_url
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_VERIFY_SSL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .exceptions import (
    PicoKVMAuthError,
    PicoKVMConnectionError,
    PicoKVMRpcError,
)

_LOGGER = logging.getLogger(__name__)


async def _async_validate_connection(
    url: str,
    password: str | None,
    verify_ssl: bool,
) -> tuple[str, str]:
    """Validate credentials and connectivity, returning ``(normalized_url, device_id)``."""
    normalized = normalize_base_url(url)
    client = PicoKVMClient(
        normalized,
        password=password or None,
        verify_ssl=verify_ssl,
    )
    try:
        if password:
            await client.async_login()
        if not await client.async_ping():
            raise PicoKVMConnectionError("Device did not respond with pong")
        device_id = await client.async_get_device_id()
    finally:
        await client.async_close()
    return normalized, device_id


def _build_user_schema(defaults: Mapping[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_URL, default=defaults.get(CONF_URL, "http://")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            vol.Optional(
                CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Optional(
                CONF_VERIFY_SSL,
                default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            ): BooleanSelector(),
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=MAX_SCAN_INTERVAL,
                    step=1,
                    unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )
            ),
        }
    )


class PicoKVMConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Luckfox PicoKVM."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            url = user_input[CONF_URL]
            password = user_input.get(CONF_PASSWORD) or ""
            verify_ssl = bool(user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
            scan_interval = int(
                user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            )

            try:
                normalized_url, device_id = await _async_validate_connection(
                    url, password, verify_ssl
                )
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            except PicoKVMAuthError:
                errors["base"] = "invalid_auth"
            except (PicoKVMConnectionError, PicoKVMRpcError):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during PicoKVM config flow")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured(
                    updates={
                        CONF_URL: normalized_url,
                        CONF_PASSWORD: password,
                        CONF_VERIFY_SSL: verify_ssl,
                    }
                )
                host = urlparse(normalized_url).hostname or device_id
                return self.async_create_entry(
                    title=f"PicoKVM ({host})",
                    data={
                        CONF_URL: normalized_url,
                        CONF_PASSWORD: password,
                        CONF_VERIFY_SSL: verify_ssl,
                    },
                    options={
                        CONF_SCAN_INTERVAL: scan_interval,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_build_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when the device password changes."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm new password during re-authentication."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            password = user_input.get(CONF_PASSWORD) or ""
            try:
                await _async_validate_connection(
                    reauth_entry.data[CONF_URL],
                    password,
                    bool(reauth_entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)),
                )
            except PicoKVMAuthError:
                errors["base"] = "invalid_auth"
            except (PicoKVMConnectionError, PicoKVMRpcError):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during PicoKVM reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_PASSWORD: password},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_PASSWORD, default=""): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"url": reauth_entry.data[CONF_URL]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of an existing entry."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            url = user_input[CONF_URL]
            password = user_input.get(CONF_PASSWORD) or ""
            verify_ssl = bool(user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
            scan_interval = int(
                user_input.get(
                    CONF_SCAN_INTERVAL,
                    reconfigure_entry.options.get(
                        CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                    ),
                )
            )
            try:
                normalized_url, device_id = await _async_validate_connection(
                    url, password, verify_ssl
                )
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            except PicoKVMAuthError:
                errors["base"] = "invalid_auth"
            except (PicoKVMConnectionError, PicoKVMRpcError):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during PicoKVM reconfigure")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data_updates={
                        CONF_URL: normalized_url,
                        CONF_PASSWORD: password,
                        CONF_VERIFY_SSL: verify_ssl,
                    },
                    options={CONF_SCAN_INTERVAL: scan_interval},
                )

        defaults = {
            CONF_URL: reconfigure_entry.data.get(CONF_URL, ""),
            CONF_PASSWORD: reconfigure_entry.data.get(CONF_PASSWORD, ""),
            CONF_VERIFY_SSL: reconfigure_entry.data.get(
                CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL
            ),
            CONF_SCAN_INTERVAL: reconfigure_entry.options.get(
                CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
            ),
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_build_user_schema(user_input or defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return PicoKVMOptionsFlow()


class PicoKVMOptionsFlow(OptionsFlow):
    """Handle options for Luckfox PicoKVM."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage polling options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                },
            )

        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=MAX_SCAN_INTERVAL,
                            step=1,
                            unit_of_measurement="s",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
        )
