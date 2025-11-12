# Kasa Control Panel

A minimal Tkinter GUI for Linux Mint/Cinnamon that discovers every TP-Link Kasa plug on your LAN and lets you turn individual devices on, off, or toggle them from one window.

## Features
- UDP discovery lists every reachable Kasa plug with alias, model, IP, and power state.
- Select any device and click **Turn On**, **Turn Off**, or **Toggle**.
- Status bar reflects discovery progress and recent actions; dialog boxes surface errors.

## Requirements
- Python 3.10+ with Tkinter available (comes with Mint).
- [`python-kasa`](https://github.com/python-kasa/python-kasa) library (see below).
- Root privileges or `CAP_NET_RAW` on the Python binary so discovery can send raw UDP packets (same requirement as the `kasa` CLI).

## Setup
```bash
cd /media/holaymolay/Files/Code/kasa-control-panel
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

If you would rather reuse the system Python instead of a virtual environment, install the dependency globally:
```bash
pip3 install --user python-kasa
```

## Granting Discovery Permissions
Discovery (and first-time control) uses raw UDP sockets, so either run the GUI with `sudo`:
```bash
sudo venv/bin/python kasa_control_gui.py
```

or grant the capability once to the interpreter:
```bash
sudo setcap 'cap_net_raw,cap_net_admin+ep' /full/path/to/venv/bin/python
```
Replace the interpreter path with whichever Python you plan to use. After granting the capability you can run the GUI as a regular user:
```bash
venv/bin/python kasa_control_gui.py
```

## Running the GUI
```bash
source .venv/bin/activate
python kasa_control_gui.py
```
- Click **Refresh** to discover devices (takes ~5–10 seconds).
- Select a device row to enable the control buttons.
- Use **Toggle** for quick on/off or **Turn On/Turn Off** for explicit control.

All device updates reuse discovery so the list stays in sync.
