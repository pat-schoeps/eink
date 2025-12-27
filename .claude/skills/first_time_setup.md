# First Time Setup

Complete setup guide for the E-Reader Weather Display project.

## Prerequisites

- Raspberry Pi Zero 2 W
- Waveshare 9.7" E-Paper Display (IT8951 driver)
- MicroSD card (16GB+ recommended)
- Power supply for Pi
- WiFi network credentials

## Step 1: Flash Raspberry Pi OS

**CRITICAL: Use 32-bit Raspberry Pi OS**

1. Download Raspberry Pi Imager
2. Select **Raspberry Pi OS (32-bit)** - NOT 64-bit
3. Select your Pi model: **Raspberry Pi Zero 2 W**
4. Configure settings before flashing:
   - Set hostname: `raspberrypi`
   - Enable SSH with password authentication
   - Set username: `pi` with a secure password
   - Configure WiFi (SSID and password)
   - Set locale/timezone

5. Flash to SD card and insert into Pi

## Step 2: First Boot

**IMPORTANT: First boot takes approximately 2.5-3.5 minutes** before the Pi is reachable on the network.

Wait for the Pi to appear on the network:
```bash
ping raspberrypi.local
```

Once reachable, SSH in:
```bash
ssh pi@raspberrypi.local
```

## Step 3: Set Up SSH Key Authentication (Recommended)

On your local machine:
```bash
# Copy your SSH key to Pi for passwordless access
ssh-copy-id pi@raspberrypi.local
```

This enables the webapp's "Sync to Device" feature to work without password prompts.

## Step 4: Clone and Run Setup Script

On the Pi:
```bash
cd ~
git clone <your-repo-url> ereader
cd ereader
chmod +x pi/setup.sh
./pi/setup.sh
```

The setup script will:
- Install system dependencies (libtiff6, libopenjp2-7, etc.)
- Enable SPI interface
- Install Python packages (IT8951, Pillow, google-api-python-client, etc.)
- Create systemd services for display and listener
- Set up config directory at `/etc/ereader/`

## Step 5: Connect the E-Paper Display

1. Power off the Pi
2. Connect the flat ribbon cable from the IT8951 HAT to the Pi's GPIO header
3. Connect the e-paper panel to the IT8951 controller
4. Power on the Pi

**Note the VCOM value** on your display's label (e.g., -2.06) - you'll need this for configuration.

## Step 6: Configure the Display

Create or edit the config file:
```bash
sudo mkdir -p /etc/ereader
sudo nano /etc/ereader/config.json
```

Minimal config:
```json
{
  "location": {
    "city": "Your City, ST",
    "latitude": 40.7128,
    "longitude": -74.0060
  },
  "display": {
    "layout": "detailed",
    "temp_unit": "fahrenheit",
    "time_format": "12h"
  },
  "hardware": {
    "vcom": -2.06
  }
}
```

## Step 7: Start Services

```bash
# Start the display service
sudo systemctl start ereader-display
sudo systemctl enable ereader-display

# Start the network listener (for webapp communication)
sudo systemctl start ereader-listener
sudo systemctl enable ereader-listener
```

## Step 8: Set Up Web Server (on your computer)

On your local machine:
```bash
cd /path/to/ereader/config-app/src
python3 web_app.py
```

Open http://localhost:8080 in your browser.

## Step 9: Google OAuth Setup (Optional)

For Gmail and Calendar integration:

1. Create a Google Cloud project
2. Enable Gmail API and Calendar API
3. Create OAuth 2.0 credentials (Desktop app)
4. Download `credentials.json` to `config-app/credentials.json`
5. Use the webapp's "Google Auth" tab to authenticate
6. Click "Sync to Device" to copy token to Pi

## Troubleshooting

### Display shows garbage or doesn't update
- Check ribbon cable connections
- Verify VCOM value matches your display
- Run: `ssh pi@raspberrypi.local 'cd ~/ereader/src && python3 reset_display.py'`

### Memory errors on Pi
- Ensure you're using 32-bit OS (64-bit uses more RAM)
- Stop unnecessary services: `sudo systemctl stop lightdm`
- Check display reports correct size (not 65535x65535 - indicates cable issue)

### Webapp can't connect to Pi
- Ensure listener is running: `ssh pi@raspberrypi.local 'pgrep -f serial_listener'`
- Check port 9876 is open: `ssh pi@raspberrypi.local 'ss -tlnp | grep 9876'`
- Start listener: `ssh pi@raspberrypi.local 'cd ~/ereader/src && python3 serial_listener.py &'`

### Boot takes too long
- Normal boot time is 2.5-3.5 minutes
- To speed up, disable cloud-init: `sudo touch /etc/cloud/cloud-init.disabled`
