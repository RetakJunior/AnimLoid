"""Profile, AnimeciX Account, Recent Watches, and Watchlist View for AnimLoid GUI."""

import webbrowser
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QProgressBar, QDialog, QTabWidget,
    QLineEdit, QPlainTextEdit, QMessageBox, QSizePolicy, QCheckBox, QFileDialog
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QCursor, QPixmap

from weeb_cli.gui.workers import (
    AnimecixLoginWorker, AnimecixSyncWorker, CloudBackupWorker, GitHubDeviceFlowWorker, ImageLoaderWorker,
    start_background_worker, start_image_worker,
)
from weeb_cli.services.animecix_account import animecix_account
from weeb_cli.services.cloud_sync import cloud_sync
from weeb_cli.services.progress import progress_tracker


class AnimecixAuthDialog(QDialog):
    """Dialog for logging into AnimeciX with credentials or importing via Cookie/Token."""

    account_connected = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AnimeciX Hesabı Bağla / Otomatik Giriş")
        self.setMinimumSize(480, 360)
        self._login_worker = None
        self._silent_probe = False
        self._watch_remaining = 0
        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(3000)
        self._watch_timer.timeout.connect(self._poll_browser_session)
        self._build_ui()
        QTimer.singleShot(150, lambda: self._run_auto_import(silent=True))

    def closeEvent(self, event):
        self._watch_timer.stop()
        super().closeEvent(event)

    def reject(self):
        self._watch_timer.stop()
        super().reject()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        header = QLabel("AnimeciX Hesabını Aktar")
        header.setObjectName("ViewTitle")
        layout.addWidget(header)

        desc = QLabel(
            "Hesabınız yerel veritabanında hatırlanır; uygulamayı yeniden açtığınızda tekrar giriş yapmanız gerekmez."
        )
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        self.tabs = QTabWidget()

        # Tab 1: Automatic Browser Import & Google OAuth
        google_tab = QWidget()
        google_layout = QVBoxLayout(google_tab)
        google_layout.setContentsMargins(12, 12, 12, 12)
        google_layout.setSpacing(10)

        g_info = QLabel(
            "Tarayıcınızda (Firefox, Brave, Chrome vb.) açık olan AnimeciX hesabınızı otomatik bulur "
            "veya Google ile giriş yaptığınızda oturumu kendisi yakalayıp kalıcı olarak aktarır."
        )
        g_info.setObjectName("SecondaryLabel")
        g_info.setWordWrap(True)
        google_layout.addWidget(g_info)

        self.auto_import_btn = QPushButton("▸ Açık Tarayıcıdaki Hesabı Otomatik Aktar")
        self.auto_import_btn.setProperty("class", "PrimaryButton")
        self.auto_import_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.auto_import_btn.clicked.connect(lambda: self._run_auto_import(silent=False))
        google_layout.addWidget(self.auto_import_btn)

        self.google_open_btn = QPushButton("● Google ile Oturum Aç (Otomatik Yakala)")
        self.google_open_btn.setProperty("class", "SuccessButton")
        self.google_open_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.google_open_btn.clicked.connect(self._open_google_oauth)
        google_layout.addWidget(self.google_open_btn)

        google_layout.addStretch()

        self.tabs.addTab(google_tab, "Otomatik & Google OAuth")

        # Tab 2: Email & Password
        cred_tab = QWidget()
        cred_layout = QVBoxLayout(cred_tab)
        cred_layout.setContentsMargins(12, 12, 12, 12)
        cred_layout.setSpacing(10)

        email_lbl = QLabel("E-posta veya Kullanıcı Adı:")
        email_lbl.setObjectName("SecondaryLabel")
        cred_layout.addWidget(email_lbl)
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("ornek@mail.com")
        cred_layout.addWidget(self.email_input)

        pass_lbl = QLabel("Şifre:")
        pass_lbl.setObjectName("SecondaryLabel")
        cred_layout.addWidget(pass_lbl)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("••••••••")
        self.password_input.returnPressed.connect(self._submit_credentials)
        cred_layout.addWidget(self.password_input)

        cred_layout.addStretch()

        self.cred_btn = QPushButton("Giriş Yap ve Hesabı Hatırla")
        self.cred_btn.setProperty("class", "PrimaryButton")
        self.cred_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.cred_btn.clicked.connect(self._submit_credentials)
        cred_layout.addWidget(self.cred_btn)
        self.tabs.addTab(cred_tab, "E-posta & Şifre")

        # Tab 2: Cookie / Token Import
        token_tab = QWidget()
        token_layout = QVBoxLayout(token_tab)
        token_layout.setContentsMargins(12, 12, 12, 12)
        token_layout.setSpacing(8)

        help_lbl = QLabel(
            "Cloudflare koruması varsa tarayıcınızdan (F12 → Network/Application) "
            "Cookie veya Bearer Token bilgisini yapıştırarak hesabınızı aktarabilirsiniz."
        )
        help_lbl.setObjectName("MutedLabel")
        help_lbl.setWordWrap(True)
        token_layout.addWidget(help_lbl)

        self.fallback_name_input = QLineEdit()
        self.fallback_name_input.setPlaceholderText("Görünen ad (isteğe bağlı)")
        token_layout.addWidget(self.fallback_name_input)

        self.token_input = QPlainTextEdit()
        self.token_input.setPlaceholderText("animecix_session=...; XSRF-TOKEN=... veya Bearer token...")
        self.token_input.setMinimumHeight(85)
        token_layout.addWidget(self.token_input)

        self.token_btn = QPushButton("Cookie / Token ile Aktar")
        self.token_btn.setProperty("class", "PrimaryButton")
        self.token_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.token_btn.clicked.connect(self._submit_token)
        token_layout.addWidget(self.token_btn)
        self.tabs.addTab(token_tab, "Cookie / Token ile Aktar")

        layout.addWidget(self.tabs, stretch=1)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("MutedLabel")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

    def _set_busy(self, busy: bool, msg: str = ""):
        self.auto_import_btn.setEnabled(not busy)
        self.google_open_btn.setEnabled(not busy)
        self.cred_btn.setEnabled(not busy)
        self.token_btn.setEnabled(not busy)
        if msg:
            self.status_lbl.setText(msg)

    def _run_auto_import(self, silent: bool = False):
        if self._login_worker is not None:
            return
        self._silent_probe = silent
        if silent and self._watch_remaining > 0:
            self.status_lbl.setText(
                f"Tarayıcıda Google girişi bekleniyor ({self._watch_remaining * 3} sn)... Giriş bitince otomatik bağlanacak."
            )
        elif silent:
            self.status_lbl.setText("Tarayıcıda açık AnimeciX oturumu kontrol ediliyor...")
        else:
            self._set_busy(True, "Tarayıcıdaki açık AnimeciX oturumu aranıyor...")
        self._login_worker = AnimecixLoginWorker(mode="auto")
        self._login_worker.finished_with_result.connect(self._on_auth_finished, Qt.QueuedConnection)
        start_background_worker(self, self._login_worker)

    def _open_google_oauth(self):
        url = animecix_account.get_google_oauth_url()
        webbrowser.open(url)
        self._watch_remaining = 30  # 30 * 3s = 90 seconds auto-capture window
        self._watch_timer.start()
        self.status_lbl.setText(
            "Tarayıcıda Google OAuth açıldı. Girişi tamamladığınızda oturum otomatik yakalanacaktır..."
        )

    def _poll_browser_session(self):
        if self._watch_remaining <= 0:
            self._watch_timer.stop()
            self.status_lbl.setText(
                "Otomatik bekleme süresi doldu. Giriş yaptıysanız 'Açık Tarayıcıdaki Hesabı Otomatik Aktar' butonuna basın."
            )
            return
        self._watch_remaining -= 1
        self._run_auto_import(silent=True)

    def _submit_credentials(self):
        email = self.email_input.text().strip()
        password = self.password_input.text()
        if not email or not password:
            self.status_lbl.setText("Lütfen e-posta ve şifre girin.")
            return
        self._set_busy(True, "AnimeciX oturumu doğrulanıyor...")
        self._login_worker = AnimecixLoginWorker(mode="credentials", email=email, password=password)
        self._login_worker.finished_with_result.connect(self._on_auth_finished, Qt.QueuedConnection)
        start_background_worker(self, self._login_worker)

    def _submit_token(self):
        raw_token = self.token_input.toPlainText().strip()
        fallback_name = self.fallback_name_input.text().strip()
        if not raw_token:
            self.status_lbl.setText("Lütfen Cookie veya Token bilgisini yapıştırın.")
            return
        self._set_busy(True, "Cookie / Token doğrulanıyor ve geçmiş çekiliyor...")
        self._login_worker = AnimecixLoginWorker(
            mode="token_cookie",
            raw_token=raw_token,
            fallback_username=fallback_name,
        )
        self._login_worker.finished_with_result.connect(self._on_auth_finished, Qt.QueuedConnection)
        start_background_worker(self, self._login_worker)

    def _on_auth_finished(self, ok: bool, message: str, account):
        if self.sender() is not self._login_worker:
            return
        self._login_worker = None
        was_silent = self._silent_probe
        self._silent_probe = False
        if ok and isinstance(account, dict):
            self._watch_timer.stop()
            self._set_busy(False, message)
            self.account_connected.emit(account)
            self.accept()
            return
        if was_silent and self._watch_timer.isActive():
            return
        if was_silent:
            self._set_busy(False, "Hazır. 'Otomatik Aktar' veya 'Google ile Oturum Aç' ile giriş yapabilirsiniz.")
            return
        self._set_busy(False, message)


class CloudBackupDialog(QDialog):
    """Free permanent cloud backup & restore dialog (GitHub Gist, AniList, JSON)."""

    restored = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ücretsiz Kalıcı Bulut Yedeği & Kurtarma")
        self.setMinimumSize(560, 460)
        self._worker = None
        self._device_worker = None
        self._clip_remaining = 0
        self._clip_timer = QTimer(self)
        self._clip_timer.setInterval(1000)
        self._clip_timer.timeout.connect(self._poll_clipboard_token)
        self._build_ui()

    def closeEvent(self, event):
        self._clip_timer.stop()
        if self._device_worker is not None:
            try:
                self._device_worker.cancel()
            except Exception:
                pass
        super().closeEvent(event)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        title = QLabel("Sonsuza Dek Kalıcı & Ücretsiz Bulut Yedekleme")
        title.setObjectName("ViewTitle")
        layout.addWidget(title)

        sub = QLabel(
            "PC sıfırlansa bile izleme geçmişiniz, listeleriniz, ayarlarınız ve hesabınız kaybolmaz."
        )
        sub.setObjectName("MutedLabel")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        tabs = QTabWidget()

        # Tab 1: GitHub Secret Gist (100% Free & Stores Everything)
        gist_tab = QWidget()
        g_layout = QVBoxLayout(gist_tab)
        g_layout.setContentsMargins(12, 12, 12, 12)
        g_layout.setSpacing(10)

        g_help = QLabel(
            "Butona basın: tarayıcıda GitHub token sayfası 'gist' yetkisi hazır açılır. "
            "Token'ı oluşturup kopyaladığınız anda AnimLoid otomatik bağlanır ve yedekler."
        )
        g_help.setObjectName("MutedLabel")
        g_help.setWordWrap(True)
        g_layout.addWidget(g_help)

        self.github_oauth_btn = QPushButton("● GitHub ile Bağlan & Otomatik Yedekle")
        self.github_oauth_btn.setProperty("class", "PrimaryButton")
        self.github_oauth_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.github_oauth_btn.clicked.connect(self._start_github_auto_connect)
        g_layout.addWidget(self.github_oauth_btn)

        cfg = cloud_sync.get_github_config()

        tok_lbl = QLabel("GitHub Token (gist yetkili):")
        tok_lbl.setObjectName("SecondaryLabel")
        g_layout.addWidget(tok_lbl)
        self.token_edit = QLineEdit(cfg.get("token") or "")
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setPlaceholderText("ghp_... veya github_pat_...")
        g_layout.addWidget(self.token_edit)

        gid_lbl = QLabel("Gist ID (boş bırakırsanız otomatik bulunur / oluşturulur):")
        gid_lbl.setObjectName("SecondaryLabel")
        g_layout.addWidget(gid_lbl)
        self.gist_id_edit = QLineEdit(cfg.get("gist_id") or "")
        self.gist_id_edit.setPlaceholderText("Otomatik")
        g_layout.addWidget(self.gist_id_edit)

        self.auto_sync_chk = QCheckBox("Bölüm izlediğimde otomatik buluta yedekle")
        self.auto_sync_chk.setChecked(bool(cfg.get("auto_sync")))
        self.auto_sync_chk.toggled.connect(self._save_auto_sync)
        g_layout.addWidget(self.auto_sync_chk)

        g_btns = QHBoxLayout()
        self.gist_backup_btn = QPushButton("▸ Buluta Yedekle")
        self.gist_backup_btn.setProperty("class", "PrimaryButton")
        self.gist_backup_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.gist_backup_btn.clicked.connect(self._run_gist_backup)
        g_btns.addWidget(self.gist_backup_btn)

        self.gist_restore_btn = QPushButton("↻ Buluttan Geri Yükle")
        self.gist_restore_btn.setProperty("class", "SuccessButton")
        self.gist_restore_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.gist_restore_btn.clicked.connect(self._run_gist_restore)
        g_btns.addWidget(self.gist_restore_btn)
        g_layout.addLayout(g_btns)
        g_layout.addStretch()

        tabs.addTab(gist_tab, "GitHub Gist (Ücretsiz)")

        # Tab 2: AniList Free Cloud Sync
        al_tab = QWidget()
        al_layout = QVBoxLayout(al_tab)
        al_layout.setContentsMargins(12, 12, 12, 12)
        al_layout.setSpacing(10)

        al_info = QLabel(
            "AniList ücretsiz anime takip bulutudur. Bağladığınızda izlediğiniz bölümler otomatik AniList'e işlenir "
            "ve yeni bir PC'de tek tıkla geri çekilebilir."
        )
        al_info.setObjectName("MutedLabel")
        al_info.setWordWrap(True)
        al_layout.addWidget(al_info)

        from weeb_cli.services.tracker import anilist_tracker
        al_user = anilist_tracker.get_username() if anilist_tracker.is_authenticated() else None
        self.al_status_lbl = QLabel(
            f"Durum: Bağlı ({al_user})" if al_user else "Durum: AniList hesabı bağlı değil"
        )
        self.al_status_lbl.setObjectName("StatusSuccess" if al_user else "SecondaryLabel")
        al_layout.addWidget(self.al_status_lbl)

        al_btns = QHBoxLayout()
        self.al_connect_btn = QPushButton("● AniList ile Giriş Yap")
        self.al_connect_btn.setProperty("class", "PrimaryButton")
        self.al_connect_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.al_connect_btn.clicked.connect(self._connect_anilist)
        al_btns.addWidget(self.al_connect_btn)

        self.al_restore_btn = QPushButton("↻ AniList'ten Geri Yükle")
        self.al_restore_btn.setProperty("class", "SuccessButton")
        self.al_restore_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.al_restore_btn.clicked.connect(self._restore_anilist)
        al_btns.addWidget(self.al_restore_btn)
        al_layout.addLayout(al_btns)
        al_layout.addStretch()

        tabs.addTab(al_tab, "AniList Bulut")

        # Tab 3: Portable JSON File
        json_tab = QWidget()
        j_layout = QVBoxLayout(json_tab)
        j_layout.setContentsMargins(12, 12, 12, 12)
        j_layout.setSpacing(10)

        j_info = QLabel(
            "Tüm izleme geçmişinizi, AnimeciX listenizi ve ayarlarınızı tek bir taşınabilir JSON dosyasına aktarın. "
            "Google Drive, Telegram Kayıtlı Mesajlar veya USB'de sonsuza dek saklayabilirsiniz."
        )
        j_info.setObjectName("MutedLabel")
        j_info.setWordWrap(True)
        j_layout.addWidget(j_info)

        j_btns = QHBoxLayout()
        export_btn = QPushButton("⇩ Taşınabilir Yedek İndir (JSON)")
        export_btn.setProperty("class", "PrimaryButton")
        export_btn.setCursor(QCursor(Qt.PointingHandCursor))
        export_btn.clicked.connect(self._export_json)
        j_btns.addWidget(export_btn)

        import_btn = QPushButton("↻ Yedek Dosyasından Yükle")
        import_btn.setProperty("class", "SuccessButton")
        import_btn.setCursor(QCursor(Qt.PointingHandCursor))
        import_btn.clicked.connect(self._import_json)
        j_btns.addWidget(import_btn)
        j_layout.addLayout(j_btns)
        j_layout.addStretch()

        tabs.addTab(json_tab, "Taşınabilir Dosya")

        layout.addWidget(tabs, stretch=1)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("MutedLabel")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

    def _save_auto_sync(self, val: bool):
        cloud_sync.save_github_config(self.token_edit.text(), self.gist_id_edit.text(), val)

    def _set_busy(self, busy: bool, msg: str = ""):
        self.github_oauth_btn.setEnabled(not busy)
        self.gist_backup_btn.setEnabled(not busy)
        self.gist_restore_btn.setEnabled(not busy)
        self.al_restore_btn.setEnabled(not busy)
        self.status_lbl.setText(msg)

    def _start_github_auto_connect(self):
        # Use Device Flow if an OAuth Client ID is configured; otherwise open
        # pre-filled GitHub token page and auto-capture copied token from clipboard.
        if cloud_sync.db.get_config("cloud_github_client_id"):
            self._set_busy(True, "GitHub bağlantı kodu alınıyor...")
            self._device_worker = GitHubDeviceFlowWorker()
            self._device_worker.code_ready.connect(self._on_device_code_ready, Qt.QueuedConnection)
            self._device_worker.finished_with_result.connect(self._on_device_flow_done, Qt.QueuedConnection)
            start_background_worker(self, self._device_worker)
            return

        webbrowser.open(cloud_sync.get_github_new_token_url())
        self._clip_remaining = 90
        self._clip_timer.start()
        self.status_lbl.setText(
            "GitHub token sayfası açıldı. 'Generate token' → Kopyala dediğinizde otomatik algılanıp yedeklenecek..."
        )

    def _poll_clipboard_token(self):
        if self._clip_remaining <= 0:
            self._clip_timer.stop()
            return
        self._clip_remaining -= 1
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip() if clipboard is not None else ""
        if text.startswith(("ghp_", "github_pat_", "gho_")) and len(text) >= 20:
            self._clip_timer.stop()
            self._connect_and_auto_sync_token(text)

    def _connect_and_auto_sync_token(self, token: str):
        self.token_edit.setText(token)
        self.auto_sync_chk.setChecked(True)
        self._set_busy(True, "GitHub token algılandı! Bulut yedeği kontrol ediliyor ve eşitleniyor...")
        self._worker = CloudBackupWorker("gist_auto_connect", token)
        self._worker.finished_with_result.connect(self._on_auto_connect_done, Qt.QueuedConnection)
        start_background_worker(self, self._worker)

    def _on_auto_connect_done(self, ok: bool, msg: str, gid: str):
        if self.sender() is not self._worker:
            return
        self._worker = None
        if gid:
            self.gist_id_edit.setText(gid)
        self._set_busy(False, msg)
        if ok:
            self.restored.emit()

    def _on_device_code_ready(self, user_code: str, verify_url: str):
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(user_code)
        webbrowser.open(verify_url)
        self.status_lbl.setText(
            f"Kod panoya kopyalandı: {user_code} — Tarayıcıda onayladığınızda otomatik bağlanacaktır..."
        )

    def _on_device_flow_done(self, ok: bool, msg: str, token: str):
        if self.sender() is not self._device_worker:
            return
        self._device_worker = None
        if ok and token:
            self._connect_and_auto_sync_token(token)
            return
        self._set_busy(False, msg)

    def _run_gist_backup(self):
        tok = self.token_edit.text().strip()
        gid = self.gist_id_edit.text().strip()
        cloud_sync.save_github_config(tok, gid, self.auto_sync_chk.isChecked())
        self._set_busy(True, "GitHub Gizli Gist'e yedekleniyor...")
        self._worker = CloudBackupWorker("gist_backup", tok, gid)
        self._worker.finished_with_result.connect(self._on_worker_done, Qt.QueuedConnection)
        start_background_worker(self, self._worker)

    def _run_gist_restore(self):
        tok = self.token_edit.text().strip()
        gid = self.gist_id_edit.text().strip()
        self._set_busy(True, "GitHub Gizli Gist'ten geri yükleniyor...")
        self._worker = CloudBackupWorker("gist_restore", tok, gid)
        self._worker.finished_with_result.connect(self._on_restore_done, Qt.QueuedConnection)
        start_background_worker(self, self._worker)

    def _connect_anilist(self):
        from weeb_cli.services.tracker import anilist_tracker
        self.status_lbl.setText("Tarayıcıda AniList girişi açıldı; onayladığınızda otomatik bağlanacak...")
        token = anilist_tracker.start_auth_server(timeout=90)
        if token and anilist_tracker.authenticate(token):
            name = anilist_tracker.get_username() or "Bağlı"
            self.al_status_lbl.setText(f"Durum: Bağlı ({name})")
            self.al_status_lbl.setObjectName("StatusSuccess")
            self.status_lbl.setText(f"AniList hesabı bağlandı: {name}")
        else:
            self.status_lbl.setText("AniList bağlantısı tamamlanamadı.")

    def _restore_anilist(self):
        self._set_busy(True, "AniList bulutundan geçmiş çekiliyor...")
        self._worker = CloudBackupWorker("anilist_restore")
        self._worker.finished_with_result.connect(self._on_restore_done, Qt.QueuedConnection)
        start_background_worker(self, self._worker)

    def _on_worker_done(self, ok: bool, msg: str, gid: str):
        if self.sender() is not self._worker:
            return
        self._worker = None
        if gid:
            self.gist_id_edit.setText(gid)
        self._set_busy(False, msg)

    def _on_restore_done(self, ok: bool, msg: str, _gid: str):
        if self.sender() is not self._worker:
            return
        self._worker = None
        self._set_busy(False, msg)
        if ok:
            self.restored.emit()

    def _export_json(self):
        dest, _ = QFileDialog.getSaveFileName(self, "Taşınabilir Yedek Kaydet", "animloid_yedek.json", "JSON (*.json)")
        if dest:
            ok, msg = cloud_sync.export_json_file(dest)
            self.status_lbl.setText(msg)
            if ok:
                QMessageBox.information(self, "Yedeklendi", msg)

    def _import_json(self):
        src, _ = QFileDialog.getOpenFileName(self, "Taşınabilir Yedek Seç", "", "JSON (*.json)")
        if src:
            ok, msg = cloud_sync.import_json_file(src)
            self.status_lbl.setText(msg)
            if ok:
                self.restored.emit()
                QMessageBox.information(self, "Geri Yüklendi", msg)


class HistoryCard(QFrame):
    resume_clicked = pyqtSignal(dict)
    detail_clicked = pyqtSignal(dict)

    def __init__(self, anime_info: dict):
        super().__init__()
        self.anime_info = anime_info
        self.setObjectName("HistoryCard")

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Header: Title & Last watched badge
        header_layout = QHBoxLayout()
        title = anime_info.get("title") or anime_info.get("slug") or "Anime"
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        header_layout.addWidget(self.title_label, stretch=1)

        last_watched = anime_info.get("last_watched", 0)
        ep_badge = QLabel(f"Son: Bölüm {last_watched}")
        ep_badge.setProperty("class", "BadgeAccent")
        header_layout.addWidget(ep_badge)
        layout.addLayout(header_layout)

        # Progress bar & stats
        completed_list = anime_info.get("completed", [])
        total_eps = anime_info.get("total_episodes", 0)
        watched_count = len(completed_list)

        progress_layout = QHBoxLayout()
        progress_bar = QProgressBar()
        if total_eps > 0:
            progress_bar.setRange(0, total_eps)
            progress_bar.setValue(min(watched_count, total_eps))
            ratio_text = f"{watched_count} / {total_eps} Bölüm"
        else:
            progress_bar.setRange(0, max(1, watched_count))
            progress_bar.setValue(watched_count)
            ratio_text = f"{watched_count} Bölüm İzlendi"

        progress_layout.addWidget(progress_bar, stretch=1)

        ratio_label = QLabel(ratio_text)
        ratio_label.setObjectName("MutedLabel")
        progress_layout.addWidget(ratio_label)
        layout.addLayout(progress_layout)

        # Date & Action Buttons
        footer_layout = QHBoxLayout()
        date_str = anime_info.get("last_watched_at") or ""
        if date_str and "T" in date_str:
            date_str = date_str.split("T")[0]
        date_label = QLabel(f"• {date_str}" if date_str else "")
        date_label.setObjectName("MutedLabel")
        footer_layout.addWidget(date_label)
        footer_layout.addStretch()

        detail_btn = QPushButton("Detay")
        detail_btn.setProperty("class", "SecondaryButton")
        detail_btn.setCursor(QCursor(Qt.PointingHandCursor))
        detail_btn.clicked.connect(lambda: self.detail_clicked.emit(self.anime_info))
        footer_layout.addWidget(detail_btn)

        layout.addLayout(footer_layout)


class HistoryView(QWidget):
    anime_selected = pyqtSignal(dict)
    account_changed = pyqtSignal()
    cloud_restored = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._last_render_signature = None
        self._sync_worker = None
        self._avatar_worker = None
        self._expected_avatar_url = None
        self._auto_synced_once = False
        self._sync_silent = False
        self._recent_entries = []
        self._recent_page = 0
        self._recent_per_page = 3
        self.init_ui()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._auto_synced_once and animecix_account.is_logged_in():
            acc = animecix_account.get_account() or {}
            total_cix = int((acc.get("stats") or {}).get("total_anime") or 0)
            if len(acc.get("recent_watches") or []) <= 20 and total_cix > 20:
                self._auto_synced_once = True
                self._sync_animecix(silent=True)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 20, 24, 20)
        main_layout.setSpacing(14)

        # Title & Refresh Row
        top_row = QHBoxLayout()
        title_label = QLabel("Profil, Son İzlemeler ve İzleme Geçmişi")
        title_label.setObjectName("ViewTitle")
        top_row.addWidget(title_label)
        top_row.addStretch()

        refresh_btn = QPushButton("↻ Yenile")
        refresh_btn.setProperty("class", "SecondaryButton")
        refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        refresh_btn.clicked.connect(lambda: self.refresh_history(force=True))
        top_row.addWidget(refresh_btn)

        cloud_btn = QPushButton("▸ Bulut Yedeği")
        cloud_btn.setProperty("class", "SecondaryButton")
        cloud_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cloud_btn.clicked.connect(self._open_cloud_dialog)
        top_row.addWidget(cloud_btn)
        main_layout.addLayout(top_row)

        # Profile & AnimeciX Account Card
        self.profile_card = QFrame()
        self.profile_card.setObjectName("ProfileCard")
        profile_layout = QHBoxLayout(self.profile_card)
        profile_layout.setContentsMargins(16, 14, 16, 14)
        profile_layout.setSpacing(14)

        self.avatar_label = QLabel("A")
        self.avatar_label.setFixedSize(48, 48)
        self.avatar_label.setAlignment(Qt.AlignCenter)
        self.avatar_label.setObjectName("PosterPlaceholder")
        profile_layout.addWidget(self.avatar_label)

        profile_info = QVBoxLayout()
        profile_info.setSpacing(3)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        self.profile_name_lbl = QLabel("AnimeciX Hesabı Bağlı Değil")
        self.profile_name_lbl.setObjectName("CardTitle")
        name_row.addWidget(self.profile_name_lbl)

        self.profile_badge_lbl = QLabel("Çevrimdışı")
        self.profile_badge_lbl.setProperty("class", "Badge")
        name_row.addWidget(self.profile_badge_lbl)
        name_row.addStretch()
        profile_info.addLayout(name_row)

        self.profile_sub_lbl = QLabel(
            "AnimeciX hesabınızı bağlayarak profilinizi ve son izlediklerinizi kalıcı olarak aktarabilirsiniz."
        )
        self.profile_sub_lbl.setObjectName("MutedLabel")
        self.profile_sub_lbl.setWordWrap(True)
        profile_info.addWidget(self.profile_sub_lbl)
        profile_layout.addLayout(profile_info, stretch=1)

        self.connect_btn = QPushButton("● AnimeciX Hesabı Bağla")
        self.connect_btn.setProperty("class", "PrimaryButton")
        self.connect_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.connect_btn.clicked.connect(self._open_auth_dialog)
        profile_layout.addWidget(self.connect_btn)

        self.sync_btn = QPushButton("⟳ Senkronize Et")
        self.sync_btn.setProperty("class", "SecondaryButton")
        self.sync_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.sync_btn.clicked.connect(self._sync_animecix)
        profile_layout.addWidget(self.sync_btn)

        self.logout_btn = QPushButton("Çıkış")
        self.logout_btn.setProperty("class", "DangerButton")
        self.logout_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.logout_btn.clicked.connect(self._logout_animecix)
        profile_layout.addWidget(self.logout_btn)

        main_layout.addWidget(self.profile_card)

        # Stats Cards Row
        self.stats_row = QHBoxLayout()
        self.stats_row.setSpacing(12)

        self.total_anime_card = self._create_stat_card("Toplam Anime", "0", "★")
        self.total_episodes_card = self._create_stat_card("İzlenen Bölüm", "0", "▸")
        self.total_hours_card = self._create_stat_card("İzleme Süresi", "0 sa", "◷")

        self.stats_row.addWidget(self.total_anime_card)
        self.stats_row.addWidget(self.total_episodes_card)
        self.stats_row.addWidget(self.total_hours_card)
        main_layout.addLayout(self.stats_row)

        # History Scroll Area (holds both Son İzlemeler and full History cards without squishing)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background-color: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 4, 0, 8)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setAlignment(Qt.AlignTop)

        # Recent Watches Section (inside scroll area so cards keep full height)
        self.recent_section = QWidget()
        recent_sec_layout = QVBoxLayout(self.recent_section)
        recent_sec_layout.setContentsMargins(0, 0, 0, 4)
        recent_sec_layout.setSpacing(8)

        recent_header_row = QHBoxLayout()
        recent_header = QLabel("Son İzlemeler")
        recent_header.setObjectName("SectionTitle")
        recent_header_row.addWidget(recent_header)
        self.recent_page_lbl = QLabel("")
        self.recent_page_lbl.setObjectName("MutedLabel")
        recent_header_row.addWidget(self.recent_page_lbl)
        recent_header_row.addStretch()

        self.recent_prev_btn = QPushButton("‹")
        self.recent_prev_btn.setProperty("class", "SecondaryButton")
        self.recent_prev_btn.setFixedSize(32, 28)
        self.recent_prev_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.recent_prev_btn.clicked.connect(lambda: self._step_recent_page(-1))
        recent_header_row.addWidget(self.recent_prev_btn)

        self.recent_next_btn = QPushButton("›")
        self.recent_next_btn.setProperty("class", "SecondaryButton")
        self.recent_next_btn.setFixedSize(32, 28)
        self.recent_next_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.recent_next_btn.clicked.connect(lambda: self._step_recent_page(1))
        recent_header_row.addWidget(self.recent_next_btn)

        recent_sec_layout.addLayout(recent_header_row)

        self.recent_row = QHBoxLayout()
        self.recent_row.setSpacing(10)
        recent_sec_layout.addLayout(self.recent_row)
        self.cards_layout.addWidget(self.recent_section)

        self.history_cards_layout = QVBoxLayout()
        self.history_cards_layout.setSpacing(10)
        self.cards_layout.addLayout(self.history_cards_layout)

        self.scroll_area.setWidget(self.cards_container)
        main_layout.addWidget(self.scroll_area, stretch=1)

        self.refresh_history(force=True)

    def _create_stat_card(self, title: str, val: str, icon: str):
        frame = QFrame()
        frame.setObjectName("StatCard")
        l = QVBoxLayout(frame)
        l.setSpacing(2)
        l.setContentsMargins(14, 10, 14, 10)

        t_lbl = QLabel(f"{icon} {title}")
        t_lbl.setObjectName("StatTitle")
        l.addWidget(t_lbl)

        v_lbl = QLabel(val)
        v_lbl.setObjectName("StatValue")
        l.addWidget(v_lbl)
        return frame

    def _refresh_profile_card(self):
        account = animecix_account.get_account()
        if not account:
            self._expected_avatar_url = None
            self.avatar_label.setPixmap(QPixmap())
            self.avatar_label.setText("A")
            self.profile_name_lbl.setText("AnimeciX Hesabı Bağlı Değil")
            self.profile_badge_lbl.setText("Misafir")
            self.profile_badge_lbl.setProperty("class", "Badge")
            self.profile_sub_lbl.setText(
                "AnimeciX hesabınızı bağlayarak profilinizi ve son izlediklerinizi kalıcı olarak aktarabilirsiniz."
            )
            self.connect_btn.show()
            self.sync_btn.hide()
            self.logout_btn.hide()
        else:
            display_name = account.get("display_name") or account.get("username") or "AnimeciX"
            email = account.get("email") or ""
            sync_at = (account.get("last_sync_at") or "").replace("T", " ")[:16]
            self.profile_name_lbl.setText(display_name)
            self.profile_badge_lbl.setText("Bağlı · Hatırlandı")
            self.profile_badge_lbl.setProperty("class", "BadgeSuccess")
            sub_parts = [p for p in [email, f"Son senkron: {sync_at}" if sync_at else ""] if p]
            self.profile_sub_lbl.setText(" · ".join(sub_parts) if sub_parts else "Oturum kalıcı olarak kaydedildi.")
            self.connect_btn.hide()
            self.sync_btn.show()
            self.logout_btn.show()

            avatar_url = account.get("avatar_url")
            if avatar_url:
                self._expected_avatar_url = avatar_url
                self._avatar_worker = ImageLoaderWorker(avatar_url, self.avatar_label.size(), parent=self)
                self._avatar_worker.signals.image_loaded.connect(self._on_avatar_loaded, Qt.QueuedConnection)
                start_image_worker(self._avatar_worker)
            else:
                self._expected_avatar_url = None
                self.avatar_label.setPixmap(QPixmap())
                self.avatar_label.setText(display_name[:1].upper())

        self.profile_badge_lbl.style().unpolish(self.profile_badge_lbl)
        self.profile_badge_lbl.style().polish(self.profile_badge_lbl)

    def _on_avatar_loaded(self, url: str, image):
        if url == self._expected_avatar_url and not image.isNull():
            self.avatar_label.setPixmap(QPixmap.fromImage(image))

    def _open_auth_dialog(self):
        dialog = AnimecixAuthDialog(self)
        dialog.account_connected.connect(self._on_account_connected)
        dialog.exec_()

    def _open_cloud_dialog(self):
        dialog = CloudBackupDialog(self)
        dialog.restored.connect(self._on_cloud_restored)
        dialog.exec_()

    def _on_cloud_restored(self):
        self.refresh_history(force=True)
        self.account_changed.emit()
        self.cloud_restored.emit()

    def _on_account_connected(self, _acc=None):
        self.refresh_history(force=True)
        self.account_changed.emit()

    def _sync_animecix(self, silent: bool = False):
        if self._sync_worker is not None:
            return
        self._sync_silent = silent
        self.sync_btn.setEnabled(False)
        self.sync_btn.setText("Senkronize ediliyor...")
        self._sync_worker = AnimecixSyncWorker()
        self._sync_worker.finished_with_result.connect(self._on_sync_finished, Qt.QueuedConnection)
        start_background_worker(self, self._sync_worker)

    def _on_sync_finished(self, ok: bool, msg: str, _acc):
        if self.sender() is not self._sync_worker:
            return
        self._sync_worker = None
        self.sync_btn.setEnabled(True)
        self.sync_btn.setText("⟳ Senkronize Et")
        if ok:
            self.refresh_history(force=True)
            self.account_changed.emit()
        elif not self._sync_silent:
            QMessageBox.warning(self, "Senkronizasyon Hatası", msg)

    def _logout_animecix(self):
        reply = QMessageBox.question(
            self,
            "Hesaptan Çıkış Yap",
            "Kayıtlı AnimeciX oturumu kaldırılsın mı? Yerel izleme geçmişiniz korunur.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            animecix_account.logout()
            self.refresh_history(force=True)
            self.account_changed.emit()

    def _step_recent_page(self, delta: int):
        total = len(self._recent_entries)
        if total == 0:
            return
        max_page = max(0, (total - 1) // self._recent_per_page)
        new_page = max(0, min(max_page, self._recent_page + delta))
        if new_page != self._recent_page:
            self._recent_page = new_page
            self._render_recent_page()

    def _refresh_recent_watches(self, recent_entries):
        self._recent_entries = list(recent_entries or [])
        max_page = max(0, (len(self._recent_entries) - 1) // self._recent_per_page)
        if self._recent_page > max_page:
            self._recent_page = 0
        self._render_recent_page()

    def _render_recent_page(self):
        while self.recent_row.count():
            item = self.recent_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        entries = self._recent_entries
        self.recent_section.setVisible(bool(entries))
        if not entries:
            return

        total = len(entries)
        per_page = self._recent_per_page
        start = self._recent_page * per_page
        end = min(total, start + per_page)
        self.recent_page_lbl.setText(f"({start + 1}-{end} / {total})")
        self.recent_prev_btn.setEnabled(self._recent_page > 0)
        self.recent_next_btn.setEnabled(end < total)

        for entry in entries[start:end]:
            card = QFrame()
            card.setObjectName("RecentWatchCard")
            card.setMinimumSize(0, 96)
            card.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            c_layout = QVBoxLayout(card)
            c_layout.setContentsMargins(10, 8, 10, 8)
            c_layout.setSpacing(4)

            title = entry.get("title") or "Anime"
            display_title = title if len(title) <= 26 else title[:24] + "…"
            ep_num = entry.get("episode_number") or 1
            src = entry.get("source_label") or "Yerel"

            t_lbl = QLabel(display_title)
            t_lbl.setToolTip(title)
            t_lbl.setObjectName("AnimeCardTitle")
            t_lbl.setWordWrap(False)
            t_lbl.setMinimumWidth(0)
            c_layout.addWidget(t_lbl)

            meta_lbl = QLabel(f"Bölüm {ep_num} · {src}")
            meta_lbl.setObjectName("MutedLabel")
            c_layout.addWidget(meta_lbl)

            open_btn = QPushButton("▶ Devam Et")
            open_btn.setProperty("class", "SecondaryButton")
            open_btn.setCursor(QCursor(Qt.PointingHandCursor))
            open_btn.clicked.connect(lambda checked=False, info=entry: self._on_detail_clicked(info))
            c_layout.addWidget(open_btn)

            self.recent_row.addWidget(card)

    def refresh_history(self, force: bool = False):
        self._refresh_profile_card()

        all_progress = progress_tracker.get_in_progress_anime()
        completed = progress_tracker.get_completed_anime()
        all_list = all_progress + completed
        recent_entries = animecix_account.get_recent_watches(limit=0)
        cix_stats = animecix_account.get_account_stats()

        render_sig = (
            tuple((x.get("slug"), x.get("last_watched"), len(x.get("completed", []))) for x in all_list),
            tuple((r.get("slug"), r.get("episode_number"), r.get("source_label")) for r in recent_entries),
            tuple(sorted(cix_stats.items())),
        )
        if not force and render_sig == self._last_render_signature:
            return
        self._last_render_signature = render_sig

        # Update Stats (combine local progress with AnimeciX lifetime stats)
        stats = progress_tracker.get_stats()
        total_anime = max(int(stats.get("total_anime", 0)), int(cix_stats.get("total_anime", 0)))
        total_eps = max(int(stats.get("total_episodes", 0)), int(cix_stats.get("total_episodes", 0)))
        total_hours = max(float(stats.get("total_hours", 0)), float(cix_stats.get("total_hours", 0)))
        self.total_anime_card.findChild(QLabel, "StatValue").setText(str(total_anime))
        self.total_episodes_card.findChild(QLabel, "StatValue").setText(str(total_eps))
        self.total_hours_card.findChild(QLabel, "StatValue").setText(f"{int(total_hours) if total_hours >= 10 else total_hours} sa")

        self._refresh_recent_watches(recent_entries)

        self.cards_container.setUpdatesEnabled(False)
        try:
            # Clear Cards
            while self.history_cards_layout.count():
                item = self.history_cards_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            if not all_list:
                empty_lbl = QLabel(
                    "Henüz izlenen bir anime geçmişi bulunmuyor.\nArama sekmesinden bir anime seçip izlemeye başlayabilirsiniz!"
                )
                empty_lbl.setAlignment(Qt.AlignCenter)
                empty_lbl.setObjectName("EmptyNotice")
                self.history_cards_layout.addWidget(empty_lbl)
                return

            for anime_info in all_list:
                card = HistoryCard(anime_info)
                card.detail_clicked.connect(self._on_detail_clicked)
                self.history_cards_layout.addWidget(card)
        finally:
            self.cards_container.setUpdatesEnabled(True)

    def _on_detail_clicked(self, anime_info: dict):
        src = anime_info.get("source")
        if not src and "AnimeciX" in str(anime_info.get("source_label") or ""):
            src = "animecix"
        anime_data = {
            "id": anime_info.get("slug") or anime_info.get("id"),
            "slug": anime_info.get("slug") or anime_info.get("id"),
            "title": anime_info.get("title") or anime_info.get("slug"),
            "name": anime_info.get("title") or anime_info.get("slug"),
        }
        if src:
            anime_data["source"] = src
        self.anime_selected.emit(anime_data)
