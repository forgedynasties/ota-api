import logging
from fastapi import APIRouter
from app.models import UpdateRequest, UpdateResponse, UpdateStatusReport
from app.config import get_update_config
from app.storage import update_device, find_group_for_device, record_update_offered, record_update_status

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/check-update", response_model=UpdateResponse)
def check_update(payload: UpdateRequest):
    logger.info(f"Update check: Serial={payload.serial_number}, Current Build={payload.build_id}")
    update_device(serial=payload.serial_number, build_id=payload.build_id)

    group = find_group_for_device(payload.serial_number)
    
    if not group:
        logger.warning(f"Device {payload.serial_number} is not in any group allowlist. No update available.")
        return UpdateResponse(update_available=False)

    config = group.get("config", {})
    
    # Verify config has required fields for OTA
    if not config or not all(key in config for key in ["latest_build_id", "update_url", "payload_size"]):
        logger.warning(f"Group '{group['name']}' does not have a valid OTA config. No update available.")
        return UpdateResponse(update_available=False)
    
    if not config.get("enabled", False):
        logger.info(f"Update group '{group['name']}' is currently disabled.")
        return UpdateResponse(update_available=False)

    latest_build = config.get("latest_build_id")
    if payload.build_id == latest_build:
        logger.info(f"Device {payload.serial_number} is already on latest build for group '{group['name']}'.")
        return UpdateResponse(update_available=False)

    logger.info(f"Update available for {payload.serial_number} in group '{group['name']}': {latest_build}")
    record_update_offered(serial=payload.serial_number, build_id=latest_build)
    return UpdateResponse(
        update_available=True,
        update_url=config.get("update_url"),
        payload_offset=config.get("payload_offset"),
        payload_size=config.get("payload_size"),
        payload_headers=config.get("payload_headers")
    )


@router.post("/update-status")
def report_update_status(payload: UpdateStatusReport):
    logger.info(f"Update status: Serial={payload.serial_number} phase={payload.phase} progress={payload.progress}")
    record_update_status(
        serial=payload.serial_number,
        phase=payload.phase,
        progress=payload.progress,
    )
    return {"status": "ok"}