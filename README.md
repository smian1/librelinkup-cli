# LibreLinkUp CLI

A Python command-line tool to fetch and display glucose data from Abbott's LibreLinkUp cloud service.

![Demo](https://img.shields.io/badge/Libre%203-Supported-green) ![Python](https://img.shields.io/badge/Python-3.7+-blue)

## Features

- Fetch real-time glucose readings from LibreLinkUp
- Display current glucose with trend arrow
- ASCII graph visualization of glucose history
- **Big number display** - Giant ASCII art glucose reading
- **Color-coded output** - Green (in range), Yellow (elevated), Red (high), Blue (low)
- **Sound alerts** - Audio notifications for high/low glucose (macOS)
- Support for mg/dL and mmol/L units
- Raw JSON output for scripting/automation

## Screenshots

```
==================================================
🟢 IN RANGE    ➡ stable
==================================================

  █   ███  █████
 ██  █   █ █
  █      █ ████
  █    ██      █
  █      █     █
  █  █   █ █   █
 ███  ███   ███

  mg/dL
==================================================
```

## Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/librelinkup-cli.git
   cd librelinkup-cli
   ```

2. Install dependencies:
   ```bash
   pip install requests python-dotenv
   ```

3. Set up your credentials:
   ```bash
   cp .env.example .env
   # Edit .env with your LibreLink account credentials
   ```

## Usage

### Basic usage (shows current reading + history)
```bash
python librelinkup_fetch.py
```

### Show ASCII graph
```bash
python librelinkup_fetch.py --graph
```

### All fun features (big number + color graph + sound alerts)
```bash
python librelinkup_fetch.py --fun
```

### Available options

| Option | Short | Description |
|--------|-------|-------------|
| `--graph` | `-g` | Show ASCII graph of glucose trend |
| `--big` | `-b` | Show big ASCII art number display |
| `--color` | `-c` | Enable colored output |
| `--sound` | `-s` | Play alert sounds for high/low glucose |
| `--fun` | | Enable all fun features (big + color + sound) |
| `--unit` | `-u` | Set unit: `mg/dL` (default) or `mmol/L` |
| `--raw` | `-r` | Output raw JSON response |

### Examples

```bash
# Color graph
python librelinkup_fetch.py --graph --color

# Big display with colors
python librelinkup_fetch.py --big --color

# mmol/L units
python librelinkup_fetch.py --unit mmol/L --fun

# Raw JSON for scripting
python librelinkup_fetch.py --raw | jq '.data.connection.glucoseMeasurement'
```

## How It Works

This tool connects to Abbott's LibreLinkUp cloud API - the same service used by the LibreLink mobile app to share glucose data. It:

1. Authenticates with your LibreLink credentials
2. Fetches your current glucose reading and historical data
3. Displays the data in various formats

### API Endpoints Used

- `POST /llu/auth/login` - Authentication
- `GET /llu/connections` - Get patient connections
- `GET /llu/connections/{patientId}/graph` - Fetch glucose data

## Requirements

- Python 3.7+
- `requests` library
- `python-dotenv` library (optional, for .env file support)
- A Libre 3 sensor with LibreLinkUp enabled in the LibreLink app
- LibreLink account credentials

## Glucose Ranges

| Range | mg/dL | mmol/L | Color |
|-------|-------|--------|-------|
| Low | < 70 | < 3.9 | 🔵 Blue |
| In Range | 70-140 | 3.9-7.8 | 🟢 Green |
| Elevated | 140-180 | 7.8-10.0 | 🟡 Yellow |
| High | > 180 | > 10.0 | 🔴 Red |

## Disclaimer

This tool is for informational purposes only. Do not make medical decisions based solely on this data. Always consult with your healthcare provider and use your official glucose monitoring device for medical decisions.

This project is not affiliated with, endorsed by, or connected to Abbott Laboratories.

## License

MIT License - See LICENSE file for details.

## Acknowledgments

Inspired by the [GlucoseDirect](https://github.com/creepymonster/GlucoseDirect) iOS app.
