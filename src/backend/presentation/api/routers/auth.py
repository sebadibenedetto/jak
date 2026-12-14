"""Router de autenticación: Google → validación → allowlist → cookie de sesión."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from application.dto.api_models import AuthConfigDTO, GoogleLoginIn, UserDTO
from domain.exceptions import AccessDeniedError
from domain.ports import UserIdentity
from infrastructure.auth.session_manager import SESSION_COOKIE
from presentation.api.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_session_cookie(response: Response, container: ContainerDep, user: UserIdentity) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        container.sessions.issue(user),
        max_age=container.sessions.max_age_seconds,
        httponly=True,            # JavaScript no puede leerla (mitiga XSS)
        secure=container.settings.cookie_secure,  # solo por HTTPS
        samesite="strict",        # no viaja en pedidos de otros sitios (mitiga CSRF)
        path="/",
    )


@router.get("/config", response_model=AuthConfigDTO)
def auth_config(container: ContainerDep) -> AuthConfigDTO:
    """Público: el frontend necesita el client_id para dibujar el botón de Google."""
    return AuthConfigDTO(
        google_client_id=container.settings.google_client_id,
        dev_login_enabled=container.dev_verifier is not None,
    )


@router.post("/google", response_model=UserDTO)
def login_with_google(body: GoogleLoginIn, response: Response, container: ContainerDep) -> UserDTO:
    try:
        user = container.google_verifier.verify(body.credential)
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    _set_session_cookie(response, container, user)
    return UserDTO(email=user.email, name=user.name, picture=user.picture)


@router.post("/dev", response_model=UserDTO)
def login_dev(body: GoogleLoginIn, response: Response, container: ContainerDep) -> UserDTO:
    """Atajo de desarrollo: 'credential' es directamente el email. Deshabilitado por defecto."""
    if container.dev_verifier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    try:
        user = container.dev_verifier.verify(body.credential)
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    _set_session_cookie(response, container, user)
    return UserDTO(email=user.email, name=user.name, picture=user.picture)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=UserDTO)
def me(user: CurrentUser) -> UserDTO:
    return UserDTO(email=user.email, name=user.name, picture=user.picture)
