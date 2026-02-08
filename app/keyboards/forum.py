from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from app.utils.cbdata import ForumCb

def kb_forum_home() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🏠 Форум", callback_data=ForumCb(a="home").pack())
    b.adjust(1)
    return b.as_markup()

def kb_subcategory(subcat_id: int, page: int, pages: int, sort: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🧵 Создать тему", callback_data=ForumCb(a="new_thread", id=subcat_id).pack())
    b.adjust(1)

    # сортировки
    b.button(text=("✅ Новые" if sort == "new" else "Новые"), callback_data=ForumCb(a="threads", id=subcat_id, page=1, sort="new").pack())
    b.button(text=("✅ Активные" if sort == "active" else "Активные"), callback_data=ForumCb(a="threads", id=subcat_id, page=1, sort="active").pack())
    b.button(text=("✅ Популярные" if sort == "popular" else "Популярные"), callback_data=ForumCb(a="threads", id=subcat_id, page=1, sort="popular").pack())
    b.adjust(1, 3)

    prev_p = max(1, page - 1)
    next_p = min(pages, page + 1)
    b.button(text="◀️", callback_data=ForumCb(a="threads", id=subcat_id, page=prev_p, sort=sort).pack())
    b.button(text=f"Стр. {page}/{pages}", callback_data=ForumCb(a="noop").pack())
    b.button(text="▶️", callback_data=ForumCb(a="threads", id=subcat_id, page=next_p, sort=sort).pack())
    b.adjust(1, 3)

    b.button(text="⬅️ Назад", callback_data=ForumCb(a="home").pack())
    b.adjust(1)
    return b.as_markup()

def kb_thread(thread_id: int, page: int, pages: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="💬 Ответить", callback_data=ForumCb(a="reply", id=thread_id).pack())
    b.adjust(1)

    prev_p = max(1, page - 1)
    next_p = min(pages, page + 1)
    b.button(text="◀️", callback_data=ForumCb(a="thread", id=thread_id, page=prev_p).pack())
    b.button(text=f"Стр. {page}/{pages}", callback_data=ForumCb(a="noop").pack())
    b.button(text="▶️", callback_data=ForumCb(a="thread", id=thread_id, page=next_p).pack())
    b.adjust(1, 3)

    b.button(text="⬅️ Назад к форуму", callback_data=ForumCb(a="home").pack())
    b.adjust(1)
    return b.as_markup()
