from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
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
    async_add_entities([FeishinRatingNumber(entry, player)])


class FeishinRatingNumber(NumberEntity):
    _attr_has_entity_name = True
    _attr_name = "Rating"
    _attr_native_min_value = 0
    _attr_native_max_value = 5
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_rating"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        return self._player.has_track_loaded

    @property
    def native_value(self) -> int:
        return self._player.rating

    @property
    def icon(self) -> str:
        return "mdi:star" if self.native_value > 0 else "mdi:star-outline"

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        await self._player.async_set_rating(int(value))
