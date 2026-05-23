# Changelog

All notable changes to Immich Kiosk are documented here.

---

## [1.0.0] — Initial Release

### Features
- Fullscreen kiosk mode with no window chrome or taskbar
- Connects to self-hosted Immich server via URL and API key
- 4-strategy API fallback for compatibility with all modern Immich versions
- Random or sequential photo ordering
- Auto-hiding HUD with playback controls
- Brightness and interval sliders
- Pause / Previous / Next controls (HUD + keyboard)
- Portrait photo pairing — two vertical photos displayed side by side
- 12-hour live clock with outlined white text, no background
- Clock font and size selection with live preview (5 fonts, 7 sizes)
- Watchdog — auto-recovers from slideshow stalls after interval + 30 seconds
- Prefetch — loads next 2 images in background to eliminate loading gaps
- Persistent settings saved to `~/.immich_kiosk.ini`
- Clean quit button with confirmation overlay (no Toplevel dialog issues)
- Sentinel file system so intentional quit doesn't trigger auto-restart
- Auto-restart launcher loop for crash recovery
- XDG + LXDE-pi autostart on desktop login
- HDMI blanking disabled automatically on install
