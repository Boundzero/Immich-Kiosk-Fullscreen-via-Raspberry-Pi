#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SENTINEL="$SCRIPT_DIR/.kiosk_quit"
cd "$SCRIPT_DIR"

rm -f "$SENTINEL"

xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true
xset s noblank 2>/dev/null || true

unclutter -idle 0.1 -root 2>/dev/null &

pkill -x lxpanel     2>/dev/null || true
pkill -x xfce4-panel 2>/dev/null || true
pkill -x waybar      2>/dev/null || true
pkill -x tint2       2>/dev/null || true
pkill -x picom       2>/dev/null || true
pkill -x xcompmgr    2>/dev/null || true

sleep 2

export DISPLAY=:0
export WAYLAND_DISPLAY=wayland-0
export XDG_RUNTIME_DIR=/run/user/1000

while true; do
    python3 "$SCRIPT_DIR/immich_kiosk.py"
    if [ -f "$SENTINEL" ]; then
        echo "Kiosk quit by user."
        rm -f "$SENTINEL"
        break
    fi
    echo "Kiosk exited unexpectedly, restarting in 5s..."
    sleep 5
done
