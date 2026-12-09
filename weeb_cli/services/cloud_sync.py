"""Free, permanent cloud backup & recovery (GitHub Secret Gist, AniList, Portable JSON)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

from weeb_cli.services.database import db

GIST_FILENAME = "animloid-cloud-backup.json"
GIST_TOKEN_KEY = "cloud_github_token"
GIST_ID_KEY = "cloud_github_gist_id"
CLOUD_LAST_SYNC_KEY = "cloud_last_sync_at"
CLOUD_AUTO_SYNC_KEY = "cloud_auto_sync"
def _ssl_verify():
    """Return certifi CA bundle path when available (fixes PyInstaller SSL verification)."""
    try:
        import certifi
        ca_path = certifi.where()
        if ca_path and Path(ca_path).exists():
            return ca_path
    except Exception:
        pass
    return True

SYNCED_CONFIG_KEYS = (
    "theme",
    "language",
    "scraping_source",
    "discord_rpc_enabled",
    "max_concurrent_downloads",
    "animecix_account",
)


class CloudSyncService:
    """Persist and recover user progress, lists, and account data in free cloud storage."""

    def __init__(self, database=None):
        self._db = database

    @property
    def db(self):
        return self._db if self._db is not None else db

    def build_backup_payload(self, include_account: bool = True) -> Dict[str, Any]:
        progress = self.db.get_all_progress() or {}
        all_cfg = self.db.get_all_config() or {}
        settings = {}
        for key in SYNCED_CONFIG_KEYS:
            if key == "animecix_account" and not include_account:
                continue
            if key in all_cfg and all_cfg[key] is not None:
                settings[key] = all_cfg[key]

        return {
            "schema_version": 1,
            "exported_at": datetime.now().isoformat(),
            "progress": progress,
            "settings": settings,
        }

    def apply_backup_payload(self, payload: Dict[str, Any]) -> Tuple[int, int]:
        if not isinstance(payload, dict):
            raise ValueError("Geçersiz yedek dosyası formatı.")

        progress = payload.get("progress") or {}
        existing_progress = self.db.get_all_progress() or {}
        restored_progress = 0
        if isinstance(progress, dict):
            for slug, info in progress.items():
                if not isinstance(info, dict):
                    continue
                cur = existing_progress.get(slug)
                new_completed = sorted(set(info.get("completed") or []))
                if cur:
                    merged_completed = sorted(set(cur.get("completed") or []) | set(new_completed))
                    last_watched = max(int(cur.get("last_watched") or 0), int(info.get("last_watched") or 0))
                    total_eps = max(int(cur.get("total_episodes") or 0), int(info.get("total_episodes") or 0))
                    title = info.get("title") or cur.get("title") or slug
                    watched_at = max(str(cur.get("last_watched_at") or ""), str(info.get("last_watched_at") or ""))
                else:
                    merged_completed = new_completed
                    last_watched = int(info.get("last_watched") or 0)
                    total_eps = int(info.get("total_episodes") or 0)
                    title = info.get("title") or slug
                    watched_at = info.get("last_watched_at")

                self.db.save_progress(slug, title, last_watched, total_eps, merged_completed, watched_at)
                restored_progress += 1

        settings = payload.get("settings") or {}
        restored_settings = 0
        if isinstance(settings, dict):
            for key in SYNCED_CONFIG_KEYS:
                if key in settings and settings[key] is not None:
                    self.db.set_config(key, settings[key])
                    restored_settings += 1

        return restored_progress, restored_settings

    def export_json_file(self, dest_path: str) -> Tuple[bool, str]:
        try:
            payload = self.build_backup_payload(include_account=True)
            Path(dest_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return True, f"Taşınabilir yedek kaydedildi ({len(payload['progress'])} anime)."
        except Exception as exc:
            return False, f"Yedekleme hatası: {exc}"

    def import_json_file(self, src_path: str) -> Tuple[bool, str]:
        try:
            raw = Path(src_path).read_text(encoding="utf-8")
            payload = json.loads(raw)
            p_count, s_count = self.apply_backup_payload(payload)
            return True, f"Geri yüklendi: {p_count} anime geçmişi, {s_count} ayar."
        except Exception as exc:
            return False, f"Geri yükleme hatası: {exc}"

    def get_github_config(self) -> Dict[str, Any]:
        return {
            "token": self.db.get_config(GIST_TOKEN_KEY) or "",
            "gist_id": self.db.get_config(GIST_ID_KEY) or "",
            "last_sync_at": self.db.get_config(CLOUD_LAST_SYNC_KEY) or "",
            "auto_sync": bool(self.db.get_config(CLOUD_AUTO_SYNC_KEY, False)),
        }

    def save_github_config(self, token: str, gist_id: str = "", auto_sync: bool = False) -> None:
        self.db.set_config(GIST_TOKEN_KEY, token.strip())
        if gist_id.strip():
            self.db.set_config(GIST_ID_KEY, gist_id.strip())
        self.db.set_config(CLOUD_AUTO_SYNC_KEY, bool(auto_sync))

    @staticmethod
    def get_github_new_token_url() -> str:
        return "https://github.com/settings/tokens/new?scopes=gist&description=AnimLoid+Cloud+Backup"

    def auto_connect_and_sync_github(self, token: str) -> Tuple[bool, str, str]:
        """Save GitHub token, enable auto-sync, merge any existing Gist backup, and upload."""
        tok = (token or "").strip()
        if not tok:
            return False, "Geçerli bir GitHub token bulunamadı.", ""
        self.save_github_config(tok, self.db.get_config(GIST_ID_KEY) or "", auto_sync=True)
        # Try restoring/merging existing cloud backup first so nothing is overwritten
        self.restore_from_github_gist(token=tok)
        return self.backup_to_github_gist(token=tok)

    def start_github_device_flow(self, client_id: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        cid = (client_id or self.db.get_config("cloud_github_client_id") or "").strip()
        if not cid:
            return False, "GitHub OAuth App Client ID tanımlı değil.", None
        try:
            resp = requests.post(
                "https://github.com/login/device/code",
                headers={"Accept": "application/json"},
                data={"client_id": cid, "scope": "gist"},
                timeout=12,
                verify=_ssl_verify(),
            )
            if resp.status_code != 200:
                return False, f"GitHub Device Flow başlatılamadı ({resp.status_code}).", None
            data = resp.json()
            if not data.get("device_code") or not data.get("user_code"):
                return False, data.get("error_description") or "Geçersiz GitHub yanıtı.", None
            return True, "Kod hazır.", data
        except Exception as exc:
            return False, f"Bağlantı hatası: {exc}", None

    def poll_github_device_token(self, device_code: str, client_id: Optional[str] = None) -> Tuple[str, str]:
        cid = (client_id or self.db.get_config("cloud_github_client_id") or "").strip()
        try:
            resp = requests.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "client_id": cid,
                    "device_code": device_code,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
                timeout=12,
                verify=_ssl_verify(),
            )
            data = resp.json()
            if data.get("access_token"):
                tok = str(data["access_token"])
                self.db.set_config(GIST_TOKEN_KEY, tok)
                return "authorized", tok
            err = data.get("error") or ""
            if err == "authorization_pending":
                return "pending", ""
            if err == "slow_down":
                return "slow_down", ""
            if err in ("expired_token", "access_denied"):
                return "expired", data.get("error_description") or "Oturum süresi doldu veya iptal edildi."
            return "error", data.get("error_description") or err or "Bilinmeyen hata."
        except Exception as exc:
            return "error", str(exc)

    def backup_to_github_gist(self, token: Optional[str] = None, gist_id: Optional[str] = None) -> Tuple[bool, str, str]:
        cfg = self.get_github_config()
        tok = (token if token is not None else cfg["token"]).strip()
        gid = (gist_id if gist_id is not None else cfg["gist_id"]).strip()
        if not tok:
            return False, "GitHub Personal Access Token (gist yetkili) gerekli.", gid

        headers = {
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
        }
        payload = self.build_backup_payload(include_account=True)
        body = {
            "description": "AnimLoid Kalıcı Bulut Yedeği (Otomatik)",
            "public": False,
            "files": {
                GIST_FILENAME: {
                    "content": json.dumps(payload, ensure_ascii=False, indent=2),
                }
            },
        }

        try:
            if not gid:
                gid = self._find_existing_backup_gist(headers) or ""

            if gid:
                resp = requests.patch(
                    f"https://api.github.com/gists/{gid}",
                    headers=headers,
                    json=body,
                    timeout=15,
                    verify=_ssl_verify(),
                )
                if resp.status_code == 404:
                    resp = requests.post(
                        "https://api.github.com/gists",
                        headers=headers,
                        json=body,
                        timeout=15,
                        verify=_ssl_verify(),
                    )
            else:
                resp = requests.post(
                    "https://api.github.com/gists",
                    headers=headers,
                    json=body,
                    timeout=15,
                    verify=_ssl_verify(),
                )

            if resp.status_code not in (200, 201):
                return False, f"GitHub Gist hatası ({resp.status_code}): Token veya 'gist' yetkisini kontrol edin.", gid

            data = resp.json()
            new_gid = str(data.get("id") or gid)
            now_iso = datetime.now().isoformat()
            self.db.set_config(GIST_TOKEN_KEY, tok)
            self.db.set_config(GIST_ID_KEY, new_gid)
            self.db.set_config(CLOUD_LAST_SYNC_KEY, now_iso)
            return True, f"Bulut yedeği güncellendi ({len(payload['progress'])} anime).", new_gid
        except Exception as exc:
            return False, f"Bulut yedekleme bağlantı hatası: {exc}", gid

    def restore_from_github_gist(self, token: Optional[str] = None, gist_id: Optional[str] = None) -> Tuple[bool, str]:
        cfg = self.get_github_config()
        tok = (token if token is not None else cfg["token"]).strip()
        gid = (gist_id if gist_id is not None else cfg["gist_id"]).strip()
        if not tok and not gid:
            return False, "Geri yüklemek için GitHub Token veya Gist ID girin."

        headers = {"Accept": "application/vnd.github+json"}
        if tok:
            headers["Authorization"] = f"Bearer {tok}"

        try:
            if not gid and tok:
                gid = self._find_existing_backup_gist(headers) or ""
            if not gid:
                return False, "Bu hesapta kayıtlı 'animloid-cloud-backup.json' Gist yedeği bulunamadı."

            resp = requests.get(
                f"https://api.github.com/gists/{gid}",
                headers=headers,
                timeout=15,
                verify=_ssl_verify(),
            )
            if resp.status_code != 200:
                return False, f"Gist okunamadı ({resp.status_code})."

            gist_data = resp.json()
            file_entry = (gist_data.get("files") or {}).get(GIST_FILENAME)
            if not file_entry or not file_entry.get("content"):
                return False, f"Gist içinde '{GIST_FILENAME}' bulunamadı."

            payload = json.loads(file_entry["content"])
            p_count, s_count = self.apply_backup_payload(payload)
            if tok:
                self.db.set_config(GIST_TOKEN_KEY, tok)
            self.db.set_config(GIST_ID_KEY, gid)
            self.db.set_config(CLOUD_LAST_SYNC_KEY, datetime.now().isoformat())
            return True, f"Buluttan geri yüklendi: {p_count} anime geçmişi, {s_count} ayar!"
        except Exception as exc:
            return False, f"Buluttan geri yükleme hatası: {exc}"

    def _find_existing_backup_gist(self, headers: Dict[str, str]) -> Optional[str]:
        try:
            resp = requests.get(
                "https://api.github.com/gists?per_page=30",
                headers=headers,
                timeout=12,
                verify=_ssl_verify(),
            )
            if resp.status_code != 200:
                return None
            for g in resp.json():
                if GIST_FILENAME in (g.get("files") or {}):
                    return str(g.get("id"))
        except Exception:
            pass
        return None

    def restore_from_anilist(self) -> Tuple[bool, str]:
        from weeb_cli.services.tracker import anilist_tracker

        if not anilist_tracker.is_authenticated():
            return False, "Önce AniList hesabınızı bağlayın."

        user_id = anilist_tracker.user_id
        if not user_id:
            viewer = anilist_tracker._get_viewer()
            if viewer and viewer.get("id"):
                user_id = str(viewer["id"])
                self.db.set_config("anilist_user_id", user_id)
        if not user_id:
            return False, "AniList kullanıcı kimliği alınamadı."

        query = """
        query ($userId: Int) {
            MediaListCollection(userId: $userId, type: ANIME) {
                lists {
                    entries {
                        progress
                        updatedAt
                        media {
                            id
                            episodes
                            title { romaji english }
                        }
                    }
                }
            }
        }
        """
        data = anilist_tracker._graphql(query, {"userId": int(user_id)})
        if not data or not data.get("MediaListCollection"):
            return False, "AniList listesi çekilemedi."

        existing = self.db.get_all_progress() or {}
        restored = 0
        for lst in data["MediaListCollection"].get("lists", []):
            for entry in lst.get("entries", []):
                media = entry.get("media") or {}
                title_obj = media.get("title") or {}
                title = title_obj.get("english") or title_obj.get("romaji")
                ep_prog = int(entry.get("progress") or 0)
                if not title or ep_prog <= 0:
                    continue
                slug = f"anilist-{media.get('id')}"
                total_eps = int(media.get("episodes") or 0)
                cur = existing.get(slug)
                if cur and int(cur.get("last_watched") or 0) >= ep_prog:
                    continue
                completed = list(range(1, ep_prog + 1))
                ts = entry.get("updatedAt")
                watched_at = datetime.fromtimestamp(ts).isoformat() if ts else datetime.now().isoformat()
                self.db.save_progress(slug, title, ep_prog, total_eps, completed, watched_at)
                restored += 1
        return True, f"AniList bulutundan {restored} anime geçmişi geri yüklendi."


cloud_sync = CloudSyncService()
