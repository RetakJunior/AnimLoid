"""Anime details serialization and fast memory+disk TTL caching."""

import threading
import time
from typing import Dict, Optional

from weeb_cli.services.cache import get_cache
from weeb_cli.services.scraper import Scraper, scraper

_DETAILS_MEM_CACHE: Dict[str, tuple] = {}
_DETAILS_LOCK = threading.Lock()
_DETAILS_TTL_SECONDS = 15 * 60
_DETAILS_MEM_LIMIT = 128


def serialize_details(details) -> Optional[Dict]:
    if not details:
        return None

    return {
        "id": details.id,
        "slug": details.id,
        "title": details.title,
        "name": details.title,
        "description": details.description,
        "synopsis": details.description,
        "cover": details.cover,
        "genres": details.genres,
        "year": details.year,
        "status": details.status,
        "total_episodes": details.total_episodes,
        "episodes": [
            {
                "id": ep.id,
                "number": ep.number,
                "ep_num": ep.number,
                "title": ep.title,
                "name": ep.title or f"Bölüm {ep.number}",
                "season": ep.season,
                "url": ep.url,
            }
            for ep in details.episodes
        ],
    }


def get_details(anime_id: str, source_name: Optional[str] = None, force_refresh: bool = False) -> Optional[Dict]:
    """Return details with fast in-memory and disk TTL caching."""
    cache_key = f"details:{source_name or 'default'}:{anime_id}"
    now = time.monotonic()

    if not force_refresh:
        with _DETAILS_LOCK:
            mem = _DETAILS_MEM_CACHE.get(cache_key)
            if mem and (now - mem[0]) < _DETAILS_TTL_SECONDS:
                return mem[1]

        disk_hit = get_cache().get(cache_key, max_age=_DETAILS_TTL_SECONDS)
        if isinstance(disk_hit, dict) and disk_hit.get("episodes"):
            with _DETAILS_LOCK:
                _DETAILS_MEM_CACHE[cache_key] = (now, disk_hit)
            return disk_hit

    client = Scraper(source_name) if source_name else scraper
    data = serialize_details(client.get_details(anime_id))
    if data and data.get("episodes"):
        with _DETAILS_LOCK:
            _DETAILS_MEM_CACHE[cache_key] = (now, data)
            if len(_DETAILS_MEM_CACHE) > _DETAILS_MEM_LIMIT:
                oldest = min(_DETAILS_MEM_CACHE, key=lambda k: _DETAILS_MEM_CACHE[k][0])
                _DETAILS_MEM_CACHE.pop(oldest, None)
        try:
            get_cache().set(cache_key, data)
        except Exception:
            pass
    return data
