from aiogram.fsm.state import StatesGroup, State

class NewThread(StatesGroup):
    title = State()
    text = State()

class Reply(StatesGroup):
    text = State()
