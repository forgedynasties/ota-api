import json
import os

CONFIG_FILE = os.path.join("data", "update_config.json")

def get_update_url(device_build_id: str) -> str | None:
    if not os.path.exists(CONFIG_FILE):
        return None

    with open(CONFIG_FILE, "r") as f:
        data = json.load(f)

    latest_build_id = data.get("latest_build_id")
    if latest_build_id and device_build_id != latest_build_id:
        return data.get("update_url")
    return None
