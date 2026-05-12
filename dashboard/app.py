"""
QES Dashboard — FastAPI with WebSocket and feedback endpoint.
"""
import asyncio
import threading
from fastapi import FastAPI, WebSocket, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from loguru import logger
from configs.settings import settings
from dashboard.websocket_server import ws_server
from signals.operator_feedback import operator_feedback

app = FastAPI()
templates = Jinja2Templates(directory="/root/qeslab/dashboard/templates")

@app.on_event("startup")
async def startup_event():
    """Start WebSocket broadcast loop in background."""
    loop = asyncio.get_event_loop()
    loop.create_task(ws_server.run())
    logger.info("WebSocket server started on port 8001")

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_server.register(websocket)
    try:
        while True:
            await asyncio.sleep(1)
    except Exception as e:
        logger.error(f"WS error: {e}")
        await ws_server.unregister(websocket)

@app.post("/feedback")
async def feedback(request: dict):
    """Operator WIN/LOSS/BE/SKIP tap."""
    try:
        signal_id = request.get("signal_id")
        outcome = request.get("outcome")
        stream = request.get("stream")
        operator_feedback.feedback(signal_id, outcome, stream)
        return {"status": "ok"}
    except Exception as e:
        logger.error(f"Feedback error: {e}")
        return {"status": "error", "detail": str(e)}

@app.post("/stream/toggle")
async def toggle_stream(request: dict):
    """Toggle stream enabled state."""
    stream = request.get("stream")
    enabled = request.get("enabled")
    # TODO: update settings/stream controller DB
    logger.info(f"Stream toggle {stream} → {enabled}")
    return {"status": "ack"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.DASHBOARD_PORT)
