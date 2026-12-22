"""Button entities for queue manipulation and playing/queueing search results."""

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
    """Register all Feishin button entities bound to the shared FeishinMediaPlayer."""
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FeishinRemoveSelectedButton(entry, player),
            FeishinClearQueueButton(entry, player),
            FeishinTrackRadioButton(entry, player),
            FeishinAddToPlaylistButton(entry, player),
            FeishinMoveBeforeTargetButton(entry, player),
            FeishinMoveToBottomButton(entry, player),
            FeishinPlaySearchResultButton(entry, player),
            FeishinQueueSearchResultButton(entry, player),
            FeishinAddSearchResultToPlaylistButton(entry, player),
        ]
    )

class FeishinRemoveSelectedButton(ButtonEntity):
    """Remove the track selected in Move Track Source (or Queue Track) from the queue."""

    _attr_has_entity_name = True
    _attr_name = "Remove Selected Track"
    _attr_icon = "mdi:playlist-remove"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Remove Selected Track button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_remove_selected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when the queue contains at least one track."""
        return len(self._player._queue_items) > 0

    async def async_press(self) -> None:
        """Send remove-from-queue for the selected source or queue track."""
        uid = getattr(self._player, "_move_source_uid", None) or getattr(
            self._player, "_selected_queue_uid", None
        )
        if uid:
            await self._player.async_remove_from_queue(uid)

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinClearQueueButton(ButtonEntity):
    """Clear all tracks from the active Feishin playback queue."""

    _attr_has_entity_name = True
    _attr_name = "Clear Queue"
    _attr_icon = "mdi:notification-clear-all"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Clear Queue button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_clear_queue"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when the queue contains at least one track."""
        return len(self._player._queue_items) > 0

    async def async_press(self) -> None:
        """Clear the Feishin queue and await operation-ack confirmation."""
        await self._player.async_clear_playlist()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinTrackRadioButton(ButtonEntity):
    """Start an instant track radio mix seeded from the currently playing track."""

    _attr_has_entity_name = True
    _attr_name = "Start Track Radio"
    _attr_icon = "mdi:radio-tower"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Start Track Radio button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_track_radio"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when an active track is loaded in Feishin."""
        return self._player.has_track_loaded

    async def async_press(self) -> None:
        """Start track radio from the active song and await operation-ack confirmation."""
        await self._player.async_play_track_radio()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinAddToPlaylistButton(ButtonEntity):
    """Add the currently playing track to the playlist selected in Target Playlist."""

    _attr_has_entity_name = True
    _attr_name = "Add Track to Playlist"
    _attr_icon = "mdi:playlist-plus"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Add Track to Playlist button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_add_to_playlist"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when both a track is loaded and a target playlist is selected."""
        return bool(
            self._player.has_track_loaded
            and getattr(self._player, "_selected_playlist_id", None)
        )

    async def async_press(self) -> None:
        """Add the active track to the selected playlist and await confirmation."""
        await self._player.async_add_current_track_to_playlist()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinMoveBeforeTargetButton(ButtonEntity):
    """Move the Move Track Source item directly above the Move Track Target item."""

    _attr_has_entity_name = True
    _attr_name = "Move Before Target"
    _attr_icon = "mdi:arrow-up-bold-box-outline"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Move Before Target button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_move_before_target"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when distinct source and target queue tracks are selected."""
        src = getattr(self._player, "_move_source_uid", None)
        dst = getattr(self._player, "_target_queue_uid", None)
        return bool(src and dst and src != dst)

    async def async_press(self) -> None:
        """Reorder the source track before the target track without disrupting playback."""
        src = getattr(self._player, "_move_source_uid", None)
        dst = getattr(self._player, "_target_queue_uid", None)
        if src and dst and src != dst:
            await self._player.async_reorder_queue(src, dst, "top")

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()


class FeishinMoveToBottomButton(ButtonEntity):
    """Move the Move Track Source item to the very end of the queue."""

    _attr_has_entity_name = True
    _attr_name = "Move Track to Bottom"
    _attr_icon = "mdi:arrow-collapse-down"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Move Track to Bottom button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_move_to_bottom"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when the source track is not already the last item in the queue."""
        src = getattr(self._player, "_move_source_uid", None)
        items = self._player._queue_items
        return bool(src and len(items) > 1 and items[-1].get("uniqueId") != src)

    async def async_press(self) -> None:
        """Reorder the source track to the bottom of the queue."""
        src = getattr(self._player, "_move_source_uid", None)
        if src:
            await self._player.async_move_queue_item_to_bottom(src)

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinPlaySearchResultButton(ButtonEntity):
    """Immediately play the album, playlist, or track chosen in Search Results."""

    _attr_has_entity_name = True
    _attr_name = "Play Search Result"
    _attr_icon = "mdi:play"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Play Search Result button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_play_search_result"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when a search result is currently selected."""
        return bool(getattr(self._player, "_selected_search_id", None))

    async def async_press(self) -> None:
        """Parse 'media_type:id' from _selected_search_id and play it immediately."""
        selected = getattr(self._player, "_selected_search_id", None)
        if selected:
            media_type, _, media_id = selected.partition(":")
            if not media_id:
                media_type, media_id = "track", selected
            await self._player.async_feishin_play_media(
                media_type=media_type,
                media_id=media_id,
                play_type="now",
            )

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()


class FeishinQueueSearchResultButton(ButtonEntity):
    """Append the album, playlist, or track chosen in Search Results to the end of the queue."""

    _attr_has_entity_name = True
    _attr_name = "Queue Search Result"
    _attr_icon = "mdi:playlist-plus"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Queue Search Result button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_search_result"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    @property
    def available(self) -> bool:
        """Return True when a search result is currently selected."""
        return bool(getattr(self._player, "_selected_search_id", None))

    async def async_press(self) -> None:
        """Parse 'media_type:id' from _selected_search_id and enqueue it at the end."""
        selected = getattr(self._player, "_selected_search_id", None)
        if selected:
            media_type, _, media_id = selected.partition(":")
            if not media_id:
                media_type, media_id = "track", selected
            await self._player.async_feishin_play_media(
                media_type=media_type,
                media_id=media_id,
                play_type="last",
            )

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()

class FeishinAddSearchResultToPlaylistButton(ButtonEntity):
    """Add the track selected in Search Results to the playlist chosen in Target Playlist."""

    _attr_has_entity_name = True
    _attr_name = "Add Search Result to Playlist"
    _attr_icon = "mdi:playlist-plus"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Add Search Result to Playlist button."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_add_search_result_to_playlist"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _selected_track_id(self) -> str | None:
        """Return the track ID if Search Results currently has a track selected."""
        selected = getattr(self._player, "_selected_search_id", None)
        if not selected:
            return None
        media_type, _, media_id = selected.partition(":")
        if not media_id:
            return selected
        return media_id if media_type == "track" else None

    @property
    def available(self) -> bool:
        """Return True when a searched track and a target playlist are both selected."""
        return bool(
            self._selected_track_id()
            and getattr(self._player, "_selected_playlist_id", None)
        )

    async def async_press(self) -> None:
        """Add the selected search result track to the chosen target playlist."""
        track_id = self._selected_track_id()
        if track_id:
            await self._player.async_add_current_track_to_playlist(
                song_id=track_id
            )

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh button availability when player state updates."""
        self.async_write_ha_state()
