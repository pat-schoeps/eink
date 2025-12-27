#!/usr/bin/env python3
"""
E-Reader Configuration CLI
Command-line tool for configuring the e-reader device.
"""

import serial
import serial.tools.list_ports
import json
import sys
import time


class SerialConnection:
    """Handles serial communication with the Pi."""

    def __init__(self):
        self.port = None
        self.serial = None

    def find_device(self):
        """Find the Pi's serial port."""
        ports = serial.tools.list_ports.comports()
        for port in ports:
            print(f"  Found: {port.device} - {port.description}")
            # Look for USB serial gadget
            if "usbmodem" in port.device.lower() or "usb" in port.description.lower():
                return port.device
            # Also check for serial
            if "serial" in port.description.lower():
                return port.device
        return None

    def connect(self, port=None):
        """Connect to the device."""
        if port is None:
            port = self.find_device()

        if port is None:
            return False, "No device found"

        try:
            self.serial = serial.Serial(port, 115200, timeout=2)
            self.port = port
            time.sleep(0.5)
            return True, f"Connected to {port}"
        except serial.SerialException as e:
            return False, f"Could not connect: {e}"

    def disconnect(self):
        """Disconnect from the device."""
        if self.serial:
            self.serial.close()
            self.serial = None
            self.port = None

    def send_command(self, cmd_data):
        """Send a command and get response."""
        if not self.serial:
            return {"status": "error", "message": "Not connected"}

        try:
            cmd_str = json.dumps(cmd_data) + "\n"
            self.serial.write(cmd_str.encode("utf-8"))
            self.serial.flush()

            response_line = self.serial.readline().decode("utf-8", errors="ignore").strip()

            if response_line:
                return json.loads(response_line)
            else:
                return {"status": "error", "message": "No response from device"}

        except (serial.SerialException, json.JSONDecodeError) as e:
            return {"status": "error", "message": str(e)}

    @property
    def is_connected(self):
        return self.serial is not None and self.serial.is_open


def print_menu():
    print("\n=== E-Reader Configuration ===")
    print("1. Check connection (ping)")
    print("2. Get WiFi status")
    print("3. Set WiFi credentials")
    print("4. Get current config")
    print("5. Set layout")
    print("6. Set location")
    print("7. Refresh display")
    print("8. Reboot device")
    print("0. Exit")
    print()


def main():
    conn = SerialConnection()

    print("E-Reader Configuration Tool")
    print("=" * 40)
    print("\nSearching for device...")

    success, message = conn.connect()
    if success:
        print(f"✓ {message}")
    else:
        print(f"✗ {message}")
        print("\nMake sure the Pi is:")
        print("  - Connected via USB")
        print("  - Finished booting (wait ~2 min on first boot)")
        print("  - Using the 'USB' port, not 'PWR IN'")

        # List all ports for debugging
        print("\nAvailable serial ports:")
        ports = serial.tools.list_ports.comports()
        if not ports:
            print("  (none found)")
        for port in ports:
            print(f"  {port.device}: {port.description}")

        retry = input("\nRetry connection? (y/n): ")
        if retry.lower() == 'y':
            success, message = conn.connect()
            if not success:
                print(f"Still cannot connect: {message}")
                return
            print(f"✓ {message}")
        else:
            return

    # Test with ping
    print("\nTesting connection...")
    response = conn.send_command({"cmd": "ping"})
    if response.get("status") == "ok":
        print(f"✓ Device responded: {response.get('data', {}).get('message')}")
    else:
        print(f"✗ Device not responding: {response.get('message')}")
        return

    while True:
        print_menu()
        choice = input("Select option: ").strip()

        if choice == "0":
            print("Goodbye!")
            break

        elif choice == "1":
            response = conn.send_command({"cmd": "ping"})
            print(f"Response: {json.dumps(response, indent=2)}")

        elif choice == "2":
            response = conn.send_command({"cmd": "wifi_status"})
            if response.get("status") == "ok":
                data = response.get("data", {})
                if data.get("connected"):
                    print(f"✓ Connected to: {data.get('ssid')}")
                    print(f"  IP: {data.get('ip')}")
                    print(f"  Signal: {data.get('signal')} dBm")
                else:
                    print("✗ Not connected to WiFi")
            else:
                print(f"Error: {response.get('message')}")

        elif choice == "3":
            ssid = input("Network name (SSID): ").strip()
            password = input("Password: ").strip()
            if ssid:
                response = conn.send_command({
                    "cmd": "wifi_set",
                    "ssid": ssid,
                    "password": password
                })
                if response.get("status") == "ok":
                    print("✓ WiFi configured! Connecting...")
                    time.sleep(5)
                    # Check status
                    status = conn.send_command({"cmd": "wifi_status"})
                    if status.get("data", {}).get("connected"):
                        print(f"✓ Connected to {ssid}")
                    else:
                        print("Still connecting... check again in a few seconds")
                else:
                    print(f"Error: {response.get('message')}")

        elif choice == "4":
            response = conn.send_command({"cmd": "config_get"})
            print(f"Current config:\n{json.dumps(response.get('data', {}), indent=2)}")

        elif choice == "5":
            print("Available layouts:")
            print("  1. minimal - Large temp and time")
            print("  2. detailed - Full weather info")
            print("  3. clock_only - Just time and date")
            print("  4. week_forecast - 5-day forecast")
            layout_choice = input("Select layout (1-4): ").strip()
            layouts = {"1": "minimal", "2": "detailed", "3": "clock_only", "4": "week_forecast"}
            if layout_choice in layouts:
                response = conn.send_command({
                    "cmd": "layout_set",
                    "layout": layouts[layout_choice]
                })
                if response.get("status") == "ok":
                    print(f"✓ Layout set to: {layouts[layout_choice]}")
                else:
                    print(f"Error: {response.get('message')}")

        elif choice == "6":
            city = input("City name: ").strip()
            lat = input("Latitude (e.g., 40.7128): ").strip()
            lon = input("Longitude (e.g., -74.0060): ").strip()
            try:
                response = conn.send_command({
                    "cmd": "location_set",
                    "city": city,
                    "latitude": float(lat),
                    "longitude": float(lon)
                })
                if response.get("status") == "ok":
                    print(f"✓ Location set to: {city}")
                else:
                    print(f"Error: {response.get('message')}")
            except ValueError:
                print("Invalid latitude/longitude")

        elif choice == "7":
            response = conn.send_command({"cmd": "refresh"})
            if response.get("status") == "ok":
                print("✓ Display refresh triggered")
            else:
                print(f"Error: {response.get('message')}")

        elif choice == "8":
            confirm = input("Reboot device? (y/n): ").strip()
            if confirm.lower() == "y":
                conn.send_command({"cmd": "reboot"})
                print("Device rebooting... please wait 30 seconds and reconnect")
                break

    conn.disconnect()


if __name__ == "__main__":
    main()
