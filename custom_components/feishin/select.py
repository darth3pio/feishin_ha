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
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FeishinQueueSelect(entry, player),
            FeishinQueueMoveSourceSelect(entry, player),
            FeishinQueueTargetSelect(entry, player),
            FeishinSearchResultsSelect(entry, player),
        ]
    )


class FeishinQueueSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_name = "Queue Track"
    _attr_icon = "mdi:playlist-play"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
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
        return len(self._player._queue_items) > 0

    @property
    def options(self) -> list[str]:
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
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
        option_map = self._build_option_map()
        if option in option_map:
            uid = option_map[option]
            self._player._selected_queue_uid = uid
            self._player._current_queue_uid = uid
            self.async_write_ha_state()
            await self._player.async_play_from_queue(uid)

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()


class FeishinQueueMoveSourceSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_name = "Move Track Source"
    _attr_icon = "mdi:playlist-edit"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_move_source"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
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
        return len(self._player._queue_items) > 0

    @property
    def options(self) -> list[str]:
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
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
        option_map = self._build_option_map()
        if option in option_map:
            self._player._move_source_uid = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()


class FeishinQueueTargetSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_name = "Move Track Target"
    _attr_icon = "mdi:target"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_queue_move_target"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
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
        return len(self._player._queue_items) > 1

    @property
    def options(self) -> list[str]:
        opts = list(self._build_option_map().keys())
        return opts if opts else ["Queue is empty"]

    @property
    def current_option(self) -> str | None:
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
        option_map = self._build_option_map()
        if option in option_map:
            self._player._target_queue_uid = option_map[option]
            self._player._notify_state_updated()

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()


class FeishinSearchResultsSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_name = "Search Results"
    _attr_icon = "mdi:music-box-multiple"

    def __init__(self, entry: ConfigEntry, player: Any) -> None:
        self._player = player
        self._attr_unique_id = f"{entry.entry_id}_search_results_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    def _build_option_map(self) -> dict[str, str]:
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
        return len(getattr(self._player, "_search_results", [])) > 0

    @property
    def options(self) -> list[str]:
        opts = list(self._build_option_map().keys())
        return opts if opts else ["No search results"]

    @property
    def current_option(self) -> str | None:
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
        option_map = self._build_option_map()
        if option in option_map:
            self._player._selected_search_id = option_map[option]
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._player.register_listener(self._handle_player_update)

    async def async_will_remove_from_hass(self) -> None:
        self._player.unregister_listener(self._handle_player_update)

    @callback
    def _handle_player_update(self) -> None:
        self.async_write_ha_state()
