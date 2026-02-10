import json
import os
import threading
from datetime import datetime

DATA_DIR = "data"
DEVICES_FILE = os.path.join(DATA_DIR, "devices.json")
CONFIG_FILE = os.path.join(DATA_DIR, "update_config.json")

_lock = threading.Lock()


def _ensure_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DEVICES_FILE):
        with open(DEVICES_FILE, "w") as f:
            json.dump({}, f)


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
    return load_devices()

def save_update_config(config_data: dict):
    _ensure_files()
    with _lock:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config_data, f, indent=2)
