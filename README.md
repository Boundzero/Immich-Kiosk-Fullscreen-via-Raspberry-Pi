# 🖼️ Immich Kiosk

A fullscreen photo slideshow kiosk for your [Immich](https://immich.app) server, built for Raspberry Pi.

Connects to your self-hosted Immich instance, fetches your entire photo library, and displays it as a beautiful auto-advancing slideshow — with a live clock, portrait photo pairing, brightness control, and a polished HUD that hides itself out of the way.

---

## Features

- **Fullscreen kiosk mode** — no taskbar, no window chrome, no distractions
- **Auto-connects to Immich** — supports all modern Immich versions via 4 API fallback strategies
- **Portrait photo pairing** — consecutive portrait photos display side by side to fill the screen
- **Live 12-hour clock** — white outlined text, always visible in the bottom-right corner
- **Auto-hiding HUD** — move the mouse to reveal controls, hides after 3.5 seconds
- **Brightness & interval sliders** — adjust on the fly without leaving the slideshow
- **Pause / Previous / Next** — full playback control via HUD or keyboard
- **Watchdog** — automatically recovers if the slideshow stalls (great for long overnight runs)
- **Anti-freeze** — prefetches next 2 images, decodes off the main thread, capped memory caches
- **Auto-restart** — launcher loop restarts the app on crash, stops cleanly on intentional quit
- **Persistent settings** — URL, API key, brightness, interval, clock font/size all saved to `~/.immich_kiosk.ini`
- **Settings panel** — clock font and size with live preview, random order toggle
- **Clean quit** — dedicated ⏻ Quit button with confirmation returns you to the desktop

---

## Requirements

| Component | Requirement |
|-----------|-------------|
| Hardware | Raspberry Pi 3B+ / 4 / 5 / Zero 2W |
| OS | Raspberry Pi OS Bookworm or Bullseye (desktop) |
| Python | 3.10 or newer |
| Immich | Any recent version |
| Display | Any HDMI or DSI display |

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/immich-kiosk.git
cd immich-kiosk
```

### 2. Run the installer

```bash
bash install.sh
```

The installer will:
- Install all system and Python dependencies
- Copy the app to `~/immich-kiosk/`
- Write the launcher script with auto-restart logic
- Set up autostart on desktop login (XDG + LXDE-pi)
- Disable HDMI blanking in `/boot/config.txt`

### 3. Enable desktop autologin

```bash
sudo raspi-config
# → System Options → Boot / Auto Login → Desktop Autologin
```

### 4. Reboot

```bash
sudo reboot
```

The kiosk launches automatically on boot. On first run, enter your Immich server URL and API key.

---

## Getting Your API Key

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
| ⚙ | Open settings |
| ↩ Setup | Return to connection screen |
| ⏻ Quit | Close app, return to desktop |
| ☀ slider | Adjust brightness |
| ⏱ slider | Adjust interval (3–120 seconds) |

### Keyboard

| Key | Action |
|-----|--------|
| `Space` | Pause / Resume |
| `←` / `→` | Previous / Next photo |
| `↑` / `↓` | Brightness up / down |
| `+` / `-` | Interval longer / shorter |
| `h` | Toggle HUD |
| `Esc` | Return to setup screen |
| `Ctrl+Q` | Quit |

---

## Settings Panel

Open with the ⚙ button in the HUD.

| Setting | Options |
|---------|---------|
| Random order | On / Off |
| Clock font | Georgia, Helvetica, Courier New, Arial, Times New Roman |
| Clock size | 24, 32, 40, 48, 56, 64, 72 px |

Changes to font and size preview live on screen before you save.

---

## Managing via SSH

```bash
# Stop the kiosk
pkill -f launch.sh && pkill -f immich_kiosk.py

# Stop cleanly (won't auto-restart)
pkill -f launch.sh
pkill -f immich_kiosk.py
touch ~/immich-kiosk/.kiosk_quit

# Start manually
~/immich-kiosk/launch.sh &

# View live logs
journalctl -f   # or just watch the terminal you launched from

# Edit settings directly
nano ~/.immich_kiosk.ini
```

---

## Configuration File

Settings are stored at `~/.immich_kiosk.ini` — completely separate from the app folder so reinstalling won't wipe your config.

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

## Performance Guide

| Pi Model | Recommended Interval | Notes |
|----------|---------------------|-------|
| Pi 5 | Any | Smooth at 4K |
| Pi 4 | ≥ 5 s | Smooth at 1080p |
| Pi 3B+ | ≥ 8 s | BILINEAR resize used automatically for large images |
| Pi Zero 2W | ≥ 12 s | 720p display recommended |

---

## Display Rotation

Edit `/boot/firmware/config.txt` (Bookworm) or `/boot/config.txt` (Bullseye):

```
display_rotate=0   # Normal
display_rotate=1   # 90° clockwise
display_rotate=2   # 180° (upside down)
display_rotate=3   # 270° clockwise
```

---

## Troubleshooting

**"No image assets found" on connect**
The app tries 4 different API strategies automatically. If none work:
- Make sure your API key has `assets:read` permission
- Try your Immich URL in a browser to confirm it's reachable
- Check your Immich version is recent enough to have a REST API

**Kiosk freezes after a few hours**
The built-in watchdog should recover from this automatically. If it doesn't:
- Lower your interval so photos advance more often
- Check available RAM with `free -h` over SSH — Pi Zero 2W may need a lower prefetch

**Old version keeps loading on reboot**
```bash
# Find and remove all autostart entries
rm -f ~/.config/autostart/immich-kiosk.desktop
grep -v "immich" ~/.config/lxsession/LXDE-pi/autostart > /tmp/_ac.tmp
mv /tmp/_ac.tmp ~/.config/lxsession/LXDE-pi/autostart

# Check what's actually running
ps aux | grep python | grep -v grep

# Reinstall clean
cd ~/immich-kiosk
bash install.sh
```

**Screen goes blank after a while**
The installer disables HDMI blanking automatically. If it still happens:
```bash
xset s off
xset -dpms
xset s noblank
```

---

## Architecture

```
ImmichKioskApp
├── SetupScreen         — URL + API key entry, live connection test
└── KioskScreen
    ├── ImmichClient    — REST API with 4 fallback strategies for all Immich versions
    ├── Photo canvas    — PIL/Tkinter fullscreen rendering
    │   ├── Single      — landscape or solo portrait, centred
    │   └── Pair        — two portrait photos composited side by side
    ├── Clock           — 12-hour canvas-drawn text with black outline, no background
    ├── HUD overlay     — auto-hiding control bar with sliders and buttons
    ├── Prefetch        — loads next 2 images in background threads
    └── Watchdog        — detects and auto-recovers from stalls every 5 seconds
```

---

## Contributing

Pull requests welcome! Some ideas for contributions:

- [ ] Slideshow transitions (crossfade, slide)
- [ ] Album filtering (show only specific albums)
- [ ] Touch screen support for swipe gestures
- [ ] EXIF data display (camera, location)
- [ ] Wayfire/Wayland support for Pi 5
- [ ] Docker container for non-Pi deployments

---

## License

MIT License — free to use, modify, and distribute. See [LICENSE](LICENSE) for details.
