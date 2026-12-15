# Feishin Remote for Home Assistant

A custom Home Assistant integration that connects to the **[Feishin](https://github.com/jeffvli/feishin)** desktop music client over its built-in WebSocket Remote API, giving you full playback control, library browsing, track search, queue management, and metadata sync right from your Home Assistant dashboard.

## Features

- **Full Media Player Control:** Play, pause, skip next/previous, seek, volume control, shuffle, and repeat modes with live album art and track progress.
- **Library Browser & Search:** Browse your albums, playlists, and tracks directly inside Home Assistant's Media Browser, or search tracks from a dedicated text input and play/queue results with one click.
- **Interactive Queue Management:** Jump to any track in the current queue (`Queue Track`), reorder tracks without interrupting active playback (`Move Track Source` + `Move Track Target` with `Move Before Target`, `Play Selected Track Next`, `Move Track to Bottom`), or remove items (`Remove Selected Track`).
- **Favorites & Ratings Sync:** Toggle track favorites (`switch`) and adjust 0–5 star ratings (`number`) synced in real time with Feishin.
- **Extra State Attributes & Sensors:** Exposes queue length, queue index, up-next track, radio status, and Feishin's dynamic dark/light album accent hex colors for custom dashboard theming.

## Prerequisites

1. Open **Feishin** on your desktop.
2. Go to **Settings → Window → Remote**.
3. Enable **Remote Control**, note the **Port** (default `4333`), and optionally set a **Username** and **Password**.
4. Note your computer's device name (e.g., `DESKTOP-PC`) or mDNS hostname (e.g., `DESKTOP-PC.local`) so Home Assistant can reconnect automatically even if your router assigns a new IP address.

## Installation

### Option 1: HACS (Custom Repository)

1. Open **HACS** in Home Assistant.
2. Click the three dots in the top-right corner and select **Custom repositories**.
3. Add `https://github.com/darth3pio/feishin_ha` with the category **Integration**.
4. Search for **Feishin Remote** in HACS, download it, and restart Home Assistant.

### Option 2: Manual Installation

1. Copy the `custom_components/feishin` folder into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

## Configuration

1. In Home Assistant, go to **Settings → Devices & Services**.
2. Click **+ Add Integration** and search for **Feishin Remote**.
3. Enter your computer's **Device Name** (e.g., `DESKTOP-PC`), **mDNS hostname** (e.g., `DESKTOP-PC.local`), or **IP Address**, along with the **Port** (`4333`) and optional **Username** / **Password**.
4. To update the host, port, or credentials later without removing the integration, open the **Feishin Remote** integration page, click the three-dot menu, and select **Reconfigure**.

## Custom Services

- `feishin.play_media` — Play or enqueue a `track`, `album`, or `playlist` ID with `play_type` (`now`, `shuffle`, `next`, `nextShuffle`, `last`, `lastShuffle`).
- `feishin.remove_from_queue` — Remove a queue item by its `unique_id`.
- `feishin.reorder_queue` — Move a queue item (`unique_id`) before or after (`edge`: `top` or `bottom`) a target item (`target_unique_id`).
