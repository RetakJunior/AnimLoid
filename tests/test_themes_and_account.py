"""Tests for 5-theme stylesheet system, logo asset, DB pooling, and AnimeciX account."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from weeb_cli.gui.styles import DEFAULT_THEME, THEME_OPTIONS, THEMES, build_stylesheet
from weeb_cli.gui.workers import ImageLoaderWorker, is_worker_running
from weeb_cli.services.animecix_account import AnimecixAccountService
from weeb_cli.services.cloud_sync import CloudSyncService
from weeb_cli.services.database import Database


class _FakeResponse:
    def __init__(self, status_code=200, json_data=None, cookies=None):
        self.status_code = status_code
        self._json = json_data or {}
        self.cookies = cookies or {}
        self.text = ""

    def json(self):
        return self._json


class TestThemeSystem(unittest.TestCase):
    def test_all_five_themes_available_and_orange_default(self):
        keys = [k for k, _ in THEME_OPTIONS]
        self.assertEqual(DEFAULT_THEME, "orange_black")
        self.assertEqual(
            keys,
            ["orange_black", "yellow_black", "light", "dark", "blue_black"],
        )
        for key in keys:
            self.assertIn(key, THEMES)
            qss = build_stylesheet(key)
            self.assertIn("QMainWindow", qss)
            self.assertIn("QFrame#ProfileCard", qss)
            self.assertNotIn("{t[", qss)

    def test_logo_asset_exists(self):
        root = Path(__file__).resolve().parent.parent
        pkg_logo = root / "weeb_cli" / "assets" / "animloid-avatar.jpeg"
        docs_logo = root / "docs" / "assets" / "animloid-avatar.jpeg"
        self.assertTrue(pkg_logo.exists())
        self.assertTrue(docs_logo.exists())
        self.assertEqual(pkg_logo.read_bytes(), docs_logo.read_bytes())

    def test_is_worker_running_handles_deleted_qt_wrapper(self):
        deleted_worker = MagicMock()
        deleted_worker.isRunning.side_effect = RuntimeError("wrapped C/C++ object has been deleted")
        self.assertFalse(is_worker_running(None))
        self.assertFalse(is_worker_running(deleted_worker))


class TestDatabaseAndAnimecixAccount(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_weeb.db"
        self.db = Database.__new__(Database)
        self.db.db_path = self.db_path
        import threading
        self.db._local = threading.local()
        self.db._connections = set()
        self.db._conn_lock = threading.Lock()
        self.db._init_db()

    def tearDown(self):
        self.db.close_all_connections()
        self.tmp.cleanup()

    def test_db_persists_config_and_backup(self):
        self.db.set_config("theme", "yellow_black")
        self.assertEqual(self.db.get_config("theme"), "yellow_black")

        backup_file = Path(self.tmp.name) / "backup.db"
        self.assertTrue(self.db.backup_database(backup_file))
        self.assertTrue(backup_file.exists())

    def test_login_persists_account_and_merges_watches(self):
        fake_session = MagicMock()
        fake_session.cookies = {"animecix_session": "abc123"}

        def fake_post(url, json=None, headers=None, timeout=15):
            return _FakeResponse(
                200,
                {
                    "access_token": "tok_xyz",
                    "user": {
                        "id": 42,
                        "username": "otaku_tr",
                        "display_name": "Otaku TR",
                        "email": "otaku@example.com",
                    },
                },
            )

        def fake_get(url, headers=None, timeout=12):
            return _FakeResponse(
                200,
                {
                    "items": [
                        {
                            "title_id": 999,
                            "episode_number": 5,
                            "updated_at": "2026-12-09T18:00:00",
                            "title": {"id": 999, "name": "Solo Leveling", "episode_count": 12},
                        }
                    ]
                },
            )

        fake_session.post.side_effect = fake_post
        fake_session.get.side_effect = fake_get

        svc = AnimecixAccountService(database=self.db)
        with patch("weeb_cli.services.animecix_account._create_http_session", return_value=(fake_session, True)):
            ok, _msg, account = svc.login_with_credentials("otaku@example.com", "secret")

        self.assertTrue(ok)
        self.assertEqual(account["username"], "otaku_tr")

        # New service instance reading from same DB remembers session
        svc2 = AnimecixAccountService(database=self.db)
        self.assertTrue(svc2.is_logged_in())
        self.assertEqual(svc2.get_account()["token"], "tok_xyz")

        # Merged into local progress & recent watches
        prog = self.db.get_progress("999")
        self.assertEqual(prog["last_watched"], 5)
        recent = svc2.get_recent_watches(limit=5)
        self.assertEqual(recent[0]["title"], "Solo Leveling")

        # Logout clears account but preserves local progress
        svc2.logout()
        self.assertFalse(svc2.is_logged_in())
        self.assertEqual(self.db.get_progress("999")["last_watched"], 5)

    def test_import_with_cookie_or_token(self):
        fake_session = MagicMock()
        fake_session.get.side_effect = [
            _FakeResponse(200, {"user": {"id": 7, "username": "cix_user", "email": "cix@example.com"}}),
            _FakeResponse(200, {"items": []}),
        ]

        svc = AnimecixAccountService(database=self.db)
        with patch("weeb_cli.services.animecix_account._create_http_session", return_value=(fake_session, True)):
            ok, _msg, account = svc.import_with_token_or_cookie("animecix_session=xyz; XSRF-TOKEN=123")

        self.assertTrue(ok)
        self.assertEqual(account["username"], "cix_user")
        self.assertEqual(account["cookies"], "animecix_session=xyz; XSRF-TOKEN=123")

    def test_auto_import_from_browser(self):
        fake_cookie_1 = MagicMock()
        fake_cookie_1.name = "animecix_session"
        fake_cookie_1.value = "sess_val"
        fake_cookie_2 = MagicMock()
        fake_cookie_2.name = "XSRF-TOKEN"
        fake_cookie_2.value = "xsrf_val"

        fake_bc3 = MagicMock()
        fake_bc3.firefox.return_value = [fake_cookie_1, fake_cookie_2]
        fake_bc3.brave.side_effect = RuntimeError("not installed")
        fake_bc3.chrome.side_effect = RuntimeError("not installed")
        fake_bc3.chromium.side_effect = RuntimeError("not installed")
        fake_bc3.librewolf.side_effect = RuntimeError("not installed")
        fake_bc3.edge.side_effect = RuntimeError("not installed")
        fake_bc3.vivaldi.side_effect = RuntimeError("not installed")
        fake_bc3.opera.side_effect = RuntimeError("not installed")

        fake_session = MagicMock()
        fake_session.get.side_effect = [
            _FakeResponse(200, {"user": {"id": 99, "username": "auto_otaku", "email": "auto@example.com"}}),
            _FakeResponse(200, {"items": []}),
        ]

        svc = AnimecixAccountService(database=self.db)
        with patch.dict("sys.modules", {"browser_cookie3": fake_bc3}), patch(
            "weeb_cli.services.animecix_account._create_http_session", return_value=(fake_session, True)
        ):
            ok, msg, account = svc.auto_import_from_browser()

        self.assertTrue(ok)
        self.assertIn("Firefox", msg)
        self.assertEqual(account["username"], "auto_otaku")
        self.assertIn("animecix_session=sess_val", account["cookies"])
        self.assertTrue(svc.is_logged_in())

    def test_animecix_pagination_watches_and_lists(self):
        fake_session = MagicMock()

        def fake_get(url, headers=None, timeout=12):
            if "watch-history" in url:
                return _FakeResponse(
                    200,
                    {
                        "pagination": {
                            "data": [
                                {
                                    "title_id": 501,
                                    "episode_number": 12,
                                    "updated_at": "2026-12-09T20:00:00",
                                    "title": {"id": 501, "name": "Bleach", "episode_count": 366},
                                }
                            ]
                        }
                    },
                )
            if "/lists/" in url:
                return _FakeResponse(
                    200,
                    {
                        "items": {
                            "data": [
                                {"id": 777, "name": "Frieren", "year": 2023, "episode_count": 28}
                            ]
                        }
                    },
                )
            if "lists" in url:
                return _FakeResponse(
                    200,
                    {
                        "pagination": {
                            "data": [
                                {"id": 10, "name": "Favorilerim", "items_count": 1}
                            ]
                        }
                    },
                )
            return _FakeResponse(404, {})

        fake_session.get.side_effect = fake_get
        svc = AnimecixAccountService(database=self.db)
        svc.save_account({"user_id": "42", "username": "devil", "token": "tok", "cookies": ""})
        with patch("weeb_cli.services.animecix_account._create_http_session", return_value=(fake_session, True)):
            ok, _msg, account = svc.sync_account()

        self.assertTrue(ok)
        self.assertEqual(len(account["recent_watches"]), 1)
        self.assertEqual(account["recent_watches"][0]["title"], "Bleach")
        lists = svc.get_user_lists()
        self.assertEqual(len(lists), 1)
        self.assertEqual(lists[0]["name"], "Favorilerim")
        self.assertEqual(lists[0]["items"][0]["title"], "Frieren")

    def test_profile_last_activity_stats_and_image_url_normalisation(self):
        self.assertEqual(
            ImageLoaderWorker._normalise_url("https://image.tmdb.org/t/p/original/abc.jpg"),
            "https://image.tmdb.org/t/p/w342/abc.jpg",
        )
        self.assertEqual(
            ImageLoaderWorker._normalise_url("storage/posters/test.jpg"),
            "https://animecix.tv/storage/posters/test.jpg",
        )

        fake_session = MagicMock()

        def fake_get(url, headers=None, timeout=12):
            if "/secure/user-profile/42/lists" in url:
                return _FakeResponse(200, {"pagination": {"data": []}})
            if "/secure/user-profile/42" in url:
                return _FakeResponse(
                    200,
                    {
                        "user": {
                            "id": 42,
                            "stats": {"totalAnimeCount": 185, "totalEpisodesCount": 760, "totalHoursCount": 253},
                            "lastActivity": [
                                {
                                    "id": 7776,
                                    "name": "Chuunibyou demo Koi ga Shitai!",
                                    "date": 1796802029503,
                                    "episode_count": 24,
                                    "poster": "https://image.tmdb.org/t/p/original/1Iap.jpg",
                                    "videos": [{"episode_num": 10}],
                                }
                            ],
                        }
                    },
                )
            return _FakeResponse(404, {})

        fake_session.get.side_effect = fake_get
        svc = AnimecixAccountService(database=self.db)
        svc.save_account({"user_id": "42", "username": "devil", "token": "tok", "cookies": ""})
        with patch("weeb_cli.services.animecix_account._create_http_session", return_value=(fake_session, True)):
            ok, _msg, account = svc.sync_account()

        self.assertTrue(ok)
        self.assertEqual(account["stats"]["total_anime"], 185)
        self.assertEqual(account["stats"]["total_episodes"], 760)
        self.assertEqual(account["recent_watches"][0]["title"], "Chuunibyou demo Koi ga Shitai!")
        self.assertEqual(account["recent_watches"][0]["episode_number"], 10)

    def test_cloud_json_and_gist_backup_restore_on_fresh_db(self):
        self.db.set_config("theme", "yellow_black")
        self.db.save_progress("one-piece", "One Piece", 10, 1180, [1, 2, 10], "2026-12-09T20:00:00")

        cloud = CloudSyncService(database=self.db)
        backup_file = Path(self.tmp.name) / "portable.json"
        ok, _ = cloud.export_json_file(str(backup_file))
        self.assertTrue(ok)

        # Fresh empty DB simulating wiped PC
        import threading
        fresh_db = Database.__new__(Database)
        fresh_db.db_path = Path(self.tmp.name) / "fresh.db"
        fresh_db._local = threading.local()
        fresh_db._connections = set()
        fresh_db._conn_lock = threading.Lock()
        fresh_db._init_db()
        try:
            fresh_cloud = CloudSyncService(database=fresh_db)
            ok2, _ = fresh_cloud.import_json_file(str(backup_file))
            self.assertTrue(ok2)
            self.assertEqual(fresh_db.get_config("theme"), "yellow_black")
            self.assertEqual(fresh_db.get_progress("one-piece")["last_watched"], 10)

            # Test Gist backup/restore with mocked requests
            exported = fresh_cloud.build_backup_payload()
            with patch("weeb_cli.services.cloud_sync.requests.post") as mock_post, patch(
                "weeb_cli.services.cloud_sync.requests.get"
            ) as mock_get:
                mock_get.return_value = _FakeResponse(200, [])
                mock_post.return_value = _FakeResponse(201, {"id": "gist_123"})
                ok_up, _msg_up, gid = fresh_cloud.backup_to_github_gist(token="ghp_test")
                self.assertTrue(ok_up)
                self.assertEqual(gid, "gist_123")

                import json
                mock_get.return_value = _FakeResponse(
                    200,
                    {"files": {"animloid-cloud-backup.json": {"content": json.dumps(exported)}}},
                )
                ok_down, _msg_down = fresh_cloud.restore_from_github_gist(token="ghp_test", gist_id="gist_123")
                self.assertTrue(ok_down)

            with patch("weeb_cli.services.cloud_sync.requests.post") as mock_post:
                mock_post.return_value = _FakeResponse(
                    200,
                    {"device_code": "dev_123", "user_code": "ABCD-1234", "verification_uri": "https://github.com/login/device"},
                )
                ok_df, _msg_df, df_data = fresh_cloud.start_github_device_flow(client_id="cid_test")
                self.assertTrue(ok_df)
                self.assertEqual(df_data["user_code"], "ABCD-1234")

                mock_post.return_value = _FakeResponse(200, {"access_token": "gho_auto_tok"})
                st, tok = fresh_cloud.poll_github_device_token("dev_123", client_id="cid_test")
                self.assertEqual(st, "authorized")
                self.assertEqual(tok, "gho_auto_tok")
                self.assertEqual(fresh_db.get_config("cloud_github_token"), "gho_auto_tok")
        finally:
            fresh_db.close_all_connections()


if __name__ == "__main__":
    unittest.main()
