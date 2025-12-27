#!/usr/bin/env python3
"""
E-Reader Configuration App
Cross-platform desktop app for configuring the e-reader device.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import threading
import time
import socket

try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False


class NetworkConnection:
    """Handles network communication with the Pi (for development)."""

    def __init__(self):
        self.host = None
        self.port = 9876
        self.sock = None
        self.lock = threading.Lock()

    def find_device(self):
        """Find the Pi via mDNS or known hostname."""
        hosts_to_try = ['raspberrypi.local', '192.168.1.219']
        for host in hosts_to_try:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                sock.connect((host, self.port))
                sock.close()
                return host
            except (socket.error, socket.timeout):
                continue
        return None

    def connect(self, host=None):
        """Connect to the device over network."""
        if host is None:
            host = self.find_device()

        if host is None:
            return False, "No device found on network. Is the Pi connected and listener running?"

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5)
            self.sock.connect((host, self.port))
            self.host = host
            return True, f"Connected to {host}:{self.port}"
        except socket.error as e:
            return False, f"Could not connect: {e}"

    def disconnect(self):
        """Disconnect from the device."""
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
            self.host = None

    def send_command(self, cmd_data):
        """Send a command and get response."""
        if not self.sock:
            return {"status": "error", "message": "Not connected"}

        with self.lock:
            try:
                cmd_str = json.dumps(cmd_data) + "\n"
                self.sock.sendall(cmd_str.encode("utf-8"))

                # Read response
                response = b""
                while True:
                    chunk = self.sock.recv(4096)
                    if not chunk:
                        break
                    response += chunk
                    if b"\n" in response:
                        break

                response_line = response.decode("utf-8", errors="ignore").strip()
                if response_line:
                    return json.loads(response_line)
                else:
                    return {"status": "error", "message": "No response from device"}

            except (socket.error, json.JSONDecodeError) as e:
                return {"status": "error", "message": str(e)}

    @property
    def is_connected(self):
        return self.sock is not None


class SerialConnection:
    """Handles serial communication with the Pi."""

    def __init__(self):
        self.port = None
        self.serial = None
        self.lock = threading.Lock()

    def find_device(self):
        """Find the Pi's serial port."""
        if not HAS_SERIAL:
            return None
        ports = serial.tools.list_ports.comports()
        for port in ports:
            # Look for USB serial gadget
            if "usbmodem" in port.device.lower() or "usb" in port.description.lower():
                return port.device
            # Windows: look for COM ports with USB Serial
            if "serial" in port.description.lower():
                return port.device
        return None

    def connect(self, port=None):
        """Connect to the device."""
        if not HAS_SERIAL:
            return False, "pyserial not installed"
        if port is None:
            port = self.find_device()

        if port is None:
            return False, "No device found. Is the Pi connected via USB?"

        try:
            self.serial = serial.Serial(port, 115200, timeout=2)
            self.port = port
            time.sleep(0.5)  # Wait for connection to stabilize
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

        with self.lock:
            try:
                # Send command
                cmd_str = json.dumps(cmd_data) + "\n"
                self.serial.write(cmd_str.encode("utf-8"))
                self.serial.flush()

                # Read response
                response_line = self.serial.readline().decode("utf-8", errors="ignore").strip()

                if response_line:
                    return json.loads(response_line)
                else:
                    return {"status": "error", "message": "No response from device"}

            except (serial.SerialException, json.JSONDecodeError) as e:
                return {"status": "error", "message": str(e)}

    @property
    def is_connected(self):
        if not HAS_SERIAL:
            return False
        return self.serial is not None and self.serial.is_open


class EReaderConfigApp:
    """Main application window."""

    def __init__(self, root):
        self.root = root
        self.root.title("E-Reader Configuration")
        self.root.geometry("550x650")
        self.root.resizable(True, True)

        # Start with network connection (for development), fall back to serial
        self.conn = NetworkConnection()
        self.serial_conn = SerialConnection()
        self.connection_mode = "network"  # or "serial"

        self.setup_ui()
        self.check_connection()

    def setup_ui(self):
        """Build the UI."""
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Connection status
        self.setup_connection_frame(main_frame)

        # Notebook for tabs
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        # WiFi tab
        wifi_frame = ttk.Frame(notebook, padding="10")
        notebook.add(wifi_frame, text="WiFi Setup")
        self.setup_wifi_tab(wifi_frame)

        # Layout tab
        layout_frame = ttk.Frame(notebook, padding="10")
        notebook.add(layout_frame, text="Display Layout")
        self.setup_layout_tab(layout_frame)

        # Location tab
        location_frame = ttk.Frame(notebook, padding="10")
        notebook.add(location_frame, text="Location")
        self.setup_location_tab(location_frame)

        # Settings tab
        settings_frame = ttk.Frame(notebook, padding="10")
        notebook.add(settings_frame, text="Settings")
        self.setup_settings_tab(settings_frame)

    def setup_connection_frame(self, parent):
        """Connection status and controls."""
        frame = ttk.LabelFrame(parent, text="Device Connection", padding="5")
        frame.pack(fill=tk.X)

        # Connection mode selector
        mode_frame = ttk.Frame(frame)
        mode_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(mode_frame, text="Mode:").pack(side=tk.LEFT)
        self.mode_var = tk.StringVar(value="network")
        ttk.Radiobutton(mode_frame, text="Network (Dev)", variable=self.mode_var,
                       value="network", command=self.switch_mode).pack(side=tk.LEFT, padx=(5, 10))
        ttk.Radiobutton(mode_frame, text="USB Serial", variable=self.mode_var,
                       value="serial", command=self.switch_mode).pack(side=tk.LEFT)

        # Status and buttons
        status_frame = ttk.Frame(frame)
        status_frame.pack(fill=tk.X)

        self.status_label = ttk.Label(status_frame, text="Disconnected", foreground="red")
        self.status_label.pack(side=tk.LEFT)

        self.connect_btn = ttk.Button(status_frame, text="Connect", command=self.toggle_connection)
        self.connect_btn.pack(side=tk.RIGHT)

        self.refresh_btn = ttk.Button(status_frame, text="Refresh", command=self.check_connection)
        self.refresh_btn.pack(side=tk.RIGHT, padx=(0, 5))

    def switch_mode(self):
        """Switch between network and serial connection modes."""
        # Disconnect current connection
        self.conn.disconnect()

        mode = self.mode_var.get()
        if mode == "network":
            self.conn = NetworkConnection()
            self.connection_mode = "network"
        else:
            self.conn = self.serial_conn
            self.connection_mode = "serial"

        self.status_label.config(text="Disconnected", foreground="red")
        self.connect_btn.config(text="Connect")
        self.check_connection()

    def setup_wifi_tab(self, parent):
        """WiFi configuration tab."""
        # Current status
        status_frame = ttk.LabelFrame(parent, text="Current Status", padding="5")
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.wifi_status_label = ttk.Label(status_frame, text="Unknown")
        self.wifi_status_label.pack(anchor=tk.W)

        ttk.Button(status_frame, text="Check Status", command=self.check_wifi_status).pack(anchor=tk.W, pady=(5, 0))

        # WiFi credentials
        creds_frame = ttk.LabelFrame(parent, text="Configure WiFi", padding="5")
        creds_frame.pack(fill=tk.X)

        ttk.Label(creds_frame, text="Network Name (SSID):").pack(anchor=tk.W)
        self.ssid_entry = ttk.Entry(creds_frame, width=40)
        self.ssid_entry.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(creds_frame, text="Password:").pack(anchor=tk.W)
        self.password_entry = ttk.Entry(creds_frame, width=40, show="*")
        self.password_entry.pack(fill=tk.X, pady=(0, 10))

        self.show_password_var = tk.BooleanVar()
        ttk.Checkbutton(creds_frame, text="Show password", variable=self.show_password_var,
                        command=self.toggle_password_visibility).pack(anchor=tk.W)

        ttk.Button(creds_frame, text="Connect to WiFi", command=self.set_wifi).pack(pady=(10, 0))

    def setup_layout_tab(self, parent):
        """Display layout selection tab."""
        ttk.Label(parent, text="Select Display Layout:").pack(anchor=tk.W)

        self.layout_var = tk.StringVar(value="minimal")

        layouts = [
            ("Minimal", "minimal", "Large temperature and time, clean look"),
            ("Detailed", "detailed", "Full weather info with date and conditions"),
            ("Clock Only", "clock_only", "Just time and date, no weather"),
            ("Week Forecast", "week_forecast", "5-day forecast overview")
        ]

        for name, value, description in layouts:
            frame = ttk.Frame(parent)
            frame.pack(fill=tk.X, pady=5)

            ttk.Radiobutton(frame, text=name, variable=self.layout_var, value=value).pack(side=tk.LEFT)
            ttk.Label(frame, text=f"- {description}", foreground="gray").pack(side=tk.LEFT, padx=(10, 0))

        ttk.Button(parent, text="Apply Layout", command=self.set_layout).pack(pady=(20, 0))

    def setup_location_tab(self, parent):
        """Location configuration tab."""
        ttk.Label(parent, text="Set your location for weather data:").pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(parent, text="City Name:").pack(anchor=tk.W)
        self.city_entry = ttk.Entry(parent, width=40)
        self.city_entry.insert(0, "New York")
        self.city_entry.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(parent, text="Latitude:").pack(anchor=tk.W)
        self.lat_entry = ttk.Entry(parent, width=20)
        self.lat_entry.insert(0, "40.7128")
        self.lat_entry.pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(parent, text="Longitude:").pack(anchor=tk.W)
        self.lon_entry = ttk.Entry(parent, width=20)
        self.lon_entry.insert(0, "-74.0060")
        self.lon_entry.pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(parent, text="(Tip: Search 'latitude longitude [city]' online)", foreground="gray").pack(anchor=tk.W)

        ttk.Button(parent, text="Save Location", command=self.set_location).pack(pady=(20, 0))

    def setup_settings_tab(self, parent):
        """General settings tab."""
        # Temperature unit
        ttk.Label(parent, text="Temperature Unit:").pack(anchor=tk.W)
        self.temp_unit_var = tk.StringVar(value="fahrenheit")
        temp_frame = ttk.Frame(parent)
        temp_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Radiobutton(temp_frame, text="Fahrenheit", variable=self.temp_unit_var, value="fahrenheit").pack(side=tk.LEFT)
        ttk.Radiobutton(temp_frame, text="Celsius", variable=self.temp_unit_var, value="celsius").pack(side=tk.LEFT, padx=(20, 0))

        # Time format
        ttk.Label(parent, text="Time Format:").pack(anchor=tk.W)
        self.time_format_var = tk.StringVar(value="12h")
        time_frame = ttk.Frame(parent)
        time_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Radiobutton(time_frame, text="12 Hour", variable=self.time_format_var, value="12h").pack(side=tk.LEFT)
        ttk.Radiobutton(time_frame, text="24 Hour", variable=self.time_format_var, value="24h").pack(side=tk.LEFT, padx=(20, 0))

        # Show date
        self.show_date_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(parent, text="Show date on display", variable=self.show_date_var).pack(anchor=tk.W, pady=(10, 0))

        ttk.Button(parent, text="Save Settings", command=self.save_settings).pack(pady=(20, 0))

        # Separator
        ttk.Separator(parent, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=20)

        # Actions
        ttk.Button(parent, text="Refresh Display Now", command=self.refresh_display).pack()
        ttk.Button(parent, text="Reboot Device", command=self.reboot_device).pack(pady=(10, 0))

    def check_connection(self):
        """Check if device is connected."""
        port = self.conn.find_device()
        if port:
            self.status_label.config(text=f"Found device at {port}", foreground="orange")
            if not self.conn.is_connected:
                self.toggle_connection()
        else:
            self.status_label.config(text="No device found", foreground="red")
            self.connect_btn.config(text="Connect")

    def toggle_connection(self):
        """Connect or disconnect from device."""
        if self.conn.is_connected:
            self.conn.disconnect()
            self.status_label.config(text="Disconnected", foreground="red")
            self.connect_btn.config(text="Connect")
        else:
            success, message = self.conn.connect()
            if success:
                # Test connection with ping
                response = self.conn.send_command({"cmd": "ping"})
                if response.get("status") == "ok":
                    self.status_label.config(text=f"Connected - {message}", foreground="green")
                    self.connect_btn.config(text="Disconnect")
                    self.load_current_config()
                else:
                    self.status_label.config(text="Connected but device not responding", foreground="orange")
            else:
                messagebox.showerror("Connection Error", message)

    def load_current_config(self):
        """Load current configuration from device."""
        response = self.conn.send_command({"cmd": "config_get"})
        if response.get("status") == "ok":
            data = response.get("data", {})

            # Update layout
            self.layout_var.set(data.get("layout", "minimal"))

            # Update location
            location = data.get("location", {})
            self.city_entry.delete(0, tk.END)
            self.city_entry.insert(0, location.get("city", ""))
            self.lat_entry.delete(0, tk.END)
            self.lat_entry.insert(0, str(location.get("latitude", "")))
            self.lon_entry.delete(0, tk.END)
            self.lon_entry.insert(0, str(location.get("longitude", "")))

            # Update options
            options = data.get("options", {})
            self.temp_unit_var.set(options.get("temp_unit", "fahrenheit"))
            self.time_format_var.set(options.get("time_format", "12h"))
            self.show_date_var.set(options.get("show_date", True))

    def check_wifi_status(self):
        """Check WiFi status on device."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        response = self.conn.send_command({"cmd": "wifi_status"})
        if response.get("status") == "ok":
            data = response.get("data", {})
            if data.get("connected"):
                status = f"Connected to: {data.get('ssid')}\nIP: {data.get('ip')}\nSignal: {data.get('signal')} dBm"
            else:
                status = "Not connected to WiFi"
            self.wifi_status_label.config(text=status)
        else:
            self.wifi_status_label.config(text=f"Error: {response.get('message')}")

    def toggle_password_visibility(self):
        """Toggle password visibility."""
        if self.show_password_var.get():
            self.password_entry.config(show="")
        else:
            self.password_entry.config(show="*")

    def set_wifi(self):
        """Set WiFi credentials on device."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        ssid = self.ssid_entry.get().strip()
        password = self.password_entry.get()

        if not ssid:
            messagebox.showwarning("Missing Info", "Please enter the network name.")
            return

        response = self.conn.send_command({
            "cmd": "wifi_set",
            "ssid": ssid,
            "password": password
        })

        if response.get("status") == "ok":
            messagebox.showinfo("Success", "WiFi configured! The device will connect shortly.")
            self.root.after(3000, self.check_wifi_status)
        else:
            messagebox.showerror("Error", response.get("message", "Unknown error"))

    def set_layout(self):
        """Set display layout."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        response = self.conn.send_command({
            "cmd": "layout_set",
            "layout": self.layout_var.get()
        })

        if response.get("status") == "ok":
            messagebox.showinfo("Success", "Layout updated!")
        else:
            messagebox.showerror("Error", response.get("message", "Unknown error"))

    def set_location(self):
        """Set weather location."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        try:
            lat = float(self.lat_entry.get())
            lon = float(self.lon_entry.get())
        except ValueError:
            messagebox.showwarning("Invalid Input", "Latitude and longitude must be numbers.")
            return

        response = self.conn.send_command({
            "cmd": "location_set",
            "city": self.city_entry.get().strip(),
            "latitude": lat,
            "longitude": lon
        })

        if response.get("status") == "ok":
            messagebox.showinfo("Success", "Location updated!")
        else:
            messagebox.showerror("Error", response.get("message", "Unknown error"))

    def save_settings(self):
        """Save general settings."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        response = self.conn.send_command({
            "cmd": "config_set",
            "options": {
                "temp_unit": self.temp_unit_var.get(),
                "time_format": self.time_format_var.get(),
                "show_date": self.show_date_var.get()
            }
        })

        if response.get("status") == "ok":
            messagebox.showinfo("Success", "Settings saved!")
        else:
            messagebox.showerror("Error", response.get("message", "Unknown error"))

    def refresh_display(self):
        """Force display refresh."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        response = self.conn.send_command({"cmd": "refresh"})
        if response.get("status") == "ok":
            messagebox.showinfo("Success", "Display refresh triggered!")
        else:
            messagebox.showerror("Error", response.get("message", "Unknown error"))

    def reboot_device(self):
        """Reboot the Pi."""
        if not self.conn.is_connected:
            messagebox.showwarning("Not Connected", "Please connect to the device first.")
            return

        if messagebox.askyesno("Confirm Reboot", "Are you sure you want to reboot the device?"):
            self.conn.send_command({"cmd": "reboot"})
            self.conn.disconnect()
            self.status_label.config(text="Device rebooting...", foreground="orange")
            messagebox.showinfo("Rebooting", "Device is rebooting. Please wait about 30 seconds and reconnect.")


def main():
    root = tk.Tk()
    app = EReaderConfigApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
