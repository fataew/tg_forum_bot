from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import select, func, update, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    User,
    Category,
    Subcategory,
    Thread,
    Post,
    Ban,
    Restriction,
    ThreadPrefix,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Repo:
    def __init__(self, s: AsyncSession):
        self.s = s

    # ---------- users ----------
    async def upsert_user(self, tg_id: int, username: str | None, name: str) -> User:
        u = await self.s.get(User, tg_id)
        if not u:
            u = User(tg_id=tg_id, username=username, name=name)
            self.s.add(u)
            await self.s.flush()
        else:
            u.username = username
            u.name = name
            u.last_active_at = utcnow()
        return u

    async def get_user(self, tg_id: int) -> User | None:
        return await self.s.get(User, tg_id)

    async def find_user(self, q: str) -> User | None:
        if q.isdigit():
            return await self.s.get(User, int(q))
        q = q.lstrip("@")
        st = select(User).where(func.lower(User.username) == q.lower())
        return (await self.s.execute(st)).scalars().first()

    # ---------- bans ----------
    async def get_active_ban(self, user_id: int) -> Ban | None:
        now = utcnow().replace(tzinfo=None)  # SQLite без timezone
        st = select(Ban).where(
            Ban.user_id == user_id,
            Ban.is_active.is_(True),
            and_(Ban.ends_at.is_(None) | (Ban.ends_at > now)),
        ).order_by(desc(Ban.starts_at))
        return (await self.s.execute(st)).scalars().first()

    async def ban_user(self, user_id: int, admin_id: int, reason: str, ends_at: datetime | None) -> Ban:
        b = Ban(user_id=user_id, admin_id=admin_id, reason=reason, ends_at=ends_at, is_active=True)
        self.s.add(b)
        await self.s.flush()
        return b

    async def unban_user(self, user_id: int) -> int:
        st = update(Ban).where(Ban.user_id == user_id, Ban.is_active.is_(True)).values(is_active=False)
        r = await self.s.execute(st)
        return r.rowcount or 0

    # ---------- restrictions ----------
    async def get_active_restrictions(self, user_id: int) -> list[Restriction]:
        now = utcnow().replace(tzinfo=None)
        st = select(Restriction).where(
            Restriction.user_id == user_id,
            Restriction.is_active.is_(True),
            and_(Restriction.ends_at.is_(None) | (Restriction.ends_at > now)),
        )
        return list((await self.s.execute(st)).scalars().all())

    # ---------- forum listing ----------
    async def list_categories(self) -> list[Category]:
        st = select(Category).order_by(Category.sort_order.asc(), Category.id.asc())
        return list((await self.s.execute(st)).scalars().all())

    async def list_subcategories(self, category_id: int) -> list[Subcategory]:
        st = (
            select(Subcategory)
            .where(Subcategory.category_id == category_id)
            .order_by(Subcategory.sort_order.asc(), Subcategory.id.asc())
        )
        return list((await self.s.execute(st)).scalars().all())

    async def subcat_metrics(self, subcat_id: int) -> dict:
        threads_count = await self.s.scalar(select(func.count(Thread.id)).where(Thread.subcat_id == subcat_id))
        posts_count = await self.s.scalar(
            select(func.count(Post.id))
            .join(Thread, Thread.id == Post.thread_id)
            .where(Thread.subcat_id == subcat_id, Post.deleted_at.is_(None))
        )

        last_post = (
            await self.s.execute(
                select(Post, Thread, User)
                .join(Thread, Thread.id == Post.thread_id)
                .join(User, User.tg_id == Post.author_id)
                .where(Thread.subcat_id == subcat_id, Post.deleted_at.is_(None))
                .order_by(Post.created_at.desc())
                .limit(1)
            )
        ).first()

        last = None
        if last_post:
            post, thread, user = last_post
            last = {"thread_id": thread.id, "thread_title": thread.title, "at": post.created_at, "author": user}

        return {"threads": int(threads_count or 0), "posts": int(posts_count or 0), "last": last}

    async def list_threads(self, subcat_id: int, sort: str, page: int, per_page: int) -> tuple[list[Thread], int]:
        base = select(Thread).where(Thread.subcat_id == subcat_id)

        if sort == "new":
            base = base.order_by(Thread.created_at.desc())
        elif sort == "active":
            base = base.order_by(Thread.updated_at.desc())
        elif sort == "popular":
            base = base.order_by(Thread.views.desc(), Thread.replies.desc())
        else:
            base = base.order_by(Thread.updated_at.desc())

        total = await self.s.scalar(select(func.count(Thread.id)).where(Thread.subcat_id == subcat_id))
        st = base.offset((page - 1) * per_page).limit(per_page)
        items = list((await self.s.execute(st)).scalars().all())
        return items, int(total or 0)

    async def thread_last_reply(self, thread_id: int) -> dict | None:
        row = (
            await self.s.execute(
                select(Post, User)
                .join(User, User.tg_id == Post.author_id)
                .where(Post.thread_id == thread_id, Post.deleted_at.is_(None))
                .order_by(Post.created_at.desc())
                .limit(1)
            )
        ).first()
        if not row:
            return None
        post, user = row
        return {"at": post.created_at, "user": user}

    async def get_thread(self, thread_id: int) -> Thread | None:
        return await self.s.get(Thread, thread_id)

    async def inc_thread_view(self, thread_id: int) -> None:
        await self.s.execute(update(Thread).where(Thread.id == thread_id).values(views=Thread.views + 1))

    async def list_posts(self, thread_id: int, page: int, per_page: int) -> tuple[list[Post], int]:
        total = await self.s.scalar(
            select(func.count(Post.id)).where(Post.thread_id == thread_id, Post.deleted_at.is_(None))
        )
        st = (
            select(Post)
            .where(Post.thread_id == thread_id, Post.deleted_at.is_(None))
            .order_by(Post.created_at.asc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
        items = list((await self.s.execute(st)).scalars().all())
        return items, int(total or 0)

    async def create_thread(self, subcat_id: int, author_id: int, title: str, text: str, prefix_id: int | None) -> Thread:
        t = Thread(subcat_id=subcat_id, author_id=author_id, title=title, prefix_id=prefix_id)
        self.s.add(t)
        await self.s.flush()
        p = Post(thread_id=t.id, author_id=author_id, text=text)
        self.s.add(p)
        await self.s.flush()
        return t

    async def create_post(self, thread_id: int, author_id: int, text: str) -> Post:
        p = Post(thread_id=thread_id, author_id=author_id, text=text)
        self.s.add(p)
        await self.s.flush()
        await self.s.execute(
            update(Thread).where(Thread.id == thread_id).values(replies=Thread.replies + 1, updated_at=func.now())
        )
        return p

    async def create_category(self, title: str, description: str | None) -> Category:
        c = Category(title=title, description=description)
        self.s.add(c)
        await self.s.flush()
        return c

    async def create_subcategory(self, category_id: int, title: str, description: str | None, settings: dict) -> Subcategory:
        sc = Subcategory(category_id=category_id, title=title, description=description, settings=settings or {})
        self.s.add(sc)
        await self.s.flush()
        return sc

    async def stats(self) -> dict:
        users = await self.s.scalar(select(func.count(User.tg_id)))
        verified = await self.s.scalar(select(func.count(User.tg_id)).where(User.is_verified.is_(True)))
        threads = await self.s.scalar(select(func.count(Thread.id)))
        posts = await self.s.scalar(select(func.count(Post.id)).where(Post.deleted_at.is_(None)))
        cats = await self.s.scalar(select(func.count(Category.id)))
        subcats = await self.s.scalar(select(func.count(Subcategory.id)))
        return {
            "users": int(users or 0),
            "verified": int(verified or 0),
            "threads": int(threads or 0),
            "posts": int(posts or 0),
            "categories": int(cats or 0),
            "subcategories": int(subcats or 0),
        }

    async def list_prefixes(self, subcat_id: int) -> list[ThreadPrefix]:
        st = select(ThreadPrefix).where(ThreadPrefix.subcat_id == subcat_id).order_by(ThreadPrefix.sort_order.asc())
        return list((await self.s.execute(st)).scalars().all())
