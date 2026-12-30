"""Sensor entity exposing Feishin's queue length, current index, next track, and track list."""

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
    """Register the FeishinQueueSensor entity bound to the shared FeishinMediaPlayer."""
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([FeishinQueueSensor(entry, player)])

class FeishinQueueSensor(SensorEntity):
    """Sensor reporting the number of queued tracks and full queue item metadata."""

    _attr_has_entity_name = True
    _attr_name = "Queue"
    _attr_icon = "mdi:playlist-music"
    _attr_native_unit_of_measurement = "tracks"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Queue sensor entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def native_value(self) -> int:
        """Return the total count of tracks currently in Feishin's queue."""
        return len(self._player._queue_items)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the 1-based queue index, upcoming track label, and structured item list."""
        return {
            "queue_index": self._player._queue_index,
            "next_track": self._player._next_track,
            "items": [
                {
                    "title": item.get("name"),
                    "artist": item.get("artistName"),
                    "album": item.get("album"),
                    "unique_id": item.get("uniqueId"),
                    "image_url": item.get("imageUrl"),
                }
                for item in self._player._queue_items
            ],
        }

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh sensor state when player state updates."""
        self.async_write_ha_state()