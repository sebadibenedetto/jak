"""Sesiones propias: JWT HS256 firmado con SESSION_SECRET, guardado en cookie HttpOnly.

¿Por qué no reutilizar el id_token de Google como sesión? Dura solo 1 hora y
pertenece a Google. Tras validarlo UNA vez, emitimos nuestra propia sesión
(30 días por defecto) que el navegador envía sola y JavaScript no puede leer.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import jwt

from domain.exceptions import AccessDeniedError
from domain.ports import IClock, UserIdentity

SESSION_COOKIE = "cc_session"
ALGORITHM = "HS256"
ISSUER = "central-confort"


class SessionManager:
    def __init__(self, secret: str, lifetime: timedelta, allowed_emails: frozenset[str], clock: IClock) -> None:
        if len(secret) < 32:
            raise ValueError("SESSION_SECRET debe tener al menos 32 caracteres (ver Fase 6)")
        self._secret = secret
        self._lifetime = lifetime
        self._allowed_emails = allowed_emails
        self._clock = clock

    @property
    def max_age_seconds(self) -> int:
        return int(self._lifetime.total_seconds())

    def issue(self, user: UserIdentity) -> str:
        now: datetime = self._clock.now()
        payload = {
            "iss": ISSUER,
            "sub": user.email,
            "name": user.name,
            "picture": user.picture,
            "iat": int(now.timestamp()),
            "exp": int((now + self._lifetime).timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm=ALGORITHM)

    def read(self, token: str | None) -> UserIdentity:
        if not token:
            raise AccessDeniedError("Sesión ausente")
        try:
            payload = jwt.decode(token, self._secret, algorithms=[ALGORITHM], issuer=ISSUER)
        except jwt.PyJWTError as exc:
            raise AccessDeniedError("Sesión inválida o vencida") from exc
        email = str(payload.get("sub", "")).lower()
        # Si sacás a alguien de ALLOWED_EMAILS, pierde acceso aunque tenga una sesión vigente.
        if email not in self._allowed_emails:
            raise AccessDeniedError("La cuenta ya no está autorizada")
        return UserIdentity(email=email, name=str(payload.get("name", email)), picture=payload.get("picture"))
