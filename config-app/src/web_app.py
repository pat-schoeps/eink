#!/usr/bin/env python3
"""
E-Reader Configuration Web App
Simple web-based interface for configuring the e-reader device.
Works with any Python version and browser.
"""

import http.server
import socketserver
import json
import socket
import urllib.parse
import webbrowser
import threading
import time
import sys
import subprocess
from pathlib import Path

# Add parent directory to path for gmail_service import
sys.path.insert(0, str(Path(__file__).parent))

# Gmail service (lazy import to avoid errors if not configured)
gmail_service = None
calendar_service = None

def reset_google_services():
    """Clear cached Google services to force reload with fresh tokens."""
    global gmail_service, calendar_service
    gmail_service = None
    calendar_service = None
    print("Google services cache cleared")

def get_gmail(force_reload=False):
    """Lazy load Gmail service."""
    global gmail_service
    if force_reload:
        gmail_service = None
    if gmail_service is None:
        try:
            from gmail_service import get_gmail_service
            gmail_service = get_gmail_service()
        except Exception as e:
            print(f"Gmail service not available: {e}")
            return None
    return gmail_service

def get_calendar(force_reload=False):
    """Lazy load Calendar service."""
    global calendar_service
    if force_reload:
        calendar_service = None
    if calendar_service is None:
        try:
            from calendar_service import get_calendar_service
            calendar_service = get_calendar_service()
        except Exception as e:
            print(f"Calendar service not available: {e}")
            return None
    return calendar_service

# Configuration
PI_HOST = 'raspberrypi.local'
PI_PORT = 9876
WEB_PORT = 8080
TOKEN_FILE = Path(__file__).parent.parent / "token.json"


class PiConnection:
    """Handles network communication with the Pi."""

    def __init__(self, host=PI_HOST, port=PI_PORT):
        self.host = host
        self.port = port

    def send_command(self, cmd_data):
        """Send a command and get response."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((self.host, self.port))
            sock.sendall((json.dumps(cmd_data) + "\n").encode("utf-8"))

            response = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response += chunk
                if b"\n" in response:
                    break

            sock.close()
            return json.loads(response.decode("utf-8", errors="ignore").strip())
        except Exception as e:
            return {"status": "error", "message": str(e)}


def send_token_to_pi():
    """Copy token.json to Pi via scp."""
    try:
        if not TOKEN_FILE.exists():
            return {"success": False, "error": "Token file not found"}

        result = subprocess.run(
            ["scp", str(TOKEN_FILE), f"pi@{PI_HOST}:/home/pi/ereader/token.json"],
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0:
            return {"success": True, "message": "Token sent to Pi successfully"}
        else:
            return {"success": False, "error": result.stderr or "SCP failed"}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Connection timeout"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# Global connection
pi = PiConnection()


HTML_PAGE = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>E-Reader Configuration</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f7;
        }
        h1 { color: #1d1d1f; margin-bottom: 20px; font-size: 24px; }
        h2 { color: #1d1d1f; margin: 20px 0 10px; font-size: 18px; }
        h3 { color: #1d1d1f; margin: 15px 0 10px; font-size: 16px; }
        .card {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .status {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 14px;
            font-weight: 500;
        }
        .status.connected { background: #d4edda; color: #155724; }
        .status.disconnected { background: #f8d7da; color: #721c24; }
        label { display: block; margin-bottom: 5px; color: #6e6e73; font-size: 14px; }
        input[type="text"], input[type="password"], select {
            width: 100%;
            padding: 10px;
            border: 1px solid #d2d2d7;
            border-radius: 8px;
            font-size: 16px;
            margin-bottom: 15px;
        }
        input:focus, select:focus { outline: none; border-color: #0071e3; }
        button {
            background: #0071e3;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 8px;
            font-size: 16px;
            cursor: pointer;
            margin-right: 10px;
            margin-bottom: 10px;
        }
        button:hover { background: #0077ed; }
        button.secondary {
            background: #e8e8ed;
            color: #1d1d1f;
        }
        button.secondary:hover { background: #d2d2d7; }
        button.danger { background: #ff3b30; }
        button.danger:hover { background: #ff453a; }
        .radio-group { margin-bottom: 15px; }
        .radio-group label {
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            padding: 10px;
            background: #f5f5f7;
            border-radius: 8px;
            margin-bottom: 8px;
            cursor: pointer;
            min-height: 40px;
        }
        .radio-group input { margin-right: 10px; }
        .radio-group .desc { color: #6e6e73; font-size: 12px; margin-left: 24px; }
        .message {
            padding: 10px;
            border-radius: 8px;
            margin-bottom: 15px;
            display: none;
        }
        .message.success { background: #d4edda; color: #155724; display: block; }
        .message.error { background: #f8d7da; color: #721c24; display: block; }
        .tabs {
            display: flex;
            border-bottom: 1px solid #d2d2d7;
            margin-bottom: 20px;
        }
        .tab {
            padding: 10px 20px;
            cursor: pointer;
            border-bottom: 2px solid transparent;
            color: #6e6e73;
        }
        .tab.active { border-bottom-color: #0071e3; color: #0071e3; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }
        .info { background: #f5f5f7; padding: 10px; border-radius: 8px; font-size: 14px; margin-bottom: 15px; }
        #log-panel {
            background: #1d1d1f;
            color: #00ff00;
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 12px;
            padding: 15px;
            border-radius: 8px;
            height: 200px;
            overflow-y: auto;
            margin-top: 10px;
        }
        #log-panel .log-entry { margin-bottom: 4px; }
        #log-panel .log-time { color: #888; }
        #log-panel .log-info { color: #00ff00; }
        #log-panel .log-error { color: #ff6b6b; }
        #log-panel .log-warn { color: #ffd93d; }
        #log-panel .log-response { color: #6bcfff; }
        .main-layout {
            display: grid;
            gap: 20px;
            max-width: 60vw;
            margin-left: auto;
            margin-right: auto;
            grid-template-columns: 2fr 1fr;
            padding-top: 30px;
        }
        .main-content { flex: 1; max-width: 100%; overflow: scroll; }
        .log-sidebar { width: 350px; }
        @media (max-width: 768px) {
            .main-layout { flex-direction: column; max-width: 95vw; }
            .log-sidebar { width: 100%; }
        }
        .data-section {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-top: 20px;
        }
        .data-panel {
            background: #f9f9f9;
            border-radius: 8px;
            padding: 15px;
        }
        .data-panel h4 {
            margin-bottom: 10px;
            font-size: 14px;
            color: #1d1d1f;
            border-bottom: 1px solid #d2d2d7;
            padding-bottom: 8px;
        }
        .event-item, .email-item {
            padding: 8px 0;
            border-bottom: 1px solid #eee;
            font-size: 13px;
        }
        .event-time, .email-date {
            color: #6e6e73;
            font-size: 11px;
        }
        .event-title, .email-subject {
            font-weight: 500;
        }
        .email-sender {
            color: #0071e3;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="main-layout">
    <div class="main-content">

    <div class="card">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px;">
            <h1 style="margin: 0; font-size: 22px;">E-Reader Configuration</h1>
            <button class="secondary" onclick="checkConnection()" style="margin: 0;">Refresh</button>
        </div>
        <div style="display: flex; gap: 10px; align-items: center;">
            <span class="status" id="connection-status">Checking...</span>
            <span class="status" id="display-status">Display: ?</span>
        </div>
    </div>

    <div id="message" class="message"></div>

    <div class="tabs">
        <div class="tab active" onclick="showTab('wifi')">WiFi</div>
        <div class="tab" onclick="showTab('layout')">Layout</div>
        <div class="tab" onclick="showTab('location')">Location</div>
        <div class="tab" onclick="showTab('google')">Google Auth</div>
        <div class="tab" onclick="showTab('settings')">Settings</div>
    </div>

    <div id="wifi" class="tab-content active card">
        <h2>WiFi Status</h2>
        <div class="info" id="wifi-status">Loading...</div>
        <button class="secondary" onclick="checkWifiStatus()">Check Status</button>

        <h2>Configure WiFi</h2>
        <label>Network Name (SSID)</label>
        <input type="text" id="ssid" placeholder="Enter network name">
        <label>Password</label>
        <input type="password" id="wifi-password" placeholder="Enter password">
        <button onclick="setWifi()">Connect to WiFi</button>
    </div>

    <div id="layout" class="tab-content card">
        <h2>Display Layout</h2>
        <div class="radio-group">
            <label><input type="radio" name="layout" value="minimal" checked> Minimal
                <div class="desc">Large temperature and time, clean look</div>
            </label>
            <label><input type="radio" name="layout" value="detailed"> Detailed
                <div class="desc">Full weather info with date and conditions</div>
            </label>
            <label><input type="radio" name="layout" value="week_forecast"> Week Forecast
                <div class="desc">5-day forecast overview</div>
            </label>
            <label><input type="radio" name="layout" value="detailed_calendar"> Detailed + Calendar
                <div class="desc">Weather with today's agenda</div>
            </label>
        </div>
        <button onclick="setLayout()">Apply Layout</button>
    </div>

    <div id="location" class="tab-content card">
        <h2>Weather Location</h2>
        <p style="color: #6e6e73; font-size: 14px; margin-bottom: 15px;">
            Enter a city name and click Lookup to auto-fill coordinates.
        </p>
        <label>City Name</label>
        <div style="display: flex; gap: 10px; margin-bottom: 15px;">
            <input type="text" id="city" placeholder="e.g., Boston, MA" style="flex: 1; margin-bottom: 0;">
            <button class="secondary" onclick="lookupCity()">Lookup</button>
        </div>
        <label>Latitude</label>
        <input type="text" id="latitude" placeholder="Auto-filled from lookup" readonly style="background: #f5f5f7;">
        <label>Longitude</label>
        <input type="text" id="longitude" placeholder="Auto-filled from lookup" readonly style="background: #f5f5f7;">
        <button onclick="setLocation()">Save Location</button>
    </div>

    <div id="google" class="tab-content card">
        <h2>Google Account Integration</h2>
        <p style="color: #6e6e73; font-size: 14px; margin-bottom: 15px;">
            Connect your Google account to display emails and calendar events on the e-reader.
        </p>
        <div class="info" id="google-status">Checking connection status...</div>

        <div id="google-not-connected" style="display: none;">
            <button onclick="startGoogleAuth()">Connect Google Account</button>
        </div>

        <div id="google-auth-flow" style="display: none;">
            <p style="color: #6e6e73; font-size: 14px; margin-bottom: 15px;">
                <strong>Step 1:</strong> Click the link below to authorize access (opens in new tab)
            </p>
            <div style="background: #f5f5f7; padding: 10px; border-radius: 8px; margin-bottom: 15px; word-break: break-all;">
                <a id="google-auth-url" href="#" target="_blank" style="color: #0071e3;">Loading authorization URL...</a>
            </div>
            <p style="color: #6e6e73; font-size: 14px; margin-bottom: 15px;">
                <strong>Step 2:</strong> After authorizing, copy the code and paste it below:
            </p>
            <input type="text" id="google-auth-code" placeholder="Paste authorization code here">
            <button onclick="completeGoogleAuth()">Complete Authorization</button>
            <button class="secondary" onclick="cancelGoogleAuth()">Cancel</button>
        </div>

        <div id="google-connected" style="display: none;">
            <div class="data-section">
                <div class="data-panel">
                    <h4>Today's Calendar Events</h4>
                    <div id="calendar-list" style="max-height: 250px; overflow-y: auto;">Loading...</div>
                </div>
                <div class="data-panel">
                    <h4>Recent Emails</h4>
                    <div id="email-list" style="max-height: 250px; overflow-y: auto;">Loading...</div>
                </div>
            </div>
            <div style="margin-top: 15px;">
                <button class="secondary" onclick="refreshGoogleData()">Refresh Data</button>
                <button class="secondary" onclick="sendTokenToPi()">Sync to Device</button>
                <button class="danger" onclick="disconnectGoogle()">Disconnect Account</button>
            </div>
        </div>
    </div>

    <div id="settings" class="tab-content card">
        <h2>Display Settings</h2>
        <label>Temperature Unit</label>
        <div class="radio-group">
            <label><input type="radio" name="temp_unit" value="fahrenheit" checked> Fahrenheit</label>
            <label><input type="radio" name="temp_unit" value="celsius"> Celsius</label>
        </div>
        <label>Time Format</label>
        <div class="radio-group">
            <label><input type="radio" name="time_format" value="12h" checked> 12 Hour</label>
            <label><input type="radio" name="time_format" value="24h"> 24 Hour</label>
        </div>
        <button onclick="saveSettings()">Save Settings</button>

        <h2 style="margin-top: 30px;">Actions</h2>
        <button class="secondary" onclick="refreshDisplay()">Refresh Display Now</button>
        <button class="secondary" onclick="startDisplay()">Start Display Service</button>
        <button class="danger" onclick="rebootDevice()">Reboot Device</button>
    </div>

    </div><!-- end main-content -->

    <div class="log-sidebar">
        <div class="card">
            <h2>Activity Log</h2>
            <button class="secondary" onclick="clearLog()" style="float: right; padding: 5px 10px; font-size: 12px;">Clear</button>
            <div style="clear: both;"></div>
            <div id="log-panel"></div>
        </div>
        <div class="card">
            <h2>Current Config</h2>
            <pre id="config-display" style="font-size: 11px; background: #f5f5f7; padding: 10px; border-radius: 8px; overflow: auto; max-height: 150px;"></pre>
        </div>
    </div>
    </div><!-- end main-layout -->

    <script>
        // Logging functions
        function log(message, type = 'info') {
            const panel = document.getElementById('log-panel');
            const time = new Date().toLocaleTimeString();
            const entry = document.createElement('div');
            entry.className = 'log-entry';
            entry.innerHTML = `<span class="log-time">[${time}]</span> <span class="log-${type}">${message}</span>`;
            panel.appendChild(entry);
            panel.scrollTop = panel.scrollHeight;
        }

        function clearLog() {
            document.getElementById('log-panel').innerHTML = '';
            log('Log cleared', 'info');
        }

        function showTab(tabId) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
            document.querySelector(`.tab[onclick="showTab('${tabId}')"]`).classList.add('active');
            document.getElementById(tabId).classList.add('active');
            log(`Switched to ${tabId} tab`, 'info');

            // Refresh Google data when switching to that tab
            if (tabId === 'google') {
                checkGoogleStatus();
            }
        }

        function showMessage(text, isError) {
            const msg = document.getElementById('message');
            msg.textContent = text;
            msg.className = 'message ' + (isError ? 'error' : 'success');
            setTimeout(() => msg.className = 'message', 3000);
        }

        async function apiCall(cmd) {
            log(`Sending: ${JSON.stringify(cmd)}`, 'info');
            try {
                const response = await fetch('/api', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(cmd)
                });
                const result = await response.json();
                log(`Response: ${JSON.stringify(result)}`, result.status === 'ok' ? 'response' : 'error');
                return result;
            } catch (e) {
                log(`Error: ${e.toString()}`, 'error');
                return {status: 'error', message: e.toString()};
            }
        }

        async function checkConnection() {
            const status = document.getElementById('connection-status');
            const displayStatus = document.getElementById('display-status');
            status.textContent = 'Checking...';
            status.className = 'status';
            log('Checking connection to Pi...', 'info');

            const result = await apiCall({cmd: 'ping'});
            if (result.status === 'ok') {
                status.textContent = 'Connected';
                status.className = 'status connected';
                log('Connected to Pi successfully', 'info');
                loadConfig();
                checkDisplayStatus();
            } else {
                status.textContent = 'Disconnected';
                status.className = 'status disconnected';
                displayStatus.textContent = 'Display: Unknown';
                displayStatus.className = 'status';
                log('Failed to connect to Pi', 'error');
            }
        }

        async function checkDisplayStatus() {
            const displayStatus = document.getElementById('display-status');
            const result = await apiCall({cmd: 'display_status'});
            if (result.status === 'ok' && result.data) {
                if (result.data.running) {
                    displayStatus.textContent = 'Display: Running';
                    displayStatus.className = 'status connected';
                } else {
                    displayStatus.textContent = 'Display: Stopped';
                    displayStatus.className = 'status disconnected';
                }
            } else {
                displayStatus.textContent = 'Display: Unknown';
                displayStatus.className = 'status';
            }
        }

        async function startDisplay() {
            log('Starting display service...', 'info');
            const result = await apiCall({cmd: 'start_display'});
            showMessage(result.message || (result.status === 'ok' ? 'Display started!' : 'Error'), result.status !== 'ok');
            setTimeout(checkDisplayStatus, 2000);
        }

        async function checkWifiStatus() {
            const result = await apiCall({cmd: 'wifi_status'});
            const statusDiv = document.getElementById('wifi-status');
            if (result.status === 'ok' && result.data) {
                if (result.data.connected) {
                    statusDiv.innerHTML = `<strong>Connected to:</strong> ${result.data.ssid}<br>
                        <strong>IP:</strong> ${result.data.ip}<br>
                        <strong>Signal:</strong> ${result.data.signal} dBm`;
                } else {
                    statusDiv.textContent = 'Not connected to WiFi';
                }
            } else {
                statusDiv.textContent = 'Error: ' + (result.message || 'Unknown');
            }
        }

        async function loadConfig() {
            log('Loading current config...', 'info');
            const result = await apiCall({cmd: 'config_get'});
            if (result.status === 'ok' && result.data) {
                const d = result.data;

                // Load full config for sidebar (separate call)
                const fullResult = await apiCall({cmd: 'config_get_full'});
                if (fullResult.status === 'ok' && fullResult.data) {
                    document.getElementById('config-display').textContent = JSON.stringify(fullResult.data, null, 2);
                } else {
                    document.getElementById('config-display').textContent = JSON.stringify(d, null, 2);
                }

                if (d.layout) {
                    const layoutRadio = document.querySelector(`input[name="layout"][value="${d.layout}"]`);
                    if (layoutRadio) layoutRadio.checked = true;
                    log(`Current layout: ${d.layout}`, 'info');
                }
                if (d.location) {
                    document.getElementById('city').value = d.location.city || '';
                    document.getElementById('latitude').value = d.location.latitude || '';
                    document.getElementById('longitude').value = d.location.longitude || '';
                }
                if (d.options) {
                    if (d.options.temp_unit) {
                        const tempRadio = document.querySelector(`input[name="temp_unit"][value="${d.options.temp_unit}"]`);
                        if (tempRadio) tempRadio.checked = true;
                    }
                    if (d.options.time_format) {
                        const timeRadio = document.querySelector(`input[name="time_format"][value="${d.options.time_format}"]`);
                        if (timeRadio) timeRadio.checked = true;
                    }
                }
            }
            checkWifiStatus();
        }

        async function setWifi() {
            const ssid = document.getElementById('ssid').value.trim();
            const password = document.getElementById('wifi-password').value;
            if (!ssid) { showMessage('Please enter a network name', true); return; }

            const result = await apiCall({cmd: 'wifi_set', ssid, password});
            showMessage(result.message || (result.status === 'ok' ? 'WiFi configured!' : 'Error'), result.status !== 'ok');
            setTimeout(checkWifiStatus, 3000);
        }

        async function setLayout() {
            const layout = document.querySelector('input[name="layout"]:checked').value;
            const result = await apiCall({cmd: 'layout_set', layout});
            if (result.status === 'ok') {
                showMessage('Layout updated! Refreshing display...');
                // Trigger immediate refresh
                await apiCall({cmd: 'refresh'});
                showMessage('Display refreshed!');
            } else {
                showMessage(result.message || 'Error', true);
            }
        }

        async function setLocation() {
            const city = document.getElementById('city').value.trim();
            const latitude = parseFloat(document.getElementById('latitude').value);
            const longitude = parseFloat(document.getElementById('longitude').value);

            if (isNaN(latitude) || isNaN(longitude)) {
                showMessage('Please enter valid coordinates', true);
                return;
            }

            const result = await apiCall({cmd: 'location_set', city, latitude, longitude});
            if (result.status === 'ok') {
                showMessage('Location saved! Refreshing weather...');
                // Trigger immediate refresh to fetch weather for new location
                await apiCall({cmd: 'refresh'});
                showMessage('Location updated and display refreshed!');
            } else {
                showMessage(result.message || 'Error', true);
            }
        }

        async function lookupCity() {
            const cityInput = document.getElementById('city');
            const city = cityInput.value.trim();

            if (!city) {
                showMessage('Please enter a city name', true);
                return;
            }

            log(`Looking up coordinates for: ${city}`, 'info');

            try {
                const response = await fetch(`/geocode?city=${encodeURIComponent(city)}`);
                const result = await response.json();

                if (result.success) {
                    document.getElementById('latitude').value = result.latitude.toFixed(4);
                    document.getElementById('longitude').value = result.longitude.toFixed(4);
                    // Update city name with full display name (but keep it short)
                    const shortCity = result.city.split(',').slice(0, 2).join(',');
                    cityInput.value = shortCity;
                    log(`Found: ${shortCity} (${result.latitude.toFixed(4)}, ${result.longitude.toFixed(4)})`, 'response');
                    showMessage(`Found: ${shortCity}`, false);
                } else {
                    log(`Lookup failed: ${result.error}`, 'error');
                    showMessage(result.error || 'City not found', true);
                }
            } catch (e) {
                log(`Lookup error: ${e}`, 'error');
                showMessage('Error looking up city: ' + e.toString(), true);
            }
        }

        async function saveSettings() {
            const temp_unit = document.querySelector('input[name="temp_unit"]:checked').value;
            const time_format = document.querySelector('input[name="time_format"]:checked').value;

            const result = await apiCall({cmd: 'config_set', options: {temp_unit, time_format}});
            showMessage(result.message || (result.status === 'ok' ? 'Settings saved!' : 'Error'), result.status !== 'ok');
        }

        async function refreshDisplay() {
            const result = await apiCall({cmd: 'refresh'});
            showMessage(result.message || (result.status === 'ok' ? 'Display refresh triggered!' : 'Error'), result.status !== 'ok');
        }

        async function rebootDevice() {
            if (!confirm('Are you sure you want to reboot the device?')) return;
            const result = await apiCall({cmd: 'reboot'});
            showMessage('Device rebooting... Please wait 30 seconds.', false);
        }

        // Google Auth functions
        async function checkGoogleStatus() {
            log('Checking Google connection status...', 'info');
            try {
                const response = await fetch('/google/status');
                const result = await response.json();
                log(`Google status: ${JSON.stringify(result)}`, result.authenticated ? 'response' : 'warn');

                const statusDiv = document.getElementById('google-status');
                const notConnected = document.getElementById('google-not-connected');
                const authFlow = document.getElementById('google-auth-flow');
                const connected = document.getElementById('google-connected');

                if (result.authenticated) {
                    let statusHtml = '<span style="color: #155724;">Connected</span>';
                    if (result.scopes) {
                        statusHtml += '<br><small style="color: #6e6e73;">Scopes: ' + result.scopes.join(', ') + '</small>';
                    }
                    statusDiv.innerHTML = statusHtml;
                    notConnected.style.display = 'none';
                    authFlow.style.display = 'none';
                    connected.style.display = 'block';
                    refreshGoogleData();
                } else {
                    statusDiv.innerHTML = '<span style="color: #6e6e73;">Not connected</span>';
                    notConnected.style.display = 'block';
                    authFlow.style.display = 'none';
                    connected.style.display = 'none';
                }
            } catch (e) {
                log(`Google status error: ${e}`, 'error');
                document.getElementById('google-status').innerHTML = '<span style="color: #721c24;">Google service not available</span>';
            }
        }

        async function startGoogleAuth() {
            log('Starting Google OAuth flow...', 'info');
            try {
                const response = await fetch('/google/auth-url');
                const result = await response.json();

                if (result.url) {
                    document.getElementById('google-auth-url').href = result.url;
                    document.getElementById('google-auth-url').textContent = 'Click here to authorize Google access';
                    document.getElementById('google-not-connected').style.display = 'none';
                    document.getElementById('google-auth-flow').style.display = 'block';
                    log('Auth URL generated - click link to authorize', 'info');
                } else {
                    showMessage('Error getting auth URL: ' + (result.error || 'Unknown error'), true);
                    log('Failed to get auth URL: ' + (result.error || 'Unknown'), 'error');
                }
            } catch (e) {
                showMessage('Error: ' + e.toString(), true);
                log('Auth URL error: ' + e.toString(), 'error');
            }
        }

        async function completeGoogleAuth() {
            const code = document.getElementById('google-auth-code').value.trim();
            if (!code) {
                showMessage('Please enter the authorization code', true);
                return;
            }

            log('Completing Google authorization...', 'info');
            try {
                const response = await fetch('/google/auth-complete', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({code})
                });
                const result = await response.json();

                if (result.success) {
                    showMessage('Google connected! Syncing to device...', false);
                    log('Google authorization successful!', 'response');
                    document.getElementById('google-auth-code').value = '';

                    // Auto-sync to Pi
                    await sendTokenToPi();

                    checkGoogleStatus();
                } else {
                    showMessage('Authorization failed: ' + (result.error || 'Unknown error'), true);
                    log('Auth failed: ' + (result.error || 'Unknown'), 'error');
                }
            } catch (e) {
                showMessage('Error: ' + e.toString(), true);
                log('Auth complete error: ' + e.toString(), 'error');
            }
        }

        function cancelGoogleAuth() {
            document.getElementById('google-auth-flow').style.display = 'none';
            document.getElementById('google-not-connected').style.display = 'block';
            document.getElementById('google-auth-code').value = '';
            log('Google auth cancelled', 'info');
        }

        async function refreshGoogleData() {
            log('Fetching Google data...', 'info');

            // Fetch emails
            try {
                const emailResponse = await fetch('/google/emails');
                const emailResult = await emailResponse.json();

                const emailList = document.getElementById('email-list');
                if (emailResult.emails && emailResult.emails.length > 0) {
                    emailList.innerHTML = emailResult.emails.slice(0, 8).map(email => `
                        <div class="email-item" style="${email.is_unread ? 'background: #f0f7ff;' : ''}">
                            <div class="email-sender">${escapeHtml(email.sender)}</div>
                            <div class="email-subject">${escapeHtml(email.subject)}</div>
                            <div class="email-date">${escapeHtml(email.date)}</div>
                        </div>
                    `).join('');
                    log(`Fetched ${emailResult.emails.length} emails`, 'response');
                } else {
                    emailList.innerHTML = '<div style="color: #6e6e73; text-align: center; padding: 20px;">No emails found</div>';
                }
            } catch (e) {
                document.getElementById('email-list').innerHTML = '<div style="color: #721c24;">Error loading emails</div>';
                log('Email fetch error: ' + e.toString(), 'error');
            }

            // Fetch calendar events
            try {
                const calResponse = await fetch('/google/calendar');
                const calResult = await calResponse.json();

                const calList = document.getElementById('calendar-list');
                if (calResult.events && calResult.events.length > 0) {
                    calList.innerHTML = calResult.events.map(event => `
                        <div class="event-item">
                            <div class="event-time">${escapeHtml(event.start_time)}${event.end_time ? ' - ' + escapeHtml(event.end_time) : ''}</div>
                            <div class="event-title">${escapeHtml(event.title)}</div>
                            ${event.location ? '<div style="color: #6e6e73; font-size: 11px;">' + escapeHtml(event.location) + '</div>' : ''}
                        </div>
                    `).join('');
                    log(`Fetched ${calResult.events.length} calendar events`, 'response');
                } else {
                    calList.innerHTML = '<div style="color: #6e6e73; text-align: center; padding: 20px;">No events today</div>';
                }
            } catch (e) {
                document.getElementById('calendar-list').innerHTML = '<div style="color: #721c24;">Error loading calendar</div>';
                log('Calendar fetch error: ' + e.toString(), 'error');
            }
        }

        async function sendTokenToPi() {
            log('Syncing token to Pi...', 'info');
            try {
                const response = await fetch('/google/sync-to-pi', {method: 'POST'});
                const result = await response.json();

                if (result.success) {
                    showMessage('Token synced to device!', false);
                    log('Token synced to Pi successfully', 'response');
                } else {
                    showMessage('Sync failed: ' + (result.error || 'Unknown error'), true);
                    log('Sync failed: ' + (result.error || 'Unknown'), 'error');
                }
            } catch (e) {
                showMessage('Error: ' + e.toString(), true);
                log('Sync error: ' + e.toString(), 'error');
            }
        }

        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text || '';
            return div.innerHTML;
        }

        async function disconnectGoogle() {
            if (!confirm('Are you sure you want to disconnect your Google account?')) return;

            log('Disconnecting Google...', 'info');
            try {
                const response = await fetch('/google/disconnect', {method: 'POST'});
                const result = await response.json();
                showMessage('Google disconnected', false);
                log('Google disconnected', 'info');
                checkGoogleStatus();
            } catch (e) {
                showMessage('Error: ' + e.toString(), true);
                log('Disconnect error: ' + e.toString(), 'error');
            }
        }

        // Initial load
        checkConnection();
        checkGoogleStatus();
    </script>
</body>
</html>
'''


class RequestHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP request handler with API endpoint."""

    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode())

        elif self.path == '/google/status':
            self.send_json_response(self.handle_google_status())

        elif self.path == '/google/auth-url':
            self.send_json_response(self.handle_google_auth_url())

        elif self.path == '/google/emails':
            self.send_json_response(self.handle_google_emails())

        elif self.path == '/google/calendar':
            self.send_json_response(self.handle_google_calendar())

        # Keep old /gmail endpoints for backwards compatibility
        elif self.path == '/gmail/status':
            self.send_json_response(self.handle_google_status())

        elif self.path == '/gmail/auth-url':
            self.send_json_response(self.handle_google_auth_url())

        elif self.path == '/gmail/emails':
            self.send_json_response(self.handle_google_emails())

        elif self.path.startswith('/geocode?'):
            self.send_json_response(self.handle_geocode())

        else:
            self.send_error(404)

    def send_json_response(self, data):
        """Send a JSON response."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def handle_google_status(self):
        """Check Google authentication status."""
        gmail = get_gmail()
        if gmail is None:
            return {"authenticated": False, "error": "Google service not available"}

        authenticated = gmail.is_authenticated()
        result = {"authenticated": authenticated}

        # Include scopes info if authenticated
        if authenticated and hasattr(gmail, 'creds') and gmail.creds:
            result["scopes"] = [s.split('/')[-1] for s in (gmail.creds.scopes or [])]

        return result

    def handle_google_auth_url(self):
        """Get Google OAuth authorization URL."""
        gmail = get_gmail()
        if gmail is None:
            return {"error": "Google service not available"}
        try:
            url = gmail.get_auth_url()
            return {"url": url}
        except FileNotFoundError as e:
            return {"error": f"credentials.json not found: {e}"}
        except Exception as e:
            return {"error": str(e)}

    def handle_google_emails(self):
        """Fetch recent emails."""
        gmail = get_gmail()
        if gmail is None:
            return {"error": "Google service not available"}
        if not gmail.is_authenticated():
            return {"error": "Not authenticated"}
        try:
            emails = gmail.fetch_emails(max_results=10)
            return {"emails": [e.to_dict() for e in emails]}
        except Exception as e:
            error_str = str(e).lower()
            # Check for token expiration/revocation errors
            if 'invalid_grant' in error_str or 'expired' in error_str or 'revoked' in error_str:
                print("Token error detected, reloading Gmail service...")
                # Clear cache and retry with fresh credentials
                gmail = get_gmail(force_reload=True)
                if gmail and gmail.is_authenticated():
                    try:
                        emails = gmail.fetch_emails(max_results=10)
                        return {"emails": [e.to_dict() for e in emails]}
                    except Exception as retry_error:
                        return {"error": f"Retry failed: {retry_error}"}
                return {"error": "Token expired - please re-authenticate"}
            return {"error": str(e)}

    def handle_google_calendar(self):
        """Fetch today's calendar events."""
        calendar = get_calendar()
        if calendar is None:
            return {"error": "Calendar service not available", "events": []}
        if not calendar.is_authenticated():
            return {"error": "Not authenticated", "events": []}
        try:
            events = calendar.fetch_todays_events()
            return {"events": [e.to_dict() for e in events]}
        except Exception as e:
            error_str = str(e).lower()
            # Check for token expiration/revocation errors
            if 'invalid_grant' in error_str or 'expired' in error_str or 'revoked' in error_str:
                print("Token error detected, reloading Calendar service...")
                # Clear cache and retry with fresh credentials
                calendar = get_calendar(force_reload=True)
                if calendar and calendar.is_authenticated():
                    try:
                        events = calendar.fetch_todays_events()
                        return {"events": [e.to_dict() for e in events]}
                    except Exception as retry_error:
                        return {"error": f"Retry failed: {retry_error}", "events": []}
                return {"error": "Token expired - please re-authenticate", "events": []}
            return {"error": str(e), "events": []}

    def handle_geocode(self):
        """Geocode a city name using OpenStreetMap Nominatim."""
        import urllib.request

        # Parse query string
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query)
        city = params.get('city', [''])[0]

        if not city:
            return {"error": "No city provided"}

        try:
            # Use Nominatim API (free, no key required)
            encoded_city = urllib.parse.quote(city)
            url = f"https://nominatim.openstreetmap.org/search?q={encoded_city}&format=json&limit=1"

            req = urllib.request.Request(url, headers={
                'User-Agent': 'EReaderConfigApp/1.0'  # Nominatim requires a User-Agent
            })

            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode())

            if data and len(data) > 0:
                result = data[0]
                return {
                    "success": True,
                    "city": result.get('display_name', city),
                    "latitude": float(result['lat']),
                    "longitude": float(result['lon'])
                }
            else:
                return {"error": "City not found"}
        except Exception as e:
            return {"error": str(e)}

    def do_POST(self):
        if self.path == '/api':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)

            try:
                cmd_data = json.loads(post_data.decode('utf-8'))
                response = pi.send_command(cmd_data)
            except json.JSONDecodeError:
                response = {"status": "error", "message": "Invalid JSON"}

            self.send_json_response(response)

        elif self.path == '/google/auth-complete' or self.path == '/gmail/auth-complete':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)

            try:
                data = json.loads(post_data.decode('utf-8'))
                code = data.get('code', '').strip()
                response = self.handle_google_auth_complete(code)
            except json.JSONDecodeError:
                response = {"success": False, "error": "Invalid JSON"}

            self.send_json_response(response)

        elif self.path == '/google/disconnect' or self.path == '/gmail/disconnect':
            self.send_json_response(self.handle_google_disconnect())

        elif self.path == '/google/sync-to-pi':
            self.send_json_response(send_token_to_pi())

        else:
            self.send_error(404)

    def handle_google_auth_complete(self, code):
        """Complete Google OAuth with authorization code."""
        gmail = get_gmail()
        if gmail is None:
            return {"success": False, "error": "Google service not available"}
        if not code:
            return {"success": False, "error": "No authorization code provided"}
        try:
            success = gmail.authenticate_with_code(code)
            if success:
                # Clear cached services to use fresh credentials
                reset_google_services()
                # Try to sync token to Pi (don't fail if Pi unreachable)
                try:
                    sync_result = send_token_to_pi()
                    pi_synced = sync_result.get("success", False)
                    print(f"Token synced to Pi: {pi_synced}")
                except Exception as sync_err:
                    print(f"Could not sync token to Pi: {sync_err}")
                    pi_synced = False
                return {"success": True, "pi_synced": pi_synced}
            else:
                return {"success": False, "error": "Authentication failed"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def handle_google_disconnect(self):
        """Disconnect Google account."""
        global gmail_service, calendar_service
        gmail = get_gmail()
        if gmail is None:
            return {"success": False, "error": "Google service not available"}
        try:
            gmail.disconnect()
            # Reset services so they reload
            gmail_service = None
            calendar_service = None
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def log_message(self, format, *args):
        # Suppress log messages
        pass


def main():
    """Start the web server."""
    print(f"Starting E-Reader Configuration Web App...")
    print(f"Open your browser to: http://localhost:{WEB_PORT}")
    print("Press Ctrl+C to stop\n")

    # Open browser automatically after a short delay
    def open_browser():
        time.sleep(1)
        webbrowser.open(f'http://localhost:{WEB_PORT}')

    threading.Thread(target=open_browser, daemon=True).start()

    with socketserver.TCPServer(("", WEB_PORT), RequestHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")


if __name__ == '__main__':
    main()
