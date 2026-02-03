import logging
from fastapi import APIRouter
from app.models import UpdateRequest, UpdateResponse
from app.storage import update_device
from app.config import get_update_url

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/check-update", response_model=UpdateResponse)
def check_update(payload: UpdateRequest):
    logger.info(f"Update check: Serial {payload.serial_number} is on Build {payload.build_id}")
    
    update_device(
        serial=payload.serial_number,
        build_id=payload.build_id
    )

    update_url = get_update_url(payload.build_id)

    if not update_url:
        logger.info(f"Device {payload.serial_number} is already up to date.")
        return UpdateResponse(update_available=False)

    logger.info(f"Update AVAILABLE for {payload.serial_number} -> {update_url}")
    return UpdateResponse(
        update_available=True,
        update_url=update_url
    )