import json
import os

CONFIG_FILE = os.path.join("data", "update_config.json")

def get_update_config() -> dict | None:
    if not os.path.exists(CONFIG_FILE):
        return None

    with open(CONFIG_FILE, "r") as f:
        return json.load(f)