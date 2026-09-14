#!/usr/bin/env python3
"""
Immich Kiosk - Raspberry Pi Fullscreen Photo Slideshow
A beautiful, touch/keyboard-friendly kiosk for your Immich photo library.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import requests
import threading
import json
import os
import time
import random
import io
from PIL import Image, ImageTk, ImageEnhance, ImageFilter
import configparser
import sys

CONFIG_FILE = os.path.expanduser("~/.immich_kiosk.ini")

# ─────────────────────────────────────────────
#  Colour palette & design tokens
# ─────────────────────────────────────────────
BG      = "#0a0a0f"
SURFACE = "#13131a"
CARD    = "#1c1c28"
ACCENT  = "#7c6af7"
ACCENT2 = "#a78bfa"
TEXT    = "#e8e6f0"
SUBTEXT = "#9490a8"
SUCCESS = "#4ade80"
WARN    = "#facc15"
DANGER  = "#f87171"
WHITE   = "#ffffff"

FONT_TITLE  = ("Georgia", 28, "bold")
FONT_LABEL  = ("Georgia", 12)
FONT_SMALL  = ("Georgia", 10)
FONT_MONO   = ("Courier New", 11)
FONT_BTN    = ("Georgia", 13, "bold")
FONT_HERO   = ("Georgia", 42, "bold")


CLOCK_FONTS = ["Georgia", "Helvetica", "Courier New", "Arial", "Times New Roman"]
CLOCK_SIZES = [24, 32, 40, 48, 56, 64, 72]


def load_config():
    cfg = configparser.ConfigParser()
    cfg.read(CONFIG_FILE)
    return {
        "url":        cfg.get("immich", "url",        fallback=""),
        "api_key":    cfg.get("immich", "api_key",    fallback=""),
        "interval":   cfg.getint("settings", "interval",   fallback=10),
        "brightness": cfg.getfloat("settings", "brightness", fallback=1.0),
        "random":     cfg.getboolean("settings", "random",  fallback=True),
        "clock_font": cfg.get("settings", "clock_font", fallback="Georgia"),
        "clock_size": cfg.getint("settings", "clock_size", fallback=48),
    }


def save_config(data: dict):
    cfg = configparser.ConfigParser()
    cfg["immich"]   = {"url": data["url"], "api_key": data["api_key"]}
    cfg["settings"] = {
        "interval":   str(data["interval"]),
        "brightness": str(data["brightness"]),
        "random":     str(data["random"]),
        "clock_font": str(data.get("clock_font", "Georgia")),
        "clock_size": str(data.get("clock_size", 48)),
    }
    with open(CONFIG_FILE, "w") as f:
        cfg.write(f)


# ─────────────────────────────────────────────
#  Immich API helper
# ─────────────────────────────────────────────
class ImmichClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key  = api_key
        self.session  = requests.Session()
        self.session.headers.update({
            "x-api-key":    api_key,
            "Accept":       "application/json",
        })
        self.session.timeout = 15

    def ping(self) -> bool:
        try:
            r = self.session.get(f"{self.base_url}/api/server/ping")
            return r.status_code == 200
        except Exception:
            return False

    def get_all_asset_ids(self, status_cb=None) -> list:
        """Fetch all image asset IDs, trying multiple strategies for different Immich versions."""

        def _cb(msg):
            if status_cb:
                status_cb(msg)

        # ── Strategy 1: /api/assets (works on most versions) ──────────────
        _cb("Trying /api/assets endpoint…")
        ids = self._fetch_via_assets_endpoint()
        if ids:
            _cb(f"Found {len(ids)} assets via /api/assets")
            return ids

        # ── Strategy 2: POST /api/search/metadata ─────────────────────────
        _cb("Trying /api/search/metadata endpoint…")
        ids = self._fetch_via_search_metadata()
        if ids:
            _cb(f"Found {len(ids)} assets via search/metadata")
            return ids

        # ── Strategy 3: POST /api/search/quick-filters (older Immich) ─────
        _cb("Trying /api/search/quick-filters endpoint…")
        ids = self._fetch_via_quick_filters()
        if ids:
            _cb(f"Found {len(ids)} assets via quick-filters")
            return ids

        # ── Strategy 4: /api/timeline/buckets + /api/timeline/bucket ──────
        _cb("Trying timeline endpoint…")
        ids = self._fetch_via_timeline()
        if ids:
            _cb(f"Found {len(ids)} assets via timeline")
            return ids

        _cb("No assets found on any endpoint.")
        return []

    def _fetch_via_assets_endpoint(self) -> list:
        """GET /api/assets with pagination — works on Immich v1.90+"""
        ids = []
        page = 1
        size = 500
        while True:
            try:
                r = self.session.get(
                    f"{self.base_url}/api/assets",
                    params={"page": page, "size": size, "type": "IMAGE", "isVisible": "true"},
                    timeout=20,
                )
                if r.status_code != 200:
                    break
                data = r.json()
                # Response can be a list or dict with items/assets key
                if isinstance(data, list):
                    items = data
                elif isinstance(data, dict):
                    items = data.get("items") or data.get("assets") or data.get("data") or []
                else:
                    break
                if not items:
                    break
                ids.extend(a["id"] for a in items if a.get("type") in ("IMAGE", None))
                if len(items) < size:
                    break
                page += 1
            except Exception:
                break
        return ids

    def _fetch_via_search_metadata(self) -> list:
        """POST /api/search/metadata — works on Immich v1.84-1.105"""
        ids = []
        page = 1
        while True:
            try:
                r = self.session.post(
                    f"{self.base_url}/api/search/metadata",
                    json={"type": "IMAGE", "page": page, "size": 1000, "isVisible": True},
                    timeout=20,
                )
                if r.status_code != 200:
                    break
                data = r.json()
                # Nested assets object
                assets_obj = data.get("assets") or data
                items = assets_obj.get("items") or assets_obj.get("data") or []
                if isinstance(data, list):
                    items = data
                if not items:
                    break
                ids.extend(a["id"] for a in items)
                total = assets_obj.get("total", 0) if isinstance(assets_obj, dict) else 0
                if len(ids) >= total > 0 or len(items) < 1000:
                    break
                page += 1
            except Exception:
                break
        return ids

    def _fetch_via_quick_filters(self) -> list:
        """POST /api/search/quick-filters — older Immich compatibility"""
        ids = []
        try:
            r = self.session.post(
                f"{self.base_url}/api/search/quick-filters",
                json={"type": "IMAGE"},
                timeout=20,
            )
            if r.status_code == 200:
                data = r.json()
                items = data if isinstance(data, list) else data.get("items", [])
                ids = [a["id"] for a in items]
        except Exception:
            pass
        return ids

    def _fetch_via_timeline(self) -> list:
        """GET /api/timeline/buckets then fetch each bucket — v1.100+ fallback"""
        ids = []
        try:
            r = self.session.get(
                f"{self.base_url}/api/timeline/buckets",
                params={"size": "MONTH", "isArchived": "false"},
                timeout=20,
            )
            if r.status_code != 200:
                return []
            buckets = r.json()
            if not isinstance(buckets, list):
                return []
            for bucket in buckets[:24]:  # limit to 24 months to avoid very long loads
                try:
                    timeBucket = bucket.get("timeBucket", "")
                    rb = self.session.get(
                        f"{self.base_url}/api/timeline/bucket",
                        params={"size": "MONTH", "timeBucket": timeBucket, "isArchived": "false"},
                        timeout=20,
                    )
                    if rb.status_code == 200:
                        assets = rb.json()
                        if isinstance(assets, list):
                            ids.extend(a["id"] for a in assets if a.get("type") == "IMAGE")
                except Exception:
                    continue
        except Exception:
            pass
        return ids

    def get_image_bytes(self, asset_id: str) -> bytes | None:
        try:
            r = self.session.get(
                f"{self.base_url}/api/assets/{asset_id}/thumbnail",
                params={"size": "preview"},
                timeout=20,
            )
            if r.status_code == 200:
                return r.content
        except Exception:
            pass
        return None

    def get_asset_info(self, asset_id: str) -> dict:
        try:
            r = self.session.get(f"{self.base_url}/api/assets/{asset_id}")
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        return {}


# ─────────────────────────────────────────────
#  Setup / Login screen
# ─────────────────────────────────────────────
class SetupScreen(tk.Frame):
    def __init__(self, master, on_connect):
        super().__init__(master, bg=BG)
        self.on_connect = on_connect
        self.cfg = load_config()
        self._build()

    def _build(self):
        # Decorative left gradient strip
        strip = tk.Frame(self, bg=ACCENT, width=6)
        strip.pack(side="left", fill="y")

        content = tk.Frame(self, bg=BG)
        content.pack(expand=True, fill="both", padx=60, pady=0)

        # ── Top-right quit button — always visible, no connection needed ──
        top_bar = tk.Frame(content, bg=BG)
        top_bar.pack(fill="x", pady=(16, 0))
        tk.Button(
            top_bar, text="⏻  Quit to Desktop",
            font=FONT_SMALL, fg=DANGER, bg=BG,
            activebackground=CARD, activeforeground=DANGER,
            relief="flat", cursor="hand2", padx=12, pady=6,
            bd=0, highlightthickness=0,
            command=self._quit_to_desktop,
        ).pack(side="right")

        # Hero header
        tk.Frame(content, bg=BG, height=20).pack()
        tk.Label(content, text="✦ IMMICH", font=FONT_HERO,
                 fg=ACCENT2, bg=BG).pack(anchor="w")
        tk.Label(content, text="KIOSK", font=("Georgia", 42),
                 fg=TEXT, bg=BG).pack(anchor="w")
        tk.Label(content, text="Raspberry Pi Photo Slideshow",
                 font=FONT_LABEL, fg=SUBTEXT, bg=BG).pack(anchor="w", pady=(4, 32))

        self._field(content, "Server URL", "url_var",
                    self.cfg["url"] or "http://your-immich-server:2283",
                    "🌐")
        tk.Frame(content, bg=BG, height=16).pack()
        self._field(content, "API Key", "key_var",
                    self.cfg["api_key"], "🔑", show="•")

        tk.Frame(content, bg=BG, height=32).pack()

        # Connect button row
        btn_row = tk.Frame(content, bg=BG)
        btn_row.pack(anchor="w")

        self.btn = tk.Button(
            btn_row, text="CONNECT  →",
            font=FONT_BTN, fg=WHITE, bg=ACCENT,
            activebackground=ACCENT2, activeforeground=WHITE,
            relief="flat", cursor="hand2", padx=32, pady=14,
            command=self._connect,
        )
        self.btn.pack(side="left")

        self.status_lbl = tk.Label(content, text="", font=FONT_SMALL,
                                   fg=SUBTEXT, bg=BG)
        self.status_lbl.pack(anchor="w", pady=(12, 0))

        # Footer — keyboard hints + network status
        tk.Frame(content, bg=BG).pack(expand=True)
        footer = tk.Frame(content, bg=BG)
        footer.pack(fill="x", pady=20)

        tk.Label(footer,
                 text="Ctrl+Q  quit  ·  Esc  return to this screen",
                 font=FONT_SMALL, fg=SUBTEXT, bg=BG, anchor="w").pack(side="left")

        # Live network indicator
        self.net_lbl = tk.Label(footer, text="", font=FONT_SMALL, bg=BG)
        self.net_lbl.pack(side="right")
        self._poll_network()

    def _poll_network(self):
        """Check network connectivity every 5 s and show status in footer."""
        import socket
        def _check():
            try:
                socket.setdefaulttimeout(2)
                socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("8.8.8.8", 53))
                return True
            except Exception:
                return False

        def _run():
            online = _check()
            try:
                self.after(0, lambda: self.net_lbl.config(
                    text="🟢  Network OK" if online else "🔴  No network",
                    fg=SUCCESS if online else DANGER,
                ))
                self.after(5000, self._poll_network)
            except Exception:
                pass  # widget destroyed — stop polling

        threading.Thread(target=_run, daemon=True, name="net-check").start()

    def _quit_to_desktop(self):
        """Write sentinel and destroy — returns user to desktop."""
        try:
            import os
            sentinel = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), ".kiosk_quit")
            with open(sentinel, "w") as f:
                f.write("quit")
        except Exception:
            pass
        self.master.destroy()

    def _field(self, parent, label, attr, default, icon, show=None):
        row = tk.Frame(parent, bg=BG)
        row.pack(anchor="w", fill="x")

        tk.Label(row, text=f"{icon}  {label}", font=FONT_LABEL,
                 fg=SUBTEXT, bg=BG).pack(anchor="w")
        var = tk.StringVar(value=default)
        setattr(self, attr, var)

        entry_frame = tk.Frame(row, bg=CARD, highlightbackground=ACCENT,
                               highlightthickness=1)
        entry_frame.pack(anchor="w", fill="x", pady=(4, 0), ipadx=4, ipady=4)
        e = tk.Entry(entry_frame, textvariable=var, font=FONT_MONO,
                     fg=TEXT, bg=CARD, insertbackground=ACCENT2,
                     relief="flat", show=show or "")
        e.pack(fill="x", padx=10, pady=6)

    def _set_status(self, msg, color=SUBTEXT):
        self.status_lbl.config(text=msg, fg=color)
        self.status_lbl.update()

    def _connect(self):
        url = self.url_var.get().strip()
        key = self.key_var.get().strip()
        if not url or not key:
            self._set_status("⚠  Please enter both URL and API Key.", WARN)
            return

        self.btn.config(state="disabled", text="Connecting…")
        self._set_status("Contacting server…", SUBTEXT)
        self.update()

        def _try():
            client = ImmichClient(url, key)
            if client.ping():
                self.after(0, lambda: self._set_status("✔  Connected! Searching for assets…", SUCCESS))
                def _status_cb(msg):
                    self.after(0, lambda m=msg: self._set_status(m, SUBTEXT))
                ids = client.get_all_asset_ids(status_cb=_status_cb)
                if not ids:
                    self.after(0, lambda: self._fail(
                        "No image assets found. Ensure your account has photos "
                        "and the API key has read permission."))
                    return
                save_config({
                    **load_config(),
                    "url": url,
                    "api_key": key,
                })
                self.after(0, lambda: self.on_connect(client, ids))
            else:
                self.after(0, lambda: self._fail("Cannot reach server. Check URL / API key."))

        threading.Thread(target=_try, daemon=True).start()

    def _fail(self, msg):
        self._set_status(f"✗  {msg}", DANGER)
        self.btn.config(state="normal", text="CONNECT  →")


# ─────────────────────────────────────────────
#  Kiosk / Slideshow screen
# ─────────────────────────────────────────────
class KioskScreen(tk.Frame):
    def __init__(self, master, client: ImmichClient, asset_ids: list,
                 cfg: dict, on_exit):
        super().__init__(master, bg="black")
        self.client     = client
        self.asset_ids  = list(asset_ids)
        self.cfg        = cfg
        self.on_exit    = on_exit

        self.index      = 0
        self.history    = []        # visited indices (capped at 50)
        self.paused     = False
        self.brightness  = cfg.get("brightness", 1.0)
        self.interval    = cfg.get("interval", 10)
        self.random_mode = cfg.get("random", True)
        self.clock_font  = cfg.get("clock_font", "Georgia")
        self.clock_size  = cfg.get("clock_size", 48)
        self._clock_after = None

        self._tk_image      = None
        self._prev_tk_image = None   # hold one extra ref to prevent GC flicker
        self._after_id      = None
        self._watchdog_id   = None
        self._load_thread   = None
        self._loading       = False  # True while a photo load is in flight
        self._load_lock     = threading.Lock()
        self._prefetch      = {}     # id -> bytes  (max 3 entries)
        self._current_info  = {}     # id -> metadata dict (max 50 entries)
        self._last_advance  = time.time()  # for watchdog
        self._portrait_pending = None  # (asset_id, img) waiting for a partner

        # Shuffle once upfront
        if self.random_mode:
            random.shuffle(self.asset_ids)

        self._build_ui()
        self._bind_keys()
        self._show_photo(0)

    # ── UI ────────────────────────────────────
    def _build_ui(self):
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        # Photo canvas
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        # HUD overlay (semi-transparent bottom bar)
        self.hud = tk.Frame(self, bg="#000000")
        self.hud.grid(row=0, column=0, sticky="sew")
        self.hud.grid_remove()         # hidden by default

        self._build_hud()

        # Overlay for loading / errors
        self.overlay_lbl = tk.Label(
            self, text="", font=("Georgia", 16), fg=WHITE,
            bg="black", wraplength=600, justify="center"
        )

        # Clock drawn directly on canvas so we can do outline + no-bg effect
        self._clock_text_ids = []  # canvas item ids for outline + fill layers
        self._tick_clock()

        # Show HUD on mouse move
        self.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Motion>", self._on_motion)
        self._hud_hide_after = None
        self._hud_visible = False

    def _tick_clock(self):
        """Redraw the clock on the canvas every second — 12-hour HH:MM, white with black outline."""
        now = time.strftime("%I:%M %p").lstrip("0")  # 12-hour, strip leading zero → "9:45 AM"
        self._draw_clock(now)
        self._clock_after = self.after(1000, self._tick_clock)

    def _draw_clock(self, text: str = None):
        """Draw clock text on canvas with a black outline (no background fill)."""
        if not hasattr(self, "canvas"):
            return
        # Remove old clock items
        for item_id in getattr(self, "_clock_text_ids", []):
            try:
                self.canvas.delete(item_id)
            except Exception:
                pass
        self._clock_text_ids = []

        if text is None:
            text = time.strftime("%I:%M %p").lstrip("0")

        W = self.canvas.winfo_width()
        H = self.canvas.winfo_height()
        if W < 10 or H < 10:
            return

        font = (self.clock_font, self.clock_size, "bold")
        x = W - 24
        y = H - 24

        # Draw black outline by rendering text offset in 8 directions
        for dx, dy in [(-2,-2),(0,-2),(2,-2),(-2,0),(2,0),(-2,2),(0,2),(2,2)]:
            item = self.canvas.create_text(
                x + dx, y + dy, text=text, anchor="se",
                font=font, fill="black",
            )
            self._clock_text_ids.append(item)

        # Draw white fill on top
        item = self.canvas.create_text(
            x, y, text=text, anchor="se",
            font=font, fill="white",
        )
        self._clock_text_ids.append(item)

    def _update_clock_font(self):
        """Re-draw clock with updated font/size after settings change."""
        self._draw_clock()

    def _build_hud(self):
        hud = self.hud
        hud.configure(pady=0)

        # Progress bar
        self.progress_var = tk.DoubleVar(value=0)
        self.progress = ttk.Progressbar(
            hud, variable=self.progress_var,
            maximum=100, length=400,
        )

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("hud.Horizontal.TProgressbar",
                        troughcolor="#222230", background=ACCENT,
                        bordercolor="#222230", lightcolor=ACCENT2,
                        darkcolor=ACCENT)
        self.progress.configure(style="hud.Horizontal.TProgressbar")

        # Info row
        info_row = tk.Frame(hud, bg="#000000")
        info_row.pack(fill="x", padx=20, pady=(10, 4))

        self.info_lbl = tk.Label(info_row, text="", font=FONT_LABEL,
                                 fg=TEXT, bg="#000000", anchor="w")
        self.info_lbl.pack(side="left", expand=True, fill="x")

        self.count_lbl = tk.Label(info_row, text="", font=FONT_SMALL,
                                  fg=SUBTEXT, bg="#000000")
        self.count_lbl.pack(side="right")

        # Controls row
        ctrl = tk.Frame(hud, bg="#000000")
        ctrl.pack(fill="x", padx=20, pady=(0, 14))

        btn_cfg = dict(font=FONT_BTN, bg="#111118", fg=WHITE,
                       activebackground=ACCENT, activeforeground=WHITE,
                       relief="flat", cursor="hand2", padx=16, pady=8,
                       bd=0, highlightthickness=0)

        self.btn_prev     = tk.Button(ctrl, text="⏮", command=self.prev_photo, **btn_cfg)
        self.btn_pause    = tk.Button(ctrl, text="⏸", command=self.toggle_pause, **btn_cfg)
        self.btn_next     = tk.Button(ctrl, text="⏭", command=self.next_photo, **btn_cfg)
        self.btn_settings = tk.Button(ctrl, text="⚙", command=self._open_settings, **btn_cfg)
        self.btn_exit     = tk.Button(ctrl, text="↩  Setup", command=self.on_exit,
                                      **{**btn_cfg, "bg": "#1a1a2e", "fg": SUBTEXT})
        self.btn_quit     = tk.Button(ctrl, text="⏻  Quit", command=self._confirm_quit,
                                      **{**btn_cfg, "bg": "#2a1010", "fg": DANGER})

        for b in (self.btn_prev, self.btn_pause, self.btn_next,
                  self.btn_settings, self.btn_exit, self.btn_quit):
            b.pack(side="left", padx=4)

        # Brightness slider
        tk.Label(ctrl, text="☀", font=FONT_LABEL, fg=SUBTEXT,
                 bg="#000000").pack(side="right", padx=(0, 4))
        self.bright_slider = tk.Scale(
            ctrl, from_=0.2, to=1.8, resolution=0.05,
            orient="horizontal", length=140,
            variable=tk.DoubleVar(value=self.brightness),
            command=self._on_brightness,
            bg="#111118", fg=TEXT, troughcolor=CARD,
            highlightthickness=0, sliderrelief="flat",
            font=FONT_SMALL, showvalue=False,
        )
        self.bright_slider.set(self.brightness)
        self.bright_slider.pack(side="right", padx=8)

        # Interval slider
        tk.Label(ctrl, text="⏱", font=FONT_LABEL, fg=SUBTEXT,
                 bg="#000000").pack(side="right", padx=(12, 4))
        self.interval_slider = tk.Scale(
            ctrl, from_=3, to=120, resolution=1,
            orient="horizontal", length=140,
            command=self._on_interval,
            bg="#111118", fg=TEXT, troughcolor=CARD,
            highlightthickness=0, sliderrelief="flat",
            font=FONT_SMALL, showvalue=True, label="",
        )
        self.interval_slider.set(self.interval)
        self.interval_slider.pack(side="right", padx=8)

        self.progress.pack(fill="x", padx=20, pady=(0, 4))

    # ── Key bindings ──────────────────────────
    def _bind_keys(self):
        self.master.bind("<Escape>",       lambda e: self.on_exit())
        self.master.bind("<space>",        lambda e: self.toggle_pause())
        self.master.bind("<Left>",         lambda e: self.prev_photo())
        self.master.bind("<Right>",        lambda e: self.next_photo())
        self.master.bind("<Up>",           lambda e: self._adj_brightness(0.1))
        self.master.bind("<Down>",         lambda e: self._adj_brightness(-0.1))
        self.master.bind("<plus>",         lambda e: self._adj_interval(5))
        self.master.bind("<minus>",        lambda e: self._adj_interval(-5))
        self.master.bind("<f>",            lambda e: self._toggle_fullscreen())
        self.master.bind("<h>",            lambda e: self._toggle_hud())

    # ── Photo display ─────────────────────────
    @staticmethod
    def _is_portrait(img: "Image.Image") -> bool:
        """Return True if image is taller than wide (portrait orientation)."""
        w, h = img.size
        return h > w

    def _show_photo(self, index: int):
        # Prevent re-entrant loads stacking up
        if self._loading:
            return
        self._loading = True

        self.index = index % len(self.asset_ids)
        asset_id = self.asset_ids[self.index]

        self._cancel_timer()
        self._update_hud_labels(asset_id)

        self.overlay_lbl.place(relx=0.5, rely=0.5, anchor="center")
        self.overlay_lbl.config(text="Loading…")

        # Cap history size to prevent unbounded memory growth
        if len(self.history) > 50:
            self.history = self.history[-50:]

        # Purge stale metadata cache
        if len(self._current_info) > 50:
            keys = list(self._current_info.keys())
            for k in keys[:-20]:
                del self._current_info[k]

        def _load():
            try:
                with self._load_lock:
                    data = self._prefetch.pop(asset_id, None)
                if data is None:
                    data = self.client.get_image_bytes(asset_id)
                if data:
                    try:
                        img = Image.open(io.BytesIO(data))
                        img.load()   # force decode inside thread, not on main thread
                        img = img.convert("RGB")

                        if self._is_portrait(img):
                            # Portrait: check if we already have a pending partner
                            if self._portrait_pending is not None:
                                # We have two portrait images — render them side by side
                                first_id, first_img = self._portrait_pending
                                self._portrait_pending = None
                                self.after(0, lambda: self._render_pair(
                                    first_img, first_id, img, asset_id))
                            else:
                                # Hold this one and load the next immediately
                                self._portrait_pending = (asset_id, img)
                                self._loading = False
                                # Advance index and load next photo right away
                                self.after(0, lambda: self._show_photo(self.index + 1))
                                return
                        else:
                            # Landscape — clear any pending portrait and show solo
                            self._portrait_pending = None
                            self.after(0, lambda: self._render_image(img, asset_id))
                    except Exception as ex:
                        self._portrait_pending = None
                        self.after(0, lambda: self._show_error(f"Image error: {ex}"))
                else:
                    self._portrait_pending = None
                    self.after(0, lambda: self._show_error("Failed to load image."))
            finally:
                self._loading = False
                # Pre-fetch next two in background
                self._prefetch_next()

        self._load_thread = threading.Thread(target=_load, daemon=True, name="photo-load")
        self._load_thread.start()

    def _fit_image(self, img: "Image.Image", max_w: int, max_h: int) -> "Image.Image":
        """Resize image to fit within max_w x max_h, preserving aspect ratio."""
        iw, ih = img.size
        scale = min(max_w / iw, max_h / ih)
        nw, nh = max(1, int(iw * scale)), max(1, int(ih * scale))
        resample = Image.BILINEAR if (nw * nh > 1_000_000) else Image.LANCZOS
        return img.resize((nw, nh), resample)

    def _apply_brightness(self, img: "Image.Image") -> "Image.Image":
        return ImageEnhance.Brightness(img).enhance(self.brightness)

    def _render_image(self, img: "Image.Image", asset_id: str):
        """Render a single (landscape or solo portrait) image centred on canvas."""
        self.overlay_lbl.place_forget()

        W = self.canvas.winfo_width()  or self.winfo_width()
        H = self.canvas.winfo_height() or self.winfo_height()
        if W < 10 or H < 10:
            self.after(100, lambda: self._render_image(img, asset_id))
            return

        img = self._fit_image(img, W, H)
        img = self._apply_brightness(img)

        self._prev_tk_image = self._tk_image
        self._tk_image = ImageTk.PhotoImage(img)

        self.canvas.delete("all")
        self.canvas.create_image(W // 2, H // 2, image=self._tk_image, anchor="center")
        self._prev_tk_image = None

        self._draw_watermark(asset_id, W, H)
        self._draw_clock()   # redraw clock on top after canvas wipe
        self._on_render_complete(asset_id)

    def _render_pair(self, img_l: "Image.Image", id_l: str,
                     img_r: "Image.Image", id_r: str):
        """Render two portrait images side by side filling the screen."""
        self.overlay_lbl.place_forget()

        W = self.canvas.winfo_width()  or self.winfo_width()
        H = self.canvas.winfo_height() or self.winfo_height()
        if W < 10 or H < 10:
            self.after(100, lambda: self._render_pair(img_l, id_l, img_r, id_r))
            return

        GAP = 6                      # pixel gap between the two photos
        half_w = (W - GAP) // 2

        img_l = self._fit_image(img_l, half_w, H)
        img_r = self._fit_image(img_r, half_w, H)
        img_l = self._apply_brightness(img_l)
        img_r = self._apply_brightness(img_r)

        # Compose onto a single black canvas image
        combined = Image.new("RGB", (W, H), (0, 0, 0))
        # Centre each photo vertically in its half
        lx = (half_w - img_l.width) // 2
        ly = (H - img_l.height) // 2
        rx = half_w + GAP + (half_w - img_r.width) // 2
        ry = (H - img_r.height) // 2
        combined.paste(img_l, (lx, ly))
        combined.paste(img_r, (rx, ry))

        self._prev_tk_image = self._tk_image
        self._tk_image = ImageTk.PhotoImage(combined)

        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self._tk_image, anchor="nw")
        self._prev_tk_image = None

        # Watermark for both photos
        self._draw_watermark(id_l, half_w, H, x_offset=0)
        self._draw_watermark(id_r, W, H, x_offset=0)
        self._draw_clock()   # redraw clock on top after canvas wipe
        self._on_render_complete(id_r)

    def _draw_watermark(self, asset_id: str, W: int, H: int, x_offset: int = 0):
        info = self._current_info.get(asset_id, {})
        date_str = info.get("localDateTime", "")[:10] if info else ""
        if date_str:
            self.canvas.create_text(
                W - 16, H - 16, text=date_str,
                font=FONT_SMALL, fill="#ffffff44", anchor="se",
            )

    def _on_render_complete(self, asset_id: str):
        """Shared post-render logic for both single and pair renders."""
        self._last_advance = time.time()
        self._update_progress()
        if not self.paused:
            self._schedule_next()
        if self._watchdog_id is None:
            self._start_watchdog()
        # Async metadata fetch
        if asset_id not in self._current_info:
            def _get_info():
                try:
                    d = self.client.get_asset_info(asset_id)
                    self._current_info[asset_id] = d
                    if d:
                        name = d.get("originalFileName", "")
                        date = d.get("localDateTime", "")[:10]
                        self.after(0, lambda: self.info_lbl.config(
                            text=f"{name}   {date}"))
                except Exception:
                    pass
            threading.Thread(target=_get_info, daemon=True, name="meta-fetch").start()

    def _prefetch_next(self):
        # Prefetch next 2 images — needed so portrait pairs load without waiting
        next_ids = [
            self.asset_ids[(self.index + 1) % len(self.asset_ids)],
            self.asset_ids[(self.index + 2) % len(self.asset_ids)],
        ]
        # Evict stale entries
        for k in list(self._prefetch.keys()):
            if k not in next_ids:
                del self._prefetch[k]
        for nid in next_ids:
            if nid not in self._prefetch:
                def _fetch(asset_id=nid):
                    try:
                        data = self.client.get_image_bytes(asset_id)
                        if data:
                            with self._load_lock:
                                self._prefetch[asset_id] = data
                    except Exception:
                        pass
                threading.Thread(target=_fetch, daemon=True, name="prefetch").start()

    def _show_error(self, msg: str):
        self._loading = False
        self.canvas.delete("all")
        self.overlay_lbl.place(relx=0.5, rely=0.5, anchor="center")
        self.overlay_lbl.config(text=f"⚠  {msg}", fg=WARN)
        if not self.paused:
            self._schedule_next()

    # ── Watchdog — kicks the slideshow if it stalls ──
    def _start_watchdog(self):
        self._watchdog_id = self.after(5000, self._watchdog_tick)

    def _watchdog_tick(self):
        """Called every 5 s. If slideshow has stalled for >interval+30s, force-advance."""
        if self.paused:
            self._watchdog_id = self.after(5000, self._watchdog_tick)
            return
        stall_limit = max(self.interval + 30, 60)
        stalled_for = time.time() - self._last_advance
        if stalled_for > stall_limit:
            # Reset loading flag in case a thread died mid-load
            self._loading = False
            self._cancel_timer()
            self.next_photo()
        self._watchdog_id = self.after(5000, self._watchdog_tick)

    def _stop_watchdog(self):
        if self._watchdog_id:
            self.after_cancel(self._watchdog_id)
            self._watchdog_id = None

    # ── Timer / progress ──────────────────────
    def _schedule_next(self):
        self._cancel_timer()
        self._progress_start = time.time()
        self._tick_progress()

    def _tick_progress(self):
        elapsed = time.time() - self._progress_start
        pct = min(elapsed / self.interval * 100, 100)
        self.progress_var.set(pct)
        if pct < 100:
            self._after_id = self.after(200, self._tick_progress)
        else:
            self.next_photo()

    def _cancel_timer(self):
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None
        self.progress_var.set(0)

    def _update_progress(self):
        self.count_lbl.config(
            text=f"{self.index + 1} / {len(self.asset_ids)}"
        )

    # ── Controls ──────────────────────────────
    def next_photo(self):
        if self._loading:
            return
        self.history.append(self.index)
        self._show_photo(self.index + 1)

    def prev_photo(self):
        if self.history:
            prev = self.history.pop()
            self._show_photo(prev)
        else:
            self._show_photo(self.index - 1)

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self._cancel_timer()
            self.btn_pause.config(text="▶")
        else:
            self.btn_pause.config(text="⏸")
            self._schedule_next()

    def _on_brightness(self, val):
        self.brightness = float(val)
        save_config({**load_config(), "brightness": self.brightness})
        # Re-render current image with new brightness
        asset_id = self.asset_ids[self.index]
        self._show_photo(self.index)

    def _adj_brightness(self, delta):
        nb = max(0.2, min(1.8, self.brightness + delta))
        self.bright_slider.set(nb)

    def _on_interval(self, val):
        self.interval = int(float(val))
        save_config({**load_config(), "interval": self.interval})
        if not self.paused:
            self._cancel_timer()
            self._schedule_next()

    def _adj_interval(self, delta):
        ni = max(3, min(120, self.interval + delta))
        self.interval_slider.set(ni)

    # ── HUD show/hide ─────────────────────────
    def _on_motion(self, event=None):
        self._show_hud()
        if self._hud_hide_after:
            self.after_cancel(self._hud_hide_after)
        self._hud_hide_after = self.after(3500, self._hide_hud)

    def _show_hud(self):
        if not self._hud_visible:
            self.hud.grid()
            self._hud_visible = True
            self.master.config(cursor="arrow")

    def _hide_hud(self):
        self.hud.grid_remove()
        self._hud_visible = False
        self.master.config(cursor="none")

    def _toggle_hud(self):
        if self._hud_visible:
            self._hide_hud()
        else:
            self._show_hud()

    def _toggle_fullscreen(self):
        fs = self.master.attributes("-fullscreen")
        self.master.attributes("-fullscreen", not fs)

    # ── Quit app entirely ─────────────────────
    def _confirm_quit(self):
        """Overlay a quit confirmation directly on the canvas — no Toplevel needed."""
        self._cancel_timer()
        self._stop_watchdog()
        self.paused = True
        # Show cursor so user can click the buttons
        self.master.config(cursor="arrow")

        # Semi-transparent dark overlay frame drawn over the photo
        self._quit_overlay = tk.Frame(self, bg="#0a0a0f")
        self._quit_overlay.place(relx=0.5, rely=0.5, anchor="center",
                                 width=380, height=210)

        tk.Label(self._quit_overlay, text="⏻  Quit Immich Kiosk?",
                 font=FONT_TITLE, fg=DANGER, bg="#0a0a0f").pack(pady=(28, 8))

        tk.Label(self._quit_overlay,
                 text="This will close the app and\nreturn you to the desktop.",
                 font=FONT_LABEL, fg=SUBTEXT, bg="#0a0a0f",
                 justify="center").pack(pady=(0, 20))

        btn_row = tk.Frame(self._quit_overlay, bg="#0a0a0f")
        btn_row.pack()

        tk.Button(btn_row, text="Cancel", font=FONT_BTN,
                  bg=CARD, fg=TEXT, relief="flat", cursor="hand2",
                  padx=20, pady=10,
                  command=self._cancel_quit).pack(side="left", padx=8)

        tk.Button(btn_row, text="Yes, Quit", font=FONT_BTN,
                  bg=DANGER, fg=WHITE, relief="flat", cursor="hand2",
                  padx=20, pady=10,
                  command=self._do_quit).pack(side="left", padx=8)

        # Force focus onto the overlay so keyboard/mouse events go there
        self._quit_overlay.focus_set()
        self._quit_overlay.lift()

    def _do_quit(self):
        """Write sentinel so launch.sh knows this was a deliberate quit, then exit."""
        try:
            sentinel = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".kiosk_quit")
            with open(sentinel, "w") as f:
                f.write("quit")
        except Exception:
            pass
        self.master.destroy()

    def _cancel_quit(self):
        """Dismiss the overlay and resume the slideshow."""
        if hasattr(self, "_quit_overlay") and self._quit_overlay:
            self._quit_overlay.destroy()
            self._quit_overlay = None
        self.master.config(cursor="none")
        self.paused = False
        self._schedule_next()
        self._start_watchdog()

    # ── Settings popup ────────────────────────
    def _open_settings(self):
        if not self.paused:
            self.toggle_pause()
        self.master.config(cursor="arrow")

        # Use same in-screen overlay approach as quit dialog (no Toplevel)
        overlay = tk.Frame(self, bg=SURFACE, highlightbackground=ACCENT,
                           highlightthickness=1)
        overlay.place(relx=0.5, rely=0.5, anchor="center", width=480, height=400)
        self._settings_overlay = overlay

        tk.Label(overlay, text="⚙  Settings", font=FONT_TITLE,
                 fg=ACCENT2, bg=SURFACE).pack(pady=(20, 2))

        frm = tk.Frame(overlay, bg=SURFACE)
        frm.pack(padx=30, pady=8, fill="x")

        def row(label_text, widget_fn):
            r = tk.Frame(frm, bg=SURFACE)
            r.pack(fill="x", pady=7)
            tk.Label(r, text=label_text, font=FONT_LABEL, fg=TEXT,
                     bg=SURFACE, width=18, anchor="w").pack(side="left")
            widget_fn(r)

        # Random order
        mode_var = tk.BooleanVar(value=self.random_mode)
        def _make_check(p):
            tk.Checkbutton(p, variable=mode_var, bg=SURFACE,
                           fg=ACCENT2, selectcolor=CARD,
                           activebackground=SURFACE).pack(side="left")
        row("Random order:", _make_check)

        # Clock font
        font_var = tk.StringVar(value=self.clock_font)
        def _make_font(p):
            om = tk.OptionMenu(p, font_var, *CLOCK_FONTS)
            om.config(bg=CARD, fg=TEXT, activebackground=ACCENT,
                      activeforeground=WHITE, relief="flat",
                      font=FONT_LABEL, highlightthickness=0)
            om["menu"].config(bg=CARD, fg=TEXT, activebackground=ACCENT,
                              activeforeground=WHITE, font=FONT_LABEL)
            om.pack(side="left")
            # Live preview
            def _preview(*_):
                if hasattr(self, "clock_lbl"):
                    self.clock_lbl.config(font=(font_var.get(), size_var.get(), "bold"))
            font_var.trace_add("write", _preview)
        row("Clock font:", _make_font)

        # Clock size
        size_var = tk.IntVar(value=self.clock_size)
        def _make_size(p):
            for s in CLOCK_SIZES:
                tk.Radiobutton(
                    p, text=str(s), variable=size_var, value=s,
                    bg=SURFACE, fg=TEXT, selectcolor=CARD,
                    activebackground=SURFACE, font=FONT_SMALL,
                    command=lambda: self.clock_lbl.config(
                        font=(font_var.get(), size_var.get(), "bold"))
                        if hasattr(self, "clock_lbl") else None,
                ).pack(side="left", padx=3)
        row("Clock size:", _make_size)

        # Buttons row
        btn_row = tk.Frame(overlay, bg=SURFACE)
        btn_row.pack(pady=(12, 0))

        def _close_settings():
            overlay.destroy()
            self._settings_overlay = None
            self.master.config(cursor="none")
            if self.paused:
                self.toggle_pause()

        def _save():
            self.random_mode = mode_var.get()
            self.clock_font  = font_var.get()
            self.clock_size  = size_var.get()
            if self.random_mode:
                random.shuffle(self.asset_ids)
            self._update_clock_font()
            save_config({
                **load_config(),
                "random":     self.random_mode,
                "interval":   self.interval,
                "brightness": self.brightness,
                "clock_font": self.clock_font,
                "clock_size": self.clock_size,
            })
            _close_settings()

        tk.Button(btn_row, text="Cancel", font=FONT_BTN,
                  bg=CARD, fg=TEXT, relief="flat", cursor="hand2",
                  padx=16, pady=10, command=_close_settings).pack(side="left", padx=8)

        tk.Button(btn_row, text="Save & Close", font=FONT_BTN,
                  bg=ACCENT, fg=WHITE, relief="flat", cursor="hand2",
                  padx=16, pady=10, command=_save).pack(side="left", padx=8)

        overlay.lift()
        overlay.focus_set()

    # ── HUD label helper ──────────────────────
    def _update_hud_labels(self, asset_id: str):
        self.info_lbl.config(text="Loading…")
        self._update_progress()


# ─────────────────────────────────────────────
#  Main Application
# ─────────────────────────────────────────────
class ImmichKioskApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Immich Kiosk")
        self.root.configure(bg=BG)

        # Fullscreen — use -fullscreen attribute which works on both X11 and XWayland
        # overrideredirect(True) is intentionally avoided — it crashes silently on Wayland
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{sw}x{sh}+0+0")
        self.root.resizable(False, False)
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.lift()

        self.root.config(cursor="none")
        self.root.focus_force()

        self.root.bind("<Alt-F4>",    lambda e: self._quit_sentinel())
        self.root.bind("<Control-q>", lambda e: self._quit_sentinel())

        self._current_screen = None
        self._show_setup()
        self.root.mainloop()

    def _quit_sentinel(self):
        """Write sentinel then destroy so launch.sh doesn't auto-restart."""
        try:
            sentinel = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), ".kiosk_quit")
            with open(sentinel, "w") as f:
                f.write("quit")
        except Exception:
            pass
        self.root.destroy()

    def _show_setup(self):
        if self._current_screen:
            self._current_screen.destroy()
        self.root.config(cursor="arrow")
        self.root.attributes("-fullscreen", True)
        screen = SetupScreen(self.root, self._on_connected)
        screen.pack(expand=True, fill="both")
        self._current_screen = screen

    def _on_connected(self, client: ImmichClient, asset_ids: list):
        if self._current_screen:
            self._current_screen.destroy()
        cfg = load_config()
        self.root.config(cursor="none")
        screen = KioskScreen(
            self.root, client, asset_ids, cfg,
            on_exit=self._show_setup,
        )
        screen.pack(expand=True, fill="both")
        self._current_screen = screen


if __name__ == "__main__":
    ImmichKioskApp()
