#!/bin/bash
# ────────────────────────────────────────────────────────────────────────────
#  Immich Kiosk — Raspberry Pi Installer
#  Run with:  bash install.sh
#  Works on: Raspberry Pi OS Bookworm / Bullseye (LXDE or Labwc desktop)
# ────────────────────────────────────────────────────────────────────────────

set -e

INSTALL_DIR="$HOME/immich-kiosk"
USER_ID=$(id -u)

echo ""
echo "  ✦ IMMICH KIOSK INSTALLER"
echo "  ─────────────────────────────────────────"
echo ""

# ── System packages ──────────────────────────────────────────────────────────
echo "[1/6] Installing system packages..."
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
echo "[2/6] Installing Python packages..."
pip3 install --break-system-packages --quiet Pillow requests

# ── Copy application files ───────────────────────────────────────────────────
echo "[3/6] Installing application to $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR"
cp immich_kiosk.py "$INSTALL_DIR/"

# ── Write launcher script ────────────────────────────────────────────────────
echo "[4/6] Writing launcher..."
cat > "$INSTALL_DIR/launch.sh" << 'LAUNCH'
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
LAUNCH
chmod +x "$INSTALL_DIR/launch.sh"

# ── Systemd user service (works on Labwc/Wayland and LXDE) ──────────────────
echo "[5/6] Setting up systemd autostart..."

mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/immich-kiosk.service" << SERVICE
[Unit]
Description=Immich Kiosk
After=graphical-session.target
Wants=graphical-session.target

[Service]
Type=simple
Environment=DISPLAY=:0
Environment=WAYLAND_DISPLAY=wayland-0
Environment=XDG_RUNTIME_DIR=/run/user/${USER_ID}
ExecStartPre=/bin/sleep 5
ExecStart=$INSTALL_DIR/launch.sh
Restart=on-failure
RestartSec=10

[Install]
WantedBy=graphical-session.target
SERVICE

systemctl --user daemon-reload
systemctl --user enable immich-kiosk.service

# Enable lingering so the user service starts on boot without login prompt
sudo loginctl enable-linger "$USER"

# ── XDG autostart fallback (LXDE / older Pi OS) ─────────────────────────────
echo "[6/6] Setting up XDG autostart fallback..."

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

# Labwc autostart
mkdir -p "$HOME/.config/labwc"
grep -v "immich-kiosk" "$HOME/.config/labwc/autostart" > /tmp/_lb.tmp 2>/dev/null || true
echo "$INSTALL_DIR/launch.sh &" >> /tmp/_lb.tmp
mv /tmp/_lb.tmp "$HOME/.config/labwc/autostart"

# LXDE-pi autostart
LXDE_AUTOSTART="$HOME/.config/lxsession/LXDE-pi/autostart"
mkdir -p "$(dirname "$LXDE_AUTOSTART")"
grep -v "immich-kiosk" "$LXDE_AUTOSTART" > /tmp/_ac.tmp 2>/dev/null || true
echo "@$INSTALL_DIR/launch.sh" >> /tmp/_ac.tmp
mv /tmp/_ac.tmp "$LXDE_AUTOSTART"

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
echo "  Make sure your Pi is set to auto-login to desktop:"
echo "    sudo raspi-config → System Options → Boot/Auto Login → Desktop Autologin"
echo ""
echo "  Then reboot to start the kiosk:"
echo "    sudo reboot"
echo ""
echo "  ── Stopping the kiosk via SSH ──────────────────"
echo "    pkill -f launch.sh && pkill -f immich_kiosk.py"
echo "    touch ~/immich-kiosk/.kiosk_quit  (prevent restart)"
echo ""
echo "  ── Keyboard shortcuts ──────────────────────────"
echo "    Space        Pause / Resume"
echo "    ← →          Previous / Next photo"
echo "    ↑ ↓          Brightness up / down"
echo "    + -          Interval longer / shorter"
echo "    Ctrl+Q       Quit to desktop"
echo "  ────────────────────────────────────────────────"
echo ""
