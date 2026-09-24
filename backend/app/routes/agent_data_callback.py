# /routes/agent_data_callback.py

import logging

from fastapi import APIRouter, Body, Depends, HTTPException, WebSocket

from app.utils.callback_auth import require_callback_token
from app.utils.websocket_manager import WebSocketManager

logger = logging.getLogger(__name__)
router = APIRouter()

# Track active WebSocket connections by job_number (optional; mostly for debug)
active_connections: dict[str, WebSocket] = {}

# Initialize WebSocketManager
ws_manager = WebSocketManager()


# WebSocket endpoint for clients (third-party apps) to connect and receive data
@router.websocket("/ws/{job_number}")
async def websocket_endpoint(websocket: WebSocket, job_number: str):
    """
    WebSocket endpoint for third-party apps to connect.
    Each connection is identified by a unique job_number.
    """
    await websocket.accept()
    await ws_manager.connect(job_number, websocket)
    active_connections[job_number] = websocket

    try:
        # Keep the connection alive; we don't require incoming frames
        while True:
            await websocket.receive_text()
    except Exception as e:
        logger.info("WebSocket closed for job_number %s: %s", job_number, e)
    finally:
        active_connections.pop(job_number, None)
        await ws_manager.disconnect(job_number)


# HTTP callback endpoint to receive agent data from the subscriber
@router.post(
    "",
    dependencies=[Depends(require_callback_token)],
    openapi_extra={"security": [{"CallbackToken": []}]},
)
async def agent_data_callback(
    job_number: str,
    data: list = Body(...),
):
    """
    Callback endpoint to receive agent data from the subscriber.
    The data will be sent to the WebSocket client identified by the job_number.
    """
    # Ensure there's an active WS for this job_number
    if not ws_manager.is_connected(job_number):
        raise HTTPException(
            status_code=404,
            detail="WebSocket connection not found for this job_number",
        )

    try:
        await ws_manager.send_message(job_number, data)
        return {
            "status": "success",
            "job_number": job_number,
            "data_length": len(data),
        }
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="The result could not be delivered to the waiting client",
        )
