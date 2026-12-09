"""Persistent AnimeciX account import, session management, and watch history sync."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

from weeb_cli.services import logger
from weeb_cli.services.database import db

ANIMECHIX_BASE_URL = "https://animecix.tv"
ACCOUNT_CONFIG_KEY = "animecix_account"


def _create_http_session():
    try:
        from curl_cffi import requests as curl_requests
        return curl_requests.Session(impersonate="chrome120"), True
    except ImportError:
        import requests
        return requests.Session(), False


def _default_headers(token: str = "", cookies: str = "") -> Dict[str, str]:
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Origin": ANIMECHIX_BASE_URL,
        "Referer": f"{ANIMECHIX_BASE_URL}/",
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
    }
    if token:
        headers["Authorization"] = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    if cookies:
        headers["Cookie"] = cookies
        xsrf = _extract_cookie_value(cookies, "XSRF-TOKEN")
        if xsrf:
            headers["X-XSRF-TOKEN"] = unquote(xsrf)
    return headers


def _extract_cookie_value(cookies: str, target_name: str) -> str:
    for part in cookies.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip() == target_name:
                return v.strip()
    return ""


class AnimecixAccountService:
    """Manage persistent AnimeciX account login, token/cookie import, and sync."""

    def __init__(self, database=None):
        self._db = database

    @property
    def db(self):
        return self._db if self._db is not None else db

    def get_account(self) -> Optional[Dict[str, Any]]:
        data = self.db.get_config(ACCOUNT_CONFIG_KEY)
        if isinstance(data, dict) and (data.get("username") or data.get("token") or data.get("cookies")):
            return data
        return None

    def is_logged_in(self) -> bool:
        return self.get_account() is not None

    @staticmethod
    def get_google_oauth_url() -> str:
        return f"{ANIMECHIX_BASE_URL}/secure/auth/social/google"

    def auto_import_from_browser(self) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Automatically detect an active AnimeciX session from installed browsers."""
        try:
            import browser_cookie3
        except ImportError:
            return False, "Otomatik tarayıcı okuma modülü (browser-cookie3) bulunamadı.", None

        browser_loaders = [
            ("Brave", getattr(browser_cookie3, "brave", None)),
            ("Firefox", getattr(browser_cookie3, "firefox", None)),
            ("Chrome", getattr(browser_cookie3, "chrome", None)),
            ("Chromium", getattr(browser_cookie3, "chromium", None)),
            ("LibreWolf", getattr(browser_cookie3, "librewolf", None)),
            ("Edge", getattr(browser_cookie3, "edge", None)),
            ("Vivaldi", getattr(browser_cookie3, "vivaldi", None)),
            ("Opera", getattr(browser_cookie3, "opera", None)),
        ]

        candidates: List[Tuple[str, str, int]] = []
        for browser_name, loader in browser_loaders:
            if loader is None:
                continue
            try:
                jar = loader(domain_name="animecix.tv")
                cookie_pairs = []
                priority = 0
                for c in jar:
                    if not c.name or c.value is None:
                        continue
                    cookie_pairs.append(f"{c.name}={c.value}")
                    lname = c.name.lower()
                    if "session" in lname or "remember_web" in lname:
                        priority += 10
                    elif "xsrf" in lname:
                        priority += 2
                if cookie_pairs:
                    candidates.append((browser_name, "; ".join(cookie_pairs), priority))
            except Exception as exc:
                logger.debug(f"Browser cookie read skipped for {browser_name}: {exc}")

        if not candidates:
            return (
                False,
                "Tarayıcılarda (Firefox/Brave/Chrome) kayıtlı AnimeciX oturumu bulunamadı. "
                "'Google ile Oturum Aç' butonuna tıklayıp giriş yapabilirsiniz.",
                None,
            )

        # Try candidates with session cookies first
        candidates.sort(key=lambda item: item[2], reverse=True)
        session, _ = _create_http_session()

        for browser_name, cookies_str, _prio in candidates:
            user_obj = self._verify_session_and_get_user(session, token="", cookies=cookies_str)
            if user_obj:
                account = self._build_account_record(
                    user_obj=user_obj,
                    fallback_email="",
                    token="",
                    cookies=cookies_str,
                    auth_type=f"browser_auto ({browser_name})",
                )
                watches, stats = self._fetch_profile_activity_and_stats(session, account)
                if not watches:
                    watches = self._fetch_remote_watches(session, account)
                lists = self._fetch_user_lists(session, account)
                account["recent_watches"] = watches
                account["stats"] = stats
                account["lists"] = lists
                self._merge_watches_into_local_progress(watches)
                self.save_account(account)
                return True, f"{browser_name} üzerinden otomatik giriş yapıldı: {account['display_name']}", account

        return (
            False,
            "Tarayıcıda oturum çerezi bulundu ancak süresi dolmuş veya henüz giriş yapılmamış.",
            None,
        )

    def _verify_session_and_get_user(
        self,
        session,
        token: str = "",
        cookies: str = "",
    ) -> Optional[Dict[str, Any]]:
        headers = _default_headers(token=token, cookies=cookies)
        me_urls = [
            f"{ANIMECHIX_BASE_URL}/secure/auth/me",
            f"{ANIMECHIX_BASE_URL}/api/v1/auth/me",
            f"{ANIMECHIX_BASE_URL}/secure/bootstrap-data",
        ]
        for url in me_urls:
            try:
                resp = session.get(url, headers=headers, timeout=12)
                if resp.status_code == 200:
                    extracted = self._extract_user_object(self._safe_json(resp))
                    if extracted:
                        return extracted
            except Exception as exc:
                logger.debug(f"AnimeciX session probe failed for {url}: {exc}")

        # Fallback: extract window.bootstrapData from AnimeciX homepage HTML
        try:
            html_headers = dict(headers)
            html_headers["Accept"] = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
            resp = session.get(f"{ANIMECHIX_BASE_URL}/", headers=html_headers, timeout=12)
            if resp.status_code == 200 and getattr(resp, "text", ""):
                match = re.search(r"window\.bootstrapData\s*=\s*(\{.*?\});", resp.text, re.S)
                if match:
                    data = json.loads(match.group(1))
                    extracted = self._extract_user_object(data)
                    if extracted:
                        return extracted
        except Exception as exc:
            logger.debug(f"AnimeciX HTML bootstrapData probe failed: {exc}")
        return None

    def save_account(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        self.db.set_config(ACCOUNT_CONFIG_KEY, account_data)
        return account_data

    def logout(self) -> None:
        self.db.set_config(ACCOUNT_CONFIG_KEY, None)

    def login_with_credentials(self, email: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        email = (email or "").strip()
        password = password or ""
        if not email or not password:
            return False, "E-posta ve şifre alanları boş bırakılamaz.", None

        session, _ = _create_http_session()
        login_urls = [
            f"{ANIMECHIX_BASE_URL}/secure/auth/login",
            f"{ANIMECHIX_BASE_URL}/api/v1/auth/login",
        ]
        payload = {
            "email": email,
            "password": password,
            "remember": True,
            "token_name": "animloid-desktop",
        }

        last_error = "AnimeciX sunucusuna bağlanılamadı."
        for url in login_urls:
            try:
                resp = session.post(
                    url,
                    json=payload,
                    headers=_default_headers(),
                    timeout=15,
                )
            except Exception as exc:
                last_error = f"Bağlantı hatası: {exc}"
                continue

            if resp.status_code in (403, 429):
                last_error = (
                    "AnimeciX güvenlik doğrulaması (Cloudflare) doğrudan girişi engelledi. "
                    "Lütfen 'Cookie / Token ile Aktar' sekmesini kullanın."
                )
                continue

            body = self._safe_json(resp)
            if resp.status_code in (401, 422):
                msg = self._extract_error_message(body) or "E-posta veya şifre hatalı."
                return False, msg, None

            if resp.status_code == 200 and isinstance(body, dict):
                user_obj = self._extract_user_object(body)
                token = (
                    body.get("access_token")
                    or body.get("token")
                    or (user_obj.get("access_token") if isinstance(user_obj, dict) else "")
                    or ""
                )
                cookies_str = self._serialize_cookies(getattr(resp, "cookies", None), getattr(session, "cookies", None))
                if user_obj or token or cookies_str:
                    account = self._build_account_record(
                        user_obj=user_obj or {},
                        fallback_email=email,
                        token=str(token or ""),
                        cookies=cookies_str,
                        auth_type="credentials",
                    )
                    watches, stats = self._fetch_profile_activity_and_stats(session, account)
                    if not watches:
                        watches = self._fetch_remote_watches(session, account)
                    lists = self._fetch_user_lists(session, account)
                    account["recent_watches"] = watches
                    account["stats"] = stats
                    account["lists"] = lists
                    self._merge_watches_into_local_progress(watches)
                    self.save_account(account)
                    return True, f"Hoş geldin, {account['display_name']}!", account

            last_error = f"Beklenmeyen yanıt ({resp.status_code}). Cookie / Token ile aktarmayı deneyebilirsiniz."

        return False, last_error, None

    def import_with_token_or_cookie(self, raw_input: str, fallback_username: str = "") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        raw = (raw_input or "").strip()
        if not raw:
            return False, "Lütfen tarayıcıdan kopyaladığınız Cookie veya Token bilgisini girin.", None

        token, cookies, parsed_user = self._parse_token_or_cookie(raw)
        session, _ = _create_http_session()

        user_obj = self._verify_session_and_get_user(session, token=token, cookies=cookies) or parsed_user or {}
        verified = bool(user_obj and (user_obj.get("id") or user_obj.get("email") or user_obj.get("username")))

        if not verified:
            return False, "Girilen Cookie/Token doğrulanamadı veya süresi dolmuş. Lütfen güncel bilgiyi yapıştırın.", None

        account = self._build_account_record(
            user_obj=user_obj,
            fallback_email=fallback_username,
            token=token,
            cookies=cookies,
            auth_type="token_cookie",
        )
        watches, stats = self._fetch_profile_activity_and_stats(session, account)
        if not watches:
            watches = self._fetch_remote_watches(session, account)
        lists = self._fetch_user_lists(session, account)
        account["recent_watches"] = watches
        account["stats"] = stats
        account["lists"] = lists
        self._merge_watches_into_local_progress(watches)
        self.save_account(account)
        return True, f"AnimeciX hesabı aktarıldı: {account['display_name']}", account

    def sync_account(self) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        account = self.get_account()
        if not account:
            return False, "Bağlı AnimeciX hesabı bulunamadı.", None

        session, _ = _create_http_session()
        token = account.get("token", "")
        cookies = account.get("cookies", "")

        # Refresh profile if possible
        for url in (f"{ANIMECHIX_BASE_URL}/secure/auth/me", f"{ANIMECHIX_BASE_URL}/api/v1/auth/me"):
            try:
                resp = session.get(url, headers=_default_headers(token=token, cookies=cookies), timeout=12)
                if resp.status_code == 200:
                    extracted = self._extract_user_object(self._safe_json(resp))
                    if extracted:
                        account = self._build_account_record(
                            user_obj=extracted,
                            fallback_email=account.get("email", ""),
                            token=token,
                            cookies=cookies,
                            auth_type=account.get("auth_type", "token_cookie"),
                        )
                        break
            except Exception:
                continue

        watches, stats = self._fetch_profile_activity_and_stats(session, account)
        if not watches:
            watches = self._fetch_remote_watches(session, account)
        lists = self._fetch_user_lists(session, account)
        if watches:
            account["recent_watches"] = watches
            self._merge_watches_into_local_progress(watches)
        if stats:
            account["stats"] = stats
        if lists is not None:
            account["lists"] = lists
        account["last_sync_at"] = datetime.now().isoformat()
        self.save_account(account)
        return (
            True,
            f"Senkronizasyon tamamlandı ({len(account.get('recent_watches', []))} izleme, {len(account.get('lists', []))} liste).",
            account,
        )

    def get_account_stats(self) -> Dict[str, int]:
        account = self.get_account()
        if not account:
            return {}
        stats = account.get("stats")
        return stats if isinstance(stats, dict) else {}

    def get_user_lists(self) -> List[Dict[str, Any]]:
        account = self.get_account()
        if not account:
            return []
        lists = account.get("lists")
        return lists if isinstance(lists, list) else []

    def get_recent_watches(self, limit: int = 0) -> List[Dict[str, Any]]:
        """Combine remote AnimeciX watches and local watch progress sorted by recency."""
        combined: Dict[str, Dict[str, Any]] = {}

        all_local = self.db.get_all_progress() or {}
        for slug, info in all_local.items():
            last_watched = int(info.get("last_watched") or 0)
            if last_watched <= 0 and not info.get("completed"):
                continue
            combined[str(slug)] = {
                "id": str(slug),
                "slug": str(slug),
                "title": info.get("title") or str(slug),
                "episode_number": last_watched or 1,
                "total_episodes": int(info.get("total_episodes") or 0),
                "watched_at": info.get("last_watched_at") or "",
                "source_label": "Yerel",
            }

        account = self.get_account()
        if account:
            for item in account.get("recent_watches", []):
                key = str(item.get("slug") or item.get("id") or item.get("title") or "")
                if not key:
                    continue
                if key not in combined:
                    combined[key] = {
                        "id": str(item.get("id") or key),
                        "slug": str(item.get("slug") or key),
                        "title": item.get("title") or key,
                        "episode_number": int(item.get("episode_number") or 1),
                        "total_episodes": int(item.get("total_episodes") or 0),
                        "watched_at": item.get("watched_at") or "",
                        "cover": item.get("cover"),
                        "source_label": "AnimeciX",
                    }
                else:
                    combined[key]["source_label"] = "AnimeciX + Yerel"
                    if item.get("cover") and not combined[key].get("cover"):
                        combined[key]["cover"] = item["cover"]

        entries = list(combined.values())
        entries.sort(key=lambda x: x.get("watched_at") or "", reverse=True)
        return entries[:limit] if limit and limit > 0 else entries

    def _fetch_profile_activity_and_stats(
        self, session, account: Dict[str, Any]
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        user_id = account.get("user_id") or ""
        if not user_id:
            return [], {}
        headers = _default_headers(token=account.get("token", ""), cookies=account.get("cookies", ""))
        try:
            resp = session.get(f"{ANIMECHIX_BASE_URL}/secure/user-profile/{user_id}", headers=headers, timeout=12)
            if resp.status_code != 200:
                return [], {}
            body = self._safe_json(resp)
            user = body.get("user") if isinstance(body, dict) else None
            if not isinstance(user, dict):
                return [], {}

            stats_raw = user.get("stats") if isinstance(user.get("stats"), dict) else {}
            stats = {
                "total_anime": int(stats_raw.get("totalAnimeCount") or stats_raw.get("totalAnime") or 0),
                "total_episodes": int(stats_raw.get("totalEpisodesCount") or stats_raw.get("totalEpisodes") or 0),
                "total_hours": int(stats_raw.get("totalHoursCount") or stats_raw.get("totalHours") or 0),
            }

            watches: List[Dict[str, Any]] = []
            seen_ids = set()

            # 1) Paginate /secure/history/continue?page=0,1,2... while has_more is True
            try:
                for page_num in range(40):
                    cont_resp = session.get(
                        f"{ANIMECHIX_BASE_URL}/secure/history/continue?page={page_num}&limit=50",
                        headers=headers,
                        timeout=12,
                    )
                    if cont_resp.status_code != 200:
                        break
                    cont_json = self._safe_json(cont_resp)
                    if not isinstance(cont_json, dict):
                        break
                    page_items = cont_json.get("items") or []
                    added_on_page = 0
                    for item in page_items:
                        if not isinstance(item, dict):
                            continue
                        t = item.get("title") if isinstance(item.get("title"), dict) else {}
                        item_id = t.get("id")
                        name = t.get("name") or t.get("title")
                        if not item_id or not name or str(item_id) in seen_ids:
                            continue
                        seen_ids.add(str(item_id))
                        added_on_page += 1
                        last = item.get("last") if isinstance(item.get("last"), dict) else {}
                        target = item.get("target") if isinstance(item.get("target"), dict) else {}
                        ep_num = int(last.get("episode_num") or target.get("episode_num") or 1)
                        raw_ts = last.get("watched_at")
                        watched_at = ""
                        if isinstance(raw_ts, (int, float)) and raw_ts > 0:
                            ts = raw_ts / 1000.0 if raw_ts > 1e12 else float(raw_ts)
                            try:
                                watched_at = datetime.fromtimestamp(ts).isoformat()
                            except Exception:
                                watched_at = ""
                        watches.append({
                            "id": str(item_id),
                            "slug": str(item_id),
                            "title": str(name),
                            "episode_number": ep_num,
                            "total_episodes": int(t.get("episode_count") or item.get("season_episode_count") or 0),
                            "watched_at": watched_at,
                            "cover": self._normalize_cover(t.get("poster") or target.get("poster")),
                            "source": "animecix",
                        })
                    if not cont_json.get("has_more") or added_on_page == 0:
                        break
            except Exception as exc:
                logger.debug(f"AnimeciX history/continue fetch failed: {exc}")

            # 2) Also merge user.lastActivity
            last_activity = user.get("lastActivity")
            if isinstance(last_activity, list):
                for entry in last_activity:
                    if not isinstance(entry, dict):
                        continue
                    item_id = entry.get("id")
                    name = entry.get("name") or entry.get("title")
                    if not item_id or not name or str(item_id) in seen_ids:
                        continue
                    seen_ids.add(str(item_id))
                    videos = entry.get("videos") if isinstance(entry.get("videos"), list) else []
                    first_vid = videos[0] if videos and isinstance(videos[0], dict) else {}
                    ep_num = int(first_vid.get("episode_num") or entry.get("episode_number") or 1)
                    raw_date = entry.get("date")
                    watched_at = ""
                    if isinstance(raw_date, (int, float)) and raw_date > 0:
                        ts = raw_date / 1000.0 if raw_date > 1e12 else float(raw_date)
                        try:
                            watched_at = datetime.fromtimestamp(ts).isoformat()
                        except Exception:
                            watched_at = ""
                    if not watched_at:
                        watched_at = str(first_vid.get("updated_at") or entry.get("updated_at") or "")
                    cover = self._normalize_cover(entry.get("poster") or entry.get("backdrop"))
                    watches.append({
                        "id": str(item_id),
                        "slug": str(item_id),
                        "title": str(name),
                        "episode_number": ep_num,
                        "total_episodes": int(entry.get("episode_count") or 0),
                        "watched_at": watched_at,
                        "cover": cover,
                        "source": "animecix",
                    })
            return watches, stats
        except Exception as exc:
            logger.debug(f"AnimeciX profile activity/stats fetch failed: {exc}")
            return [], {}

    @staticmethod
    def _normalize_cover(cover: Any) -> Optional[str]:
        if not cover or not isinstance(cover, str):
            return None
        cover = cover.strip()
        if not cover:
            return None
        if cover.startswith("//"):
            return f"https:{cover}"
        if not cover.startswith(("http://", "https://")):
            return f"{ANIMECHIX_BASE_URL}/{cover.lstrip('/')}"
        return cover

    def _fetch_remote_watches(self, session, account: Dict[str, Any]) -> List[Dict[str, Any]]:
        token = account.get("token", "")
        cookies = account.get("cookies", "")
        user_id = account.get("user_id") or ""
        headers = _default_headers(token=token, cookies=cookies)

        candidate_urls = [
            f"{ANIMECHIX_BASE_URL}/secure/watch-history?perPage=30",
            f"{ANIMECHIX_BASE_URL}/secure/episode-watches?perPage=30",
            f"{ANIMECHIX_BASE_URL}/secure/user-profile/watch-history",
            f"{ANIMECHIX_BASE_URL}/secure/titles/watch-history",
        ]
        if user_id:
            candidate_urls.insert(0, f"{ANIMECHIX_BASE_URL}/secure/user-profile/{user_id}/watch-history")
            candidate_urls.insert(1, f"{ANIMECHIX_BASE_URL}/secure/users/{user_id}/watch-history")

        watches: List[Dict[str, Any]] = []
        for url in candidate_urls:
            try:
                resp = session.get(url, headers=headers, timeout=12)
                if resp.status_code != 200:
                    continue
                data = self._safe_json(resp)
                parsed = self._parse_watch_items(data)
                if parsed:
                    watches.extend(parsed)
                    break
            except Exception:
                continue

        # Deduplicate while preserving order
        seen = set()
        unique: List[Dict[str, Any]] = []
        for item in watches:
            key = str(item.get("id") or item.get("slug") or item.get("title"))
            if key and key not in seen:
                seen.add(key)
                unique.append(item)
        return unique[:30]

    def _fetch_user_lists(self, session, account: Dict[str, Any]) -> List[Dict[str, Any]]:
        token = account.get("token", "")
        cookies = account.get("cookies", "")
        user_id = account.get("user_id") or ""
        headers = _default_headers(token=token, cookies=cookies)

        candidate_urls = [
            f"{ANIMECHIX_BASE_URL}/secure/lists?perPage=50",
            f"{ANIMECHIX_BASE_URL}/secure/watchlist?perPage=50",
        ]
        if user_id:
            candidate_urls.insert(0, f"{ANIMECHIX_BASE_URL}/secure/user-profile/{user_id}/lists?perPage=50")
            candidate_urls.insert(1, f"{ANIMECHIX_BASE_URL}/secure/lists?userId={user_id}&perPage=50")

        raw_lists: List[Dict[str, Any]] = []
        for url in candidate_urls:
            try:
                resp = session.get(url, headers=headers, timeout=12)
                if resp.status_code != 200:
                    continue
                data = self._safe_json(resp)
                rows = self._extract_collection(data)
                if rows:
                    raw_lists = rows
                    break
            except Exception:
                continue

        if not raw_lists:
            return []

        def resolve_list(entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            list_id = entry.get("id")
            list_name = entry.get("name") or entry.get("title") or "Liste"
            # Some endpoints return items directly; otherwise fetch list detail
            embedded = self._extract_collection(entry.get("items")) if isinstance(entry.get("items"), (dict, list)) else []
            items = self._parse_title_items(embedded)
            if not items and list_id:
                try:
                    detail_resp = session.get(
                        f"{ANIMECHIX_BASE_URL}/secure/lists/{list_id}?perPage=100",
                        headers=headers,
                        timeout=12,
                    )
                    if detail_resp.status_code == 200:
                        detail_json = self._safe_json(detail_resp)
                        items_container = detail_json.get("items") if isinstance(detail_json, dict) else detail_json
                        items = self._parse_title_items(self._extract_collection(items_container or detail_json))
                except Exception:
                    pass
            return {
                "id": str(list_id or list_name),
                "name": str(list_name),
                "description": str(entry.get("description") or ""),
                "items_count": int(entry.get("items_count") or len(items)),
                "items": items,
            }

        results: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=min(4, max(1, len(raw_lists)))) as pool:
            for resolved in pool.map(resolve_list, raw_lists[:20]):
                if resolved:
                    results.append(resolved)
        return results

    def _merge_watches_into_local_progress(self, watches: List[Dict[str, Any]]) -> None:
        if not watches:
            return
        existing = self.db.get_all_progress() or {}
        for item in watches:
            slug = str(item.get("slug") or item.get("id") or "").strip()
            title = str(item.get("title") or "").strip()
            ep_num = int(item.get("episode_number") or 1)
            total_eps = int(item.get("total_episodes") or 0)
            watched_at = item.get("watched_at") or datetime.now().isoformat()
            if not slug or not title:
                continue
            current = existing.get(slug)
            if current and int(current.get("last_watched") or 0) >= ep_num:
                continue
            completed = list(range(1, ep_num + 1)) if ep_num > 0 else []
            self.db.save_progress(
                slug=slug,
                title=title,
                last_watched=ep_num,
                total_episodes=total_eps,
                completed=completed,
                last_watched_at=watched_at,
            )

    @staticmethod
    def _safe_json(resp) -> Any:
        try:
            return resp.json()
        except Exception:
            try:
                return json.loads(resp.text)
            except Exception:
                return None

    @staticmethod
    def _extract_error_message(body: Any) -> str:
        if not isinstance(body, dict):
            return ""
        if body.get("message"):
            return str(body["message"])
        errors = body.get("errors")
        if isinstance(errors, dict):
            for val in errors.values():
                if isinstance(val, list) and val:
                    return str(val[0])
                if isinstance(val, str):
                    return val
        return ""

    @staticmethod
    def _extract_user_object(data: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(data, dict):
            return None
        for key in ("user", "data"):
            candidate = data.get(key)
            if isinstance(candidate, dict) and (
                candidate.get("id") or candidate.get("email") or candidate.get("username") or candidate.get("display_name")
            ):
                return candidate
        bootstrap = data.get("bootstrapData")
        if isinstance(bootstrap, dict) and isinstance(bootstrap.get("user"), dict):
            return bootstrap["user"]
        if data.get("id") or data.get("email") or data.get("username"):
            return data
        return None

    @staticmethod
    def _serialize_cookies(resp_cookies, session_cookies) -> str:
        pairs = []
        for jar in (session_cookies, resp_cookies):
            if jar is None:
                continue
            try:
                items = jar.items() if hasattr(jar, "items") else []
                for k, v in items:
                    pairs.append(f"{k}={v}")
            except Exception:
                continue
        # Preserve order, deduplicate keys
        dedup = {}
        for item in pairs:
            if "=" in item:
                k, v = item.split("=", 1)
                dedup[k] = v
        return "; ".join(f"{k}={v}" for k, v in dedup.items())

    @staticmethod
    def _parse_token_or_cookie(raw: str) -> Tuple[str, str, Optional[Dict[str, Any]]]:
        if raw.startswith("{"):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    token = str(parsed.get("access_token") or parsed.get("token") or "")
                    cookies = str(parsed.get("cookies") or parsed.get("cookie") or "")
                    user = parsed.get("user") if isinstance(parsed.get("user"), dict) else None
                    return token, cookies, user
            except Exception:
                pass

        if raw.lower().startswith("bearer "):
            return raw[7:].strip(), "", None

        # Cookie header strings contain key=val pairs separated by ';'
        if "=" in raw and (";" in raw or "session" in raw.lower() or "xsrf" in raw.lower()):
            return "", raw, None

        return raw, "", None

    @staticmethod
    def _build_account_record(
        user_obj: Dict[str, Any],
        fallback_email: str,
        token: str,
        cookies: str,
        auth_type: str,
    ) -> Dict[str, Any]:
        username = (
            user_obj.get("username")
            or user_obj.get("display_name")
            or user_obj.get("name")
            or (fallback_email.split("@")[0] if "@" in fallback_email else fallback_email)
            or "AnimeciX Kullanıcısı"
        )
        email = user_obj.get("email") or fallback_email or ""
        avatar = user_obj.get("avatar") or user_obj.get("avatar_url") or ""
        if avatar and avatar.startswith("/"):
            avatar = f"{ANIMECHIX_BASE_URL}{avatar}"
        return {
            "user_id": str(user_obj.get("id") or ""),
            "username": str(username),
            "display_name": str(user_obj.get("display_name") or username),
            "email": str(email),
            "avatar_url": str(avatar),
            "token": token,
            "cookies": cookies,
            "auth_type": auth_type,
            "last_sync_at": datetime.now().isoformat(),
            "recent_watches": [],
            "lists": [],
            "stats": {},
        }

    @staticmethod
    def _extract_collection(data: Any) -> List[Dict[str, Any]]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if not isinstance(data, dict):
            return []
        for key in ("pagination", "items", "history", "lists", "data", "results"):
            val = data.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
            if isinstance(val, dict):
                nested = val.get("data")
                if isinstance(nested, list):
                    return [x for x in nested if isinstance(x, dict)]
        return []

    @classmethod
    def _parse_title_items(cls, raw_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        parsed: List[Dict[str, Any]] = []
        for entry in raw_items:
            title_obj = entry.get("title") if isinstance(entry.get("title"), dict) else entry
            name = title_obj.get("name") or title_obj.get("title") or entry.get("name") or ""
            item_id = title_obj.get("id") or entry.get("title_id") or entry.get("id")
            if not name or not item_id:
                continue
            cover = cls._normalize_cover(
                title_obj.get("poster")
                or title_obj.get("poster_url")
                or title_obj.get("image")
                or entry.get("poster")
            )
            parsed.append({
                "id": str(item_id),
                "slug": str(item_id),
                "title": str(name),
                "name": str(name),
                "cover": cover,
                "year": title_obj.get("year"),
                "type": title_obj.get("title_type") or title_obj.get("type") or "series",
                "playable": bool(title_obj.get("episode_count", 1)),
                "source": "animecix",
            })
        return parsed

    @classmethod
    def _parse_watch_items(cls, data: Any) -> List[Dict[str, Any]]:
        raw_items = cls._extract_collection(data)
        if not raw_items:
            return []

        parsed: List[Dict[str, Any]] = []
        for entry in raw_items:
            title_obj = entry.get("title") if isinstance(entry.get("title"), dict) else entry
            name = (
                title_obj.get("name")
                or title_obj.get("title")
                or entry.get("name")
                or ""
            )
            item_id = title_obj.get("id") or entry.get("title_id") or entry.get("id")
            if not name or not item_id:
                continue
            ep_raw = entry.get("episode_number") or entry.get("episode") or 1
            if isinstance(ep_raw, dict):
                ep_raw = ep_raw.get("episode_number") or ep_raw.get("number") or 1
            try:
                ep_num = int(re.sub(r"[^\d]", "", str(ep_raw)) or 1)
            except Exception:
                ep_num = 1
            cover = cls._normalize_cover(
                title_obj.get("poster")
                or title_obj.get("poster_url")
                or title_obj.get("image")
                or entry.get("poster")
            )
            parsed.append({
                "id": str(item_id),
                "slug": str(item_id),
                "title": str(name),
                "episode_number": ep_num,
                "total_episodes": int(title_obj.get("episode_count") or 0),
                "watched_at": str(entry.get("updated_at") or entry.get("created_at") or ""),
                "cover": cover,
                "source": "animecix",
            })
        return parsed


animecix_account = AnimecixAccountService()
