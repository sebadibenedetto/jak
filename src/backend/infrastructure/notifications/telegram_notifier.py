"""TelegramNotifierAdapter: envía mensajes a uno o varios chats con la Bot API (HTTPS saliente).

No requiere abrir puertos: el backend "llama" a Telegram, nunca al revés.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

import httpx

from domain.ports import INotifier

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifierAdapter(INotifier):
    def __init__(
        self,
        bot_token: str,
        chat_ids_provider: Callable[[], list[str]],
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._bot_token = bot_token
        self._chat_ids_provider = chat_ids_provider  # se lee en cada envío: cambios en la web aplican al instante
        self._client = client or httpx.AsyncClient(timeout=10)

    @property
    def is_configured(self) -> bool:
        return bool(self._bot_token)

    async def notify(self, message: str) -> None:
        if not self._bot_token:
            logger.info("Telegram sin configurar. Mensaje: %s", message)
            return
        chat_ids = self._chat_ids_provider()
        if not chat_ids:
            logger.info("Sin chats de Telegram configurados. Mensaje: %s", message)
            return
        url = f"{TELEGRAM_API}/bot{self._bot_token}/sendMessage"
        failures: list[str] = []
        for chat_id in chat_ids:
            try:
                response = await self._client.post(url, json={"chat_id": chat_id, "text": message})
                if response.status_code != 200:
                    failures.append(f"{chat_id}: HTTP {response.status_code} {response.text[:120]}")
            except httpx.HTTPError as exc:
                failures.append(f"{chat_id}: {exc.__class__.__name__}")
        if failures:
            raise RuntimeError("Telegram falló para " + "; ".join(failures))

    async def aclose(self) -> None:
        await self._client.aclose()
