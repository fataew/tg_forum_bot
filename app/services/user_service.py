from __future__ import annotations

from app.db.enums import Role, role_power
from app.db.models import User, Subcategory
from app.db.repo import Repo


class UserService:
    def __init__(self, repo: Repo):
        self.repo = repo

    @staticmethod
    def get_role(u: User) -> Role:
        try:
            return Role(u.role)
        except Exception:
            return Role.GUEST

    def is_admin_like(self, u: User, min_role: Role = Role.MODERATOR) -> bool:
        return role_power(self.get_role(u)) >= role_power(min_role)

    async def can_create_thread(self, u: User) -> tuple[bool, str | None]:
        if not u.can_post or not u.can_create_threads:
            return False, "🚫 Вам запрещено создавать темы."
        if not u.is_verified:
            return False, "📵 Нужна верификация номера, чтобы создавать темы."
        return True, None

    async def can_reply(self, u: User) -> tuple[bool, str | None]:
        if not u.can_post or not u.can_reply:
            return False, "🚫 Вам запрещено отвечать."
        if not u.is_verified:
            return False, "📵 Нужна верификация номера, чтобы отвечать."
        return True, None

    def can_access_subcategory(self, u: User, sc: Subcategory) -> tuple[bool, str | None]:
        settings = sc.settings or {}
        allowed_roles = settings.get("allowed_roles")
        if allowed_roles:
            ur = self.get_role(u).value
            if ur not in allowed_roles:
                return False, "⛔ Доступ в подраздел ограничен по ролям."
        if settings.get("require_verification") and not u.is_verified:
            return False, "📵 Этот подраздел требует верификацию номера."
        return True, None
