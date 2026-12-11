from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", encoding="utf-8")


def _get_int(name: str, default: Optional[int] = None) -> Optional[int]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} должен быть числом, а не {raw!r}.") from exc


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} должен быть числом, а не {raw!r}.") from exc


@dataclass(frozen=True)
class Config:
    bot_token: str
    db_path: str
    delay_seconds: float
    aura_min: int
    aura_max: int
    owner_id: Optional[int]


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "BOT_TOKEN не задан.\n"
            "Скопируйте .env.example в .env и вставьте токен от @BotFather."
        )
    if ":" not in token:
        raise SystemExit("BOT_TOKEN выглядит неправильно. Проверьте токен от @BotFather.")
    if "AAExampleTokenReplaceMe" in token:
        raise SystemExit(
            "В .env всё ещё стоит токен-пример. "
            "Вставьте настоящий токен от @BotFather."
        )

    owner_id = _get_int("OWNER_ID")
    delay = _get_float("AURA_DELAY_SECONDS", 5.0)
    aura_min = _get_int("AURA_MIN", -1000)
    aura_max = _get_int("AURA_MAX", 1000)

    if aura_min is None or aura_max is None:
        raise SystemExit("Не удалось прочитать AURA_MIN/AURA_MAX.")
    if aura_max < aura_min:
        raise SystemExit("AURA_MAX должен быть больше или равен AURA_MIN.")
    if delay < 0:
        raise SystemExit("AURA_DELAY_SECONDS не может быть отрицательным.")

    db_path_raw = os.getenv("DB_PATH", "aura.db").strip() or "aura.db"
    db_path = Path(db_path_raw)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    return Config(
        bot_token=token,
        db_path=str(db_path),
        delay_seconds=delay,
        aura_min=aura_min,
        aura_max=aura_max,
        owner_id=owner_id,
    )
