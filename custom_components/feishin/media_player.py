"""Core WebSocket client, media player entity, and service handlers for Feishin."""

import asyncio
import base64
import json
import logging
import time
import uuid
from collections.abc import Callable
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.components.media_player import (BrowseMedia, MediaClass,
                                                   MediaPlayerEnqueue,
                                                   MediaPlayerEntity,
                                                   MediaPlayerEntityFeature,
                                                   MediaPlayerState, MediaType,
                                                   RepeatMode, SearchMedia,
                                                   SearchMediaQuery)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.SHUFFLE_SET
    | MediaPlayerEntityFeature.REPEAT_SET
    | MediaPlayerEntityFeature.SEEK
    | MediaPlayerEntityFeature.BROWSE_MEDIA
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.MEDIA_ENQUEUE
    | MediaPlayerEntityFeature.SEARCH_MEDIA
    | MediaPlayerEntityFeature.CLEAR_PLAYLIST
)

FEISHIN_TO_HA_REPEAT = {
    "all": RepeatMode.ALL,
    "one": RepeatMode.ONE,
    "none": RepeatMode.OFF,
}

HA_TO_FEISHIN_REPEAT = {
    RepeatMode.ALL: "all",
    RepeatMode.ONE: "one",
    RepeatMode.OFF: "none",
}


def _candidate_ws_urls(raw_host: str, port: int) -> list[str]:
    """Build WebSocket URLs, adding a .local mDNS fallback for bare hostnames."""
    cleaned = raw_host.strip().rstrip(".")
    if "." not in cleaned and ":" not in cleaned:
        return [f"ws://{cleaned}:{port}/", f"ws://{cleaned}.local:{port}/"]
    return [f"ws://{cleaned}:{port}/"]

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Register the FeishinMediaPlayer entity and custom entity services."""
    player = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([player])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        "play_media",
        {
            vol.Required("media_type"): vol.In(["track", "album", "playlist", "radio"]),
            vol.Required("media_id"): cv.string,
            vol.Optional("play_type", default="now"): vol.In(
                ["now", "shuffle", "next", "nextShuffle", "last", "lastShuffle"]
            ),
        },
        "async_feishin_play_media",
    )
    platform.async_register_entity_service(
        "remove_from_queue",
        {
            vol.Required("unique_id"): cv.string,
        },
        "async_remove_from_queue",
    )
    platform.async_register_entity_service(
        "reorder_queue",
        {
            vol.Required("unique_id"): cv.string,
            vol.Required("target_unique_id"): cv.string,
            vol.Optional("edge", default="top"): vol.In(["top", "bottom"]),
        },
        "async_reorder_queue",
    )


class FeishinMediaPlayer(MediaPlayerEntity):
    """Central WebSocket coordinator and media_player entity for Feishin Desktop."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = SUPPORTED_FEATURES
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize connection settings, playback state, and shared entity buffers."""
        self.hass = hass
        self._entry = entry
        host = entry.data[CONF_HOST]
        port = entry.data[CONF_PORT]

        self._ws_urls = _candidate_ws_urls(host, port)
        self._username = entry.data.get(CONF_USERNAME, "")
        self._password = entry.data.get(CONF_PASSWORD, "")
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._listen_task: asyncio.Task | None = None
        self._listeners: list[Callable[[], None]] = []
        self._pending_requests: dict[str, asyncio.Future[dict]] = {}
        self._pending_restore: dict[str, Any] | None = None

        self._song_id: str | None = None
        self._is_favorite = False
        self._rating = 0
        self._has_track_loaded = False
        self._raw_playback = "paused"
        self._queue_items: list[dict] = []
        self._current_queue_uid: str | None = None
        self._selected_queue_uid: str | None = None
        self._move_source_uid: str | None = None
        self._target_queue_uid: str | None = None
        self._queue_index: int | None = None
        self._next_track: str | None = None
        self._search_results: list[dict] = []
        self._selected_search_id: str | None = None
        self._playlists: list[dict] = []
        self._selected_playlist_id: str | None = None
        self._radio_active = False
        self._radio_station: str | None = None
        self._radio_image_url: str | None = None
        self._accent_dark: str | None = None
        self._accent_light: str | None = None

        self._attr_unique_id = f"{entry.entry_id}_player"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="jeffvli",
            model="Feishin Desktop Remote",
            configuration_url=f"http://{host}:{port}",
        )

        self._attr_state = MediaPlayerState.OFF
        self._attr_volume_level = 0.5
        self._attr_is_volume_muted = False
        self._pre_mute_volume = 0.5
        self._attr_media_title = None
        self._attr_media_artist = None
        self._attr_media_album_name = None
        self._attr_media_image_url = None
        self._attr_media_duration = None
        self._attr_media_position = None
        self._attr_media_position_updated_at = None
        self._attr_shuffle = False
        self._attr_repeat = RepeatMode.OFF

    @property
    def has_track_loaded(self) -> bool:
        """Return True when Feishin has an active track loaded (used by switch/number)."""
        return self._has_track_loaded and self._song_id is not None

    @property
    def is_favorite(self) -> bool:
        """Return whether the active track is favorited (read by FeishinFavoriteSwitch)."""
        return self._is_favorite

    @property
    def rating(self) -> int:
        """Return the active track's 0-5 rating (read by FeishinRatingNumber)."""
        return self._rating

    def register_listener(self, listener: Callable[[], None]) -> None:
        """Register a callback from a sibling entity to run on every state update."""
        self._listeners.append(listener)

    def unregister_listener(self, listener: Callable[[], None]) -> None:
        """Remove a sibling entity callback when that entity is unloaded."""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify_state_updated(self) -> None:
        """Write this player's state to Home Assistant and notify all sibling entities."""
        self.async_write_ha_state()
        for listener in self._listeners:
            listener()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose queue, favorite, rating, radio, playlists, search, and accent attributes."""
        return {
            "app_name": "Feishin",
            "track_loaded": self._has_track_loaded,
            "is_favorite": self._is_favorite,
            "rating": self._rating,
            "queue_length": len(self._queue_items),
            "queue_index": self._queue_index,
            "next_track": self._next_track,
            "radio_active": self._radio_active,
            "radio_station": self._radio_station,
            "accent_color_dark": self._accent_dark,
            "accent_color_light": self._accent_light,
            "playlists": [
                {"id": pl["id"], "name": pl.get("name", "Unknown")}
                for pl in self._playlists
            ],
            "search_results": [
                {
                    "key": f"{item.get('_media_type', 'track')}:{item['id']}",
                    "label": f"[{item.get('_media_type', 'track').title()}] {item.get('name', 'Unknown')}"
                    + (f" — {item['artistName']}" if item.get("artistName") else ""),
                    "image_url": item.get("imageUrl"),
                }
                for item in self._search_results
                if item.get("id")
            ],
        }

    def _sync_player_state(self) -> None:
        """Map Feishin's playback status string and track presence to MediaPlayerState."""
        if not self._has_track_loaded and not self._radio_active:
            self._attr_state = MediaPlayerState.IDLE
        elif self._raw_playback == "playing":
            self._attr_state = MediaPlayerState.PLAYING
        elif self._raw_playback == "paused":
            self._attr_state = MediaPlayerState.PAUSED
        else:
            self._attr_state = MediaPlayerState.IDLE

    def _apply_song_data(self, song: dict | None) -> None:
        """Extract metadata, artwork, duration, favorite, and rating from a song payload."""
        if isinstance(song, dict) and song.get("id"):
            self._has_track_loaded = True
            self._song_id = song.get("id")
            self._is_favorite = bool(song.get("userFavorite", False))
            raw_rating = song.get("userRating")
            self._rating = (
                int(raw_rating) if isinstance(raw_rating, (int, float)) else 0
            )
            self._attr_media_title = song.get("name")
            self._attr_media_artist = song.get("artistName")
            self._attr_media_album_name = song.get("album")
            self._attr_media_image_url = song.get("imageUrl")
            duration_ms = song.get("duration")
            if isinstance(duration_ms, (int, float)):
                self._attr_media_duration = int(duration_ms / 1000)
        else:
            self._clear_track_metadata()

    def _clear_track_metadata(self) -> None:
        """Reset all track metadata fields when playback stops or the queue is cleared."""
        self._has_track_loaded = False
        self._song_id = None
        self._is_favorite = False
        self._rating = 0
        self._attr_media_title = None
        self._attr_media_artist = None
        self._attr_media_album_name = None
        self._attr_media_image_url = None
        self._attr_media_duration = None
        self._attr_media_position = None
        self._attr_media_position_updated_at = None

    async def async_added_to_hass(self) -> None:
        """Launch the background WebSocket listener loop once added to Home Assistant."""
        self._listen_task = self.hass.async_create_background_task(
            self._ws_loop(), name="feishin_websocket_listener"
        )

    async def async_will_remove_from_hass(self) -> None:
        """Cancel the WebSocket background task and clean up hass.data on removal."""
        if self._listen_task:
            self._listen_task.cancel()
        self.hass.data.get(DOMAIN, {}).pop(self._entry.entry_id, None)

    async def _ws_loop(self) -> None:
        """Maintain a persistent WebSocket connection to Feishin with 10s retry backoff."""
        session = async_get_clientsession(self.hass)
        url_index = 0
        while True:
            ws_url = self._ws_urls[url_index % len(self._ws_urls)]
            url_index += 1
            try:
                async with session.ws_connect(ws_url, heartbeat=15) as ws:
                    self._ws = ws
                    if self._username and self._password:
                        token = base64.b64encode(
                            f"{self._username}:{self._password}".encode()
                        ).decode()
                        await ws.send_str(
                            json.dumps(
                                {
                                    "event": "authenticate",
                                    "header": f"Basic {token}",
                                }
                            )
                        )

                    self._sync_player_state()
                    self._notify_state_updated()
                    self.hass.async_create_task(self.async_refresh_playlists())

                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            self._handle_event(json.loads(msg.data))
                        elif msg.type in (
                            aiohttp.WSMsgType.CLOSED,
                            aiohttp.WSMsgType.ERROR,
                        ):
                            break

            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.debug(
                    "Feishin connection lost on %s (%s), retrying in 10s",
                    ws_url,
                    err,
                )
            finally:
                self._ws = None
                self._pending_restore = None
                for fut in self._pending_requests.values():
                    if not fut.done():
                        fut.cancel()
                self._pending_requests.clear()
                self._queue_items = []
                self._current_queue_uid = None
                self._selected_queue_uid = None
                self._move_source_uid = None
                self._target_queue_uid = None
                self._queue_index = None
                self._next_track = None
                self._playlists = []
                self._selected_playlist_id = None
                self._radio_active = False
                self._radio_station = None
                self._radio_image_url = None
                self._clear_track_metadata()
                if self._attr_state != MediaPlayerState.OFF:
                    self._attr_state = MediaPlayerState.OFF
                    self._notify_state_updated()

            await asyncio.sleep(10)

    def _get_live_position_seconds(self) -> int | None:
        """Estimate the current playback position in seconds using elapsed wall time."""
        if not isinstance(self._attr_media_position, (int, float)):
            return None
        pos = float(self._attr_media_position)
        if (
            self._raw_playback == "playing"
            and self._attr_media_position_updated_at is not None
        ):
            elapsed = (
                dt_util.utcnow() - self._attr_media_position_updated_at
            ).total_seconds()
            pos += max(0.0, elapsed)
        return max(0, int(round(pos)))

    async def _execute_pending_restore(self, restore: dict) -> None:
        """Jump back to the interrupted track and restore its position/pause state."""
        target_uid = restore.get("uid")
        saved_pos = restore.get("pos")
        was_paused = restore.get("paused", False)
        if not target_uid:
            return

        await self._send_command(
            {
                "event": "queue-jump",
                "uniqueId": target_uid,
            }
        )
        await asyncio.sleep(0.4)
        if isinstance(saved_pos, int) and saved_pos > 0:
            await self._send_command(
                {
                    "event": "position",
                    "position": saved_pos,
                }
            )
            await asyncio.sleep(0.3)
            await self._send_command(
                {
                    "event": "position",
                    "position": saved_pos,
                }
            )
        if was_paused:
            await self._send_command({"event": "pause"})
        else:
            await self._send_command({"event": "play"})

    def _check_pending_restore(self) -> None:
        """Detect if Feishin restarted playback on a reorder and schedule restoration."""
        restore = self._pending_restore
        if not restore:
            return
        if time.monotonic() > restore.get("expires", 0):
            self._pending_restore = None
            return

        target_uid = restore.get("uid")
        target_song_id = restore.get("song_id")
        uid_changed = bool(
            target_uid
            and self._current_queue_uid
            and self._current_queue_uid != target_uid
        )
        song_changed = bool(
            target_song_id
            and self._song_id
            and self._song_id != target_song_id
        )

        if uid_changed or song_changed:
            self._pending_restore = None
            self.hass.async_create_task(self._execute_pending_restore(restore))

    def _handle_event(self, payload: dict) -> None:
        """Dispatch incoming Feishin WebSocket messages to RPC futures or entity state."""
        event = payload.get("event")
        data = payload.get("data")

        if (
            event in ("tracks-response",
                       "albums-response", 
                       "playlists-response",
                       "radio-response",
                       "operation-ack")
            and isinstance(data, dict)
        ):
            req_id = data.get("requestId")
            if req_id and req_id in self._pending_requests:
                fut = self._pending_requests.pop(req_id)
                if not fut.done():
                    fut.set_result(data)
            return

        if event == "error" and isinstance(data, str):
            _LOGGER.warning("Feishin remote error: %s", data)
            return

        if event == "state" and isinstance(data, dict):
            self._apply_song_data(data.get("song"))
            status = data.get("status")
            if isinstance(status, str):
                self._raw_playback = status
            position = data.get("position")
            if isinstance(position, (int, float)):
                self._attr_media_position = int(position)
                self._attr_media_position_updated_at = dt_util.utcnow()
            volume = data.get("volume")
            if isinstance(volume, (int, float)):
                level = max(0.0, min(1.0, volume / 100.0))
                self._attr_volume_level = level
                self._attr_is_volume_muted = level == 0.0
                if level > 0.0:
                    self._pre_mute_volume = level
            shuffle = data.get("shuffle")
            if isinstance(shuffle, bool):
                self._attr_shuffle = shuffle
            repeat = data.get("repeat")
            if isinstance(repeat, str):
                self._attr_repeat = FEISHIN_TO_HA_REPEAT.get(
                    repeat, RepeatMode.OFF
                )
            self._sync_player_state()
            self._check_pending_restore()

        elif event == "playback" and isinstance(data, str):
            self._raw_playback = data
            self._sync_player_state()

        elif event == "song":
            self._apply_song_data(data if isinstance(data, dict) else None)
            self._sync_player_state()
            self._check_pending_restore()

        elif event == "favorite" and isinstance(data, dict):
            fav_id = data.get("id")
            fav_state = data.get("favorite")
            if fav_id == self._song_id and isinstance(fav_state, bool):
                self._is_favorite = fav_state

        elif event == "rating" and isinstance(data, dict):
            rate_id = data.get("id")
            rate_val = data.get("rating")
            if rate_id == self._song_id and isinstance(rate_val, (int, float)):
                self._rating = int(rate_val)

        elif event in ("queue", "queue-state") and isinstance(data, dict):
            items = data.get("items")
            current_uid = data.get("currentUniqueId")
            if isinstance(items, list):
                self._queue_items = items
                self._current_queue_uid = (
                    current_uid if isinstance(current_uid, str) else None
                )
                self._queue_index = None
                self._next_track = None

                for idx, item in enumerate(items):
                    if item.get("uniqueId") == current_uid:
                        self._queue_index = idx + 1
                        if idx + 1 < len(items):
                            nxt = items[idx + 1]
                            self._next_track = (
                                f"{nxt.get('artistName', '')} - {nxt.get('name', '')}"
                            ).strip(" -")
                        break

                if len(items) == 0:
                    self._clear_track_metadata()
                    self._sync_player_state()
                else:
                    self._check_pending_restore()

        elif event == "radio-status" and isinstance(data, dict):
            is_active = data.get("isActive")
            if isinstance(is_active, bool):
                self._radio_active = is_active
                if is_active:
                    station = data.get("stationName")
                    img = data.get("imageUrl")
                    self._radio_station = (
                        station if isinstance(station, str) else None
                    )
                    self._radio_image_url = (
                        img if isinstance(img, str) else None
                    )
                    self._clear_track_metadata()
                    self._attr_media_title = self._radio_station
                    self._attr_media_image_url = self._radio_image_url
                else:
                    self._radio_station = None
                    self._radio_image_url = None
                    if not self._has_track_loaded:
                        self._attr_media_title = None
                        self._attr_media_image_url = None
                self._sync_player_state()


        elif event == "accent-color" and isinstance(data, dict):
            dark = data.get("dark")
            light = data.get("light")
            if isinstance(dark, str):
                self._accent_dark = dark
            if isinstance(light, str):
                self._accent_light = light

        elif event == "position" and isinstance(data, (int, float)):
            self._attr_media_position = int(data)
            self._attr_media_position_updated_at = dt_util.utcnow()

        elif event == "volume" and isinstance(data, (int, float)):
            level = max(0.0, min(1.0, data / 100.0))
            self._attr_volume_level = level
            self._attr_is_volume_muted = level == 0.0
            if level > 0.0:
                self._pre_mute_volume = level

        elif event == "shuffle" and isinstance(data, bool):
            self._attr_shuffle = data

        elif event == "repeat" and isinstance(data, str):
            self._attr_repeat = FEISHIN_TO_HA_REPEAT.get(data, RepeatMode.OFF)

        self._notify_state_updated()

    async def _rpc_request(self, event: str, **kwargs: object) -> dict:
        """Send a requestId-correlated RPC command and await its matching response."""
        if self._ws is None or self._ws.closed:
            return {"items": [], "hasMore": False}

        req_id = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict] = loop.create_future()
        self._pending_requests[req_id] = fut

        try:
            await self._send_command(
                {
                    "event": event,
                    "requestId": req_id,
                    **kwargs,
                }
            )
            async with asyncio.timeout(5):
                return await fut
        except Exception:
            self._pending_requests.pop(req_id, None)
            return {"items": [], "hasMore": False}

    async def async_search_tracks(self, term: str) -> None:
        """Search albums, playlists, and tracks in parallel for Search Results select.

        Called by FeishinSearchText (text.py) whenever the user submits a search term.
        """
        cleaned = term.strip()
        if not cleaned:
            self._search_results = []
            self._selected_search_id = None
            self._notify_state_updated()
            return

        albums_resp, playlists_resp, tracks_resp, radio_resp = await asyncio.gather(
            self._rpc_request(
                "albums-request",
                startIndex=0,
                limit=10,
                searchTerm=cleaned,
            ),
            self._rpc_request(
                "playlists-request",
                startIndex=0,
                limit=10,
                searchTerm=cleaned,
            ),
            self._rpc_request(
                "tracks-request",
                startIndex=0,
                limit=20,
                searchTerm=cleaned,
            ),
            self._rpc_request(
                "radio-request",
                startIndex=0,
                limit=10,
                searchTerm=cleaned,
            ),
        )

        combined: list[dict] = []
        for album in albums_resp.get("items", []):
            if isinstance(album, dict) and album.get("id"):
                combined.append({**album, "_media_type": "album"})

        for playlist in playlists_resp.get("items", []):
            if isinstance(playlist, dict) and playlist.get("id"):
                combined.append({**playlist, "_media_type": "playlist"})

        for track in tracks_resp.get("items", []):
            if isinstance(track, dict) and track.get("id"):
                combined.append({**track, "_media_type": "track"})

        for station in radio_resp.get("items", []):
            if isinstance(station, dict) and station.get("id"):
                combined.append({**station, "_media_type": "radio"})

        self._search_results = combined
        if combined:
            first = combined[0]
            self._selected_search_id = f"{first['_media_type']}:{first['id']}"
        else:
            self._selected_search_id = None
        self._notify_state_updated()

    async def async_browse_media(
        self,
        media_content_type: MediaType | str | None = None,
        media_content_id: str | None = None,
    ) -> BrowseMedia:
        """Build paginated Albums, Playlists, and Tracks trees for HA Media Browser."""
        if media_content_id is None:
            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id="root",
                media_content_type=MediaType.MUSIC,
                title="Feishin Library",
                can_play=False,
                can_expand=True,
                children=[
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id="albums:0",
                        media_content_type=MediaType.ALBUM,
                        title="Albums",
                        can_play=False,
                        can_expand=True,
                    ),
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id="playlists:0",
                        media_content_type=MediaType.PLAYLIST,
                        title="Playlists",
                        can_play=False,
                        can_expand=True,
                    ),
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id="tracks:0",
                        media_content_type=MediaType.TRACK,
                        title="Tracks",
                        can_play=False,
                        can_expand=True,
                    ),
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id="radio:0",
                        media_content_type=MediaType.CHANNEL,
                        title="Radio Stations",
                        can_play=False,
                        can_expand=True,
                    ),
                ],
            )

        kind, _, offset_str = media_content_id.partition(":")
        try:
            start_index = int(offset_str)
        except ValueError:
            start_index = 0

        limit = 100
        children: list[BrowseMedia] = []

        if kind == "albums":
            response = await self._rpc_request(
                "albums-request", startIndex=start_index, limit=limit
            )
            items = response.get("items", [])
            has_more = bool(response.get("hasMore", False))

            for album in items:
                album_id = album.get("id")
                if not album_id:
                    continue
                artist = album.get("albumArtistName", "Unknown Artist")
                name = album.get("name", "Unknown Album")
                year = album.get("releaseYear")
                label = (
                    f"{artist} - {name} ({year})"
                    if year
                    else f"{artist} - {name}"
                )
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.ALBUM,
                        media_content_id=album_id,
                        media_content_type=MediaType.ALBUM,
                        title=label,
                        can_play=True,
                        can_expand=False,
                        thumbnail=album.get("imageUrl"),
                    )
                )

            if has_more:
                next_offset = start_index + limit
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id=f"albums:{next_offset}",
                        media_content_type=MediaType.ALBUM,
                        title=f"Next Page ({next_offset + 1}–{next_offset + limit})",
                        can_play=False,
                        can_expand=True,
                    )
                )

            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id=f"albums:{start_index}",
                media_content_type=MediaType.ALBUM,
                title="Albums",
                can_play=False,
                can_expand=True,
                children=children,
            )

        if kind == "playlists":
            response = await self._rpc_request(
                "playlists-request", startIndex=start_index, limit=limit
            )
            items = response.get("items", [])
            has_more = bool(response.get("hasMore", False))

            for playlist in items:
                playlist_id = playlist.get("id")
                if not playlist_id:
                    continue
                name = playlist.get("name", "Unknown Playlist")
                song_count = playlist.get("songCount")
                label = (
                    f"{name} ({song_count} tracks)"
                    if isinstance(song_count, int)
                    else name
                )
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.PLAYLIST,
                        media_content_id=playlist_id,
                        media_content_type=MediaType.PLAYLIST,
                        title=label,
                        can_play=True,
                        can_expand=False,
                        thumbnail=playlist.get("imageUrl"),
                    )
                )

            if has_more:
                next_offset = start_index + limit
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id=f"playlists:{next_offset}",
                        media_content_type=MediaType.PLAYLIST,
                        title=f"Next Page ({next_offset + 1}–{next_offset + limit})",
                        can_play=False,
                        can_expand=True,
                    )
                )

            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id=f"playlists:{start_index}",
                media_content_type=MediaType.PLAYLIST,
                title="Playlists",
                can_play=False,
                can_expand=True,
                children=children,
            )
        
        if kind == "radio":
            response = await self._rpc_request(
                "radio-request", startIndex=start_index, limit=limit
            )
            items = response.get("items", [])
            has_more = bool(response.get("hasMore", False))

            for station in items:
                station_id = station.get("id")
                if not station_id:
                    continue
                name = station.get("name", "Unknown Station")
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.CHANNEL,
                        media_content_id=station_id,
                        media_content_type="radio",
                        title=name,
                        can_play=True,
                        can_expand=False,
                        thumbnail=station.get("imageUrl"),
                    )
                )

            if has_more:
                next_offset = start_index + limit
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.DIRECTORY,
                        media_content_id=f"radio:{next_offset}",
                        media_content_type=MediaType.CHANNEL,
                        title=f"Next Page ({next_offset + 1}–{next_offset + limit})",
                        can_play=False,
                        can_expand=True,
                    )
                )

            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id=f"radio:{start_index}",
                media_content_type=MediaType.CHANNEL,
                title="Radio Stations",
                can_play=False,
                can_expand=True,
                children=children,
            )


        response = await self._rpc_request(
            "tracks-request", startIndex=start_index, limit=limit
        )
        items = response.get("items", [])
        has_more = bool(response.get("hasMore", False))

        for track in items:
            track_id = track.get("id")
            if not track_id:
                continue
            artist = track.get("artistName", "Unknown Artist")
            title = track.get("name", "Unknown Track")
            children.append(
                BrowseMedia(
                    media_class=MediaClass.TRACK,
                    media_content_id=track_id,
                    media_content_type=MediaType.TRACK,
                    title=f"{artist} - {title}",
                    can_play=True,
                    can_expand=False,
                    thumbnail=track.get("imageUrl"),
                )
            )

        if has_more:
            next_offset = start_index + limit
            children.append(
                BrowseMedia(
                    media_class=MediaClass.DIRECTORY,
                    media_content_id=f"tracks:{next_offset}",
                    media_content_type=MediaType.TRACK,
                    title=f"Next Page ({next_offset + 1}–{next_offset + limit})",
                    can_play=False,
                    can_expand=True,
                )
            )

        return BrowseMedia(
            media_class=MediaClass.DIRECTORY,
            media_content_id=f"tracks:{start_index}",
            media_content_type=MediaType.TRACK,
            title="Tracks",
            can_play=False,
            can_expand=True,
            children=children,
        )

    async def async_search_media(
        self,
        query: SearchMediaQuery,
    ) -> SearchMedia:
        """Search albums, playlists, and tracks in parallel for HA Media Browser search."""
        results: list[BrowseMedia] = []
        term = query.search_query.strip()
        if not term:
            return SearchMedia(result=results)

        albums_resp, playlists_resp, tracks_resp, radio_resp = await asyncio.gather(
            self._rpc_request(
                "albums-request",
                startIndex=0,
                limit=10,
                searchTerm=term,
            ),
            self._rpc_request(
                "playlists-request",
                startIndex=0,
                limit=10,
                searchTerm=term,
            ),
            self._rpc_request(
                "tracks-request",
                startIndex=0,
                limit=20,
                searchTerm=term,
            ),
            self._rpc_request(
                "radio-request",
                startIndex=0,
                limit=10,
                searchTerm=term,
            ),
        )

        for album in albums_resp.get("items", []):
            album_id = album.get("id")
            if not album_id:
                continue
            artist = album.get("albumArtistName", "Unknown Artist")
            name = album.get("name", "Unknown Album")
            year = album.get("releaseYear")
            label = (
                f"{artist} - {name} ({year})"
                if year
                else f"{artist} - {name}"
            )
            results.append(
                BrowseMedia(
                    media_class=MediaClass.ALBUM,
                    media_content_id=album_id,
                    media_content_type=MediaType.ALBUM,
                    title=label,
                    can_play=True,
                    can_expand=False,
                    thumbnail=album.get("imageUrl"),
                )
            )

        for playlist in playlists_resp.get("items", []):
            playlist_id = playlist.get("id")
            if not playlist_id:
                continue
            name = playlist.get("name", "Unknown Playlist")
            song_count = playlist.get("songCount")
            label = (
                f"{name} ({song_count} tracks)"
                if isinstance(song_count, int)
                else name
            )
            results.append(
                BrowseMedia(
                    media_class=MediaClass.PLAYLIST,
                    media_content_id=playlist_id,
                    media_content_type=MediaType.PLAYLIST,
                    title=label,
                    can_play=True,
                    can_expand=False,
                    thumbnail=playlist.get("imageUrl"),
                )
            )

        for track in tracks_resp.get("items", []):
            track_id = track.get("id")
            if not track_id:
                continue
            artist = track.get("artistName", "Unknown Artist")
            title = track.get("name", "Unknown Track")
            album = track.get("album", "")
            label = (
                f"{artist} - {title} ({album})"
                if album
                else f"{artist} - {title}"
            )
            results.append(
                BrowseMedia(
                    media_class=MediaClass.TRACK,
                    media_content_id=track_id,
                    media_content_type=MediaType.TRACK,
                    title=label,
                    can_play=True,
                    can_expand=False,
                    thumbnail=track.get("imageUrl"),
                )
            )

        for station in radio_resp.get("items", []):
            station_id = station.get("id")
            if not station_id:
                continue
            results.append(
                BrowseMedia(
                    media_class=MediaClass.CHANNEL,
                    media_content_id=station_id,
                    media_content_type="radio",
                    title=station.get("name", "Unknown Station"),
                    can_play=True,
                    can_expand=False,
                    thumbnail=station.get("imageUrl"),
                )
            )


        return SearchMedia(result=results)

    async def async_play_media(
        self,
        media_type: MediaType | str,
        media_id: str,
        enqueue: MediaPlayerEnqueue | None = None,
        **kwargs: object,
    ) -> None:
        """Play or enqueue a track, album, or playlist via Feishin's play-* events."""
        self._pending_restore = None
        if media_type == MediaType.PLAYLIST or media_type == "playlist":
            event_name = "play-playlist"
        elif media_type == MediaType.ALBUM or media_type == "album":
            event_name = "play-album"
        elif media_type == "radio":
            await self._send_command({"event": "play-radio", "id": media_id})
            return
        else:
            event_name = "play-track"

        payload: dict[str, str] = {
            "event": event_name,
            "id": media_id,
        }

        extra = kwargs.get("extra")
        custom_play_type = (
            extra.get("play_type") if isinstance(extra, dict) else None
        )

        if isinstance(custom_play_type, str) and custom_play_type:
            payload["playType"] = custom_play_type
        elif enqueue == MediaPlayerEnqueue.NEXT:
            payload["playType"] = "next"
        elif enqueue == MediaPlayerEnqueue.ADD:
            payload["playType"] = "last"
        elif enqueue == MediaPlayerEnqueue.REPLACE:
            payload["playType"] = "now"

        await self._send_ackable_command(payload)

    async def async_feishin_play_media(
        self,
        media_type: str,
        media_id: str,
        play_type: str = "now",
    ) -> None:
        """Entry point for the feishin.play_media service and Search Result buttons."""
        await self.async_play_media(
            media_type=media_type,
            media_id=media_id,
            extra={"play_type": play_type},
        )

    async def async_play_from_queue(self, unique_id: str) -> None:
        """Jump playback to a queued track by its uniqueId (called by FeishinQueueSelect)."""
        self._pending_restore = None
        await self._send_command(
            {
                "event": "queue-jump",
                "uniqueId": unique_id,
            }
        )

    async def async_remove_from_queue(self, unique_id: str) -> None:
        """Remove a track from the queue by uniqueId (called by service & Remove button)."""
        await self._send_command(
            {
                "event": "remove-from-queue",
                "uniqueId": unique_id,
            }
        )

    async def async_clear_playlist(self) -> None:
        """Clear all items from the active Feishin queue."""
        self._pending_restore = None
        await self._send_ackable_command({"event": "clear-queue"})

    async def async_play_track_radio(
        self,
        song_id: str | None = None,
        play_type: str = "now",
    ) -> None:
        """Start an instant track radio mix from the active or specified track ID."""
        target_id = song_id or self._song_id
        if not target_id:
            return
        self._pending_restore = None
        await self._send_ackable_command(
            {
                "event": "play-track-radio",
                "id": target_id,
                "playType": play_type,
            }
        )

    async def async_refresh_playlists(self) -> None:
        """Fetch available playlists from Feishin to populate the Target Playlist selector."""
        response = await self._rpc_request(
            "playlists-request", startIndex=0, limit=250
        )
        items = response.get("items", [])
        if isinstance(items, list):
            self._playlists = [
                pl for pl in items if isinstance(pl, dict) and pl.get("id")
            ]
            valid_ids = {pl["id"] for pl in self._playlists}
            if self._selected_playlist_id not in valid_ids:
                self._selected_playlist_id = (
                    self._playlists[0]["id"] if self._playlists else None
                )
            self._notify_state_updated()

    async def async_add_current_track_to_playlist(
        self,
        playlist_id: str | None = None,
        song_id: str | None = None,
    ) -> None:
        """Add the active track to the chosen playlist and await operation-ack."""
        target_playlist = playlist_id or self._selected_playlist_id
        target_song = song_id or self._song_id
        if not target_playlist or not target_song:
            return
        await self._send_ackable_command(
            {
                "event": "add-to-playlist",
                "playlistId": target_playlist,
                "songId": target_song,
            }
        )
        await self.async_refresh_playlists()

    async def async_reorder_queue(
        self,
        unique_id: str,
        target_unique_id: str,
        edge: str = "top",
    ) -> None:
        """Reorder a queue track while preserving active playback and shuffle state."""
        if unique_id == target_unique_id:
            return

        was_shuffled = bool(self._attr_shuffle)
        saved_uid = self._current_queue_uid
        saved_song_id = self._song_id
        was_paused = self._raw_playback == "paused"
        saved_pos = self._get_live_position_seconds()

        if was_shuffled:
            await self._send_command({"event": "shuffle", "shuffle": False})
            await asyncio.sleep(0.15)
        elif saved_uid:
            self._pending_restore = {
                "uid": saved_uid,
                "song_id": saved_song_id,
                "pos": saved_pos,
                "paused": was_paused,
                "expires": time.monotonic() + 3.0,
            }

        await self._send_command(
            {
                "event": "reorder-queue",
                "uniqueId": unique_id,
                "targetUniqueId": target_unique_id,
                "edge": edge,
            }
        )

        if was_shuffled:
            await asyncio.sleep(0.2)
            await self._send_command({"event": "shuffle", "shuffle": True})

    async def async_move_queue_item_to_bottom(self, unique_id: str) -> None:
        """Move a queued track to the end of the queue (called by Move to Bottom button)."""
        if not self._queue_items:
            return
        last_uid = self._queue_items[-1].get("uniqueId")
        if last_uid and last_uid != unique_id:
            await self.async_reorder_queue(unique_id, last_uid, "bottom")

    async def async_set_favorite(self, favorite: bool) -> None:
        """Toggle favorite status on the active track (called by FeishinFavoriteSwitch)."""
        if self._song_id:
            await self._send_command(
                {
                    "event": "favorite",
                    "favorite": favorite,
                    "id": self._song_id,
                }
            )
            self._is_favorite = favorite
            self._notify_state_updated()

    async def async_set_rating(self, rating: int) -> None:
        """Set a 0-5 star rating on the active track (called by FeishinRatingNumber)."""
        if self._song_id:
            clamped = max(0, min(5, int(rating)))
            await self._send_command(
                {
                    "event": "rating",
                    "id": self._song_id,
                    "rating": clamped,
                }
            )
            self._rating = clamped
            self._notify_state_updated()

    async def async_media_play(self) -> None:
        """Send the play command to resume playback."""
        await self._send_command({"event": "play"})

    async def async_media_pause(self) -> None:
        """Send the pause command to pause playback."""
        await self._send_command({"event": "pause"})

    async def async_media_stop(self) -> None:
        """Emulate stop by pausing playback and resetting track position to 0."""
        self._pending_restore = None
        await self._send_command({"event": "pause"})
        await self._send_command({"event": "position", "position": 0})
        self._raw_playback = "paused"
        self._attr_media_position = 0
        self._attr_media_position_updated_at = dt_util.utcnow()
        self._sync_player_state()
        self._notify_state_updated()

    async def async_media_next_track(self) -> None:
        """Skip forward to the next track in the queue."""
        self._pending_restore = None
        await self._send_command({"event": "next"})

    async def async_media_previous_track(self) -> None:
        """Skip backward to the previous track in the queue."""
        self._pending_restore = None
        await self._send_command({"event": "previous"})

    async def async_set_volume_level(self, volume: float) -> None:
        """Convert Home Assistant's 0.0-1.0 volume level to Feishin's 0-100 scale."""
        if volume > 0.0:
            self._pre_mute_volume = volume
        await self._send_command({"event": "volume", "volume": round(volume * 100)})

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute by sending volume 0, or unmute by restoring the previous volume level."""
        if mute:
            if (
                isinstance(self._attr_volume_level, (int, float))
                and self._attr_volume_level > 0.0
            ):
                self._pre_mute_volume = float(self._attr_volume_level)
            self._attr_is_volume_muted = True
            self._attr_volume_level = 0.0
            self._notify_state_updated()
            await self._send_command({"event": "volume", "volume": 0})
        else:
            restore_level = (
                self._pre_mute_volume if self._pre_mute_volume > 0.0 else 0.5
            )
            self._attr_is_volume_muted = False
            self._attr_volume_level = restore_level
            self._notify_state_updated()
            await self._send_command(
                {"event": "volume", "volume": round(restore_level * 100)}
            )

    async def async_set_shuffle(self, shuffle: bool) -> None:
        """Set shuffle mode on Feishin."""
        await self._send_command({"event": "shuffle", "shuffle": shuffle})

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Convert Home Assistant RepeatMode to Feishin's repeat mode string."""
        mode = HA_TO_FEISHIN_REPEAT.get(repeat, "none")
        await self._send_command({"event": "repeat", "repeat": mode})

    async def async_media_seek(self, position: float) -> None:
        """Seek to a target playback position in seconds."""
        await self._send_command({"event": "position", "position": int(position)})

    async def _send_command(self, payload: dict) -> None:
        """Serialize a command dictionary to JSON and send it over the active WebSocket."""
        if self._ws is not None and not self._ws.closed:
            await self._ws.send_str(json.dumps(payload))

    async def _send_ackable_command(self, payload: dict[str, Any]) -> None:
        """Send an ackable Feishin mutation and raise HomeAssistantError on failure."""
        if self._ws is None or self._ws.closed:
            raise HomeAssistantError("Feishin Desktop is not connected")

        req_id = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict] = loop.create_future()
        self._pending_requests[req_id] = fut

        try:
            await self._send_command({**payload, "requestId": req_id})
            async with asyncio.timeout(10):
                ack = await fut
        except TimeoutError as err:
            self._pending_requests.pop(req_id, None)
            raise HomeAssistantError(
                f"Feishin timed out waiting for {payload.get('event')} confirmation"
            ) from err
        except asyncio.CancelledError as err:
            self._pending_requests.pop(req_id, None)
            raise HomeAssistantError(
                "Feishin connection closed before command completed"
            ) from err

        if isinstance(ack, dict) and ack.get("error"):
            raise HomeAssistantError(f"Feishin error: {ack['error']}")
