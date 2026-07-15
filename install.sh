#!/usr/bin/env bash
# ============================================================
#  ASUS TUF Fan Control — Install Script
#  Untuk Linux Mint (Ubuntu/Debian based)
#  Run dengan: bash install.sh
# ============================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_NAME="asus-fan-control"
INSTALL_DIR="$HOME/.local/share/$APP_NAME"
DESKTOP_DIR="$HOME/.local/share/applications"
SERVICE_DIR="$HOME/.config/systemd/user"

echo -e "${BOLD}${BLUE}"
echo "╔══════════════════════════════════════════════════╗"
echo "║    ASUS TUF Fan Control — Linux Mint Installer   ║"
echo "║    for ASUS TUF F15 (Core i7 Gen 11)            ║"
echo "╚══════════════════════════════════════════════════╝"
echo -e "${NC}"

# ─── Check distro ───────────────────────────────────────────
if ! command -v apt &> /dev/null; then
    echo -e "${RED}[ERROR]${NC} Script ini dibuat untuk Ubuntu/Linux Mint (apt-based)."
    echo "        Untuk Arch Linux: gunakan pacman / yay."
    exit 1
fi

# ─── Step 1: Install dependencies ───────────────────────────
echo -e "\n${BOLD}[1/6] Menginstall dependensi...${NC}"
sudo apt update -qq
sudo apt install -y \
    python3 \
    python3-gi \
    python3-gi-cairo \
    python3-psutil \
    gir1.2-gtk-4.0 \
    gir1.2-adw-1 \
    gir1.2-ayatanaappindicator3-0.1 \
    libnotify-bin \
    lm-sensors \
    2>/dev/null

echo -e "${GREEN}✓ Dependensi terinstall.${NC}"

# ─── Step 2: Load asus-nb-wmi module ────────────────────────
echo -e "\n${BOLD}[2/6] Memuat kernel module asus-nb-wmi...${NC}"
if sudo modprobe asus-nb-wmi 2>/dev/null; then
    echo -e "${GREEN}✓ Module asus-nb-wmi dimuat.${NC}"
else
    echo -e "${YELLOW}⚠ Gagal memuat asus-nb-wmi — mungkin sudah aktif atau tidak didukung.${NC}"
fi

# Pastikan modul dimuat saat boot
MODULES_FILE="/etc/modules"
if ! grep -q "asus-nb-wmi" "$MODULES_FILE" 2>/dev/null; then
    echo "asus-nb-wmi" | sudo tee -a "$MODULES_FILE" > /dev/null
    echo -e "${GREEN}✓ asus-nb-wmi ditambahkan ke /etc/modules (autoload saat boot).${NC}"
fi

# ─── Step 3: Check thermal policy sysfs ─────────────────────
echo -e "\n${BOLD}[3/6] Memeriksa akses thermal policy...${NC}"
SYSFS_PATH="/sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"
if [ -f "$SYSFS_PATH" ]; then
    CURRENT_VAL=$(cat "$SYSFS_PATH")
    echo -e "${GREEN}✓ Thermal policy tersedia. Mode saat ini: ${CURRENT_VAL}${NC}"
    echo "   (0=Balanced, 1=Turbo, 2=Silent)"
else
    echo -e "${YELLOW}⚠ Thermal policy sysfs tidak ditemukan di: $SYSFS_PATH"
    echo "  Kemungkinan kernel module asus-nb-wmi tidak aktif."
    echo "  Coba jalankan: sudo modprobe asus-nb-wmi${NC}"
fi

# ─── Step 4: Install polkit rule ────────────────────────────
echo -e "\n${BOLD}[4/6] Menginstall polkit rule (akses tanpa password)...${NC}"
POLKIT_RULES_DIR="/etc/polkit-1/rules.d"
POLKIT_LEGACY_DIR="/usr/share/polkit-1/rules.d"

POLKIT_SRC="$SCRIPT_DIR/system/90-asus-fan.rules"

if [ -d "$POLKIT_RULES_DIR" ]; then
    sudo cp "$POLKIT_SRC" "$POLKIT_RULES_DIR/90-asus-fan.rules"
    echo -e "${GREEN}✓ Polkit rule diinstall ke $POLKIT_RULES_DIR${NC}"
elif [ -d "$POLKIT_LEGACY_DIR" ]; then
    sudo cp "$POLKIT_SRC" "$POLKIT_LEGACY_DIR/90-asus-fan.rules"
    echo -e "${GREEN}✓ Polkit rule diinstall ke $POLKIT_LEGACY_DIR${NC}"
else
    echo -e "${YELLOW}⚠ Polkit rules directory tidak ditemukan. GUI akan meminta password setiap kali ganti mode.${NC}"
fi

# Tambahkan udev rule untuk akses langsung (alternatif polkit)
UDEV_RULE='KERNEL=="asus-nb-wmi", SUBSYSTEM=="platform", RUN+="/bin/chmod 664 /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"'
UDEV_FILE="/etc/udev/rules.d/99-asus-fan.rules"

# Create a simpler udev rule for sysfs write access
UDEV_CONTENT='# Allow users in sudo group to control ASUS fan
ACTION=="add", SUBSYSTEM=="platform", KERNEL=="asus-nb-wmi", RUN+="/bin/sh -c '"'"'chmod 664 /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy && chgrp sudo /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy'"'"'"'
echo "$UDEV_CONTENT" | sudo tee "$UDEV_FILE" > /dev/null
sudo udevadm control --reload-rules 2>/dev/null || true
echo -e "${GREEN}✓ Udev rule diinstall.${NC}"

# Apply immediately for current session
if [ -f "$SYSFS_PATH" ]; then
    sudo chmod 664 "$SYSFS_PATH" 2>/dev/null && sudo chgrp sudo "$SYSFS_PATH" 2>/dev/null || true
fi

# ─── Step 5: Install application files ──────────────────────
echo -e "\n${BOLD}[5/6] Menginstall aplikasi...${NC}"
mkdir -p "$INSTALL_DIR"
mkdir -p "$DESKTOP_DIR"
mkdir -p "$SERVICE_DIR"

# Copy source files
cp -r "$SCRIPT_DIR/src" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/main.py" "$INSTALL_DIR/"

# Create launcher scripts
LAUNCHER="$HOME/.local/bin/asus-fan-control"
SWITCHER="$HOME/.local/bin/asus-fan-switch"
mkdir -p "$HOME/.local/bin"

cat > "$LAUNCHER" << EOF
#!/usr/bin/env bash
python3 $INSTALL_DIR/main.py "\$@"
EOF
chmod +x "$LAUNCHER"

cat > "$SWITCHER" << EOF
#!/usr/bin/env bash
python3 $INSTALL_DIR/src/fan_switcher.py "\$@"
EOF
chmod +x "$SWITCHER"

# Install .desktop file with correct paths
DESKTOP_FILE="$DESKTOP_DIR/asus-fan-control.desktop"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=ASUS Fan Control
Name[id]=ASUS Kontrol Kipas
Comment=Control fan speed on ASUS TUF laptops (Linux)
Comment[id]=Kontrol kecepatan kipas laptop ASUS TUF di Linux
Exec=python3 $INSTALL_DIR/main.py
Icon=preferences-system-power
Terminal=false
Categories=System;HardwareSettings;
Keywords=fan;cooling;asus;tuf;temperature;suhu;kipas;
StartupNotify=true
EOF
chmod +x "$DESKTOP_FILE"

echo -e "${GREEN}✓ Aplikasi diinstall ke $INSTALL_DIR${NC}"
echo -e "${GREEN}✓ Launcher Utama: $LAUNCHER${NC}"
echo -e "${GREEN}✓ Launcher Switcher: $SWITCHER${NC}"
echo -e "${GREEN}✓ Menu entry: $DESKTOP_FILE${NC}"

# Autostart entry
AUTOSTART_DIR="$HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"
cat > "$AUTOSTART_DIR/asus-fan-tray.desktop" << EOF
[Desktop Entry]
Type=Application
Name=ASUS Fan Control Tray
Exec=python3 $INSTALL_DIR/src/fan_tray.py
Hidden=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF
echo -e "${GREEN}✓ Autostart Tray diaktifkan di $AUTOSTART_DIR${NC}"

# ─── Step 6: Run sensors-detect ─────────────────────────────
echo -e "\n${BOLD}[6/6] Mendeteksi sensor hardware...${NC}"
echo -e "${YELLOW}Akan menjalankan sensors-detect secara otomatis (jawab YES untuk semua).${NC}"
echo ""

# Run sensors-detect automatically
sudo sensors-detect --auto 2>/dev/null || true

echo ""
echo -e "${GREEN}✓ Deteksi sensor selesai.${NC}"

# ─── Done ────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}"
echo "╔══════════════════════════════════════════════════╗"
echo "║              Instalasi Selesai! ✓               ║"
echo "╚══════════════════════════════════════════════════╝"
echo -e "${NC}"
echo -e "Cara menjalankan aplikasi:"
echo -e "  ${BOLD}1. Dari terminal:${NC} asus-fan-control"
echo -e "  ${BOLD}2. Dari menu aplikasi:${NC} Cari 'ASUS Fan Control'"
echo -e "  ${BOLD}3. Langsung:${NC} python3 $INSTALL_DIR/main.py"
echo ""
echo -e "${YELLOW}Catatan:${NC}"
echo "  - Saat pertama kali ganti mode, mungkin muncul dialog password."
echo "  - Setelah polkit rule aktif (atau reboot), tidak perlu password lagi."
echo "  - Jika sensor tidak terbaca, jalankan: sudo sensors-detect"
echo ""
echo -e "${YELLOW}Troubleshooting:${NC}"
echo "  - Module tidak aktif: sudo modprobe asus-nb-wmi"
echo "  - Cek mode saat ini: cat /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"
echo "  - Cek sensor: sensors"
echo ""
