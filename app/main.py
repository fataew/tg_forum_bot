from __future__ import annotations

import asyncio
from aiogram import Dispatcher

from app.bot import create_bot
from app.logging import setup_logging

from app.middlewares.db import DbSessionMiddleware
from app.middlewares.antiflood import AntiFloodMiddleware
from app.middlewares.user import UserMiddleware
from app.middlewares.ban import BanMiddleware

from app.db.session import engine
from app.db.base import Base

from app.handlers import start, forum, posting, admin


async def main() -> None:
    setup_logging()
    bot = create_bot()
    dp = Dispatcher()

    # middleware order matters
    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(AntiFloodMiddleware(rate_seconds=0.6))
    dp.update.middleware(UserMiddleware())
    dp.update.middleware(BanMiddleware())

    dp.include_router(start.router)
    dp.include_router(forum.router)
    dp.include_router(posting.router)
    dp.include_router(admin.router)

    # ✅ создаём таблицы автоматически (SQLite)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
