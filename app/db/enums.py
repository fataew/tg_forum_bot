from __future__ import annotations
from enum import StrEnum


class Role(StrEnum):
    GUEST = "guest"
    USER = "user"
    SPONSOR = "sponsor"
    SYSTEM = "system"
    MODERATOR = "moderator"
    ADMIN = "admin"
    OWNER = "owner"


ROLE_POWER: dict[Role, int] = {
    Role.GUEST: 10,
    Role.USER: 20,
    Role.SPONSOR: 30,
    Role.SYSTEM: 40,
    Role.MODERATOR: 60,
    Role.ADMIN: 80,
    Role.OWNER: 100,
}

ROLE_BADGE: dict[Role, tuple[str, str]] = {
    Role.GUEST: ("⬜", "Гость"),
    Role.USER: ("🟩", "Пользователь"),
    Role.SPONSOR: ("🟦", "Спонсор"),
    Role.SYSTEM: ("🟨", "Система"),
    Role.MODERATOR: ("🟥", "Модератор"),
    Role.ADMIN: ("🟪", "Админ"),
    Role.OWNER: ("🟫", "Владелец"),
}


def role_power(role: Role) -> int:
    return ROLE_POWER.get(role, 0)


def role_badge(role: Role) -> str:
    icon, name = ROLE_BADGE.get(role, ("⬜", "Гость"))
    return f"{icon}[{name}]"
