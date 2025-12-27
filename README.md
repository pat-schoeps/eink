# E-Reader Weather Display

A Raspberry Pi-powered e-paper weather display with Gmail and Google Calendar integration. Features a beautiful premium design using custom fonts, multiple display layouts, and a web-based configuration interface.

## Features

- Real-time weather display using Open-Meteo API (no API key required)
- Gmail inbox integration showing recent emails
- Google Calendar showing today's events
- Multiple display layouts (Minimal, Detailed, Week Forecast, Calendar+Email)
- Web-based configuration app for easy setup
- Automatic refresh with configurable intervals
- Premium typography with Porsche Next fonts

## Hardware Requirements

- **Raspberry Pi Zero 2 W** (or any Raspberry Pi with GPIO)
- **Waveshare 9.7" E-Paper Display** with IT8951 driver board
  - Resolution: 1200x825 pixels
  - Model: Compatible with IT8951-based displays
- MicroSD card (8GB+)
- Power supply (5V 2A recommended)

## Repository Structure

```
ereader/
├── pi/                      # Raspberry Pi files
│   ├── src/                 # Source code for the Pi
│   │   ├── main.py          # Main display application
│   │   ├── display_renderer.py  # Layout rendering
│   │   ├── weather_service.py   # Weather API client
│   │   ├── email_service.py     # Gmail integration
│   │   ├── calendar_service.py  # Google Calendar integration
│   │   └── serial_listener.py   # USB serial command handler
│   ├── assets/fonts/        # Fonts for the display
│   ├── setup.sh             # Pi setup script
│   └── requirements.txt     # Python dependencies
├── config-app/              # Web configuration app
│   ├── src/
│   │   ├── web_app.py       # Flask web server
│   │   ├── gmail_service.py # Gmail OAuth handling
│   │   └── calendar_service.py  # Calendar OAuth handling
│   └── requirements.txt     # Python dependencies
└── fonts/                   # Font files
```

## Setup Instructions

### Part 1: Flash the Raspberry Pi SD Card

#### macOS

1. **Download Raspberry Pi Imager**
   - Download from: https://www.raspberrypi.com/software/
   - Or install via Homebrew: `brew install raspberry-pi-imager`

2. **Flash the SD Card**
   - Insert your microSD card
   - Open Raspberry Pi Imager
   - Click "Choose OS" → "Raspberry Pi OS (other)" → "Raspberry Pi OS Lite (64-bit)"
   - Click "Choose Storage" and select your SD card
   - Click the gear icon (⚙️) to configure:
     - Set hostname: `raspberrypi`
     - Enable SSH with password authentication
     - Set username: `pi` and your password
     - Configure WiFi (SSID and password)
     - Set locale settings
   - Click "Write" and wait for completion

#### Windows

1. **Download Raspberry Pi Imager**
   - Download from: https://www.raspberrypi.com/software/

2. **Flash the SD Card**
   - Insert your microSD card
   - Open Raspberry Pi Imager
   - Follow the same steps as macOS above

### Part 2: Set Up the Raspberry Pi

1. **Insert the SD card and power on the Pi**

2. **Connect to the Pi via SSH**
   ```bash
   ssh pi@raspberrypi.local
   ```
   (Use the password you set during imaging)

3. **Clone this repository**
   ```bash
   git clone https://github.com/yourusername/ereader.git
   cd ereader/pi
   ```

4. **Run the setup script**
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```
   This will:
   - Install all system dependencies
   - Enable SPI for the e-paper display
   - Install Python packages
   - Install the IT8951 e-paper driver
   - Set up the systemd service
   - Create the default configuration

5. **Reboot the Pi**
   ```bash
   sudo reboot
   ```

### Part 3: Set Up Google API Credentials

To use Gmail and Calendar features, you need to set up Google API credentials:

1. **Create a Google Cloud Project**
   - Go to https://console.cloud.google.com/
   - Create a new project
   - Enable the Gmail API and Google Calendar API

2. **Create OAuth Credentials**
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth client ID"
   - Choose "Desktop app" as the application type
   - Download the credentials JSON file

3. **Run the configuration app on your computer**
   ```bash
   cd config-app
   pip install -r requirements.txt
   # Place your downloaded credentials.json in this directory
   python src/web_app.py
   ```

4. **Open http://localhost:8080 in your browser**
   - Click "Authorize Gmail" and complete the OAuth flow
   - Click "Authorize Calendar" and complete the OAuth flow
   - This will create a `token.json` file

5. **Copy credentials to the Pi**
   ```bash
   scp token.json pi@raspberrypi.local:~/ereader/
   scp credentials.json pi@raspberrypi.local:~/ereader/
   ```

### Part 4: Configure the Display

1. **Using the Web App**

   The web app at http://localhost:8080 allows you to:
   - Set your location for weather data
   - Choose display layout
   - Configure temperature units and time format
   - Set refresh intervals

   Configuration changes are automatically sent to the Pi over the network.

2. **Manual Configuration**

   You can also edit the config file directly on the Pi:
   ```bash
   sudo nano /etc/ereader/config.json
   ```

### Part 5: Start the Display

1. **Start the display service**
   ```bash
   ssh pi@raspberrypi.local
   sudo systemctl start ereader-display
   ```

2. **View logs**
   ```bash
   journalctl -u ereader-display -f
   ```

3. **Stop the display**
   ```bash
   sudo systemctl stop ereader-display
   ```

## Display Layouts

- **Minimal**: Large time display with temperature
- **Detailed**: Full weather info with inbox preview and upcoming events
- **Week Forecast**: 5-day weather forecast
- **Detailed + Calendar**: Weather, inbox, and full calendar sidebar

## Configuration Options

Edit `/etc/ereader/config.json` on the Pi:

```json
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
```

## Troubleshooting

### Display not working
- Ensure SPI is enabled: `sudo raspi-config` → Interface Options → SPI
- Check the IT8951 connection
- Verify the VCOM value matches your display (found on the display's cable label)

### Cannot connect to Pi
- Ensure Pi is on the same network
- Try `ping raspberrypi.local`
- If mDNS doesn't work, find the IP: `arp -a` or check your router

### Gmail/Calendar not showing
- Verify `token.json` exists in `~/ereader/`
- Check if tokens need to be refreshed (re-run auth on the web app)

### Service not starting
- Check logs: `journalctl -u ereader-display -f`
- Test manually: `python3 ~/ereader/src/main.py`

## License

MIT License

## Credits

- Weather data: [Open-Meteo](https://open-meteo.com/)
- E-Paper driver: [IT8951 Python Library](https://github.com/GregDMeyer/IT8951)
- Fonts: Porsche Next (custom typography)
