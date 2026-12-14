"""Endpoint WebSocket /ws: stream en vivo de telemetría, alertas, aprendizaje IR y estado."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from presentation.api.dependencies import websocket_user
from presentation.container import Container

router = APIRouter()


@router.websocket("/ws")
async def live_stream(websocket: WebSocket) -> None:
    if websocket_user(websocket) is None:
        # La cookie HttpOnly viaja sola en el handshake (mismo origen): sin sesión, afuera.
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    container: Container = websocket.app.state.container
    await container.hub.connect(websocket)
    try:
        await websocket.send_json({"type": "device_status", **container.gateway.device_info})
        while True:
            # El cliente solo manda "ping" para mantener viva la conexión a través de proxies.
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        await container.hub.disconnect(websocket)
