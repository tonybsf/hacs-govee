"""The Govee integration."""
from functools import partial
import logging
import ssl
from unittest.mock import patch

import certifi
from govee_api_laggat import Govee
from govee_api_laggat import api as govee_api_module
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN
from .learning_storage import GoveeLearningStorage

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = vol.Schema({DOMAIN: vol.Schema({})}, extra=vol.ALLOW_EXTRA)

# supported platforms
PLATFORMS = ["light"]


def setup(hass, config):
    """This setup does nothing, we use the async setup."""
    hass.states.set("govee.state", "setup called")
    return True


async def async_setup(hass: HomeAssistant, config: dict):
    """Set up the Govee component."""
    hass.states.async_set("govee.state", "async_setup called")
    hass.data[DOMAIN] = {}
    return True


class _PrebuiltSslContextModule:
    """Stand-in for the `ssl` module that hands out a pre-built context.

    Everything except create_default_context is forwarded to the real module.
    """

    def __init__(self, context: ssl.SSLContext):
        self._context = context

    def create_default_context(self, *args, **kwargs):
        return self._context

    def __getattr__(self, name):
        return getattr(ssl, name)


async def _async_create_hub(hass: HomeAssistant, api_key: str) -> Govee:
    """Create the Govee hub without blocking the event loop.

    govee_api_laggat builds its SSL context (loading the certifi CA bundle from
    disk) synchronously inside GoveeApi.__aenter__. Build it in the executor and
    patch only the library's own reference to `ssl` while the hub is created.
    """
    context = await hass.async_add_executor_job(
        partial(ssl.create_default_context, cafile=certifi.where())
    )
    with patch.object(govee_api_module, "ssl", _PrebuiltSslContextModule(context)):
        return await Govee.create(
            api_key, learning_storage=GoveeLearningStorage(hass)
        )


def is_online(online: bool):
    """Log online/offline change."""
    msg = "API is offline."
    if online:
        msg = "API is back online."
    _LOGGER.warning(msg)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up Govee from a config entry."""

    # get vars from ConfigFlow/OptionsFlow
    config = entry.data
    options = entry.options
    api_key = options.get(CONF_API_KEY, config.get(CONF_API_KEY, ""))

    # Setup connection with devices/cloud
    hub = await _async_create_hub(hass, api_key)
    # keep reference for disposing
    hass.data[DOMAIN] = {}
    hass.data[DOMAIN]["hub"] = hub

    # inform when api is offline/online
    hub.events.online += is_online

    # Verify that passed in configuration works
    _, err = await hub.get_devices()
    if err:
        # Don't sleep out a rate limit here - that would stall Home Assistant
        # startup. ConfigEntryNotReady makes HA retry setup with backoff.
        hass.data[DOMAIN].pop("hub", None)
        await hub.close()
        raise ConfigEntryNotReady(f"Could not connect to Govee API: {err}")

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hub = hass.data[DOMAIN].pop("hub", None)
        if hub:
            await hub.close()
    return unload_ok
