# Run Web Server

Start the E-Reader configuration web app and ensure the Pi listener is running.

## Quick Start

Run these commands to start everything:

```bash
# 1. Start the Pi listener (if not already running as a service)
ssh pi@raspberrypi.local 'pgrep -f serial_listener || (cd ~/ereader/src && nohup python3 serial_listener.py > /tmp/listener.log 2>&1 &)'

# 2. Start the web server locally
cd /Users/patrickschoes/workspace/ereader/config-app/src
python3 web_app.py
```

The webapp will open automatically at http://localhost:8080

## What Each Component Does

### Web Server (web_app.py)
- Runs on your local machine on port 8080
- Provides web UI for configuring the e-reader
- Communicates with Pi via network on port 9876
- Handles Google OAuth for Gmail/Calendar integration

### Pi Listener (serial_listener.py)
- Runs on the Raspberry Pi on port 9876
- Receives commands from the webapp
- Updates config, triggers display refresh, manages WiFi

## Verifying Services

Check if Pi listener is running:
```bash
ssh pi@raspberrypi.local 'pgrep -f serial_listener && echo "Listener running" || echo "Listener NOT running"'
```

Check if webapp can reach Pi:
```bash
curl -s -X POST http://localhost:8080/api -H "Content-Type: application/json" -d '{"cmd":"ping"}'
```

Expected response: `{"status": "ok", "data": {"message": "pong", "version": "1.0.0"}}`

## Stopping the Web Server

Press `Ctrl+C` in the terminal running web_app.py.

If port 8080 is stuck in use:
```bash
lsof -ti:8080 | xargs kill -9
```

## Common Issues

### "Connection refused" when webapp tries to reach Pi
The listener isn't running. Start it:
```bash
ssh pi@raspberrypi.local 'cd ~/ereader/src && python3 serial_listener.py &'
```

### Port 8080 already in use
Kill existing process:
```bash
kill -9 $(lsof -t -i:8080)
```

### SSH permission denied for "Sync to Device"
Set up SSH key auth:
```bash
ssh-copy-id pi@raspberrypi.local
```
