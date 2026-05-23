#!/bin/bash
# ────────────────────────────────────────────────────────────────────────────
#  Immich Kiosk — Raspberry Pi Installer
#  Run with:  bash install.sh
#  Works on: Raspberry Pi OS Bookworm / Bullseye (LXDE desktop)
# ────────────────────────────────────────────────────────────────────────────

set -e

INSTALL_DIR="$HOME/immich-kiosk"

echo ""
echo "  ✦ IMMICH KIOSK INSTALLER"
echo "  ─────────────────────────────────────────"
echo ""

# ── System packages ──────────────────────────────────────────────────────────
echo "[1/5] Installing system packages…"
sudo apt-get update -qq
sudo apt-get install -y \
    python3-pip \
    python3-pil \
    python3-pil.imagetk \
    python3-tk \
    python3-requests \
    xdotool \
    unclutter \
    --no-install-recommends

# ── Python packages ──────────────────────────────────────────────────────────
echo "[2/5] Installing Python packages…"
pip3 install --break-system-packages --quiet Pillow requests

# ── Copy application files ───────────────────────────────────────────────────
echo "[3/5] Installing application to $INSTALL_DIR…"
mkdir -p "$INSTALL_DIR"
cp immich_kiosk.py "$INSTALL_DIR/"

# ── Write launcher script ────────────────────────────────────────────────────
echo "[4/5] Writing launcher…"
cat > "$INSTALL_DIR/launch.sh" << 'LAUNCH'
#!/bin/bash
# ── Immich Kiosk launcher ────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SENTINEL="$SCRIPT_DIR/.kiosk_quit"
cd "$SCRIPT_DIR"

# Clear any leftover quit sentinel from a previous session
rm -f "$SENTINEL"

# Disable screen blanking & power saving
xset s off
xset -dpms
xset s noblank

# Hide cursor after 0.1s of inactivity
unclutter -idle 0.1 -root &

# Kill taskbar/panel so nothing shows over the kiosk
pkill -x lxpanel     2>/dev/null || true
pkill -x xfce4-panel 2>/dev/null || true
pkill -x waybar      2>/dev/null || true
pkill -x tint2       2>/dev/null || true

# Kill compositors that may cause rendering artifacts
pkill -x picom       2>/dev/null || true
pkill -x xcompmgr    2>/dev/null || true

# Wait for desktop to settle
sleep 1

# Launch loop — restarts on crash, but stops if user clicked Quit
while true; do
    python3 immich_kiosk.py

    # If the quit button was used, a sentinel file is written — stop the loop
    if [ -f "$SENTINEL" ]; then
        echo "Kiosk quit by user — not restarting."
        rm -f "$SENTINEL"
        # Restore the taskbar so user can work on the OS
        (lxpanel --profile LXDE-pi &) 2>/dev/null || true
        break
    fi

    echo "Kiosk exited unexpectedly, restarting in 5s…"
    sleep 5
done
LAUNCH
chmod +x "$INSTALL_DIR/launch.sh"

# ── Autostart on login ───────────────────────────────────────────────────────
echo "[5/5] Setting up autostart…"

# Method 1: XDG autostart (.desktop file) — works on most desktop environments
AUTOSTART_DIR="$HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"
cat > "$AUTOSTART_DIR/immich-kiosk.desktop" << DESKTOP
[Desktop Entry]
Type=Application
Name=Immich Kiosk
Comment=Fullscreen Immich photo slideshow
Exec=$INSTALL_DIR/launch.sh
X-GNOME-Autostart-enabled=true
Hidden=false
NoDisplay=false
DESKTOP

# Method 2: LXDE-pi autostart — belt-and-suspenders for Raspberry Pi OS
LXDE_AUTOSTART="$HOME/.config/lxsession/LXDE-pi/autostart"
mkdir -p "$(dirname "$LXDE_AUTOSTART")"
if [ -f "$LXDE_AUTOSTART" ]; then
    grep -v "immich-kiosk" "$LXDE_AUTOSTART" > /tmp/_ac.tmp || true
    mv /tmp/_ac.tmp "$LXDE_AUTOSTART"
fi
echo "@$INSTALL_DIR/launch.sh" >> "$LXDE_AUTOSTART"

# ── Disable HDMI blanking at boot level ─────────────────────────────────────
for cfg in /boot/config.txt /boot/firmware/config.txt; do
    if [ -f "$cfg" ] && ! grep -q "Immich Kiosk" "$cfg"; then
        printf "\n# Immich Kiosk — disable HDMI power saving\nhdmi_blanking=1\n" \
            | sudo tee -a "$cfg" > /dev/null
        break
    fi
done

echo ""
echo "  ✔  Installation complete!"
echo ""
echo "  Files installed to: $INSTALL_DIR"
echo ""
echo "  The kiosk will launch automatically on next login."
echo "  To start now without rebooting:"
echo "    $INSTALL_DIR/launch.sh"
echo ""
echo "  NOTE: Ensure your Pi auto-logs in to desktop:"
echo "    sudo raspi-config → System Options → Boot/Auto Login → Desktop Autologin"
echo ""
echo "  ── Buttons ─────────────────────────────────"
echo "    ↩ Setup      Return to connection screen"
echo "    ⏻ Quit       Close app & return to desktop"
echo "  ── Keyboard shortcuts ──────────────────────"
echo "    Space        Pause / Resume"
echo "    ← →          Previous / Next photo"
echo "    ↑ ↓          Brightness up / down"
echo "    + -          Interval longer / shorter"
echo "    Ctrl+Q       Quit completely"
echo "  ────────────────────────────────────────────"
echo ""
