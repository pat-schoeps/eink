#!/bin/bash
# E-Reader Pi Setup Script
# Run this on the Pi after first boot to install all dependencies and configure services

set -e

echo "=========================================="
echo "   E-Reader Pi Setup Script"
echo "=========================================="
echo ""

# Check if running on Raspberry Pi
if [ ! -f /proc/device-tree/model ]; then
    echo "Warning: This script is designed to run on a Raspberry Pi"
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Update system
echo "[1/10] Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install system dependencies
echo "[2/10] Installing system dependencies..."
sudo apt install -y \
    python3-pip \
    python3-pil \
    python3-numpy \
    python3-serial \
    git \
    libopenjp2-7 \
    libtiff6 \
    fonts-dejavu

# Enable SPI (required for e-paper display)
echo "[3/10] Enabling SPI interface..."
if ! grep -q "^dtparam=spi=on" /boot/config.txt 2>/dev/null && ! grep -q "^dtparam=spi=on" /boot/firmware/config.txt 2>/dev/null; then
    # Try new location first (Bookworm), fall back to old location
    if [ -f /boot/firmware/config.txt ]; then
        echo "dtparam=spi=on" | sudo tee -a /boot/firmware/config.txt
    else
        echo "dtparam=spi=on" | sudo tee -a /boot/config.txt
    fi
    echo "SPI enabled - reboot required after setup"
fi

# Configure USB Gadget Mode (for fallback network access via USB)
echo "[4/10] Configuring USB gadget mode..."
BOOT_CONFIG="/boot/firmware/config.txt"
BOOT_CMDLINE="/boot/firmware/cmdline.txt"
[ ! -f "$BOOT_CONFIG" ] && BOOT_CONFIG="/boot/config.txt"
[ ! -f "$BOOT_CMDLINE" ] && BOOT_CMDLINE="/boot/cmdline.txt"

# Add dwc2 overlay if not present
if ! grep -q "^dtoverlay=dwc2" "$BOOT_CONFIG"; then
    echo "dtoverlay=dwc2" | sudo tee -a "$BOOT_CONFIG"
    echo "USB gadget overlay enabled"
fi

# Add g_ether module to cmdline if not present
if ! grep -q "modules-load=dwc2,g_ether" "$BOOT_CMDLINE"; then
    sudo sed -i 's/$/ modules-load=dwc2,g_ether/' "$BOOT_CMDLINE"
    echo "USB ethernet gadget module enabled"
fi

# Configure static IP for USB gadget interface (usb0)
echo "[5/10] Configuring USB gadget network..."
sudo nmcli con delete "USB Gadget" 2>/dev/null || true
sudo nmcli con add type ethernet con-name "USB Gadget" ifname usb0 \
    ipv4.method manual ipv4.addresses 10.55.0.1/24 \
    connection.autoconnect yes connection.autoconnect-priority 100
echo "USB gadget will use IP: 10.55.0.1 (connect Mac with IP 10.55.0.2)"

# Install Python packages
echo "[6/10] Installing Python packages..."
pip3 install --break-system-packages \
    Pillow \
    requests \
    google-auth \
    google-auth-oauthlib \
    google-api-python-client \
    pytz \
    pyserial

# Install IT8951 e-paper driver
echo "[7/10] Installing IT8951 e-paper driver..."
if [ ! -d ~/IT8951-python ]; then
    cd ~
    git clone https://github.com/GregDMeyer/IT8951.git IT8951-python
    cd IT8951-python
    pip3 install . --break-system-packages
else
    echo "IT8951 driver already installed"
fi

# Create ereader directory structure
echo "[8/10] Setting up ereader directories..."
mkdir -p ~/ereader/src
mkdir -p ~/ereader/assets/fonts
sudo mkdir -p /etc/ereader

# Set permissions for config directory
sudo chown -R pi:pi /etc/ereader

# Copy source files if running from repo
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
if [ -d "$SCRIPT_DIR/src" ]; then
    echo "Copying source files..."
    cp -r "$SCRIPT_DIR/src/"* ~/ereader/src/
fi
if [ -d "$SCRIPT_DIR/assets" ]; then
    echo "Copying assets..."
    cp -r "$SCRIPT_DIR/assets/"* ~/ereader/assets/
fi

# Install systemd service for display
echo "[9/10] Installing systemd service..."
sudo tee /etc/systemd/system/ereader-display.service > /dev/null << 'EOF'
[Unit]
Description=E-Reader Weather Display
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/ereader/src
ExecStart=/usr/bin/python3 /home/pi/ereader/src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable ereader-display.service

# Create default config if not exists
echo "[10/10] Creating default configuration..."
if [ ! -f /etc/ereader/config.json ]; then
    sudo tee /etc/ereader/config.json > /dev/null << 'EOF'
{
    "location": {
        "latitude": 40.7128,
        "longitude": -74.0060,
        "city": "New York, NY"
    },
    "display": {
        "layout": "detailed",
        "temp_unit": "fahrenheit",
        "time_format": "12h",
        "show_date": true,
        "show_humidity": true,
        "show_wind": true,
        "show_high_low": true
    },
    "refresh": {
        "data_interval_minutes": 15,
        "time_interval_seconds": 60,
        "full_refresh_hours": 1
    },
    "hardware": {
        "vcom": -2.06
    }
}
EOF
    sudo chown pi:pi /etc/ereader/config.json
fi

echo ""
echo "=========================================="
echo "   Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Reboot the Pi: sudo reboot"
echo "2. After reboot, copy your Google credentials:"
echo "   - token.json and credentials.json to ~/ereader/"
echo "3. Start the display service:"
echo "   sudo systemctl start ereader-display"
echo ""
echo "USB Gadget Fallback:"
echo "  If WiFi is unavailable, connect Pi via USB-C to your Mac."
echo "  On Mac, run: sudo ifconfig en6 10.55.0.2 netmask 255.255.255.0 up"
echo "  Then SSH to Pi: ssh pi@10.55.0.1"
echo ""
echo "Useful commands:"
echo "  View logs:    journalctl -u ereader-display -f"
echo "  Stop service: sudo systemctl stop ereader-display"
echo "  Test display: python3 ~/ereader/src/main.py"
echo ""
