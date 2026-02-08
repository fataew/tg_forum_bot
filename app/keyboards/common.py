from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def kb_verify_contact() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="✅ Подтвердить номер", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
