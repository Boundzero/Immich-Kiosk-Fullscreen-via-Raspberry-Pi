#!/bin/bash
# ── Immich Kiosk launcher ──────────────────────────────────────────────────
# Designed for Raspberry Pi OS (Bookworm/Bullseye) with LXDE or Wayfire.
# Launches in true kiosk mode: no taskbar, no cursor, no window decorations.

cd "$(dirname "$0")"

# ── Disable screen blanking & power saving ─────────────────────────────────
xset s off
xset -dpms
xset s noblank

# ── Hide mouse cursor after 0.1s of inactivity ────────────────────────────
unclutter -idle 0.1 -root &

# ── Kill taskbar / panel so nothing shows over the kiosk ──────────────────
# LXDE panel
pkill -x lxpanel 2>/dev/null || true
# XFCE panel
pkill -x xfce4-panel 2>/dev/null || true
# Waybar (used on some Pi builds)
pkill -x waybar 2>/dev/null || true
# Tint2
pkill -x tint2 2>/dev/null || true

# ── Disable compositor shadows/effects that might show through ─────────────
if command -v xcompmgr &>/dev/null; then
    pkill -x xcompmgr 2>/dev/null || true
fi
if command -v picom &>/dev/null; then
    pkill -x picom 2>/dev/null || true
fi

# ── Wait a moment for WM to settle ────────────────────────────────────────
sleep 0.5

# ── Launch kiosk ──────────────────────────────────────────────────────────
exec python3 immich_kiosk.py
