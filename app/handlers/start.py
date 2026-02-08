from __future__ import annotations

from aiogram import Router, F
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo
from app.keyboards.forum import kb_forum_home
from app.keyboards.admin import kb_admin_home
from app.services.user_service import UserService
from app.db.enums import Role

router = Router()

@router.message(F.text.in_({"/start", "Форум", "🏠 Форум"}))
async def cmd_start(m: Message, session: AsyncSession, repo: Repo):
    u = await repo.get_user(m.from_user.id)
    us = UserService(repo)
    role = us.get_role(u)

    text = (
        "🧵 <b>Форум</b>\n"
        "Навигация: разделы → подразделы → темы → сообщения.\n\n"
        f"Ваш статус: <b>{role.value}</b>\n"
        "Если хочешь писать — пройди верификацию в любом разделе при попытке постинга."
    )
    await m.answer(text, reply_markup=kb_forum_home())

@router.message(F.text.in_({"/admin", "⚙️ Админка"}))
async def admin_entry(m: Message, session: AsyncSession, repo: Repo):
    u = await repo.get_user(m.from_user.id)
    us = UserService(repo)
    if not us.is_admin_like(u, Role.MODERATOR):
        await m.answer("⛔ Нет доступа.")
        return
    await m.answer("⚙️ <b>Админка</b>", reply_markup=kb_admin_home())
