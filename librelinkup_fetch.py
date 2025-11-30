#!/usr/bin/env python3
"""
LibreLinkUp Glucose Data Fetcher

Fetches glucose data from Abbott's LibreLinkUp cloud API.
Based on the GlucoseDirect iOS app implementation.

Usage:
    1. Copy .env.example to .env and fill in your credentials
    2. Run: python librelinkup_fetch.py

    Or pass credentials directly:
    python librelinkup_fetch.py --email YOUR_EMAIL --password YOUR_PASSWORD
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    import requests
except ImportError:
    print("Error: 'requests' library is required.")
    print("Install it with: pip install requests")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    # Load .env file from the same directory as the script
    env_path = Path(__file__).parent / ".env"
    load_dotenv(env_path)
except ImportError:
    # python-dotenv not installed, will rely on system env vars
    pass


# API Configuration
API_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Content-Type": "application/json",
    "product": "llu.ios",
    "version": "4.16.0",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Pragma": "no-cache",
    "Cache-Control": "no-cache",
}

# Regional API endpoints
REGIONS = ["ae", "ap", "au", "de", "eu", "eu2", "fr", "jp", "us"]

# ANSI Color codes
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"

# Big ASCII digit font (7 lines tall)
BIG_DIGITS = {
    '0': [
        " ███ ",
        "█   █",
        "█   █",
        "█   █",
        "█   █",
        "█   █",
        " ███ "
    ],
    '1': [
        "  █  ",
        " ██  ",
        "  █  ",
        "  █  ",
        "  █  ",
        "  █  ",
        " ███ "
    ],
    '2': [
        " ███ ",
        "█   █",
        "    █",
        "  ██ ",
        " █   ",
        "█    ",
        "█████"
    ],
    '3': [
        " ███ ",
        "█   █",
        "    █",
        "  ██ ",
        "    █",
        "█   █",
        " ███ "
    ],
    '4': [
        "█   █",
        "█   █",
        "█   █",
        "█████",
        "    █",
        "    █",
        "    █"
    ],
    '5': [
        "█████",
        "█    ",
        "████ ",
        "    █",
        "    █",
        "█   █",
        " ███ "
    ],
    '6': [
        " ███ ",
        "█    ",
        "█    ",
        "████ ",
        "█   █",
        "█   █",
        " ███ "
    ],
    '7': [
        "█████",
        "    █",
        "   █ ",
        "  █  ",
        "  █  ",
        "  █  ",
        "  █  "
    ],
    '8': [
        " ███ ",
        "█   █",
        "█   █",
        " ███ ",
        "█   █",
        "█   █",
        " ███ "
    ],
    '9': [
        " ███ ",
        "█   █",
        "█   █",
        " ████",
        "    █",
        "    █",
        " ███ "
    ],
    '.': [
        "     ",
        "     ",
        "     ",
        "     ",
        "     ",
        " ██  ",
        " ██  "
    ],
    ' ': [
        "     ",
        "     ",
        "     ",
        "     ",
        "     ",
        "     ",
        "     "
    ]
}


def sha256_hash(text: str) -> str:
    """Generate SHA256 hash of text."""
    return hashlib.sha256(text.encode()).hexdigest()


def get_api_region(country: str) -> str:
    """Map country code to API region."""
    country = country.lower()
    if country in REGIONS:
        return country
    if country == "gb":
        return "eu2"
    return "eu"


def get_base_url(region: Optional[str] = None) -> str:
    """Get the API base URL for a region."""
    if region:
        return f"https://api-{region}.libreview.io"
    return "https://api.libreview.io"


class LibreLinkUpClient:
    """Client for interacting with LibreLinkUp API."""

    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password
        self.session = requests.Session()
        self.session.headers.update(API_HEADERS)

        self.auth_token: Optional[str] = None
        self.user_id: Optional[str] = None
        self.patient_id: Optional[str] = None
        self.api_region: Optional[str] = None

    def login(self, region: Optional[str] = None) -> dict:
        """
        Login to LibreLinkUp API.

        Returns the login response data.
        Handles redirects to regional APIs automatically.
        """
        base_url = get_base_url(region)
        url = f"{base_url}/llu/auth/login"

        print(f"Logging in to {url}...")

        response = self.session.post(url, json={
            "email": self.email,
            "password": self.password
        })

        if response.status_code == 911:
            raise Exception("LibreLinkUp is under maintenance")
        if response.status_code == 401:
            raise Exception("Invalid credentials - check your email and password")
        if response.status_code != 200:
            raise Exception(f"Login failed with status {response.status_code}")

        data = response.json()

        # Check if Terms of Use acceptance is required (status 4)
        if data.get("status") == 4:
            print("Terms of Use acceptance required...")
            auth_token = data.get("data", {}).get("authTicket", {}).get("token")
            if auth_token:
                data = self._accept_tou(region, auth_token)

        # Check if redirect to different region is needed
        login_data = data.get("data", {})
        if login_data.get("redirect") and login_data.get("region"):
            new_region = login_data["region"]
            print(f"Redirecting to region: {new_region}")
            return self.login(region=new_region)

        # Extract authentication info
        user = login_data.get("user", {})
        auth_ticket = login_data.get("authTicket", {})

        self.user_id = user.get("id")
        self.auth_token = auth_ticket.get("token")
        self.api_region = region or get_api_region(user.get("country", "eu"))

        if not self.auth_token:
            raise Exception("No auth token received")

        print(f"Logged in successfully! Region: {self.api_region}")
        return data

    def _accept_tou(self, region: Optional[str], auth_token: str) -> dict:
        """Accept Terms of Use."""
        base_url = get_base_url(region)
        url = f"{base_url}/auth/continue/tou"

        headers = {"Authorization": f"Bearer {auth_token}"}
        response = self.session.post(url, headers=headers)

        if response.status_code != 200:
            raise Exception(f"Failed to accept ToU: {response.status_code}")

        return response.json()

    def get_connections(self) -> list:
        """
        Get list of patient connections.

        Returns list of connected patients.
        """
        if not self.auth_token:
            raise Exception("Not logged in")

        base_url = get_base_url(self.api_region)
        url = f"{base_url}/llu/connections"

        print(f"Fetching connections...")

        headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Account-Id": sha256_hash(self.user_id) if self.user_id else ""
        }

        response = self.session.get(url, headers=headers)

        if response.status_code == 911:
            raise Exception("LibreLinkUp is under maintenance")
        if response.status_code == 401:
            raise Exception("Authentication expired")
        if response.status_code != 200:
            raise Exception(f"Failed to get connections: {response.status_code}")

        data = response.json()
        connections = data.get("data", [])

        if connections:
            # Use first connection or match by user_id
            for conn in connections:
                if conn.get("patientId") == self.user_id:
                    self.patient_id = conn["patientId"]
                    break
            if not self.patient_id:
                self.patient_id = connections[0].get("patientId")

        print(f"Found {len(connections)} connection(s)")
        return connections

    def fetch_glucose_data(self) -> dict:
        """
        Fetch glucose data for the connected patient.

        Returns dict with current reading and graph data.
        """
        if not self.auth_token or not self.patient_id:
            raise Exception("Not logged in or no patient connection")

        base_url = get_base_url(self.api_region)
        url = f"{base_url}/llu/connections/{self.patient_id}/graph"

        print(f"Fetching glucose data...")

        headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Account-Id": sha256_hash(self.user_id) if self.user_id else ""
        }

        response = self.session.get(url, headers=headers)

        if response.status_code == 911:
            raise Exception("LibreLinkUp is under maintenance")
        if response.status_code == 401:
            raise Exception("Authentication expired")
        if response.status_code != 200:
            raise Exception(f"Failed to fetch data: {response.status_code}")

        return response.json()


def format_glucose(value: float, unit: str = "mg/dL") -> str:
    """Format glucose value with unit."""
    if unit == "mmol/L":
        return f"{value / 18.0:.1f} mmol/L"
    return f"{int(value)} mg/dL"


def get_glucose_color(value: float, use_color: bool = True) -> str:
    """Get the appropriate color for a glucose value."""
    if not use_color:
        return ""
    if value < 70:
        return Colors.BLUE + Colors.BOLD  # Low - blue
    elif value > 180:
        return Colors.RED + Colors.BOLD   # High - red
    elif value > 140:
        return Colors.YELLOW              # Elevated - yellow
    else:
        return Colors.GREEN               # In range - green


def play_alert_sound(value: float, silent: bool = False):
    """Play alert sound based on glucose level."""
    if silent:
        return

    try:
        import subprocess
        import platform

        if value < 70:
            # Low glucose - urgent beeps
            if platform.system() == "Darwin":  # macOS
                # Three quick beeps for low
                subprocess.run(["afplay", "/System/Library/Sounds/Sosumi.aiff"], capture_output=True)
            else:
                # Linux/other - use bell
                print("\a\a\a", end="", flush=True)
        elif value > 180:
            # High glucose - warning beep
            if platform.system() == "Darwin":
                subprocess.run(["afplay", "/System/Library/Sounds/Ping.aiff"], capture_output=True)
            else:
                print("\a", end="", flush=True)
        # No sound for in-range values
    except Exception:
        # If sound fails, just skip it
        pass


def display_big_number(value: float, unit: str = "mg/dL", trend: Optional[int] = None, use_color: bool = True):
    """Display glucose value as large ASCII art."""
    # Format the number
    if unit == "mmol/L":
        display_val = f"{value / 18.0:.1f}"
    else:
        display_val = str(int(value))

    # Get color based on glucose level
    color = get_glucose_color(value, use_color)
    reset = Colors.RESET if use_color else ""

    # Build each line of the big number
    lines = [""] * 7
    for char in display_val:
        if char in BIG_DIGITS:
            for i, line in enumerate(BIG_DIGITS[char]):
                lines[i] += line + " "

    # Get trend arrow
    trend_arrows = {
        1: "  ⬇⬇ FALLING FAST",
        2: "  ⬇ falling",
        3: "  ➡ stable",
        4: "  ⬆ rising",
        5: "  ⬆⬆ RISING FAST",
    }
    trend_str = trend_arrows.get(trend, "")

    # Determine status
    if value < 70:
        status = "🔵 LOW"
        status_color = Colors.BLUE + Colors.BOLD if use_color else ""
    elif value > 180:
        status = "🔴 HIGH"
        status_color = Colors.RED + Colors.BOLD if use_color else ""
    elif value > 140:
        status = "🟡 ELEVATED"
        status_color = Colors.YELLOW if use_color else ""
    else:
        status = "🟢 IN RANGE"
        status_color = Colors.GREEN if use_color else ""

    # Print the display
    print("\n" + "=" * 50)
    print(f"{status_color}{status}{reset}  {trend_str}")
    print("=" * 50)
    print()

    for line in lines:
        print(f"  {color}{line}{reset}")

    print()
    print(f"  {unit}")
    print("=" * 50)


def draw_color_graph(readings: list, unit: str = "mg/dL", width: int = 60, height: int = 15, use_color: bool = True):
    """
    Draw a colored ASCII graph of glucose readings.
    """
    if not readings:
        print("No data to graph")
        return

    # Extract values
    values = [r.get("ValueInMgPerDl", r.get("Value", 0)) for r in readings]

    if not values:
        print("No glucose values found")
        return

    # Define range thresholds
    LOW_THRESHOLD = 70
    HIGH_THRESHOLD = 180

    # Calculate bounds with some padding
    min_val = max(40, min(values) - 10)
    max_val = min(400, max(values) + 10)

    # Ensure we show the target range
    min_val = min(min_val, LOW_THRESHOLD - 10)
    max_val = max(max_val, HIGH_THRESHOLD + 10)

    value_range = max_val - min_val

    # Resample data to fit width
    if len(values) > width:
        step = len(values) / width
        sampled_values = [values[int(i * step)] for i in range(width)]
    else:
        sampled_values = values
        width = len(sampled_values)

    # Build the graph
    graph_lines = []

    # Create Y-axis labels
    y_labels = []
    for i in range(height):
        val = max_val - (i * value_range / (height - 1))
        if unit == "mmol/L":
            y_labels.append(f"{val/18.0:5.1f}")
        else:
            y_labels.append(f"{int(val):5d}")

    # Colors
    green = Colors.GREEN if use_color else ""
    red = Colors.RED if use_color else ""
    blue = Colors.BLUE if use_color else ""
    yellow = Colors.YELLOW if use_color else ""
    cyan = Colors.CYAN if use_color else ""
    reset = Colors.RESET if use_color else ""

    # Plot each row
    for row in range(height):
        row_val = max_val - (row * value_range / (height - 1))
        next_row_val = max_val - ((row + 1) * value_range / (height - 1)) if row < height - 1 else min_val

        line = f"{cyan}{y_labels[row]}{reset} │"

        for col, val in enumerate(sampled_values):
            # Check if this value falls in this row
            if val >= next_row_val and val <= row_val + (value_range / (height - 1) / 2):
                # Determine character and color based on glucose level
                if val < LOW_THRESHOLD:
                    char = f"{blue}▼{reset}"  # Low
                elif val > HIGH_THRESHOLD:
                    char = f"{red}▲{reset}"   # High
                elif val > 140:
                    char = f"{yellow}●{reset}"  # Elevated
                else:
                    char = f"{green}●{reset}"   # In range
            else:
                # Show target range bands
                if abs(row_val - LOW_THRESHOLD) < value_range / (height - 1):
                    char = f"{blue}─{reset}"
                elif abs(row_val - HIGH_THRESHOLD) < value_range / (height - 1):
                    char = f"{red}─{reset}"
                else:
                    char = " "
            line += char

        graph_lines.append(line)

    # Print header
    print("\n" + "=" * (width + 10))
    print(f"{Colors.BOLD if use_color else ''}GLUCOSE TREND GRAPH{reset}")
    if unit == "mmol/L":
        print("(mmol/L)")
    else:
        print("(mg/dL)")
    print("=" * (width + 10))

    # Print graph
    for line in graph_lines:
        print(line)

    # Print X-axis
    print(f"      └{'─' * width}")

    # Time labels
    if readings:
        first_time = readings[0].get("Timestamp", "")
        last_time = readings[-1].get("Timestamp", "")

        if first_time and last_time:
            try:
                first_short = first_time.split(" ")[1][:5] if " " in first_time else first_time[:5]
                last_short = last_time.split(" ")[1][:5] if " " in last_time else last_time[:5]

                padding = width - len(first_short) - len(last_short)
                print(f"       {first_short}" + " " * padding + f"{last_short}")
            except:
                pass

    # Legend with colors
    print()
    print(f"  Legend: {green}●{reset} In Range (70-140)  "
          f"{yellow}●{reset} Elevated (140-180)  "
          f"{red}▲{reset} High (>180)  "
          f"{blue}▼{reset} Low (<70)")

    # Stats
    avg_val = sum(values) / len(values)
    min_reading = min(values)
    max_reading = max(values)
    in_range = sum(1 for v in values if LOW_THRESHOLD <= v <= HIGH_THRESHOLD)
    in_range_pct = (in_range / len(values)) * 100

    # Color the stats based on values
    avg_color = get_glucose_color(avg_val, use_color)
    min_color = get_glucose_color(min_reading, use_color)
    max_color = get_glucose_color(max_reading, use_color)

    print()
    print(f"  Stats:  Avg: {avg_color}{format_glucose(avg_val, unit)}{reset}  "
          f"Min: {min_color}{format_glucose(min_reading, unit)}{reset}  "
          f"Max: {max_color}{format_glucose(max_reading, unit)}{reset}  "
          f"In Range: {green if in_range_pct >= 70 else yellow}{in_range_pct:.0f}%{reset}")
    print("=" * (width + 10))


def draw_ascii_graph(readings: list, unit: str = "mg/dL", width: int = 60, height: int = 15):
    """
    Draw an ASCII graph of glucose readings.

    Args:
        readings: List of dicts with 'ValueInMgPerDl' and 'Timestamp'
        unit: Display unit (mg/dL or mmol/L)
        width: Graph width in characters
        height: Graph height in lines
    """
    if not readings:
        print("No data to graph")
        return

    # Extract values
    values = [r.get("ValueInMgPerDl", r.get("Value", 0)) for r in readings]

    if not values:
        print("No glucose values found")
        return

    # Define range thresholds
    LOW_THRESHOLD = 70
    HIGH_THRESHOLD = 180

    # Calculate bounds with some padding
    min_val = max(40, min(values) - 10)
    max_val = min(400, max(values) + 10)

    # Ensure we show the target range
    min_val = min(min_val, LOW_THRESHOLD - 10)
    max_val = max(max_val, HIGH_THRESHOLD + 10)

    value_range = max_val - min_val

    # Resample data to fit width
    if len(values) > width:
        # Take evenly spaced samples
        step = len(values) / width
        sampled_values = [values[int(i * step)] for i in range(width)]
    else:
        sampled_values = values
        width = len(sampled_values)

    # Build the graph
    graph_lines = []

    # Create Y-axis labels
    y_labels = []
    for i in range(height):
        val = max_val - (i * value_range / (height - 1))
        if unit == "mmol/L":
            y_labels.append(f"{val/18.0:5.1f}")
        else:
            y_labels.append(f"{int(val):5d}")

    # Plot each row
    for row in range(height):
        row_val = max_val - (row * value_range / (height - 1))
        next_row_val = max_val - ((row + 1) * value_range / (height - 1)) if row < height - 1 else min_val

        line = y_labels[row] + " │"

        for col, val in enumerate(sampled_values):
            # Check if this value falls in this row
            if val >= next_row_val and val <= row_val + (value_range / (height - 1) / 2):
                # Determine character based on glucose level
                if val < LOW_THRESHOLD:
                    char = "▼"  # Low
                elif val > HIGH_THRESHOLD:
                    char = "▲"  # High
                else:
                    char = "●"  # In range
            else:
                # Show target range bands
                if abs(row_val - LOW_THRESHOLD) < value_range / (height - 1):
                    char = "─"
                elif abs(row_val - HIGH_THRESHOLD) < value_range / (height - 1):
                    char = "─"
                else:
                    char = " "
            line += char

        graph_lines.append(line)

    # Print header
    print("\n" + "=" * (width + 10))
    print("GLUCOSE TREND GRAPH")
    if unit == "mmol/L":
        print("(mmol/L)")
    else:
        print("(mg/dL)")
    print("=" * (width + 10))

    # Print graph
    for line in graph_lines:
        print(line)

    # Print X-axis
    print("      └" + "─" * width)

    # Time labels
    if readings:
        first_time = readings[0].get("Timestamp", "")
        last_time = readings[-1].get("Timestamp", "")

        # Extract just the time portion
        if first_time and last_time:
            try:
                first_short = first_time.split(" ")[1][:5] if " " in first_time else first_time[:5]
                last_short = last_time.split(" ")[1][:5] if " " in last_time else last_time[:5]

                padding = width - len(first_short) - len(last_short)
                print(f"       {first_short}" + " " * padding + f"{last_short}")
            except:
                pass

    # Legend
    print()
    print("  Legend: ● In Range (70-180)  ▲ High (>180)  ▼ Low (<70)")
    print("          ─ Target range boundaries")

    # Stats
    avg_val = sum(values) / len(values)
    min_reading = min(values)
    max_reading = max(values)
    in_range = sum(1 for v in values if LOW_THRESHOLD <= v <= HIGH_THRESHOLD)
    in_range_pct = (in_range / len(values)) * 100

    print()
    print(f"  Stats:  Avg: {format_glucose(avg_val, unit)}  "
          f"Min: {format_glucose(min_reading, unit)}  "
          f"Max: {format_glucose(max_reading, unit)}  "
          f"In Range: {in_range_pct:.0f}%")
    print("=" * (width + 10))


def get_trend_arrow(trend: Optional[int]) -> str:
    """Convert trend value to arrow symbol."""
    arrows = {
        1: "↓↓ (falling quickly)",
        2: "↓ (falling)",
        3: "→ (stable)",
        4: "↑ (rising)",
        5: "↑↑ (rising quickly)",
    }
    return arrows.get(trend, "?")


def display_results(data: dict, unit: str = "mg/dL"):
    """Display glucose data in a readable format."""
    print("\n" + "=" * 60)
    print("LIBRELINKUP GLUCOSE DATA")
    print("=" * 60)

    # Current reading
    connection = data.get("data", {}).get("connection", {})
    current = connection.get("glucoseMeasurement", {})

    if current:
        value = current.get("ValueInMgPerDl", current.get("Value", 0))
        timestamp = current.get("Timestamp", "Unknown")
        trend = current.get("TrendArrow")

        print(f"\n📊 CURRENT READING")
        print(f"   Value:     {format_glucose(value, unit)}")
        print(f"   Trend:     {get_trend_arrow(trend)}")
        print(f"   Time:      {timestamp}")

    # Sensor info
    sensor = connection.get("sensor", {})
    if not sensor:
        active_sensors = data.get("data", {}).get("activeSensors", [])
        if active_sensors:
            sensor = active_sensors[0].get("sensor", {})

    if sensor:
        serial = sensor.get("sn", "Unknown")
        activation = sensor.get("a")
        if activation:
            activation_date = datetime.fromtimestamp(activation)
            age_minutes = int((datetime.now() - activation_date).total_seconds() / 60)
            age_days = age_minutes // (60 * 24)
            age_hours = (age_minutes % (60 * 24)) // 60

            print(f"\n🔧 SENSOR INFO")
            print(f"   Serial:    {serial[:-1] if serial else 'Unknown'}")
            print(f"   Age:       {age_days}d {age_hours}h")
            print(f"   Activated: {activation_date.strftime('%Y-%m-%d %H:%M')}")

    # Graph data (history)
    graph_data = data.get("data", {}).get("graphData", [])

    if graph_data:
        print(f"\n📈 RECENT HISTORY ({len(graph_data)} readings)")
        print("-" * 50)

        # Show last 10 readings
        recent = graph_data[-10:] if len(graph_data) > 10 else graph_data
        for reading in reversed(recent):
            value = reading.get("ValueInMgPerDl", reading.get("Value", 0))
            timestamp = reading.get("Timestamp", "Unknown")
            print(f"   {timestamp:25} {format_glucose(value, unit):>12}")

        if len(graph_data) > 10:
            print(f"   ... and {len(graph_data) - 10} more readings")

    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch glucose data from LibreLinkUp",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Using .env file (recommended):
    cp .env.example .env
    # Edit .env with your credentials
    python librelinkup_fetch.py

    # Using command line:
    python librelinkup_fetch.py --email user@example.com --password secret

    # Show values in mmol/L:
    python librelinkup_fetch.py --unit mmol/L

    # Get raw JSON output:
    python librelinkup_fetch.py --raw
        """
    )

    parser.add_argument(
        "--email", "-e",
        default=os.environ.get("LIBRELINKUP_EMAIL"),
        help="LibreLinkUp email (or set in .env file)"
    )
    parser.add_argument(
        "--password", "-p",
        default=os.environ.get("LIBRELINKUP_PASSWORD"),
        help="LibreLinkUp password (or set in .env file)"
    )
    parser.add_argument(
        "--unit", "-u",
        choices=["mg/dL", "mmol/L"],
        default="mg/dL",
        help="Glucose unit (default: mg/dL)"
    )
    parser.add_argument(
        "--raw", "-r",
        action="store_true",
        help="Output raw JSON response"
    )
    parser.add_argument(
        "--graph", "-g",
        action="store_true",
        help="Show ASCII graph of glucose trend"
    )
    parser.add_argument(
        "--big", "-b",
        action="store_true",
        help="Show big ASCII art number display"
    )
    parser.add_argument(
        "--color", "-c",
        action="store_true",
        help="Enable colored output (graph and big number)"
    )
    parser.add_argument(
        "--sound", "-s",
        action="store_true",
        help="Play alert sounds for high/low glucose"
    )
    parser.add_argument(
        "--fun",
        action="store_true",
        help="Enable all fun features (big number + color graph + sound)"
    )

    args = parser.parse_args()

    # --fun enables all fun features
    if args.fun:
        args.big = True
        args.color = True
        args.sound = True

    if not args.email or not args.password:
        print("Error: Email and password are required")
        print()
        print("Option 1: Create a .env file")
        print("  cp .env.example .env")
        print("  # Then edit .env with your LibreLink credentials")
        print()
        print("Option 2: Pass as arguments")
        print("  python librelinkup_fetch.py --email YOUR_EMAIL --password YOUR_PASSWORD")
        print()
        print("Note: Install python-dotenv for .env support: pip install python-dotenv")
        sys.exit(1)

    try:
        # Create client and authenticate
        client = LibreLinkUpClient(args.email, args.password)
        client.login()

        # Get patient connections
        client.get_connections()

        if not client.patient_id:
            print("Error: No patient connection found")
            print("Make sure you have set up LibreLinkUp sharing in the LibreLink app")
            sys.exit(1)

        # Fetch glucose data
        data = client.fetch_glucose_data()

        # Extract current reading info
        connection = data.get("data", {}).get("connection", {})
        current = connection.get("glucoseMeasurement", {})
        value = current.get("ValueInMgPerDl", current.get("Value", 0)) if current else 0
        trend = current.get("TrendArrow") if current else None
        timestamp = current.get("Timestamp", "Unknown") if current else "Unknown"

        # Play sound alert if enabled
        if args.sound and value > 0:
            play_alert_sound(value)

        if args.raw:
            print(json.dumps(data, indent=2, default=str))
        elif args.big:
            # Big ASCII art number display
            display_big_number(value, args.unit, trend, use_color=args.color)

            # Also show color graph if --graph or --fun
            if args.graph or args.fun:
                graph_data = data.get("data", {}).get("graphData", [])
                draw_color_graph(graph_data, args.unit, use_color=args.color)
        elif args.graph:
            # Show current reading first
            if current:
                color = get_glucose_color(value, args.color)
                reset = Colors.RESET if args.color else ""
                print(f"\n📊 Current: {color}{format_glucose(value, args.unit)}{reset} {get_trend_arrow(trend)} @ {timestamp}")

            # Draw the graph (colored if --color flag)
            graph_data = data.get("data", {}).get("graphData", [])
            if args.color:
                draw_color_graph(graph_data, args.unit, use_color=True)
            else:
                draw_ascii_graph(graph_data, args.unit)
        else:
            display_results(data, args.unit)

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
