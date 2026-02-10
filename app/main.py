import logging
from fastapi import FastAPI
from app.routes import poll, update, admin

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(), # Logs to console
        logging.FileHandler("server.log") # Logs to a file
    ]
)

logger = logging.getLogger(__name__)

app = FastAPI(title="OTA Update Server")

@app.on_event("startup")
async def startup_event():
    logger.info("OTA Server starting up...")

app.include_router(poll.router, prefix="/device")
app.include_router(update.router, prefix="/device")
app.include_router(poll.router, prefix="/device")
app.include_router(update.router, prefix="/device")
app.include_router(admin.router, prefix="/admin")