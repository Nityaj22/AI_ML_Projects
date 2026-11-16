"""FastF1 cache configuration."""

import os
from pathlib import Path

import fastf1

DEFAULT_CACHE_DIR = Path(os.environ.get("F1_CACHE_DIR", "data"))


def enable_cache(cache_dir: Path = DEFAULT_CACHE_DIR) -> Path:
    """Create the cache directory if needed and point FastF1 at it."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(cache_dir))
    return cache_dir
