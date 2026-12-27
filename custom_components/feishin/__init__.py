"""Integration setup, platform forwarding, and lifecycle management for Feishin."""
import json
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .media_player import FeishinMediaPlayer

PLATFORMS = [
    Platform.MEDIA_PLAYER,
    Platform.SWITCH,
    Platform.SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.BUTTON,
    Platform.TEXT,
]

STATIC_URL = "/feishin_static/feishin-tile-features.js"


def _get_frontend_version(base_dir: Path, js_path: Path) -> str:
    """Read version from manifest.json, falling back to the JS file's mtime."""
    manifest_path = base_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if version := manifest.get("version"):
            return str(version)
    except (OSError, ValueError):
        pass
    return str(int(js_path.stat().st_mtime)) if js_path.exists() else "0"

async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve and register Feishin's custom Lovelace tile features."""
    base_dir = Path(__file__).parent
    js_path = base_dir / "www" / "feishin-tile-features.js"

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                STATIC_URL,
                str(js_path),
                cache_headers=False,
            )
        ]
    )

    version = await hass.async_add_executor_job(
        _get_frontend_version, base_dir, js_path
    )
    add_extra_js_url(hass, f"{STATIC_URL}?v={version}")
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Feishin from a config entry and forward setup to all platforms."""
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = FeishinMediaPlayer(hass=hass, entry=entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload all Feishin platforms and clean up stored player data."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the integration when entry options or reconfigure settings change."""
    await hass.config_entries.async_reload(entry.entry_id)
