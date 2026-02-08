from __future__ import annotations

from datetime import timedelta, datetime, timezone
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo
from app.db.enums import Role
from app.keyboards.admin import kb_admin_home, kb_admin_users, kb_admin_user_card, kb_admin_forum
from app.utils.cbdata import AdminCb
from app.services.user_service import UserService

router = Router()

class AdminFind(StatesGroup):
    q = State()

class AdminBan(StatesGroup):
    reason = State()
    duration = State()

class AdminForumCat(StatesGroup):
    title = State()
    desc = State()

class AdminForumSubcat(StatesGroup):
    cat_id = State()
    title = State()
    desc = State()

def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def parse_duration(s: str) -> datetime | None:
    s = (s or "").strip().lower()
    if s in {"forever", "навсегда", "0"}:
        return None
    if s.endswith("m"):
        n = int(s[:-1]); return utcnow() + timedelta(minutes=n)
    if s.endswith("h"):
        n = int(s[:-1]); return utcnow() + timedelta(hours=n)
    if s.endswith("d"):
        n = int(s[:-1]); return utcnow() + timedelta(days=n)
    raise ValueError("bad")

async def ensure_admin(obj, repo: Repo, min_role: Role = Role.MODERATOR) -> bool:
    uid = obj.from_user.id
    u = await repo.get_user(uid)
    us = UserService(repo)
    return us.is_admin_like(u, min_role=min_role)

@router.callback_query(AdminCb.filter(F.a == "home"))
async def adm_home(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    if not await ensure_admin(cq, repo):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    await cq.message.edit_text("⚙️ <b>Админка</b>", reply_markup=kb_admin_home())
    await cq.answer()

@router.callback_query(AdminCb.filter(F.a == "stats"))
async def adm_stats(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    if not await ensure_admin(cq, repo):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    s = await repo.stats()
    text = (
        "📊 <b>Статистика</b>\n"
        f"Пользователей: <b>{s['users']}</b>\n"
        f"Верифицировано: <b>{s['verified']}</b>\n"
        f"Разделов: <b>{s['categories']}</b>\n"
        f"Подразделов: <b>{s['subcategories']}</b>\n"
        f"Тем: <b>{s['threads']}</b>\n"
        f"Сообщений: <b>{s['posts']}</b>\n"
    )
    await cq.message.edit_text(text, reply_markup=kb_admin_home())
    await cq.answer()

@router.callback_query(AdminCb.filter(F.a == "users"))
async def adm_users(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    if not await ensure_admin(cq, repo):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    await cq.message.edit_text("👤 <b>Пользователи</b>", reply_markup=kb_admin_users())
    await cq.answer()

@router.callback_query(AdminCb.filter(F.a == "user_find"))
async def adm_user_find(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(cq, repo):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    await state.set_state(AdminFind.q)
    await cq.message.answer("🔎 Введите <b>tg_id</b> или <b>@username</b>:")
    await cq.answer()

@router.message(AdminFind.q)
async def adm_user_find_do(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo):
        await m.answer("⛔ Нет доступа")
        return

    q = (m.text or "").strip()
    u = await repo.find_user(q)
    if not u:
        await m.answer("❌ Не найдено.", reply_markup=kb_admin_users())
        await state.clear()
        return

    ban = await repo.get_active_ban(u.tg_id)
    until = "—"
    if ban:
        until = "Навсегда" if ban.ends_at is None else ban.ends_at.strftime("%Y-%m-%d %H:%M")

    text = (
        "👤 <b>Профиль</b>\n"
        f"tg_id: <code>{u.tg_id}</code>\n"
        f"username: @{u.username or '—'}\n"
        f"name: {u.name}\n"
        f"role: <b>{u.role}</b>\n"
        f"verified: <b>{'✅' if u.is_verified else '❌'}</b>\n"
        f"phone: <code>{u.phone or '—'}</code>\n"
        f"created: {u.created_at.strftime('%Y-%m-%d %H:%M')}\n"
        f"last_active: {u.last_active_at.strftime('%Y-%m-%d %H:%M')}\n"
        f"ban: {'🚫 ACTIVE' if ban else '—'}\n"
        f"until: {until}\n"
    )
    await m.answer(text, reply_markup=kb_admin_user_card(u.tg_id))
    await state.clear()

@router.callback_query(AdminCb.filter(F.a == "ban"))
async def adm_ban_start(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(cq, repo, Role.MODERATOR):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    target_id = AdminCb.unpack(cq.data).id
    if not target_id:
        await cq.answer()
        return

    await state.set_state(AdminBan.reason)
    await state.update_data(target_id=target_id)
    await cq.message.answer("🔨 Бан: введите <b>причину</b> (обязательно):")
    await cq.answer()

@router.message(AdminBan.reason)
async def adm_ban_reason(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.MODERATOR):
        await m.answer("⛔ Нет доступа")
        return
    reason = (m.text or "").strip()
    if len(reason) < 3:
        await m.answer("❌ Слишком коротко. Введите причину:")
        return
    await state.update_data(reason=reason)
    await state.set_state(AdminBan.duration)
    await m.answer("Введите срок: <code>1h</code>/<code>1d</code>/<code>7d</code>/<code>30d</code> или <code>навсегда</code>:")

@router.message(AdminBan.duration)
async def adm_ban_apply(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.MODERATOR):
        await m.answer("⛔ Нет доступа")
        return

    data = await state.get_data()
    target_id = int(data["target_id"])
    reason = data["reason"]

    try:
        ends = parse_duration(m.text)
    except Exception:
        await m.answer("❌ Неверный формат. Примеры: 1h, 7d, навсегда")
        return

    await repo.ban_user(user_id=target_id, admin_id=m.from_user.id, reason=reason, ends_at=ends)
    await session.commit()
    await state.clear()

    until = "Навсегда" if ends is None else ends.strftime("%Y-%m-%d %H:%M")
    await m.answer(f"✅ Забанен <code>{target_id}</code>\nПричина: {reason}\nДо: {until}")

@router.callback_query(AdminCb.filter(F.a == "unban"))
async def adm_unban(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    if not await ensure_admin(cq, repo, Role.MODERATOR):
        await cq.answer("⛔ Нет доступа", show_alert=True)
        return
    target_id = AdminCb.unpack(cq.data).id
    if not target_id:
        await cq.answer()
        return
    n = await repo.unban_user(target_id)
    await session.commit()
    await cq.message.answer(f"✅ Разбан: <code>{target_id}</code> (снято активных банов: {n})")
    await cq.answer()

@router.callback_query(AdminCb.filter(F.a == "forum"))
async def adm_forum(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    if not await ensure_admin(cq, repo, Role.ADMIN):
        await cq.answer("⛔ Нужна роль ADMIN+", show_alert=True)
        return
    await cq.message.edit_text("🧩 <b>Управление форумом</b>", reply_markup=kb_admin_forum())
    await cq.answer()

@router.callback_query(AdminCb.filter(F.a == "cat_add"))
async def adm_cat_add(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(cq, repo, Role.ADMIN):
        await cq.answer("⛔ Нужна роль ADMIN+", show_alert=True)
        return
    await state.set_state(AdminForumCat.title)
    await cq.message.answer("➕ Создать раздел\nВведите <b>название</b> раздела:")
    await cq.answer()

@router.message(AdminForumCat.title)
async def adm_cat_title(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.ADMIN):
        await m.answer("⛔ Нужна роль ADMIN+")
        return
    title = (m.text or "").strip()
    if len(title) < 2:
        await m.answer("❌ Слишком коротко. Введите название раздела:")
        return
    await state.update_data(title=title)
    await state.set_state(AdminForumCat.desc)
    await m.answer("Введите <b>описание</b> (или '-' чтобы пропустить):")

@router.message(AdminForumCat.desc)
async def adm_cat_desc(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.ADMIN):
        await m.answer("⛔ Нужна роль ADMIN+")
        return
    data = await state.get_data()
    title = data["title"]
    desc = (m.text or "").strip()
    if desc == "-":
        desc = None
    await repo.create_category(title=title, description=desc)
    await session.commit()
    await state.clear()
    await m.answer(f"✅ Раздел создан: <b>{title}</b>")

@router.callback_query(AdminCb.filter(F.a == "subcat_add"))
async def adm_subcat_add(cq: CallbackQuery, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(cq, repo, Role.ADMIN):
        await cq.answer("⛔ Нужна роль ADMIN+", show_alert=True)
        return
    await state.set_state(AdminForumSubcat.cat_id)
    await cq.message.answer("➕ Создать подраздел\nВведите <b>ID раздела</b> (category_id):")
    await cq.answer()

@router.message(AdminForumSubcat.cat_id)
async def adm_subcat_catid(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.ADMIN):
        await m.answer("⛔ Нужна роль ADMIN+")
        return
    if not (m.text or "").strip().isdigit():
        await m.answer("❌ Нужен числовой ID раздела. Введите category_id:")
        return
    await state.update_data(category_id=int(m.text.strip()))
    await state.set_state(AdminForumSubcat.title)
    await m.answer("Введите <b>название</b> подраздела:")

@router.message(AdminForumSubcat.title)
async def adm_subcat_title(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.ADMIN):
        await m.answer("⛔ Нужна роль ADMIN+")
        return
    title = (m.text or "").strip()
    if len(title) < 2:
        await m.answer("❌ Слишком коротко. Введите название подраздела:")
        return
    await state.update_data(title=title)
    await state.set_state(AdminForumSubcat.desc)
    await m.answer("Введите <b>описание</b> (или '-' чтобы пропустить):")

@router.message(AdminForumSubcat.desc)
async def adm_subcat_desc(m: Message, session: AsyncSession, repo: Repo, state: FSMContext):
    if not await ensure_admin(m, repo, Role.ADMIN):
        await m.answer("⛔ Нужна роль ADMIN+")
        return
    data = await state.get_data()
    category_id = int(data["category_id"])
    title = data["title"]
    desc = (m.text or "").strip()
    if desc == "-":
        desc = None

    settings = {
        "important": False,
        "read_only": False,
        "require_verification": True,
        "allowed_roles": None,
    }
    await repo.create_subcategory(category_id=category_id, title=title, description=desc, settings=settings)
    await session.commit()
    await state.clear()
    await m.answer(f"✅ Подраздел создан: <b>{title}</b>\n(в settings включено require_verification=true)")
