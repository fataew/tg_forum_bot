from __future__ import annotations

import math
from aiogram import Router, F
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo
from app.db.models import Subcategory, ThreadPrefix, Category, User
from app.keyboards.forum import kb_subcategory, kb_thread
from app.utils.cbdata import ForumCb
from app.utils.text import clamp
from app.utils.time import fmt_dt
from app.services.user_service import UserService
from app.db.enums import Role, role_badge

router = Router()

PER_PAGE_THREADS = 7
PER_PAGE_POSTS = 6


@router.callback_query(ForumCb.filter(F.a == "home"))
async def forum_home(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    cats = await repo.list_categories()
    if not cats:
        await cq.message.edit_text(
            "🧵 <b>Форум</b>\n"
            "Пока нет разделов.\n\n"
            "Админ: /admin → 🧩 Форум (создать)"
        )
        await cq.answer()
        return

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    b = InlineKeyboardBuilder()

    lines = ["🧵 <b>Форум</b>\n<i>Разделы</i>\n"]
    for c in cats:
        lines.append(f"• <b>{c.title}</b>" + (f" — {c.description}" if c.description else ""))
        b.button(text=f"📁 {c.title}", callback_data=ForumCb(a="category", id=c.id).pack())

    b.adjust(1)
    await cq.message.edit_text("\n".join(lines), reply_markup=b.as_markup())
    await cq.answer()


@router.callback_query(ForumCb.filter(F.a == "category"))
async def category_view(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    data = ForumCb.unpack(cq.data)
    category_id = data.id
    if not category_id:
        await cq.answer()
        return

    subcats = await repo.list_subcategories(category_id)
    if not subcats:
        await cq.message.edit_text("📁 <b>Раздел пуст</b>\nПодразделов пока нет.")
        await cq.answer()
        return

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    b = InlineKeyboardBuilder()

    lines = ["📁 <b>Раздел</b>\n<i>Подразделы</i>\n"]
    for sc in subcats:
        metrics = await repo.subcat_metrics(sc.id)
        imp = "🔥 " if (sc.settings or {}).get("important") else ""
        last = metrics["last"]
        last_line = "Последнее: —"
        if last:
            last_line = f"Последнее: {clamp(last['thread_title'], 34)} • {fmt_dt(last['at'])} • {last['author'].name}"

        lines.append(
            f"{imp}<b>{sc.title}</b>\n"
            f"{sc.description or ''}\n"
            f"Тем: <b>{metrics['threads']}</b> • Сообщений: <b>{metrics['posts']}</b>\n"
            f"{last_line}\n"
        )
        b.button(text=f"{imp}{sc.title}", callback_data=ForumCb(a="threads", id=sc.id, page=1, sort="active").pack())

    b.button(text="⬅️ Назад", callback_data=ForumCb(a="home").pack())
    b.adjust(1)

    await cq.message.edit_text("\n".join(lines), reply_markup=b.as_markup())
    await cq.answer()


@router.callback_query(ForumCb.filter(F.a == "threads"))
async def threads_list(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    data = ForumCb.unpack(cq.data)
    subcat_id = data.id
    page = data.page or 1
    sort = data.sort or "active"
    if not subcat_id:
        await cq.answer()
        return

    u = await repo.get_user(cq.from_user.id)
    us = UserService(repo)

    sc = await session.get(Subcategory, subcat_id)
    if not sc:
        await cq.message.edit_text("❓ Подраздел не найден.")
        await cq.answer()
        return

    ok, reason = us.can_access_subcategory(u, sc)
    if not ok:
        await cq.message.edit_text(reason or "⛔ Нет доступа.")
        await cq.answer()
        return

    items, total = await repo.list_threads(subcat_id, sort=sort, page=page, per_page=PER_PAGE_THREADS)
    pages = max(1, math.ceil(total / PER_PAGE_THREADS))

    lines = [f"📂 <b>{sc.title}</b>\n<i>Список тем</i>\n"]
    if sc.description:
        lines.append(f"{sc.description}\n")

    if not items:
        lines.append("Пока нет тем. Нажми <b>Создать тему</b>.")
    else:
        for t in items:
            prefix_txt = ""
            if t.prefix_id:
                pref = await session.get(ThreadPrefix, t.prefix_id)
                if pref:
                    prefix_txt = f"{pref.icon}[{pref.title}] "

            icons = ""
            if t.is_pinned:
                icons += "📌 "
            if t.is_closed:
                icons += "🔒 "

            last = await repo.thread_last_reply(t.id)
            last_line = "Последний ответ: —"
            if last:
                last_line = f"Последний ответ: {fmt_dt(last['at'])} • {last['user'].name}"

            lines.append(
                f"{icons}{prefix_txt}<b>{clamp(t.title, 64)}</b>\n"
                f"👁 {t.views} • 💬 {t.replies} • 👍 0\n"
                f"{last_line}\n"
                f"Открыть: нажми на кнопку ответа (пока упрощено)\n"
            )

    # пока открытие темы сделаем через ввод id в callback позже; чтобы не раздувать кнопки,
    # показываем thread view через отдельный callback в posting/admin в следующих версиях.
    await cq.message.edit_text(
        "\n".join(lines),
        reply_markup=kb_subcategory(subcat_id=subcat_id, page=page, pages=pages, sort=sort),
    )
    await cq.answer()


@router.callback_query(ForumCb.filter(F.a == "thread"))
async def thread_view(cq: CallbackQuery, session: AsyncSession, repo: Repo):
    data = ForumCb.unpack(cq.data)
    thread_id = data.id
    page = data.page or 1
    if not thread_id:
        await cq.answer()
        return

    t = await repo.get_thread(thread_id)
    if not t:
        await cq.message.edit_text("❓ Тема не найдена.")
        await cq.answer()
        return

    sc = await session.get(Subcategory, t.subcat_id)
    cat = await session.get(Category, sc.category_id) if sc else None

    await repo.inc_thread_view(thread_id)
    await session.commit()

    posts, total = await repo.list_posts(thread_id, page=page, per_page=PER_PAGE_POSTS)
    pages = max(1, math.ceil(total / PER_PAGE_POSTS))

    crumbs = " > ".join([x for x in [cat.title if cat else None, sc.title if sc else None, t.title] if x])
    header_icons = ("📌 " if t.is_pinned else "") + ("🔒 " if t.is_closed else "")
    lines = [f"🧵 <b>{header_icons}{clamp(t.title, 80)}</b>\n<i>{clamp(crumbs, 120)}</i>\n"]

    if t.prefix_id:
        pref = await session.get(ThreadPrefix, t.prefix_id)
        if pref:
            lines.append(f"{pref.icon}[{pref.title}]")

    if not posts:
        lines.append("Постов нет.")
    else:
        for p in posts:
            author = await session.get(User, p.author_id)
            badge = role_badge(Role(author.role)) if author else "⬜[Гость]"
            who = f"{badge} {author.name}" if author else "⬜[Гость] Unknown"
            when = fmt_dt(p.created_at)
            lines.append(
                f"\n{who} • <i>{when}</i>\n"
                f"{p.text}\n"
                f"<i>Кнопки:</i> Ответить / 👍 / Жалоба"
            )

    await cq.message.edit_text("\n".join(lines), reply_markup=kb_thread(thread_id=thread_id, page=page, pages=pages))
    await cq.answer()
