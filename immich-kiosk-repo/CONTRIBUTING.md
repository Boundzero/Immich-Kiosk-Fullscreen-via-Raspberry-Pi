# Contributing to Immich Kiosk

Thanks for your interest in contributing! Here's how to get involved.

---

## Reporting Bugs

Open a GitHub Issue and include:

- Your Raspberry Pi model and OS version (`cat /etc/os-release`)
- Python version (`python3 --version`)
- Immich server version (shown in Immich web UI footer)
- What you expected to happen vs what actually happened
- Any error output (run `python3 immich_kiosk.py` from a terminal to see errors)

---

## Submitting a Pull Request

1. Fork the repository
2. Create a branch: `git checkout -b feature/your-feature-name`
3. Make your changes to `immich_kiosk.py`
4. Test on a real Raspberry Pi if possible (or at minimum on a Linux desktop)
5. Make sure the app still starts, connects, and displays photos
6. Open a pull request with a clear description of what changed and why

---

## Code Style

- Python 3.10+ compatible
- Follow the existing structure — UI in `SetupScreen` / `KioskScreen`, API calls in `ImmichClient`
- All background work in daemon threads; all Tkinter calls via `self.after(0, ...)`
- New config values must be added to both `load_config()` and `save_config()`
- No external dependencies beyond `Pillow` and `requests` — keep it simple for Pi installs

---

## Ideas for Contributions

- [ ] Crossfade / slide transitions between photos
- [ ] Album filtering — show only selected albums
- [ ] Touch / swipe gesture support for touchscreen displays
- [ ] EXIF overlay — camera model, location, etc.
- [ ] Wayland / Wayfire support (Raspberry Pi 5 default compositor)
- [ ] Screensaver mode — dim after inactivity, brighten on motion
- [ ] Multi-monitor support
- [ ] Favourite / unfavourite photos from the kiosk

---

## Security

If you find a security issue (e.g. API key exposure), please open a private GitHub Security Advisory rather than a public issue.
