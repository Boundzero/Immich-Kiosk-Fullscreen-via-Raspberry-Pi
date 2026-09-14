# Changelog

## [1.0.0] — Initial Release

### Features
- Fullscreen kiosk mode — Wayland/Labwc and X11/LXDE compatible
- Connects to self-hosted Immich via URL and API key
- 4-strategy API fallback for all modern Immich versions
- Portrait photo pairing — two vertical photos side by side
- 12-hour live clock with outlined white text, no background
- Clock font and size selection with live preview
- Auto-hiding HUD with playback controls and sliders
- Watchdog — auto-recovers from slideshow stalls
- Prefetch — loads next 2 images in background
- Persistent settings in ~/.immich_kiosk.ini
- Clean quit with confirmation overlay
- Sentinel file system — intentional quit prevents auto-restart
- Systemd user service autostart (primary, works on Labwc/Bookworm)
- XDG + LXDE-pi + Labwc autostart fallbacks
- loginctl linger enabled for boot-time service start
- Network status indicator on setup screen
- Visible quit button on setup screen
- HDMI blanking disabled on install
