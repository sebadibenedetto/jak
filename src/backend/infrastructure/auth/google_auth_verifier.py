"""Adaptadores de autenticación.

GoogleAuthVerifier valida el `id_token` (JWT firmado por Google) que el
frontend obtiene con "Continuar con Google":
  * firma (claves públicas de Google), expiración y emisor,
  * audiencia == nuestro GOOGLE_CLIENT_ID (el token fue emitido PARA esta app),
  * email verificado y presente en ALLOWED_EMAILS (lista blanca del hogar).
"""
from __future__ import annotations

import logging

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from domain.exceptions import AccessDeniedError
from domain.ports import IAuthVerifier, UserIdentity

logger = logging.getLogger(__name__)

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleAuthVerifier(IAuthVerifier):
    def __init__(self, client_id: str, allowed_emails: frozenset[str]) -> None:
        if not client_id:
            logger.warning("GOOGLE_CLIENT_ID vacío: el login con Google no funcionará")
        self._client_id = client_id
        self._allowed_emails = allowed_emails
        self._request = google_requests.Request()  # cachea las claves públicas de Google

    def verify(self, credential: str) -> UserIdentity:
        try:
            claims = id_token.verify_oauth2_token(
                credential, self._request, self._client_id, clock_skew_in_seconds=10
            )
        except ValueError as exc:
            raise AccessDeniedError(f"Token de Google inválido: {exc}") from exc

        if claims.get("iss") not in GOOGLE_ISSUERS:
            raise AccessDeniedError("Emisor del token desconocido")
        email = str(claims.get("email", "")).lower()
        if not email or not claims.get("email_verified", False):
            raise AccessDeniedError("La cuenta de Google no tiene un email verificado")
        if email not in self._allowed_emails:
            logger.warning("Intento de acceso de un email no autorizado: %s", email)
            raise AccessDeniedError(f"{email} no está en la lista de cuentas autorizadas")
        return UserIdentity(email=email, name=str(claims.get("name", email)), picture=claims.get("picture"))


class DevAuthVerifier(IAuthVerifier):
    """Solo para desarrollo local (DEV_LOGIN_ENABLED=true): acepta cualquier email de la lista blanca."""

    def __init__(self, allowed_emails: frozenset[str]) -> None:
        self._allowed_emails = allowed_emails

    def verify(self, credential: str) -> UserIdentity:
        email = credential.strip().lower()
        if email not in self._allowed_emails:
            raise AccessDeniedError(f"{email} no está en la lista de cuentas autorizadas")
        return UserIdentity(email=email, name=email.split("@")[0].title())
