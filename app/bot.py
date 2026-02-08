from aiogram import Bot
from app.config import settings


def create_bot() -> Bot:
    return Bot(token=settings.BOT_TOKEN, parse_mode="HTML")
