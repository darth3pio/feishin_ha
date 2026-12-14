from typing import Any

from homeassistant.components.sensor import SensorEntity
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
    async_add_entities([FeishinQueueSensor(entry, player)])


class FeishinQueueSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Queue"
    _attr_icon = "mdi:playlist-music"
    _attr_native_unit_of_measurement = "tracks"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def native_value(self) -> int:
        return len(self._player._queue_items)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "queue_index": self._player._queue_index,
            "next_track": self._player._next_track,
            "items": [
                {
                    "title": item.get("name"),
                    "artist": item.get("artistName"),
                    "album": item.get("album"),
                    "unique_id": item.get("uniqueId"),
                }
                for item in self._player._queue_items
            ],
        }

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()
