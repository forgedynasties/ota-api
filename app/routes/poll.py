import logging
from fastapi import APIRouter
from app.models import DevicePoll
from app.storage import update_device

# Create a logger specific to this file
logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/poll")
def poll_device(payload: DevicePoll):
    logger.info(f"Poll received from Serial: {payload.serial_number} (Build: {payload.build_id})")
    update_device(
        serial=payload.serial_number,
        build_id=payload.build_id
    )
    return {"status": "ok"}