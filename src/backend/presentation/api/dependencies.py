"""Dependencias de FastAPI: acceso al contenedor y "middleware" de autenticación."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, WebSocket, status

from domain.exceptions import AccessDeniedError
from domain.ports import UserIdentity
from infrastructure.auth.session_manager import SESSION_COOKIE
from presentation.container import Container


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def require_user(request: Request, container: ContainerDep) -> UserIdentity:
    """Protege un router entero: sin cookie de sesión válida → 401."""
    try:
        return container.sessions.read(request.cookies.get(SESSION_COOKIE))
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


CurrentUser = Annotated[UserIdentity, Depends(require_user)]


def websocket_user(websocket: WebSocket) -> UserIdentity | None:
    container: Container = websocket.app.state.container
    try:
        return container.sessions.read(websocket.cookies.get(SESSION_COOKIE))
    except AccessDeniedError:
        return None
