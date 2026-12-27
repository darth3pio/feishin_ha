// Top of feishin-tile-features.js
const checkFeishinStateObj = (stateObj) =>
  Boolean(
    stateObj &&
      stateObj.entity_id?.startsWith("media_player.") &&
      (stateObj.attributes?.app_name === "Feishin" ||
        "track_loaded" in (stateObj.attributes || {}))
  );

const isFeishinMediaPlayer = (arg1, arg2) => {
  // Handle newer HA signature: isSupported(hass, context)
  if (arg1?.states && arg2?.entity_id) {
    return checkFeishinStateObj(arg1.states[arg2.entity_id]);
  }
  // Handle older HA signature: supported(stateObj)
  return checkFeishinStateObj(arg1);
};

const findSiblingEntity = (hass, mediaPlayerEntityId, domain, uniqueIdSuffix) => {
  const entities = hass.entities || {};
  const playerEntry = entities[mediaPlayerEntityId];
  if (playerEntry?.device_id) {
    const match = Object.values(entities).find(
      (e) =>
        e.device_id === playerEntry.device_id &&
        e.entity_id.startsWith(`${domain}.`) &&
        e.unique_id?.endsWith(uniqueIdSuffix)
    );
    if (match) return match.entity_id;
  }
  const base = mediaPlayerEntityId.replace(/^media_player\./, "");
  return Object.keys(hass.states).find(
    (id) => id.startsWith(`${domain}.`) && id.startsWith(`${domain}.${base}`)
  );
};

const getFeishinAccent = (hass, stateObj) => {
  const isDark = Boolean(hass?.themes?.darkMode);
  return (
    (isDark
      ? stateObj?.attributes?.accent_color_dark
      : stateObj?.attributes?.accent_color_light) || "var(--primary-color)"
  );
};

const BASE_STYLES = `
  :host {
    display: block;
    width: 100%;
  }
  .pill {
    display: flex;
    align-items: center;
    width: 100%;
    height: var(--feature-height, 42px);
    border-radius: var(--feature-border-radius, 12px);
    background: var(--secondary-background-color);
    box-sizing: border-box;
  }
  .disabled {
    opacity: 0.45;
    pointer-events: none;
  }
`;

// ---------------------------------------------------------------------------
// 1. Combined Star Rating + Favourite Toggle Bar
// ---------------------------------------------------------------------------
class FeishinRatingFavoriteFeature extends HTMLElement {
  setConfig(config) { this._config = config; }
  set hass(hass) { this._hass = hass; this._render(); }
  set context(context) { this._context = context; this._render(); }
  static getStubConfig() {
    return { type: "custom:feishin-rating-favorite-feature" };
  }

  _render() {
    if (!this._hass || !this._context) return;
    const stateObj = this._hass.states[this._context.entity_id];
    if (!stateObj) return;

    this._currentRating = Number(stateObj.attributes?.rating || 0);
    const isFav = Boolean(stateObj.attributes?.is_favorite);
    const trackLoaded = Boolean(stateObj.attributes?.track_loaded);
    const accent = getFeishinAccent(this._hass, stateObj);

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          ${BASE_STYLES}
          .row {
            display: flex;
            gap: 6px;
            width: 100%;
            max-width: 100%;
            height: var(--feature-height, 42px);
            box-sizing: border-box;
          }
          .stars-pill {
            flex: 1 1 0;
            min-width: 0;
            justify-content: space-between;
            padding: 0 4px;
          }
          .star-btn {
            flex: 1 1 0;
            min-width: 0;
            height: 100%;
            background: none;
            border: none;
            padding: 0;
            margin: 0;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--disabled-text-color, #9e9e9e);
            transition: transform 0.12s ease, color 0.12s ease;
            -webkit-tap-highlight-color: transparent;
          }
          .star-btn:hover { transform: scale(1.18); }
          .star-btn.filled { color: var(--amber-color, #ffc107); }
          .star-btn.preview { color: var(--amber-color, #ffc107); opacity: 0.7; }
          .star-btn ha-icon { --mdc-icon-size: min(20px, 5vw); }

          .fav-btn {
            width: var(--feature-height, 42px);
            flex-shrink: 0;
            border: none;
            cursor: pointer;
            justify-content: center;
            color: var(--primary-text-color);
            transition: background 0.15s ease, color 0.15s ease, transform 0.12s ease;
            -webkit-tap-highlight-color: transparent;
          }
          .fav-btn:hover { transform: scale(1.06); }
          .fav-btn.active {
            color: var(--feishin-accent, var(--primary-color));
            background: color-mix(in srgb, var(--feishin-accent, var(--primary-color)) 18%, transparent);
          }
          .fav-btn ha-icon { --mdc-icon-size: 20px; }
        </style>
        <div class="row">
          <div class="pill stars-pill" role="radiogroup" aria-label="Track rating">
            ${[1, 2, 3, 4, 5]
              .map(
                (star) => `
              <button type="button" class="star-btn" data-star="${star}" aria-label="Rate ${star} stars">
                <ha-icon icon="mdi:star-outline"></ha-icon>
              </button>
            `
              )
              .join("")}
          </div>
          <button type="button" class="pill fav-btn" aria-label="Toggle Favourite" title="Favourite">
            <ha-icon icon="mdi:heart-outline"></ha-icon>
          </button>
        </div>
      `;

      const bar = this.shadowRoot.querySelector(".stars-pill");
      this.shadowRoot.querySelectorAll(".star-btn").forEach((btn) => {
        const starVal = Number(btn.dataset.star);
        btn.addEventListener("mouseenter", () => this._paintStars(starVal, true));
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const newRating = starVal === this._currentRating ? 0 : starVal;
          this._currentRating = newRating;
          this._paintStars(newRating, false);

          const numEntity = findSiblingEntity(
            this._hass,
            this._context.entity_id,
            "number",
            "_rating"
          );
          if (numEntity) {
            this._hass.callService("number", "set_value", {
              entity_id: numEntity,
              value: newRating,
            });
          }
        });
      });
      bar.addEventListener("mouseleave", () =>
        this._paintStars(this._currentRating, false)
      );

      this.shadowRoot.querySelector(".fav-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        const swEntity = findSiblingEntity(
          this._hass,
          this._context.entity_id,
          "switch",
          "_favorite"
        );
        if (swEntity) {
          this._hass.callService("switch", "toggle", { entity_id: swEntity });
        }
      });
    }

    const row = this.shadowRoot.querySelector(".row");
    const favBtn = this.shadowRoot.querySelector(".fav-btn");
    row.classList.toggle("disabled", !trackLoaded);

    favBtn.style.setProperty("--feishin-accent", accent);
    favBtn.classList.toggle("active", isFav);
    favBtn
      .querySelector("ha-icon")
      .setAttribute("icon", isFav ? "mdi:heart" : "mdi:heart-outline");

    this._paintStars(this._currentRating, false);
  }

  _paintStars(targetRating, isPreview) {
    if (!this.shadowRoot) return;
    this.shadowRoot.querySelectorAll(".star-btn").forEach((btn) => {
      const star = Number(btn.dataset.star);
      const isLit = star <= targetRating;
      btn.classList.toggle("filled", isLit && !isPreview);
      btn.classList.toggle("preview", isLit && isPreview);
      btn
        .querySelector("ha-icon")
        .setAttribute("icon", isLit ? "mdi:star" : "mdi:star-outline");
    });
  }
}

// ---------------------------------------------------------------------------
// 2. Quick Playlist Selector (-> calls feishin.play_media directly)
// ---------------------------------------------------------------------------
class FeishinPlaylistFeature extends HTMLElement {
  setConfig(config) { this._config = config; }
  set hass(hass) { this._hass = hass; this._render(); }
  set context(context) { this._context = context; this._render(); }
  static getStubConfig() { return { type: "custom:feishin-playlist-feature" }; }

  _render() {
    if (!this._hass || !this._context) return;
    const stateObj = this._hass.states[this._context.entity_id];
    if (!stateObj) return;

    const playlists = stateObj.attributes?.playlists || [];
    const serialized = JSON.stringify(playlists);

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          ${BASE_STYLES}
          select {
            appearance: none;
            -webkit-appearance: none;
            border: none;
            padding: 0 36px 0 14px;
            color: var(--primary-text-color);
            font-family: inherit;
            font-size: 13px;
            font-weight: 500;
            cursor: pointer;
            outline: none;
            background-color: var(--secondary-background-color);
            background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://w3.org' viewBox='0 0 24 24' fill='%239e9e9e'><path d='M7.41 8.58L12 13.17l4.59-4.59L18 10l-6 6-6-6 1.41-1.42Z'/></svg>");
            background-repeat: no-repeat;
            background-position: right 10px center;
            background-size: 20px;
          }
        </style>
        <select class="pill" aria-label="Play Feishin Playlist"></select>
      `;

      const selectEl = this.shadowRoot.querySelector("select");
      selectEl.addEventListener("click", (e) => e.stopPropagation());
      selectEl.addEventListener("change", (e) => {
        e.stopPropagation();
        const playlistId = e.target.value;
        if (!playlistId) return;
        this._hass.callService("feishin", "play_media", {
          entity_id: this._context.entity_id,
          media_type: "playlist",
          media_id: playlistId,
          play_type: "now",
        });
        selectEl.value = "";
      });
    }

    const selectEl = this.shadowRoot.querySelector("select");
    if (this._lastPlaylists !== serialized) {
      this._lastPlaylists = serialized;
      selectEl.innerHTML =
        `<option value="">Play playlist...</option>` +
        playlists
          .map((p) => `<option value="${p.id}">${p.name}</option>`)
          .join("");
    }
  }
}

// ---------------------------------------------------------------------------
// 3. Inline Search + Results Play/Queue Bar
// ---------------------------------------------------------------------------
class FeishinSearchFeature extends HTMLElement {
  setConfig(config) { this._config = config; }
  set hass(hass) { this._hass = hass; this._render(); }
  set context(context) { this._context = context; this._render(); }
  static getStubConfig() { return { type: "custom:feishin-search-feature" }; }

  _render() {
    if (!this._hass || !this._context) return;
    const stateObj = this._hass.states[this._context.entity_id];
    if (!stateObj) return;

    const results = stateObj.attributes?.search_results || [];
    const serialized = JSON.stringify(results);

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          ${BASE_STYLES}
          .wrap {
            display: flex;
            flex-direction: column;
            gap: 6px;
            width: 100%;
          }
          .row {
            display: flex;
            gap: 6px;
            height: var(--feature-height, 42px);
          }
          input, select {
            flex: 1 1 0;
            min-width: 0;
            border: none;
            padding: 0 12px;
            color: var(--primary-text-color);
            font-family: inherit;
            font-size: 13px;
            outline: none;
            text-overflow: ellipsis;
            white-space: nowrap;
            overflow: hidden;
          }
          select {
            appearance: none;
            -webkit-appearance: none;
            padding-right: 30px;
            background-color: var(--secondary-background-color);
            background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://w3.org' viewBox='0 0 24 24' fill='%239e9e9e'><path d='M7.41 8.58L12 13.17l4.59-4.59L18 10l-6 6-6-6 1.41-1.42Z'/></svg>");
            background-repeat: no-repeat;
            background-position: right 8px center;
            background-size: 18px;
          }
          .icon-btn {
            width: var(--feature-height, 42px);
            height: var(--feature-height, 42px);
            border: none;
            border-radius: var(--feature-border-radius, 12px);
            background: var(--secondary-background-color);
            color: var(--primary-text-color);
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
          }
          .icon-btn:hover { background: var(--divider-color); }
          .hidden { display: none; }
        </style>
        <div class="wrap">
          <div class="row">
            <input class="pill" type="text" placeholder="Search Feishin..." />
            <button type="button" class="icon-btn search-btn" title="Search">
              <ha-icon icon="mdi:magnify"></ha-icon>
            </button>
          </div>
          <div class="row results-row hidden">
            <select class="pill results-select"></select>
            <button type="button" class="icon-btn play-btn" title="Play Now">
              <ha-icon icon="mdi:play"></ha-icon>
            </button>
            <button type="button" class="icon-btn queue-btn" title="Add to Queue">
              <ha-icon icon="mdi:playlist-plus"></ha-icon>
            </button>
          </div>
        </div>
      `;

      const input = this.shadowRoot.querySelector("input");
      const resultsSelect = this.shadowRoot.querySelector(".results-select");

      const runSearch = () => {
        const term = input.value.trim();
        if (!term) return;
        const textEntity = findSiblingEntity(
          this._hass,
          this._context.entity_id,
          "text",
          "_search"
        );
        if (textEntity) {
          this._hass.callService("text", "set_value", {
            entity_id: textEntity,
            value: term,
          });
        }
      };

      const triggerSelected = (playType) => {
        const val = resultsSelect.value;
        if (!val) return;
        const idx = val.indexOf(":");
        const mediaType = val.slice(0, idx);
        const mediaId = val.slice(idx + 1);
        this._hass.callService("feishin", "play_media", {
          entity_id: this._context.entity_id,
          media_type: mediaType,
          media_id: mediaId,
          play_type: playType,
        });
      };

      input.addEventListener("click", (e) => e.stopPropagation());
      input.addEventListener("keydown", (e) => {
        e.stopPropagation();
        if (e.key === "Enter") runSearch();
      });
      resultsSelect.addEventListener("click", (e) => e.stopPropagation());
      this.shadowRoot
        .querySelector(".search-btn")
        .addEventListener("click", (e) => {
          e.stopPropagation();
          runSearch();
        });
      this.shadowRoot
        .querySelector(".play-btn")
        .addEventListener("click", (e) => {
          e.stopPropagation();
          triggerSelected("now");
        });
      this.shadowRoot
        .querySelector(".queue-btn")
        .addEventListener("click", (e) => {
          e.stopPropagation();
          triggerSelected("last");
        });
    }

    const resultsRow = this.shadowRoot.querySelector(".results-row");
    const resultsSelect = this.shadowRoot.querySelector(".results-select");
    if (this._lastResults !== serialized) {
      this._lastResults = serialized;
      resultsRow.classList.toggle("hidden", results.length === 0);
      resultsSelect.innerHTML = results
        .map((r) => `<option value="${r.key}">${r.label}</option>`)
        .join("");
    }
  }
}

// ---------------------------------------------------------------------------
// 4. Live Seek & Progress Bar with Scrub Tooltip & Remaining-Time Toggle
// ---------------------------------------------------------------------------
class FeishinSeekFeature extends HTMLElement {
  setConfig(config) { this._config = config; }
  set hass(hass) { this._hass = hass; this._render(); }
  set context(context) { this._context = context; this._render(); }
  static getStubConfig() { return { type: "custom:feishin-seek-feature" }; }

  connectedCallback() {
    this._timer = setInterval(() => this._tick(), 500);
  }

  disconnectedCallback() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
  }

  _formatTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    const mins = Math.floor(s / 60);
    const secs = s % 60;
    return `${mins}:${secs < 10 ? "0" : ""}${secs}`;
  }

  _formatEndTime(pos, duration) {
    if (!Number.isFinite(duration) || duration <= 0) return "0:00";
    if (this._showRemaining) {
      const rem = Math.max(0, Math.ceil(duration - pos));
      return `-${this._formatTime(rem)}`;
    }
    return this._formatTime(duration);
  }

  _computePosition(stateObj) {
    const duration = Number(stateObj.attributes?.media_duration || 0);
    const basePos = Number(stateObj.attributes?.media_position || 0);
    const updatedAt = stateObj.attributes?.media_position_updated_at;

    if (stateObj.state === "playing" && updatedAt) {
      const elapsed = (Date.now() - Date.parse(updatedAt)) / 1000;
      const live = basePos + Math.max(0, elapsed);
      return duration > 0 ? Math.min(duration, live) : live;
    }
    return basePos;
  }

  _render() {
    if (!this._hass || !this._context) return;
    const stateObj = this._hass.states[this._context.entity_id];
    if (!stateObj) return;

    const duration = Number(stateObj.attributes?.media_duration || 0);
    const trackLoaded = Boolean(stateObj.attributes?.track_loaded) && duration > 0;
    const accent = getFeishinAccent(this._hass, stateObj);

    if (!this.shadowRoot) {
      this._showRemaining = false;
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          ${BASE_STYLES}
          .seek-pill {
            padding: 0 12px;
            gap: 10px;
            position: relative;
            user-select: none;
            touch-action: none;
          }
          .time {
            font-size: 11px;
            font-weight: 500;
            font-variant-numeric: tabular-nums;
            color: var(--secondary-text-color);
            flex-shrink: 0;
            min-width: 36px;
          }
          .time.end {
            text-align: right;
            cursor: pointer;
            border-radius: 6px;
            padding: 4px 2px;
            transition: color 0.12s ease;
          }
          .time.end:hover {
            color: var(--primary-text-color);
          }
          .slider-wrap {
            position: relative;
            flex: 1 1 0;
            min-width: 0;
            height: 100%;
            display: flex;
            align-items: center;
          }
          .scrub-tooltip {
            position: absolute;
            bottom: calc(100% + 4px);
            left: 0;
            transform: translateX(-50%) scale(0.9);
            background: var(--ha-card-background, var(--card-background-color, #1c1c1c));
            color: var(--primary-text-color);
            border: 1px solid var(--divider-color, rgba(255, 255, 255, 0.12));
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.28);
            border-radius: 8px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.12s ease, transform 0.12s ease;
            z-index: 10;
          }
          .scrub-tooltip.visible {
            opacity: 1;
            transform: translateX(-50%) scale(1);
          }
          input[type="range"] {
            -webkit-appearance: none;
            appearance: none;
            width: 100%;
            height: 6px;
            border-radius: 3px;
            background: rgba(var(--rgb-primary-text-color, 150, 150, 150), 0.18);
            outline: none;
            cursor: pointer;
            margin: 0;
          }
          input[type="range"]::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: var(--feishin-accent, var(--primary-color));
            cursor: pointer;
            transition: transform 0.12s ease;
          }
          input[type="range"]:hover::-webkit-slider-thumb,
          input[type="range"]:active::-webkit-slider-thumb {
            transform: scale(1.25);
          }
          input[type="range"]::-moz-range-thumb {
            width: 14px;
            height: 14px;
            border: none;
            border-radius: 50%;
            background: var(--feishin-accent, var(--primary-color));
            cursor: pointer;
          }
        </style>
        <div class="pill seek-pill">
          <span class="time start">0:00</span>
          <div class="slider-wrap">
            <div class="scrub-tooltip">0:00 / 0:00</div>
            <input type="range" min="0" max="100" step="1" value="0" aria-label="Seek position" />
          </div>
          <span class="time end" role="button" tabindex="0" title="Toggle remaining time">0:00</span>
        </div>
      `;

      const slider = this.shadowRoot.querySelector("input[type='range']");
      const tooltip = this.shadowRoot.querySelector(".scrub-tooltip");
      const startLabel = this.shadowRoot.querySelector(".time.start");
      const endLabel = this.shadowRoot.querySelector(".time.end");

      const toggleEndMode = (e) => {
        e.stopPropagation();
        this._showRemaining = !this._showRemaining;
        const val = Number(slider.value);
        const max = Number(slider.max);
        endLabel.textContent = this._formatEndTime(val, max);
      };

      endLabel.addEventListener("click", toggleEndMode);
      endLabel.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          toggleEndMode(e);
        }
      });

      const showTooltip = (val, max) => {
        this._positionTooltip(slider, tooltip, val, max);
        tooltip.classList.add("visible");
      };

      const hideTooltip = () => {
        if (!this._dragging) {
          tooltip.classList.remove("visible");
        }
      };

      slider.addEventListener("click", (e) => e.stopPropagation());

      slider.addEventListener("pointerenter", () => {
        if (!this._dragging) {
          showTooltip(Number(slider.value), Number(slider.max));
        }
      });

      slider.addEventListener("pointermove", (e) => {
        if (this._dragging) return;
        const rect = slider.getBoundingClientRect();
        const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
        const max = Number(slider.max);
        const hoverSec = Math.round(ratio * max);
        this._positionTooltip(slider, tooltip, hoverSec, max);
      });

      slider.addEventListener("pointerleave", hideTooltip);

      slider.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        this._dragging = true;
        showTooltip(Number(slider.value), Number(slider.max));
      });

      slider.addEventListener("input", (e) => {
        e.stopPropagation();
        const val = Number(slider.value);
        const max = Number(slider.max);
        startLabel.textContent = this._formatTime(val);
        endLabel.textContent = this._formatEndTime(val, max);
        this._updateFill(slider, val, max);
        showTooltip(val, max);
      });

      slider.addEventListener("change", (e) => {
        e.stopPropagation();
        const targetSec = Number(slider.value);
        this._dragging = false;
        tooltip.classList.remove("visible");
        this._hass.callService("media_player", "media_seek", {
          entity_id: this._context.entity_id,
          seek_position: targetSec,
        });
      });

      window.addEventListener("pointerup", () => {
        if (this._dragging) {
          this._dragging = false;
          tooltip.classList.remove("visible");
        }
      });
    }

    const pill = this.shadowRoot.querySelector(".seek-pill");
    const slider = this.shadowRoot.querySelector("input[type='range']");
    const endLabel = this.shadowRoot.querySelector(".time.end");

    pill.style.setProperty("--feishin-accent", accent);
    pill.classList.toggle("disabled", !trackLoaded);

    if (trackLoaded) {
      slider.max = Math.floor(duration);
      const pos = this._dragging ? Number(slider.value) : this._computePosition(stateObj);
      endLabel.textContent = this._formatEndTime(pos, duration);
    } else {
      slider.max = 100;
      slider.value = 0;
      this.shadowRoot.querySelector(".time.start").textContent = "0:00";
      endLabel.textContent = this._showRemaining ? "-0:00" : "0:00";
      this._updateFill(slider, 0, 100);
      return;
    }

    this._tick();
  }

  _positionTooltip(slider, tooltip, val, max) {
    const pct = max > 0 ? Math.min(1, Math.max(0, val / max)) : 0;
    const thumbRadius = 7;
    const trackWidth = slider.clientWidth || 100;
    const px = thumbRadius + pct * (trackWidth - thumbRadius * 2);
    tooltip.style.left = `${px}px`;
    tooltip.textContent = `${this._formatTime(val)} / ${this._formatTime(max)}`;
  }

  _tick() {
    if (!this.shadowRoot || !this._hass || !this._context || this._dragging) return;
    const stateObj = this._hass.states[this._context.entity_id];
    if (!stateObj) return;

    const duration = Number(stateObj.attributes?.media_duration || 0);
    if (!stateObj.attributes?.track_loaded || duration <= 0) return;

    const pos = this._computePosition(stateObj);
    const slider = this.shadowRoot.querySelector("input[type='range']");
    slider.value = Math.floor(pos);
    this.shadowRoot.querySelector(".time.start").textContent = this._formatTime(pos);
    this.shadowRoot.querySelector(".time.end").textContent = this._formatEndTime(pos, duration);
    this._updateFill(slider, pos, duration);
  }

  _updateFill(slider, val, max) {
    const pct = max > 0 ? Math.min(100, Math.max(0, (val / max) * 100)) : 0;
    slider.style.background = `linear-gradient(to right, var(--feishin-accent, var(--primary-color)) ${pct}%, rgba(150, 150, 150, 0.22) ${pct}%)`;
  }
}

customElements.define("feishin-rating-favorite-feature", FeishinRatingFavoriteFeature);
customElements.define("feishin-playlist-feature", FeishinPlaylistFeature);
customElements.define("feishin-search-feature", FeishinSearchFeature);
customElements.define("feishin-seek-feature", FeishinSeekFeature);

window.customCardFeatures = window.customCardFeatures || [];
window.customCardFeatures.push(
  {
    type: "feishin-rating-favorite-feature",
    name: "Feishin Rating & Favourite",
    supported: isFeishinMediaPlayer,
    isSupported: isFeishinMediaPlayer,
    configurable: false,
  },
  {
    type: "feishin-playlist-feature",
    name: "Feishin Playlist Selector",
    supported: isFeishinMediaPlayer,
    isSupported: isFeishinMediaPlayer,
    configurable: false,
  },
  {
    type: "feishin-search-feature",
    name: "Feishin Search & Queue",
    supported: isFeishinMediaPlayer,
    isSupported: isFeishinMediaPlayer,
    configurable: false,
  },
  {
    type: "feishin-seek-feature",
    name: "Feishin Seek Bar",
    supported: isFeishinMediaPlayer,
    isSupported: isFeishinMediaPlayer,
    configurable: false,
  }
);
