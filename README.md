# Feishin Remote for Home Assistant

A custom Home Assistant integration that connects to the **[Feishin](https://github.com/jeffvli/feishin)** desktop music client over its built-in WebSocket Remote API, giving you full playback control, library browsing, library search, queue management, and metadata sync right from your Home Assistant dashboard.

## Features

- **Full Media Player Control:** Play, pause, skip next/previous, seek, volume control, shuffle, and repeat modes with live album art and track progress.
- **Library Browser & Search:** Browse your albums, playlists, and tracks directly inside Home Assistant's Media Browser, or search across albums, playlists, and tracks from a dedicated text input and play or queue results with one click.
- **Interactive Queue Management:** Jump to any track in the current queue (`Queue Track`), reorder tracks without interrupting active playback (`Move Track Source` + `Move Track Target` with `Move Before Target` and `Move Track to Bottom`), or remove items (`Remove Selected Track`).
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

## Entities Created

| Platform | Name | What It Does |
| :--- | :--- | :--- |
| `media_player` | Feishin Remote | Main playback controls, album art, progress bar, Media Browser, and state attributes. |
| `sensor` | Queue | Shows total tracks in the queue, plus `queue_index`, `next_track`, and the full `items` list in attributes. |
| `switch` | Favorite | Toggle favorite status for the currently playing track. |
| `number` | Rating | Adjust the `0`–`5` star rating for the currently playing track. |
| `button` | Start Track Radio | Start an instant radio mix seeded from the currently playing track. |
| `select` | Target Playlist | Choose a destination playlist for adding tracks. |
| `button` | Add Track to Playlist | Add the currently playing track to the playlist selected in **Target Playlist**. |
| `text` | Search Library | Type a search query to look up albums, playlists, tracks, and radio stations. |
| `select` | Search Results | Pick an album, playlist, track, or radio station returned by **Search Library**. |
| `button` | Play Search Result | Immediately play the item chosen in **Search Results**. |
| `button` | Queue Search Result | Append the item chosen in **Search Results** to the end of the queue. |
| `button` | Add Search Result to Playlist | Add the searched track selected in **Search Results** to **Target Playlist**. |
| `select` | Queue Track | View the active queue and jump playback to any queued track. |
| `select` | Move Track Source | Choose a queued track to reorder or remove. |
| `select` | Move Track Target | Choose the destination track for reordering. |
| `button` | Move Before Target | Move **Move Track Source** directly above **Move Track Target**. |
| `button` | Move Track to Bottom | Move **Move Track Source** to the end of the queue. |
| `button` | Remove Selected Track | Remove **Move Track Source** from the queue. |
| `button` | Clear Queue | Clear all tracks from the active queue. |

## Custom Tile Features

Feishin Remote automatically registers four custom Lovelace Tile card features for your `media_player` entity—no manual dashboard resource configuration required.

To add them, edit any **Tile** card linked to your Feishin media player, open the **Features** menu, and select **Add Feature**:

| Feature Name | YAML Type | What It Does |
| :--- | :--- | :--- |
| **Feishin Seek Bar** | `custom:feishin-seek-feature` | Interactive progress bar themed with Feishin's dynamic album accent color, featuring a hover/scrub timestamp preview and a clickable end-time toggle (total duration vs. remaining time). |
| **Feishin Rating & Favourite** | `custom:feishin-rating-favorite-feature` | Combined 1–5 star rating selector (click the active star again to clear) and track favourite toggle. |
| **Feishin Playlist Selector** | `custom:feishin-playlist-feature` | Dropdown menu listing your Feishin playlists to start playback immediately with one tap. |
| **Feishin Search & Queue** | `custom:feishin-search-feature` | Inline search bar that queries your albums, playlists, tracks, and radio stations, revealing a result picker with **Play Now** and **Add to Queue** buttons. |