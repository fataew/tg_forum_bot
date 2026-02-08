from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# подхватывает .env из текущей папки
load_dotenv(".env")


def _get_required(name: str) -> str:
    v = os.getenv(name)
    if not v:
        raise RuntimeError(f"Missing required env: {name}")
    return v


def _get_int_required(name: str) -> int:
    v = _get_required(name)
    try:
        return int(v)
    except ValueError as e:
        raise RuntimeError(f"Env {name} must be int, got: {v}") from e


@dataclass(slots=True)
class Settings:
    BOT_TOKEN: str
    OWNER_ID: int
    ADMIN_IDS: str | None
    TZ: str
    DB_PATH: str

    def admin_id_set(self) -> set[int]:
        s = {self.OWNER_ID}
        if self.ADMIN_IDS:
            for part in self.ADMIN_IDS.replace(" ", "").split(","):
                if part:
                    s.add(int(part))
        return s

    def sqlite_url(self) -> str:
        p = Path(self.DB_PATH)
        p.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite+aiosqlite:///{p.as_posix()}"


settings = Settings(
    BOT_TOKEN=_get_required("BOT_TOKEN"),
    OWNER_ID=_get_int_required("OWNER_ID"),
    ADMIN_IDS=os.getenv("ADMIN_IDS"),
    TZ=os.getenv("TZ", "Asia/Qyzylorda"),
    DB_PATH=os.getenv("DB_PATH", "data/forum.db"),
)
