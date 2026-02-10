from fastapi import APIRouter, HTTPException
from app.models import UpdateConfigModel
from app.storage import get_all_devices, save_update_config
from app.config import get_update_config

router = APIRouter()

# 1. Get the current update config
@router.get("/config")
def read_config():
    config = get_update_config()
    if not config:
        raise HTTPException(status_code=404, detail="Config not found")
    return config

# 2. Update the update config
@router.post("/config")
def update_config(payload: UpdateConfigModel):
    save_update_config(payload.dict())
    return {"status": "success", "updated_config": payload}

# 3. Get all devices json
@router.get("/devices")
def read_devices():
    return get_all_devices()