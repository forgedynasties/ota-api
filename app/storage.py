import json
import os
import threading
from datetime import datetime

DATA_DIR = "data"
DEVICES_FILE = os.path.join(DATA_DIR, "devices.json")
CONFIG_FILE = os.path.join(DATA_DIR, "update_config.json")
GROUPS_FILE = os.path.join(DATA_DIR, "groups.json")

_lock = threading.Lock()


def _ensure_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DEVICES_FILE):
        with open(DEVICES_FILE, "w") as f: json.dump({}, f)
    if not os.path.exists(GROUPS_FILE):
        with open(GROUPS_FILE, "w") as f: json.dump([], f) # Starts as an empty list


def load_devices() -> dict:
    _ensure_files()
    with _lock:
        with open(DEVICES_FILE, "r") as f:
            return json.load(f)


def save_devices(devices: dict):
    with _lock:
        with open(DEVICES_FILE, "w") as f:
            json.dump(devices, f, indent=2)


def update_device(serial: str, build_id: str):
    devices = load_devices()

    devices[serial] = {
        "build_id": build_id,
        "last_seen": datetime.utcnow().isoformat()
    }

    save_devices(devices)

def get_all_devices() -> dict:
    devices = load_devices()
    # Sort by key (serial number) and reconstruct the dict
    sorted_devices = dict(sorted(devices.items()))
    return sorted_devices

def save_update_config(config_data: dict):
    _ensure_files()
    with _lock:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config_data, f, indent=2)

def load_groups() -> list:
    _ensure_files()
    with _lock:
        with open(GROUPS_FILE, "r") as f:
            return json.load(f)

def save_groups(groups: list):
    with _lock:
        with open(GROUPS_FILE, "w") as f:
            json.dump(groups, f, indent=2)

def find_group_for_device(serial: str):
    """Returns the group object if the serial is in its allowlist, or an all_devices group as fallback"""
    groups = load_groups()
    all_devices_fallback = None
    for group in groups:
        if serial in group.get("allowlist", []):
            return group
        if group.get("all_devices", False) and all_devices_fallback is None:
            all_devices_fallback = group
    return all_devices_fallback
