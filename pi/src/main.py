#!/usr/bin/env python3
"""
E-Reader Weather Display - Main Application
Displays weather and time on e-paper, refreshes periodically
Supports multiple layouts configured via config file
"""

import time
import json
import signal
import sys
import subprocess
from pathlib import Path
from datetime import datetime

from IT8951.display import AutoEPDDisplay
from IT8951.constants import DisplayModes
from weather_service import fetch_weather
from email_service import get_email_service
from display_renderer import render_display, DisplayConfig, DisplayStatus

# Configuration
CONFIG_PATH = Path("/etc/ereader/config.json")
DEFAULT_CONFIG = {
    "location": {
        "latitude": 40.7128,
        "longitude": -74.0060,
        "city": "New York, NY"
    },
    "display": {
        "layout": "detailed",
        "temp_unit": "fahrenheit",
        "time_format": "12h",
        "show_date": True,
        "show_humidity": True,
        "show_wind": True,
        "show_high_low": True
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


def check_wifi_connected() -> bool:
    """Check if WiFi is connected by pinging a reliable host."""
    try:
        # Try to ping Google's DNS - fast and reliable
        result = subprocess.run(
            ["ping", "-c", "1", "-W", "2", "8.8.8.8"],
            capture_output=True,
            timeout=5
        )
        return result.returncode == 0
    except Exception:
        # Fallback: check if wlan0 has an IP
        try:
            result = subprocess.run(
                ["ip", "addr", "show", "wlan0"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return "inet " in result.stdout and "192.168." in result.stdout
        except Exception:
            return False


class WeatherDisplay:
    def __init__(self):
        self.config = self.load_config()
        self.config_mtime = self._get_config_mtime()
        self.display = None
        self.weather_data = None
        self.last_data_fetch = 0
        self.last_full_refresh = 0
        self.last_email_ids = []  # Track email IDs for change detection
        self.last_event_ids = []  # Track event IDs for change detection
        self.force_refresh = False  # Flag for immediate refresh
        self.running = True

        # Status tracking
        self.status = DisplayStatus()
        self.consecutive_wifi_failures = 0
        self.consecutive_weather_failures = 0

        signal.signal(signal.SIGTERM, self.shutdown)
        signal.signal(signal.SIGINT, self.shutdown)
        signal.signal(signal.SIGUSR1, self.trigger_refresh)
    
    def trigger_refresh(self, signum, frame):
        """Handle SIGUSR1 signal for immediate refresh."""
        print("Received refresh signal - triggering immediate update")
        self.force_refresh = True
    
    def _get_config_mtime(self) -> float:
        """Get config file modification time."""
        if CONFIG_PATH.exists():
            return CONFIG_PATH.stat().st_mtime
        return 0
    
    def load_config(self) -> dict:
        """Load configuration from file or use defaults."""
        if CONFIG_PATH.exists():
            try:
                with open(CONFIG_PATH) as f:
                    config = json.load(f)
                    # Merge with defaults
                    for key, value in DEFAULT_CONFIG.items():
                        if key not in config:
                            config[key] = value
                        elif isinstance(value, dict):
                            for subkey, subvalue in value.items():
                                if subkey not in config[key]:
                                    config[key][subkey] = subvalue
                    return config
            except Exception as e:
                print(f"Error loading config: {e}")
        return DEFAULT_CONFIG.copy()
    
    def check_config_changed(self) -> bool:
        """Check if config file has changed since last load."""
        new_mtime = self._get_config_mtime()
        if new_mtime > self.config_mtime:
            print("Config file changed, reloading...")
            self.config = self.load_config()
            self.config_mtime = new_mtime
            return True
        return False
    
    def init_display(self):
        """Initialize the e-paper display with hardware reset."""
        # Hardware reset to clear any stuck BUSY state from unclean shutdown
        from reset_display import reset_display
        print("Resetting display hardware...")
        reset_display()

        vcom = self.config["hardware"]["vcom"]
        print(f"Initializing display (VCOM: {vcom})...")
        self.display = AutoEPDDisplay(vcom=vcom)
        print(f"Display ready: {self.display.width}x{self.display.height}")
    
    def check_connectivity(self):
        """Check WiFi and update status."""
        wifi_ok = check_wifi_connected()

        if wifi_ok:
            self.consecutive_wifi_failures = 0
            self.status.wifi_connected = True
        else:
            self.consecutive_wifi_failures += 1
            # Only mark as disconnected after 2 consecutive failures
            if self.consecutive_wifi_failures >= 2:
                self.status.wifi_connected = False
                print(f"WiFi disconnected ({self.consecutive_wifi_failures} failures)")

        return wifi_ok

    def fetch_weather_data(self):
        """Fetch fresh weather data."""
        # Check WiFi first
        if not self.check_connectivity():
            print("Skipping weather fetch - no WiFi")
            return False

        loc = self.config["location"]
        print(f"Fetching weather for {loc['city']}...")

        self.weather_data = fetch_weather(
            latitude=loc["latitude"],
            longitude=loc["longitude"],
            location_name=loc["city"],
            temp_unit=self.config["display"]["temp_unit"]
        )

        if self.weather_data:
            print(f"Weather: {self.weather_data.temperature}°, {self.weather_data.description}")
            self.last_data_fetch = time.time()
            self.status.weather_ok = True
            self.status.last_weather_update = datetime.now()
            self.status.last_successful_refresh = datetime.now()
            self.consecutive_weather_failures = 0
            return True
        else:
            self.consecutive_weather_failures += 1
            # Only mark weather as failed after 3 consecutive failures
            if self.consecutive_weather_failures >= 3:
                self.status.weather_ok = False
                print(f"Weather fetch failed ({self.consecutive_weather_failures} failures)")
            return False
    
    def should_fetch_data(self) -> bool:
        interval = self.config["refresh"]["data_interval_minutes"] * 60
        return time.time() - self.last_data_fetch >= interval
    
    def should_full_refresh(self) -> bool:
        interval = self.config["refresh"]["full_refresh_hours"] * 3600
        return time.time() - self.last_full_refresh >= interval
    
    def update_display(self, full_refresh: bool = False):
        """Render and update the display using current layout."""
        # Get layout from config
        layout = self.config["display"].get("layout", "detailed")
        print(f"Rendering layout: {layout}")

        # Check connectivity before rendering (for status display)
        self.check_connectivity()

        # Create display config
        display_config = DisplayConfig(
            layout=layout,
            temp_unit=self.config["display"]["temp_unit"],
            time_format=self.config["display"]["time_format"],
            show_date=self.config["display"]["show_date"],
            show_humidity=self.config["display"].get("show_humidity", True),
            show_wind=self.config["display"].get("show_wind", True),
            show_high_low=self.config["display"].get("show_high_low", True)
        )

        # Render the display image
        emails_changed = False
        events_changed = False
        if display_config.layout in ["detailed", "detailed_calendar"]:
            # Fetch emails for the email layout
            try:
                email_service = get_email_service()
                if email_service.is_authenticated():
                    emails = email_service.fetch_emails(6)
                    # Check if emails changed
                    current_email_ids = [e.subject + e.sender for e in emails]
                    if current_email_ids != self.last_email_ids:
                        emails_changed = True
                        self.last_email_ids = current_email_ids
                        print("Emails changed - will do full refresh")
                    self.status.gmail_ok = True
                else:
                    emails = []
            except Exception as e:
                print(f"Error fetching emails: {e}")
                self.status.gmail_ok = False
                emails = []

            # Fetch calendar events and check for changes
            try:
                from calendar_service import get_calendar_service
                cal_service = get_calendar_service()
                if cal_service.is_authenticated():
                    events = cal_service.fetch_todays_events()
                    # Check if events changed
                    current_event_ids = [e.title + e.start_time for e in events]
                    if current_event_ids != self.last_event_ids:
                        events_changed = True
                        self.last_event_ids = current_event_ids
                        print("Events changed - will do full refresh")
                    self.status.calendar_ok = True
            except Exception as e:
                print(f"Error fetching calendar: {e}")
                self.status.calendar_ok = False

            # Use render_display which routes correctly based on layout, pass status
            img = render_display(self.weather_data, display_config, self.status)
        else:
            img = render_display(self.weather_data, display_config, self.status)
        
        # Update e-paper
        self.display.frame_buf.paste(img)
        
        # Use full refresh if emails or events changed to avoid ghosting
        if full_refresh or emails_changed or events_changed:
            print("Full refresh...")
            self.display.draw_full(DisplayModes.GC16)
            self.last_full_refresh = time.time()
        else:
            self.display.draw_full(DisplayModes.DU)
    
    def shutdown(self, signum=None, frame=None):
        print("\nShutting down...")
        self.running = False
    
    def run(self):
        """Main display loop."""
        print("Starting Weather Display...")
        
        self.init_display()
        self.fetch_weather_data()
        self.update_display(full_refresh=True)
        
        # Track current minute to detect changes
        from datetime import datetime
        last_minute = datetime.now().minute
        
        while self.running:
            # Sleep until the next minute boundary (check every 1 second for faster response)
            now = datetime.now()
            
            # Check for forced refresh signal
            if self.force_refresh:
                print("Force refresh triggered")
                self.force_refresh = False
                self.config = self.load_config()  # Reload config
                self.last_data_fetch = 0  # Force weather refetch with new location
            elif now.minute == last_minute:
                # Still same minute, short sleep
                time.sleep(1)
                continue
            
            # Minute changed or force refresh - update display
            last_minute = now.minute
            
            if not self.running:
                break
            
            # Check if config changed (for layout updates)
            config_changed = self.check_config_changed()
            
            # Fetch new data if needed (weather, email, calendar)
            data_fetched = False
            if self.should_fetch_data():
                self.fetch_weather_data()
                data_fetched = True  # Force full refresh when data changes
            
            # Update display - full refresh on data fetch, config change, or hourly
            full_refresh = self.should_full_refresh() or config_changed or data_fetched
            self.update_display(full_refresh=full_refresh)
        
        print("Display stopped.")


def main():
    display = WeatherDisplay()
    display.run()


if __name__ == "__main__":
    main()
