from pydantic import BaseModel
from typing import Optional, List


class DevicePoll(BaseModel):
    serial_number: str
    build_id: str


class UpdateRequest(DevicePoll):
    pass


class UpdateResponse(BaseModel):
    update_available: bool
    update_url: Optional[str] = None
    payload_offset: Optional[int] = None
    payload_size: Optional[int] = None
    payload_headers: Optional[List[str]] = None