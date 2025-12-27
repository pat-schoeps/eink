# E-Reader Project Instructions

## CRITICAL: Pi Source Code Synchronization

**ALWAYS keep the local repository and Raspberry Pi source code in sync.**

When making ANY changes to code on the Raspberry Pi (`/home/pi/ereader/`), you MUST also update the corresponding files in the local repository (`pi/src/`).

### File Mapping

| Pi Location | Repository Location |
|-------------|---------------------|
| `/home/pi/ereader/src/main.py` | `pi/src/main.py` |
| `/home/pi/ereader/src/display_renderer.py` | `pi/src/display_renderer.py` |
| `/home/pi/ereader/src/weather_service.py` | `pi/src/weather_service.py` |
| `/home/pi/ereader/src/email_service.py` | `pi/src/email_service.py` |
| `/home/pi/ereader/src/calendar_service.py` | `pi/src/calendar_service.py` |
| `/home/pi/ereader/src/serial_listener.py` | `pi/src/serial_listener.py` |
| `/home/pi/ereader/assets/fonts/` | `pi/assets/fonts/` |

### Workflow for Code Changes

1. **After editing Pi files via SSH**, immediately copy the changes to the local repo:
   ```bash
   # Example: After editing display_renderer.py on Pi
   ssh pi@raspberrypi.local 'cat ~/ereader/src/display_renderer.py' > pi/src/display_renderer.py
   ```

2. **Or edit locally first**, then deploy to Pi:
   ```bash
   # Edit pi/src/display_renderer.py locally, then:
   scp pi/src/display_renderer.py pi@raspberrypi.local:~/ereader/src/
   ```

3. **Never leave the repository out of sync** - the repo should always contain the latest working code.

## Project Structure

```
ereader/
├── pi/                     # Raspberry Pi code (MUST mirror what's on Pi)
│   ├── src/                # Python source files
│   ├── assets/fonts/       # Font files
│   ├── setup.sh            # Pi setup script
│   └── requirements.txt    # Pi Python dependencies
├── config-app/             # Web configuration app (runs on host machine)
│   └── src/                # Flask web app and OAuth services
├── fonts/                  # Font source files
└── README.md               # Setup documentation
```

## Pi Connection

- **Hostname**: `raspberrypi.local`
- **User**: `pi`
- **SSH**: `ssh pi@raspberrypi.local`
- **Pi source location**: `/home/pi/ereader/`
- **Config location**: `/etc/ereader/config.json`

## Key Commands

```bash
# SSH to Pi
ssh pi@raspberrypi.local

# Copy file from Pi to repo
ssh pi@raspberrypi.local 'cat ~/ereader/src/FILE.py' > pi/src/FILE.py

# Copy file from repo to Pi
scp pi/src/FILE.py pi@raspberrypi.local:~/ereader/src/

# Restart display service on Pi
ssh pi@raspberrypi.local 'sudo systemctl restart ereader-display'

# View Pi logs
ssh pi@raspberrypi.local 'journalctl -u ereader-display -f'

# Test display manually
ssh pi@raspberrypi.local 'cd ~/ereader/src && python3 main.py'
```

## Credentials

**NEVER commit credentials to the repository.**

These files are in `.gitignore`:
- `credentials.json`
- `token.json`
- `config-app/credentials.json`
- `config-app/token.json`

Users must create their own Google API credentials.

## Display Layouts

- `minimal` - Large time, small temperature
- `detailed` - Full weather + inbox preview + upcoming events
- `week_forecast` - 5-day weather forecast
- `detailed_calendar` - Weather + full inbox + calendar sidebar

## Hardware

- Raspberry Pi Zero 2 W
- Waveshare 9.7" E-Paper Display (IT8951 driver)
- Display resolution: 1200x825 pixels
- VCOM: -2.06 (check your display's label)
