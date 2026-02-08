from __future__ import annotations

from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo
from app.db.models import Subcategory
from app.services.user_service import UserService
from app.states.posting import NewThread, Reply
from app.keyboards.common import kb_verify_contact
from app.utils.cbdata import ForumCb
from app.config import settings
from app.utils.time import fmt_dt

router = Router()

TITLE_MIN, TITLE_MAX = 5, 120
TEXT_MIN, TEXT_MAX = 5, 4000


def validate_len(s: str, mn: int, mx: int) -> tuple[bool, str | None]:
    s = (s or "").strip()
    if len(s) < mn:
        return False, f"Слишком коротко. Минимум {mn} символов."
    if len(s) > mx:
        return False, f"Слишком длинно. Максимум {mx} символов."
    return True, None


@router.message(F.contact)
async def contact_verify(m: Message, session: AsyncSession, repo: Repo):
    c = m.contact
    if not c:
        return
    if c.user_id != m.from_user.id:
        await m.answer(
            "❌ Это не ваш контакт. Нажмите кнопку и отправьте СВОЙ номер.",
            reply_markup=kb_verify_contact(),
        )
        return

    u = await repo.get_user(m.from_user.id)
    u.is_verified = True
    u.phone = c.phone_number
    await session.commit()

    admin_text = (
        "✅ <b>Верификация</b>\n"
        f"Телефон: <code>{c.phone_number}</code>\n"
        f"@username: @{m.from_user.username if m.from_user.username else '—'}\n"
        f"tg_id: <code>{m.from_user.id}</code>\n"
        f"Имя: {m.from_user.full_name}\n"
        f"Дата: {fmt_dt(u.last_active_at)}"
    )
    try:
        await m.bot.send_message(settings.OWNER_ID, admin_text)
    except Exception:
        pass

    await m.answer("✅ Доступ к публикации открыт")


@router.callback_query(ForumCb.filter(F.a == "new_thread"))
async def new_thread_entry(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    data = ForumCb.unpack(cq.data)
    subcat_id = data.id
    if not subcat_id:
        await cq.answer()
        return

    u = await repo.get_user(cq.from_user.id)
    us = UserService(repo)
    ok, reason = await us.can_create_thread(u)
    if not ok:
        if "верификац" in (reason or "").lower():
            await cq.message.answer("📵 Нужно подтвердить номер:", reply_markup=kb_verify_contact())
        await cq.answer(reason or "⛔ Нельзя", show_alert=True)
        return

    sc = await session.get(Subcategory, subcat_id)
    if not sc:
        await cq.answer("Подраздел не найден", show_alert=True)
        return

    if (sc.settings or {}).get("read_only"):
        await cq.answer("🔒 Раздел только для чтения.", show_alert=True)
        return

    await state.set_state(NewThread.title)
    await state.update_data(subcat_id=subcat_id)
    await cq.message.answer("🧵 <b>Создание темы</b>\nВведите <b>заголовок</b> (5–120 символов):")
    await cq.answer()


@router.message(NewThread.title)
async def new_thread_title(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    ok, err = validate_len(m.text or "", TITLE_MIN, TITLE_MAX)
    if not ok:
        await m.answer(f"❌ {err}\nВведите заголовок заново:")
        return
    await state.update_data(title=m.text.strip())
    await state.set_state(NewThread.text)
    await m.answer("Теперь отправьте <b>текст</b> первого поста (5–4000 символов):")


@router.message(NewThread.text)
async def new_thread_text(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    ok, err = validate_len(m.text or "", TEXT_MIN, TEXT_MAX)
    if not ok:
        await m.answer(f"❌ {err}\nВведите текст заново:")
        return

    data = await state.get_data()
    subcat_id = data["subcat_id"]
    title = data["title"]
    text = m.text.strip()

    # prefix_id пока None (дальше можно расширять)
    t = await repo.create_thread(subcat_id=subcat_id, author_id=m.from_user.id, title=title, text=text, prefix_id=None)
    await session.commit()

    await state.clear()
    await m.answer(f"✅ Тема создана: <b>{title}</b>\nID темы: <code>{t.id}</code>\n\n"
                   f"Чтобы открыть тему сейчас, напиши /open_{t.id}")


@router.message(F.text.regexp(r"^/open_(\d+)$"))
async def open_thread_by_command(m: Message, session: AsyncSession, repo: Repo):
    # удобный костыль, чтобы открыть тему без UI-кнопок на каждую строку
    thread_id = int(m.text.split("_", 1)[1])
    from app.utils.cbdata import ForumCb
    from app.handlers.forum import thread_view

    # имитируем callback: проще — напрямую показать текст не делаем, используем thread_view только для CQ
    # поэтому тут сделаем лёгкий вывод:
    t = await repo.get_thread(thread_id)
    if not t:
        await m.answer("❌ Тема не найдена.")
        return
    await m.answer(f"🧵 Открытие темы: <b>{t.title}</b>\n(сейчас открытие полноценным видом в кнопках будет добавлено позже)")


@router.callback_query(ForumCb.filter(F.a == "reply"))
async def reply_entry(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    data = ForumCb.unpack(cq.data)
    thread_id = data.id
    if not thread_id:
        await cq.answer()
        return

    t = await repo.get_thread(thread_id)
    if not t:
        await cq.answer("Тема не найдена", show_alert=True)
        return
    if t.is_closed:
        await cq.answer("🔒 Тема закрыта.", show_alert=True)
        return

    u = await repo.get_user(cq.from_user.id)
    us = UserService(repo)
    ok, reason = await us.can_reply(u)
    if not ok:
        if "верификац" in (reason or "").lower():
            await cq.message.answer("📵 Нужно подтвердить номер:", reply_markup=kb_verify_contact())
        await cq.answer(reason or "⛔ Нельзя", show_alert=True)
        return

    await state.set_state(Reply.text)
    await state.update_data(thread_id=thread_id)
    await cq.message.answer("💬 <b>Ответ</b>\nВведите текст сообщения (5–4000 символов):")
    await cq.answer()


@router.message(Reply.text)
async def reply_text(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    ok, err = validate_len(m.text or "", TEXT_MIN, TEXT_MAX)
    if not ok:
        await m.answer(f"❌ {err}\nВведите текст заново:")
        return

    data = await state.get_data()
    thread_id = data["thread_id"]

    await repo.create_post(thread_id=thread_id, author_id=m.from_user.id, text=m.text.strip())
    await session.commit()
    await state.clear()

    await m.answer("✅ Ответ опубликован.")
