# Contributing to Immich Kiosk

## Reporting Bugs

Open a GitHub Issue and include:
- Raspberry Pi model and OS version (`cat /etc/os-release`)
- Python version (`python3 --version`)
- Immich server version
- What happened vs what you expected
- Any errors (`python3 immich_kiosk.py 2>&1` from a terminal)

## Pull Requests

1. Fork the repository
2. Create a branch: `git checkout -b feature/your-feature`
3. Test on a real Pi if possible
4. Open a pull request with a description of what changed and why

## Code Style

- Python 3.10+ compatible
- All background work in daemon threads
- All Tkinter calls via `self.after(0, ...)`
- New config values added to both `load_config()` and `save_config()`
- No new dependencies beyond `Pillow` and `requests`

## Ideas

- [ ] Crossfade / slide transitions
- [ ] Album filtering
- [ ] Touch / swipe gesture support
- [ ] EXIF overlay (camera, location)
- [ ] Screensaver mode (dim on inactivity)
- [ ] Wayland-native Tkinter when available
