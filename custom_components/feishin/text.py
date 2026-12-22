"""Text input entity for searching Feishin's library from dashboards or automations."""

from typing import Any

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Register the FeishinSearchText entity bound to the shared FeishinMediaPlayer."""
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([FeishinSearchText(entry, player)])

class FeishinSearchText(TextEntity):
    """Text entity that queries Feishin and populates the Search Results select entity."""

    _attr_has_entity_name = True
    _attr_name = "Search Library"
    _attr_icon = "mdi:magnify"
    _attr_native_max = 100

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Search Library text entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_search_text"
        self._attr_native_value = ""
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    async def async_set_value(self, value: str) -> None:
        """Update the displayed search string and trigger a library search on Feishin."""
        self._attr_native_value = value
        self.async_write_ha_state()
        await self._player.async_search_tracks(value)