# ✦ Immich Kiosk — Raspberry Pi Photo Slideshow

A fullscreen photo slideshow kiosk for your [Immich](https://immich.app) server, built for Raspberry Pi.

---

## Features

- **Fullscreen kiosk mode** — no taskbar, no window chrome, no distractions
- **Wayland/Labwc compatible** — works on Raspberry Pi OS Bookworm (rpd-labwc)
- **Auto-connects to Immich** — 4 API fallback strategies for all Immich versions
- **Portrait photo pairing** — two portrait photos display side by side
- **Live 12-hour clock** — white outlined text, bottom-right corner
- **Auto-hiding HUD** — move mouse to reveal controls
- **Brightness & interval sliders** — adjust on the fly
- **Pause / Previous / Next** — HUD buttons and keyboard shortcuts
- **Watchdog** — auto-recovers if slideshow stalls
- **Auto-restart** — launcher restarts on crash, stops cleanly on quit
- **Persistent settings** — saved to `~/.immich_kiosk.ini`
- **Clock font & size** — configurable in settings panel with live preview
- **Clean quit** — ⏻ Quit button returns you to the desktop
- **Network indicator** — shows WiFi status on the setup screen
- **Setup screen exit** — visible Quit button even before connecting

---

## Requirements

| Component | Requirement |
|-----------|-------------|
| Hardware | Raspberry Pi 3B+ / 4 / 5 / Zero 2W |
| OS | Raspberry Pi OS Bookworm or Bullseye |
| Python | 3.10 or newer |
| Immich | Any recent version |

---

## Quick Install

```bash
git clone https://github.com/YOUR_USERNAME/immich-kiosk.git
cd immich-kiosk
bash install.sh
```

Then enable desktop autologin:

```bash
sudo raspi-config
# → System Options → Boot / Auto Login → Desktop Autologin
sudo reboot
```

---

## Getting Your Immich API Key

1. Open your Immich web interface
2. Click your profile avatar → **Account Settings**
3. Go to **API Keys** → **New API Key**
4. Give it a name (e.g. `kiosk`) and copy the key

---

## Controls

### HUD (move mouse to reveal)

| Button | Action |
|--------|--------|
| ⏮ | Previous photo |
| ⏸ / ▶ | Pause / Resume |
| ⏭ | Next photo |
| ⚙ | Settings panel |
| ↩ Setup | Return to connection screen |
| ⏻ Quit | Close app, return to desktop |
| ☀ slider | Brightness |
| ⏱ slider | Interval (3–120 s) |

### Keyboard

| Key | Action |
|-----|--------|
| `Space` | Pause / Resume |
| `←` / `→` | Previous / Next |
| `↑` / `↓` | Brightness up / down |
| `+` / `-` | Interval longer / shorter |
| `h` | Toggle HUD |
| `Esc` | Return to setup screen |
| `Ctrl+Q` | Quit |

---

## Managing via SSH

```bash
# Stop the kiosk
pkill -f launch.sh && pkill -f immich_kiosk.py

# Stop and prevent auto-restart
pkill -f launch.sh
pkill -f immich_kiosk.py
touch ~/immich-kiosk/.kiosk_quit

# Start manually
~/immich-kiosk/launch.sh &

# Check service status
systemctl --user status immich-kiosk.service
```

---

## Configuration File

`~/.immich_kiosk.ini` — separate from the app folder, survives reinstalls.

```ini
[immich]
url = https://your-immich-server.example.com
api_key = your_api_key_here

[settings]
interval = 10
brightness = 1.0
random = True
clock_font = Georgia
clock_size = 48
```

---

## Troubleshooting

**Kiosk doesn't start on boot**
```bash
systemctl --user status immich-kiosk.service
sudo loginctl enable-linger $USER
sudo raspi-config  # ensure Desktop Autologin is set
```

**Old version keeps loading**
```bash
rm -f ~/.config/autostart/immich-kiosk.desktop
grep -v "immich" ~/.config/lxsession/LXDE-pi/autostart > /tmp/_ac.tmp
mv /tmp/_ac.tmp ~/.config/lxsession/LXDE-pi/autostart
systemctl --user disable immich-kiosk.service
bash install.sh
```

**"No image assets found"**
- Verify your API key has `assets:read` permission
- Confirm URL is reachable from your Pi's browser

**Screen goes blank**
```bash
xset s off && xset -dpms && xset s noblank
```

---

## Architecture

```
ImmichKioskApp
├── SetupScreen         — URL + API key, network indicator, quit button
└── KioskScreen
    ├── ImmichClient    — REST API with 4 fallback strategies
    ├── Photo canvas    — PIL/Tkinter fullscreen rendering
    │   ├── Single      — landscape or solo portrait
    │   └── Pair        — two portrait photos side by side
    ├── Clock           — 12-hour outlined canvas text
    ├── HUD overlay     — auto-hiding controls
    ├── Prefetch        — loads next 2 images in background
    └── Watchdog        — auto-recovers from stalls
```

---

## License

MIT — free to use, modify, and distribute.
