from __future__ import annotations

import random
from pathlib import Path
from typing import Dict, List, Optional, Union

from aiogram.types import FSInputFile

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

_FILE_ID_CACHE: Dict[str, str] = {}


def list_images(kind: str) -> List[Path]:
    if kind not in {"plus", "minus"}:
        return []
    folder = ASSETS_DIR / kind
    try:
        files = [
            path
            for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ]
    except OSError:
        return []
    return sorted(files)


def _cache_key(path: Path) -> str:
    try:
        stat = path.stat()
        return f"{path}:{stat.st_mtime_ns}:{stat.st_size}"
    except OSError:
        return str(path)


def cache_file_id(path: Path, file_id: str) -> None:
    _FILE_ID_CACHE[_cache_key(path)] = file_id


def pick_image(kind: str) -> Optional[Union[str, FSInputFile]]:
    images = list_images(kind)
    if not images:
        return None
    path = random.choice(images)
    cached = _FILE_ID_CACHE.get(_cache_key(path))
    if cached:
        return cached
    return FSInputFile(path)
