from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    func,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    tg_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(32), default="guest", index=True)

    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)

    can_post: Mapped[bool] = mapped_column(Boolean, default=True)
    can_create_threads: Mapped[bool] = mapped_column(Boolean, default=True)
    can_reply: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())
    last_active_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())

    threads: Mapped[list["Thread"]] = relationship(back_populates="author")
    posts: Mapped[list["Post"]] = relationship(back_populates="author")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=100)

    subcategories: Mapped[list["Subcategory"]] = relationship(back_populates="category")


class Subcategory(Base):
    __tablename__ = "subcategories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)

    # settings JSON:
    #   important: bool
    #   read_only: bool
    #   require_verification: bool
    #   allowed_roles: list[str]
    settings: Mapped[dict] = mapped_column(JSON, default=dict)

    sort_order: Mapped[int] = mapped_column(Integer, default=100)

    category: Mapped["Category"] = relationship(back_populates="subcategories")
    prefixes: Mapped[list["ThreadPrefix"]] = relationship(back_populates="subcat")
    threads: Mapped[list["Thread"]] = relationship(back_populates="subcat")


class ThreadPrefix(Base):
    __tablename__ = "thread_prefixes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subcat_id: Mapped[int] = mapped_column(ForeignKey("subcategories.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(32))  # SALE / HELP / GUIDE
    icon: Mapped[str] = mapped_column(String(16), default="🏷")
    sort_order: Mapped[int] = mapped_column(Integer, default=100)

    subcat: Mapped["Subcategory"] = relationship(back_populates="prefixes")


class Thread(Base):
    __tablename__ = "threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subcat_id: Mapped[int] = mapped_column(ForeignKey("subcategories.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.tg_id", ondelete="CASCADE"), index=True)

    prefix_id: Mapped[int | None] = mapped_column(ForeignKey("thread_prefixes.id", ondelete="SET NULL"), nullable=True)

    title: Mapped[str] = mapped_column(String(160))
    views: Mapped[int] = mapped_column(Integer, default=0)
    replies: Mapped[int] = mapped_column(Integer, default=0)

    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), onupdate=func.now())

    subcat: Mapped["Subcategory"] = relationship(back_populates="threads")
    author: Mapped["User"] = relationship(back_populates="threads")
    posts: Mapped[list["Post"]] = relationship(back_populates="thread")


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.tg_id", ondelete="CASCADE"), index=True)

    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)

    thread: Mapped["Thread"] = relationship(back_populates="posts")
    author: Mapped["User"] = relationship(back_populates="posts")


class Ban(Base):
    __tablename__ = "bans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.tg_id", ondelete="CASCADE"), index=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.tg_id", ondelete="SET NULL"), nullable=True)

    reason: Mapped[str] = mapped_column(String(256))
    starts_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Restriction(Base):
    __tablename__ = "restrictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.tg_id", ondelete="CASCADE"), index=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.tg_id", ondelete="SET NULL"), nullable=True)

    # type: "no_post" | "no_threads" | "no_reply"
    type: Mapped[str] = mapped_column(String(32), index=True)
    reason: Mapped[str] = mapped_column(String(256))
    starts_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now())
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
