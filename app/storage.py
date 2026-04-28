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
        with open(GROUPS_FILE, "w") as f: json.dump([], f)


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
    existing = devices.get(serial, {})

    record = {
        "build_id": build_id,
        "last_seen": datetime.utcnow().isoformat(),
        "update_offered_build": existing.get("update_offered_build"),
        "update_offered_at": existing.get("update_offered_at"),
        "update_adopted_at": existing.get("update_adopted_at"),
        "update_phase": existing.get("update_phase"),
        "update_progress": existing.get("update_progress"),
        "update_status_at": existing.get("update_status_at"),
    }

    # Detect adoption: device came back on the build we offered it
    if (existing.get("build_id") != build_id
            and existing.get("update_offered_build") == build_id
            and not existing.get("update_adopted_at")):
        record["update_adopted_at"] = datetime.utcnow().isoformat()

    devices[serial] = record
    save_devices(devices)


def record_update_offered(serial: str, build_id: str):
    """Mark that a device was served an update URL for build_id."""
    devices = load_devices()
    if serial not in devices:
        return
    dev = devices[serial]
    # Reset adoption state when a new update build is being offered
    if dev.get("update_offered_build") != build_id:
        dev["update_adopted_at"] = None
    dev["update_offered_build"] = build_id
    dev["update_offered_at"] = datetime.utcnow().isoformat()
    save_devices(devices)


def record_update_status(serial: str, phase: str, progress: int = None):
    devices = load_devices()
    if serial not in devices:
        return
    dev = devices[serial]
    dev["update_phase"] = phase
    dev["update_progress"] = progress
    dev["update_status_at"] = datetime.utcnow().isoformat()
    save_devices(devices)


def get_all_devices() -> dict:
    devices = load_devices()
    return dict(sorted(devices.items()))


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
    """Returns the highest-priority group the serial belongs to, or an all_devices group as fallback."""
    groups = sorted(load_groups(), key=lambda g: g.get("priority", 0), reverse=True)
    all_devices_fallback = None
    for group in groups:
        if serial in group.get("allowlist", []):
            return group
        if group.get("all_devices", False) and all_devices_fallback is None:
            all_devices_fallback = group
    return all_devices_fallback


def find_group_for_device_from_groups(serial: str, groups: list):
    """Same as find_group_for_device but uses a pre-loaded groups list (avoids repeated disk reads)."""
    sorted_groups = sorted(groups, key=lambda g: g.get("priority", 0), reverse=True)
    all_devices_fallback = None
    for group in sorted_groups:
        if serial in group.get("allowlist", []):
            return group
        if group.get("all_devices", False) and all_devices_fallback is None:
            all_devices_fallback = group
    return all_devices_fallback


def get_group_adoption_stats(group: dict, all_devices: dict) -> dict:
    """Returns adoption counts for a group against the current latest_build_id."""
    latest_build = group.get("config", {}).get("latest_build_id")
    allowlist = group.get("allowlist", [])

    if group.get("all_devices", False):
        scope = list(all_devices.keys())
    else:
        scope = [s for s in allowlist if s in all_devices]

    total = len(scope)
    adopted = sum(1 for s in scope if all_devices.get(s, {}).get("build_id") == latest_build)
    offered = sum(
        1 for s in scope
        if all_devices.get(s, {}).get("update_offered_build") == latest_build
        and all_devices.get(s, {}).get("build_id") != latest_build
    )

    return {
        "total": total,
        "adopted": adopted,
        "offered": offered,
        "pending": total - adopted - offered,
    }
