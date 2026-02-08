from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from app.utils.cbdata import AdminCb

def kb_admin_home() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📊 Статистика", callback_data=AdminCb(a="stats").pack())
    b.button(text="👤 Пользователи", callback_data=AdminCb(a="users").pack())
    b.button(text="🧩 Форум (создать)", callback_data=AdminCb(a="forum").pack())
    b.adjust(1, 1, 1)
    return b.as_markup()

def kb_admin_users() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔎 Найти (tg_id/@user)", callback_data=AdminCb(a="user_find").pack())
    b.button(text="⬅️ Назад", callback_data=AdminCb(a="home").pack())
    b.adjust(1, 1)
    return b.as_markup()

def kb_admin_user_card(tg_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔨 Бан", callback_data=AdminCb(a="ban", id=tg_id).pack())
    b.button(text="✅ Разбан", callback_data=AdminCb(a="unban", id=tg_id).pack())
    b.button(text="⬅️ Назад", callback_data=AdminCb(a="users").pack())
    b.adjust(2, 1)
    return b.as_markup()

def kb_admin_forum() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="➕ Создать раздел", callback_data=AdminCb(a="cat_add").pack())
    b.button(text="➕ Создать подраздел", callback_data=AdminCb(a="subcat_add").pack())
    b.button(text="⬅️ Назад", callback_data=AdminCb(a="home").pack())
    b.adjust(1, 1, 1)
    return b.as_markup()
