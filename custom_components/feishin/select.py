"""Select entities for jumping to queue tracks, choosing move targets, and picking search results."""

from typing import Any

from homeassistant.components.select import SelectEntity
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
    """Register all Feishin select entities bound to the shared FeishinMediaPlayer."""
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FeishinQueueSelect(entry, player),
            FeishinQueueMoveSourceSelect(entry, player),
            FeishinQueueTargetSelect(entry, player),
            FeishinSearchResultsSelect(entry, player),
            FeishinPlaylistSelect(entry, player),
        ]
    )


class FeishinQueueSelect(SelectEntity):
    """Dropdown of queued tracks that immediately jumps playback when an option is chosen."""

    _attr_has_entity_name = True
    _attr_name = "Queue Track"
    _attr_icon = "mdi:playlist-play"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Queue Track select entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
        """Map numbered display labels ('1. Title — Artist') to queue uniqueIds."""
        mapping: dict[str, str] = {}
        for idx, item in enumerate(self._player._queue_items, start=1):
            uid = item.get("uniqueId")
            if not uid:
                continue
            title = item.get("name") or "Unknown Track"
            artist = item.get("artistName") or "Unknown Artist"
            label = f"{idx}. {title} — {artist}"
            mapping[label] = uid
        return mapping

    @property
    def available(self) -> bool:
        """Return True when the queue contains at least one track."""
        return len(self._player._queue_items) > 0

    @property
    def options(self) -> list[str]:
        """Return all formatted queue track labels, or a placeholder when empty."""
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
        """Return the label matching the currently playing queue item."""
        option_map = self._build_option_map()
        if not option_map:
            self._player._selected_queue_uid = None
            return "Queue is empty"

        active_uid = getattr(self._player, "_current_queue_uid", None)
        if active_uid:
            for label, uid in option_map.items():
                if uid == active_uid:
                    self._player._selected_queue_uid = uid
                    return label

        first_label = next(iter(option_map))
        self._player._selected_queue_uid = option_map[first_label]
        return first_label

    async def async_select_option(self, option: str) -> None:
        """Jump Feishin playback to the chosen queue track."""
        option_map = self._build_option_map()
        if option in option_map:
            uid = option_map[option]
            self._player._selected_queue_uid = uid
            self._player._current_queue_uid = uid
            self.async_write_ha_state()
            await self._player.async_play_from_queue(uid)

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh select state when player state updates."""
        self.async_write_ha_state()

class FeishinQueueMoveSourceSelect(SelectEntity):
    """Dropdown for picking which queued track to remove or reorder."""

    _attr_has_entity_name = True
    _attr_name = "Move Track Source"
    _attr_icon = "mdi:playlist-edit"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Move Track Source select entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_move_source"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
        """Map numbered display labels ('1. Title — Artist') to queue uniqueIds."""
        mapping: dict[str, str] = {}
        for idx, item in enumerate(self._player._queue_items, start=1):
            uid = item.get("uniqueId")
            if not uid:
                continue
            title = item.get("name") or "Unknown Track"
            artist = item.get("artistName") or "Unknown Artist"
            label = f"{idx}. {title} — {artist}"
            mapping[label] = uid
        return mapping

    @property
    def available(self) -> bool:
        """Return True when the queue contains at least one track."""
        return len(self._player._queue_items) > 0

    @property
    def options(self) -> list[str]:
        """Return all formatted queue track labels, or a placeholder when empty."""
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
        """Return the currently chosen source track, defaulting to the first non-playing item."""
        option_map = self._build_option_map()
        if not option_map:
            self._player._move_source_uid = None
            return "Queue is empty"

        source_uid = getattr(self._player, "_move_source_uid", None)
        if source_uid:
            for label, uid in option_map.items():
                if uid == source_uid:
                    return label

        active_uid = getattr(self._player, "_current_queue_uid", None)
        for label, uid in option_map.items():
            if uid != active_uid:
                self._player._move_source_uid = uid
                return label

        first_label = next(iter(option_map))
        self._player._move_source_uid = option_map[first_label]
        return first_label

    async def async_select_option(self, option: str) -> None:
        """Store the selected source track uniqueId and notify dependent buttons."""
        option_map = self._build_option_map()
        if option in option_map:
            self._player._move_source_uid = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh select state when player state updates."""
        self.async_write_ha_state()


class FeishinQueueTargetSelect(SelectEntity):
    """Dropdown for picking the destination track before which the source track will move."""

    _attr_has_entity_name = True
    _attr_name = "Move Track Target"
    _attr_icon = "mdi:target"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Move Track Target select entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_move_target"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
        """Map numbered display labels ('1. Title — Artist') to queue uniqueIds."""
        mapping: dict[str, str] = {}
        for idx, item in enumerate(self._player._queue_items, start=1):
            uid = item.get("uniqueId")
            if not uid:
                continue
            title = item.get("name") or "Unknown Track"
            artist = item.get("artistName") or "Unknown Artist"
            label = f"{idx}. {title} — {artist}"
            mapping[label] = uid
        return mapping

    @property
    def available(self) -> bool:
        """Return True when the queue has at least two tracks to reorder between."""
        return len(self._player._queue_items) > 1

    @property
    def options(self) -> list[str]:
        """Return all formatted queue track labels, or a placeholder when empty."""
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
        """Return the currently chosen target track, defaulting to the first queue item."""
        option_map = self._build_option_map()
        if not option_map:
            self._player._target_queue_uid = None
            return "Queue is empty"

        target_uid = getattr(self._player, "_target_queue_uid", None)
        if target_uid:
            for label, uid in option_map.items():
                if uid == target_uid:
                    return label

        first_label = next(iter(option_map))
        self._player._target_queue_uid = option_map[first_label]
        return first_label

    async def async_select_option(self, option: str) -> None:
        """Store the selected target track uniqueId and notify dependent buttons."""
        option_map = self._build_option_map()
        if option in option_map:
            self._player._target_queue_uid = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh select state when player state updates."""
        self.async_write_ha_state()

class FeishinSearchResultsSelect(SelectEntity):
    """Dropdown of albums, playlists, and tracks returned by the Search Library text entity."""

    _attr_has_entity_name = True
    _attr_name = "Search Results"
    _attr_icon = "mdi:music-box-multiple"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Search Results select entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_search_results_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
        """Format search items with media-type badges and map them to 'media_type:id' keys."""
        mapping: dict[str, str] = {}
        seen: dict[str, int] = {}
        for idx, item in enumerate(
            getattr(self._player, "_search_results", []), start=1
        ):
            item_id = item.get("id")
            if not item_id:
                continue
            media_type = item.get("_media_type", "track")
            if media_type == "album":
                name = item.get("name") or "Unknown Album"
                artist = item.get("albumArtistName") or "Unknown Artist"
                year = item.get("releaseYear")
                suffix = f" ({year})" if year else ""
                base_label = f"{idx}. [Album] {name} — {artist}{suffix}"
            elif media_type == "playlist":
                name = item.get("name") or "Unknown Playlist"
                song_count = item.get("songCount")
                suffix = (
                    f" ({song_count} tracks)"
                    if isinstance(song_count, int)
                    else ""
                )
                base_label = f"{idx}. [Playlist] {name}{suffix}"
            
            elif media_type == "radio":
                name = item.get("name") or "Unknown Station"
                base_label = f"{idx}. [Radio] {name}"

            else:
                title = item.get("name") or "Unknown Track"
                artist = item.get("artistName") or "Unknown Artist"
                album = item.get("album") or ""
                suffix = f" ({album})" if album else ""
                base_label = f"{idx}. [Track] {title} — {artist}{suffix}"

            count = seen.get(base_label, 0) + 1
            seen[base_label] = count
            label = base_label if count == 1 else f"{base_label} ({count})"
            mapping[label] = f"{media_type}:{item_id}"
        return mapping

    @property
    def available(self) -> bool:
        """Return True when at least one search result is buffered."""
        return len(getattr(self._player, "_search_results", [])) > 0

    @property
    def options(self) -> list[str]:
        """Return formatted search result labels, or a placeholder when empty."""
        opts = list(self._build_option_map().keys())
        return opts if opts else ["No search results"]

    @property
    def current_option(self) -> str | None:
        """Return the label matching _selected_search_id."""
        option_map = self._build_option_map()
        if not option_map:
            return "No search results"

        selected_id = getattr(self._player, "_selected_search_id", None)
        for label, item_key in option_map.items():
            if item_key == selected_id:
                return label

        first_label = next(iter(option_map))
        self._player._selected_search_id = option_map[first_label]
        return first_label

    async def async_select_option(self, option: str) -> None:
        """Update _selected_search_id and notify dependent buttons."""
        option_map = self._build_option_map()
        if option in option_map:
            self._player._selected_search_id = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh select state when player state updates."""
        self.async_write_ha_state()

class FeishinPlaylistSelect(SelectEntity):
    """Dropdown of Feishin playlists for adding the currently playing track."""

    _attr_has_entity_name = True
    _attr_name = "Target Playlist"
    _attr_icon = "mdi:playlist-music-outline"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        """Initialize the Target Playlist select entity."""
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_target_playlist_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
        """Map formatted playlist names to their Feishin playlist IDs."""
        mapping: dict[str, str] = {}
        seen: dict[str, int] = {}
        for pl in getattr(self._player, "_playlists", []):
            pl_id = pl.get("id")
            if not pl_id:
                continue
            name = pl.get("name") or "Unknown Playlist"
            song_count = pl.get("songCount")
            base_label = (
                f"{name} ({song_count} tracks)"
                if isinstance(song_count, int)
                else name
            )
            count = seen.get(base_label, 0) + 1
            seen[base_label] = count
            label = base_label if count == 1 else f"{base_label} ({count})"
            mapping[label] = pl_id
        return mapping

    @property
    def available(self) -> bool:
        """Return True when at least one playlist is available."""
        return len(getattr(self._player, "_playlists", [])) > 0

    @property
    def options(self) -> list[str]:
        """Return formatted playlist labels, or a placeholder when none exist."""
        opts = list(self._build_option_map().keys())
        return opts if opts else ["No playlists available"]

    @property
    def current_option(self) -> str | None:
        """Return the label matching _selected_playlist_id."""
        option_map = self._build_option_map()
        if not option_map:
            return "No playlists available"

        selected_id = getattr(self._player, "_selected_playlist_id", None)
        for label, pl_id in option_map.items():
            if pl_id == selected_id:
                return label

        first_label = next(iter(option_map))
        self._player._selected_playlist_id = option_map[first_label]
        return first_label

    async def async_select_option(self, option: str) -> None:
        """Store the selected destination playlist ID and notify dependent buttons."""
        option_map = self._build_option_map()
        if option in option_map:
            self._player._selected_playlist_id = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        """Subscribe to FeishinMediaPlayer state updates."""
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from FeishinMediaPlayer state updates."""
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        """Refresh select state when player state updates."""
        self.async_write_ha_state()
