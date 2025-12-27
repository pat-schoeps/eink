# Refresh Display

Trigger an immediate refresh of the e-reader display.

## Via Web App (Recommended)

If the webapp is running at http://localhost:8080:
1. Click the "Refresh Display Now" button in the Settings tab

Or via API:
```bash
curl -s -X POST http://localhost:8080/api -H "Content-Type: application/json" -d '{"cmd":"refresh"}'
```

## Via SSH (Direct)

Send SIGUSR1 signal to the display process:
```bash
ssh pi@raspberrypi.local 'pkill -USR1 -f main.py'
```

This will:
1. Reload the config file (picks up location/layout changes)
2. Force a weather data refetch
3. Refresh the display with a full GC16 update

## Restart Display Service

For a complete restart (useful after config changes):
```bash
ssh pi@raspberrypi.local 'sudo systemctl restart ereader-display'
```

## Check Display Status

```bash
ssh pi@raspberrypi.local 'systemctl status ereader-display --no-pager'
```

View recent logs:
```bash
ssh pi@raspberrypi.local 'journalctl -u ereader-display -n 20 --no-pager'
```

## Force Full Refresh with Weather Update

After changing location, use this to ensure weather updates:
```bash
ssh pi@raspberrypi.local 'sudo systemctl restart ereader-display'
```

The display service will:
1. Reload config with new location
2. Fetch fresh weather data for new coordinates
3. Fetch emails and calendar events
4. Render and display with full refresh

## Troubleshooting

### Display not updating
Check if service is running:
```bash
ssh pi@raspberrypi.local 'pgrep -f main.py && echo "Running" || echo "Not running"'
```

### Memory errors
The Pi may be out of memory. Reboot:
```bash
ssh pi@raspberrypi.local 'sudo reboot'
```

### Display shows 65535x65535 error
This indicates the display cable is loose or disconnected. Check physical connections.

### Weather not updating after location change
The refresh signal now forces a weather refetch. If still not updating, restart the service:
```bash
ssh pi@raspberrypi.local 'sudo systemctl restart ereader-display'
```
