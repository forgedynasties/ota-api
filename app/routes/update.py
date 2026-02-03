import logging
from fastapi import APIRouter
from app.models import UpdateRequest, UpdateResponse
from app.storage import update_device
from app.config import get_update_config

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/check-update", response_model=UpdateResponse)
def check_update(payload: UpdateRequest):
    # 1. Log the check-in and update local storage
    logger.info(f"Update check: Serial={payload.serial_number}, Current Build={payload.build_id}")
    update_device(serial=payload.serial_number, build_id=payload.build_id)

    # 2. Get the hardcoded config
    config = get_update_config()
    if not config:
        logger.warning("No update_config.json found!")
        return UpdateResponse(update_available=False)

    # 3. THIS IS THE BUILD ID CHECK
    latest_build = config.get("latest_build_id")
    
    if payload.build_id == latest_build:
        logger.info(f"Device {payload.serial_number} is already up to date.")
        return UpdateResponse(update_available=False)

    # 4. If they don't match, return the update details
    logger.info(f"Update available for {payload.serial_number}: {latest_build}")
    return UpdateResponse(
        update_available=True,
        update_url=config.get("update_url"),
        payload_offset=config.get("payload_offset"),
        payload_size=config.get("payload_size"),
        payload_headers=config.get("payload_headers")
    )