"""Puertos de servicios externos: notificaciones, autenticación, reloj y eventos en vivo."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any


class INotifier(ABC):
    @abstractmethod
    async def notify(self, message: str) -> None:
        """Envía un aviso a las personas del hogar (Telegram, email)."""


@dataclass(frozen=True)
class UserIdentity:
    email: str
    name: str
    picture: str | None = None


class IAuthVerifier(ABC):
    @abstractmethod
    def verify(self, credential: str) -> UserIdentity:
        """Valida la credencial del proveedor externo y la lista blanca.

        Lanza AccessDeniedError si la credencial es inválida o el email no está autorizado.
        """


class IClock(ABC):
    @abstractmethod
    def now(self) -> datetime:
        """Fecha/hora actual con zona horaria (UTC). Inyectable para tests."""


class IEventPublisher(ABC):
    @abstractmethod
    async def publish(self, event: dict[str, Any]) -> None:
        """Difunde un evento en vivo (WebSocket) a los clientes conectados."""
