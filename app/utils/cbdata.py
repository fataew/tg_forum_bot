from aiogram.filters.callback_data import CallbackData

class ForumCb(CallbackData, prefix="f"):
    a: str
    id: int | None = None
    page: int | None = None
    sort: str | None = None

class AdminCb(CallbackData, prefix="adm"):
    a: str
    id: int | None = None
