from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([FeishinFavoriteSwitch(entry, player)])


class FeishinFavoriteSwitch(SwitchEntity):
    _attr_has_entity_name = True
    _attr_name = "Favorite"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_favorite"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        return self._player.has_track_loaded

    @property
    def is_on(self) -> bool:
        return self._player.is_favorite

    @property
    def icon(self) -> str:
        return "mdi:heart" if self.is_on else "mdi:heart-outline"

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._player.async_set_favorite(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._player.async_set_favorite(False)
