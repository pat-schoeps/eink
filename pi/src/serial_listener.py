#!/usr/bin/env python3
"""
Serial Listener for E-Reader Configuration
Listens on USB serial gadget for JSON commands from desktop app.
"""

import json
import subprocess
import sys
import time
import threading
from pathlib import Path

CONFIG_PATH = Path("/etc/ereader/config.json")
CONFIG_DIR = Path("/etc/ereader")

DEFAULT_CONFIG = {
    "location": {"latitude": 40.7128, "longitude": -74.0060, "city": "New York, NY"},
    "display": {"layout": "minimal", "temp_unit": "fahrenheit", "time_format": "12h", "show_date": True},
    "refresh": {"weather_interval_minutes": 15, "time_interval_seconds": 60},
    "hardware": {"vcom": -2.06}
}


class ConfigManager:
    def __init__(self):
        self.config = self.load()

    def load(self) -> dict:
        if CONFIG_PATH.exists():
            try:
                with open(CONFIG_PATH, 'r') as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except:
                pass
        return DEFAULT_CONFIG.copy()

    def save(self) -> bool:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_PATH, 'w') as f:
                json.dump(self.config, f, indent=2)
            return True
        except:
            return False

    def get(self, key=None):
        return self.config if key is None else self.config.get(key)

    def set(self, key, value):
        self.config[key] = value
        return self.save()


class WiFiManager:
    @staticmethod
    def get_status() -> dict:
        try:
            result = subprocess.run(['/sbin/iwgetid', '-r'], capture_output=True, text=True, timeout=5)
            ssid = result.stdout.strip()
            if ssid:
                ip_result = subprocess.run(['hostname', '-I'], capture_output=True, text=True, timeout=5)
                ip = ip_result.stdout.strip().split()[0] if ip_result.stdout else "Unknown"
                signal = WiFiManager._get_signal()
                return {"connected": True, "ssid": ssid, "ip": ip, "signal": signal}
            return {"connected": False}
        except Exception as e:
            return {"connected": False, "error": str(e)}

    @staticmethod
    def _get_signal() -> int:
        try:
            result = subprocess.run(['/sbin/iwconfig', 'wlan0'], capture_output=True, text=True, timeout=5)
            for line in result.stdout.split('\n'):
                if 'Signal level' in line:
                    parts = line.split('Signal level=')
                    if len(parts) > 1:
                        return int(parts[1].split()[0].replace('dBm', ''))
        except:
            pass
        return -100

    @staticmethod
    def _get_current_network_id():
        """Get the currently connected network ID."""
        try:
            result = subprocess.run(
                ['wpa_cli', '-i', 'wlan0', 'status'],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split('\n'):
                if line.startswith('id='):
                    return line.split('=')[1].strip()
        except:
            pass
        return None

    @staticmethod
    def _wait_for_connection(timeout_seconds: int = 15) -> bool:
        """Wait for WiFi connection to establish."""
        start = time.time()
        while time.time() - start < timeout_seconds:
            try:
                result = subprocess.run(
                    ['hostname', '-I'],
                    capture_output=True, text=True, timeout=5
                )
                ip = result.stdout.strip()
                if ip and not ip.startswith('169.254'):
                    ping = subprocess.run(
                        ['ping', '-c', '1', '-W', '2', '8.8.8.8'],
                        capture_output=True, timeout=5
                    )
                    if ping.returncode == 0:
                        return True
            except:
                pass
            time.sleep(1)
        return False

    @staticmethod
    def set_credentials(ssid: str, password: str) -> dict:
        """Set WiFi credentials with connection verification and rollback."""
        try:
            # Step 1: Get current network info for rollback
            current_network_id = WiFiManager._get_current_network_id()

            # Step 2: Add new network
            result = subprocess.run(
                ['wpa_cli', '-i', 'wlan0', 'add_network'],
                capture_output=True, text=True, timeout=10
            )
            new_network_id = result.stdout.strip()

            # Step 3: Configure the new network
            subprocess.run(
                ['wpa_cli', '-i', 'wlan0', 'set_network', new_network_id, 'ssid', f'"{ssid}"'],
                timeout=10
            )
            if password:
                subprocess.run(
                    ['wpa_cli', '-i', 'wlan0', 'set_network', new_network_id, 'psk', f'"{password}"'],
                    timeout=10
                )
            else:
                subprocess.run(
                    ['wpa_cli', '-i', 'wlan0', 'set_network', new_network_id, 'key_mgmt', 'NONE'],
                    timeout=10
                )

            # Step 4: Enable and try to connect to new network
            subprocess.run(
                ['wpa_cli', '-i', 'wlan0', 'enable_network', new_network_id],
                timeout=10
            )
            subprocess.run(
                ['wpa_cli', '-i', 'wlan0', 'select_network', new_network_id],
                timeout=10
            )

            # Step 5: Wait for connection to establish
            if WiFiManager._wait_for_connection(timeout_seconds=20):
                # Success! Save the config
                subprocess.run(['wpa_cli', '-i', 'wlan0', 'save_config'], timeout=10)
                return {"status": "ok", "message": f"Connected to {ssid}"}
            else:
                # Step 6: Connection failed - rollback
                subprocess.run(
                    ['wpa_cli', '-i', 'wlan0', 'remove_network', new_network_id],
                    timeout=10
                )

                if current_network_id:
                    subprocess.run(
                        ['wpa_cli', '-i', 'wlan0', 'select_network', current_network_id],
                        timeout=10
                    )
                    WiFiManager._wait_for_connection(timeout_seconds=15)

                return {
                    "status": "error",
                    "message": f"Failed to connect to {ssid}. Check password and try again. Previous network restored."
                }

        except Exception as e:
            return {"status": "error", "message": str(e)}


class CommandHandler:
    def __init__(self, config_manager: ConfigManager):
        self.config = config_manager

    def handle(self, cmd_data: dict) -> dict:
        cmd = cmd_data.get('cmd')
        handlers = {
            'ping': self._ping,
            'config_get': self._config_get,
            'config_get_full': self._config_get_full,
            'config_set': self._config_set,
            'wifi_status': self._wifi_status,
            'wifi_set': self._wifi_set,
            'location_set': self._location_set,
            'layout_set': self._layout_set,
            'refresh': self._refresh,
            'reboot': self._reboot,
            'display_status': self._display_status,
            'start_display': self._start_display,
        }
        handler = handlers.get(cmd)
        if handler:
            try:
                return handler(cmd_data)
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": f"Unknown command: {cmd}"}

    def _ping(self, _) -> dict:
        return {"status": "ok", "data": {"message": "pong", "version": "1.0.0"}}

    def _config_get(self, _) -> dict:
        config = self.config.get()
        return {"status": "ok", "data": {
            "layout": config.get("display", {}).get("layout", "minimal"),
            "location": config.get("location", {}),
            "options": {
                "temp_unit": config.get("display", {}).get("temp_unit", "fahrenheit"),
                "time_format": config.get("display", {}).get("time_format", "12h"),
                "show_date": config.get("display", {}).get("show_date", True),
            }
        }}

    def _config_get_full(self, _) -> dict:
        """Return the full config file for display in webapp sidebar."""
        return {"status": "ok", "data": self.config.get()}

    def _config_set(self, cmd_data: dict) -> dict:
        options = cmd_data.get('options', {})
        display_config = self.config.get('display') or {}
        display_config.update(options)
        if self.config.set('display', display_config):
            return {"status": "ok", "message": "Settings saved"}
        return {"status": "error", "message": "Failed to save"}

    def _wifi_status(self, _) -> dict:
        return {"status": "ok", "data": WiFiManager.get_status()}

    def _wifi_set(self, cmd_data: dict) -> dict:
        ssid = cmd_data.get('ssid')
        password = cmd_data.get('password', '')
        if not ssid:
            return {"status": "error", "message": "SSID required"}
        return WiFiManager.set_credentials(ssid, password)

    def _location_set(self, cmd_data: dict) -> dict:
        location = {"city": cmd_data.get('city', 'Unknown'), "latitude": cmd_data.get('latitude'), "longitude": cmd_data.get('longitude')}
        if location['latitude'] is None or location['longitude'] is None:
            return {"status": "error", "message": "Coordinates required"}
        if self.config.set('location', location):
            return {"status": "ok", "message": "Location saved"}
        return {"status": "error", "message": "Failed to save"}

    def _layout_set(self, cmd_data: dict) -> dict:
        layout = cmd_data.get('layout')
        valid = ['minimal', 'detailed', 'clock_only', 'week_forecast', 'detailed_email', 'detailed_calendar']
        if layout not in valid:
            return {"status": "error", "message": f"Invalid layout"}
        display_config = self.config.get('display') or {}
        display_config['layout'] = layout
        if self.config.set('display', display_config):
            return {"status": "ok", "message": f"Layout set to {layout}"}
        return {"status": "error", "message": "Failed to save"}

    def _refresh(self, _) -> dict:
        try:
            subprocess.run(['pkill', '-USR1', '-f', 'main.py'], timeout=5)
        except:
            pass
        return {"status": "ok", "message": "Refresh triggered"}

    def _reboot(self, _) -> dict:
        threading.Timer(1.0, lambda: subprocess.run(['sudo', 'reboot'])).start()
        return {"status": "ok", "message": "Rebooting..."}

    def _display_status(self, _) -> dict:
        try:
            result = subprocess.run(["pgrep", "-f", "main.py"], capture_output=True, text=True, timeout=5)
            running = result.returncode == 0
            return {"status": "ok", "data": {"running": running, "pid": result.stdout.strip() if running else None}}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def _start_display(self, _) -> dict:
        try:
            check = subprocess.run(["pgrep", "-f", "main.py"], capture_output=True)
            if check.returncode == 0:
                return {"status": "ok", "message": "Display already running"}
            subprocess.Popen(["python3", "/home/pi/ereader/src/main.py"], cwd="/home/pi/ereader/src",
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return {"status": "ok", "message": "Display started"}
        except Exception as e:
            return {"status": "error", "message": str(e)}


class NetworkListener:
    def __init__(self, handler: CommandHandler, port: int = 9876):
        self.handler = handler
        self.port = port
        self.running = False

    def start(self):
        import socket
        self.running = True
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('0.0.0.0', self.port))
        server.listen(5)
        server.settimeout(1)
        print(f"Network listener on port {self.port}")

        while self.running:
            try:
                conn, addr = server.accept()
                print(f"Connection from {addr}")
                threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()
            except socket.timeout:
                continue
            except Exception as e:
                print(f"Server error: {e}")
        server.close()

    def _handle_client(self, conn):
        try:
            conn.settimeout(30)
            buffer = ""
            while True:
                data = conn.recv(4096).decode('utf-8', errors='ignore')
                if not data:
                    break
                buffer += data
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    if line.strip():
                        try:
                            cmd_data = json.loads(line)
                            response = self.handler.handle(cmd_data)
                            conn.send((json.dumps(response) + '\n').encode('utf-8'))
                        except json.JSONDecodeError:
                            conn.send(b'{"status":"error","message":"Invalid JSON"}\n')
        except Exception as e:
            print(f"Client error: {e}")
        finally:
            conn.close()

    def stop(self):
        self.running = False


def main():
    config = ConfigManager()
    handler = CommandHandler(config)
    network = NetworkListener(handler, 9876)
    try:
        network.start()
    except KeyboardInterrupt:
        print("\nShutting down...")


if __name__ == '__main__':
    main()
