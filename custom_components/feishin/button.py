from typing import Any

from homeassistant.components.button import ButtonEntity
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
    async_add_entities(
        [
            FeishinRemoveSelectedButton(entry, player),
            FeishinMoveBeforeTargetButton(entry, player),
            FeishinMoveToBottomButton(entry, player),
            FeishinPlaySelectedNextButton(entry, player),
            FeishinPlaySearchResultButton(entry, player),
            FeishinQueueSearchResultButton(entry, player),
        ]
    )

class FeishinRemoveSelectedButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Remove Selected Track"
    _attr_icon = "mdi:playlist-remove"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_remove_selected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        return len(self._player._queue_items) > 0

    async def async_press(self) -> None:
        uid = getattr(self._player, "_move_source_uid", None) or getattr(
            self._player, "_selected_queue_uid", None
        )
        if uid:
            await self._player.async_remove_from_queue(uid)

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

class FeishinMoveBeforeTargetButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Move Before Target"
    _attr_icon = "mdi:arrow-up-bold-box-outline"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_move_before_target"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        src = getattr(self._player, "_move_source_uid", None)
        dst = getattr(self._player, "_target_queue_uid", None)
        return bool(src and dst and src != dst)

    async def async_press(self) -> None:
        src = getattr(self._player, "_move_source_uid", None)
        dst = getattr(self._player, "_target_queue_uid", None)
        if src and dst and src != dst:
            await self._player.async_reorder_queue(src, dst, "top")

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

class FeishinMoveToBottomButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Move Track to Bottom"
    _attr_icon = "mdi:arrow-collapse-down"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_move_to_bottom"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        src = getattr(self._player, "_move_source_uid", None)
        items = self._player._queue_items
        return bool(src and len(items) > 1 and items[-1].get("uniqueId") != src)

    async def async_press(self) -> None:
        src = getattr(self._player, "_move_source_uid", None)
        if src:
            await self._player.async_move_queue_item_to_bottom(src)

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

class FeishinPlaySelectedNextButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Play Selected Track Next"
    _attr_icon = "mdi:playlist-star"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_play_selected_next"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        src = getattr(self._player, "_move_source_uid", None)
        cur = getattr(self._player, "_current_queue_uid", None)
        return bool(src and cur and src != cur)

    async def async_press(self) -> None:
        src = getattr(self._player, "_move_source_uid", None)
        if src:
            await self._player.async_move_queue_item_next(src)

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

class FeishinPlaySearchResultButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Play Search Result"
    _attr_icon = "mdi:play"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_play_search_result"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        return bool(getattr(self._player, "_selected_search_id", None))

    async def async_press(self) -> None:
        track_id = getattr(self._player, "_selected_search_id", None)
        if track_id:
            await self._player.async_feishin_play_media(
                media_type="track",
                media_id=track_id,
                play_type="now",
            )

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()

class FeishinQueueSearchResultButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Queue Search Result"
    _attr_icon = "mdi:playlist-plus"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_search_result"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        return bool(getattr(self._player, "_selected_search_id", None))

    async def async_press(self) -> None:
        track_id = getattr(self._player, "_selected_search_id", None)
        if track_id:
            await self._player.async_feishin_play_media(
                media_type="track",
                media_id=track_id,
                play_type="last",
            )

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()
