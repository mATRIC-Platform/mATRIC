# /routes/agent_details_callback.py

from __future__ import annotations

import logging

import asyncio
from typing import Dict, List

from fastapi import APIRouter, WebSocket, HTTPException, Body, Depends
from starlette.websockets import WebSocketDisconnect

from app.utils.websocket_manager import WebSocketManager
from app.utils.callback_auth import require_callback_token

logger = logging.getLogger(__name__)

router = APIRouter()

# Track active WebSocket connections by job_number (mostly for debug/inspection)
active_connections: Dict[str, WebSocket] = {}

# Store messages that arrived *before* the WebSocket was connected.
# Key: job_number, Value: list of agent detail dicts
pending_messages: Dict[str, List[Dict]] = {}

# Shared WebSocket manager
ws_manager = WebSocketManager()


@router.websocket("/ws/{job_number}")
async def websocket_endpoint(websocket: WebSocket, job_number: str):
    """
    WebSocket endpoint for third-party apps to connect.
    Each connection is identified by a unique job_number.
    """
    # Accept the connection
    await websocket.accept()

    # Register with the WebSocketManager
    await ws_manager.connect(job_number, websocket)
    active_connections[job_number] = websocket

    # If a callback arrived *before* this WS was connected, send queued data now
    if job_number in pending_messages:
        data = pending_messages.pop(job_number)
        await ws_manager.send_message(job_number, data)

    try:
        # Keep the connection alive; we don't really care about incoming frames
        while True:
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        # Normal close by client
        pass
    except Exception as e:
        # Optional: log e
        logger.info("WebSocket closed for job_number %s: %s", job_number, e)
    finally:
        # Clean up
        active_connections.pop(job_number, None)
        await ws_manager.disconnect(job_number)


@router.post("", dependencies=[Depends(require_callback_token)], openapi_extra={"security": [{"CallbackToken": []}]})
async def agent_details_callback(
    job_number: str,
    agent_details: List[Dict] = Body(...),
):
    """
    HTTP callback endpoint to receive agent details from the subscriber.

    If a WebSocket is already connected for this job_number, the data is sent
    immediately.

    If NOT, we queue the data in pending_messages so it can be sent as soon
    as the WebSocket connects (avoids race conditions).
    """
    if not isinstance(agent_details, list):
        raise HTTPException(
            status_code=400,
            detail="Agent details must be a list of dictionaries",
        )

    # If there's an active WS, deliver immediately
    if ws_manager.is_connected(job_number):
        await ws_manager.send_message(job_number, agent_details)
        return {
            "status": "delivered",
            "job_number": job_number,
            "data_length": len(agent_details),
        }

    # Otherwise, queue the data until the client connects its WebSocket
    pending_messages[job_number] = agent_details
    return {
        "status": "queued",
        "job_number": job_number,
        "data_length": len(agent_details),
    }
