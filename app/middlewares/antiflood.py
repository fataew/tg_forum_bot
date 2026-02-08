from __future__ import annotations

import time
from typing import Callable, Awaitable, Any
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject


class AntiFloodMiddleware(BaseMiddleware):
    def __init__(self, rate_seconds: float = 0.7):
        self.rate = rate_seconds
        self._last: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ):
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        now = time.monotonic()
        prev = self._last.get(user.id, 0.0)
        if now - prev < self.rate:
            return None

        self._last[user.id] = now
        return await handler(event, data)
