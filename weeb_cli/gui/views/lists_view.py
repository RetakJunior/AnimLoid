"""AnimeciX Custom Lists View for AnimLoid GUI."""

from PyQt5.QtCore import Qt, pyqtSignal, QThreadPool, QTimer
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QGridLayout, QFrame, QMessageBox
)

from weeb_cli.gui.views.search_view import AnimeCard
from weeb_cli.gui.workers import AnimecixSyncWorker, start_background_worker, is_worker_running
from weeb_cli.services.animecix_account import animecix_account


class ListsView(QWidget):
    anime_selected = pyqtSignal(dict)
    connect_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.thread_pool = QThreadPool.globalInstance()
        self._lists = []
        self._selected_list_id = None
        self._displayed_columns = 0
        self._sync_worker = None
        self._last_sig = None
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        top_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("AnimeciX Listelerim")
        title.setObjectName("ViewTitle")
        title_box.addWidget(title)
        self.subtitle_lbl = QLabel("AnimeciX hesabınızda oluşturduğunuz özel listeler burada görünür.")
        self.subtitle_lbl.setObjectName("MutedLabel")
        title_box.addWidget(self.subtitle_lbl)
        top_row.addLayout(title_box)
        top_row.addStretch()

        self.sync_btn = QPushButton("↻ Listeleri Güncelle")
        self.sync_btn.setProperty("class", "SecondaryButton")
        self.sync_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.sync_btn.clicked.connect(self._sync_lists)
        top_row.addWidget(self.sync_btn)
        root.addLayout(top_row)

        # List selector chips row
        self.chips_scroll = QScrollArea()
        self.chips_scroll.setWidgetResizable(True)
        self.chips_scroll.setFixedHeight(44)
        self.chips_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chips_widget = QWidget()
        self.chips_widget.setStyleSheet("background: transparent;")
        self.chips_layout = QHBoxLayout(self.chips_widget)
        self.chips_layout.setContentsMargins(0, 0, 0, 0)
        self.chips_layout.setSpacing(8)
        self.chips_layout.addStretch()
        self.chips_scroll.setWidget(self.chips_widget)
        root.addWidget(self.chips_scroll)

        # Guest / empty state card
        self.notice_card = QFrame()
        self.notice_card.setObjectName("ProfileCard")
        n_layout = QHBoxLayout(self.notice_card)
        n_layout.setContentsMargins(16, 14, 16, 14)
        self.notice_lbl = QLabel("Listelerinizi görmek için AnimeciX hesabınızı bağlayın.")
        self.notice_lbl.setObjectName("SecondaryLabel")
        self.notice_lbl.setWordWrap(True)
        n_layout.addWidget(self.notice_lbl, stretch=1)

        self.connect_btn = QPushButton("Oturum Aç")
        self.connect_btn.setProperty("class", "PrimaryButton")
        self.connect_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.connect_btn.clicked.connect(self.connect_requested.emit)
        n_layout.addWidget(self.connect_btn)
        root.addWidget(self.notice_card)

        # Cards Grid
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.grid_container = QWidget()
        self.grid_container.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 4, 0, 8)
        self.grid_layout.setSpacing(14)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.scroll_area.setWidget(self.grid_container)
        root.addWidget(self.scroll_area, stretch=1)

        self.refresh_lists(force=True)

    def refresh_lists(self, force: bool = False):
        logged_in = animecix_account.is_logged_in()
        lists = animecix_account.get_user_lists() if logged_in else []
        sig = (logged_in, tuple((l.get("id"), l.get("name"), len(l.get("items") or [])) for l in lists))
        if not force and sig == self._last_sig:
            return
        self._last_sig = sig
        self._lists = lists

        if not logged_in:
            self.chips_scroll.hide()
            self.scroll_area.hide()
            self.notice_lbl.setText("AnimeciX hesabınızda oluşturduğunuz listeleri görmek için oturum açın.")
            self.connect_btn.show()
            self.notice_card.show()
            self.sync_btn.setEnabled(False)
            return

        self.sync_btn.setEnabled(True)
        if not self._lists:
            self.chips_scroll.hide()
            self.scroll_area.hide()
            self.notice_lbl.setText(
                "Henüz senkronize edilmiş liste bulunamadı. AnimeciX'te listeniz varsa sağ üstten 'Listeleri Güncelle'ye basın."
            )
            self.connect_btn.hide()
            self.notice_card.show()
            return

        self.notice_card.hide()
        self.chips_scroll.show()
        self.scroll_area.show()

        valid_ids = {l.get("id") for l in self._lists}
        if self._selected_list_id not in valid_ids:
            self._selected_list_id = self._lists[0].get("id")

        self._render_chips()
        self._render_selected_list()

    def _render_chips(self):
        while self.chips_layout.count():
            item = self.chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for lst in self._lists:
            lid = lst.get("id")
            name = lst.get("name") or "Liste"
            count = len(lst.get("items") or []) or int(lst.get("items_count") or 0)
            btn = QPushButton(f"{name} ({count})")
            btn.setProperty("class", "PrimaryButton" if lid == self._selected_list_id else "SecondaryButton")
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda checked=False, target_id=lid: self._select_list(target_id))
            self.chips_layout.addWidget(btn)
        self.chips_layout.addStretch()

    def _select_list(self, list_id):
        if list_id == self._selected_list_id:
            return
        self._selected_list_id = list_id
        self._render_chips()
        self._render_selected_list()

    def _column_count(self):
        available_width = max(1, self.scroll_area.viewport().width())
        return max(1, (available_width + 14) // 192)

    def _render_selected_list(self):
        selected = next((l for l in self._lists if l.get("id") == self._selected_list_id), None)
        items = (selected or {}).get("items") or []
        self._displayed_columns = self._column_count()

        self.grid_container.setUpdatesEnabled(False)
        try:
            while self.grid_layout.count():
                item = self.grid_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            if not items:
                empty = QLabel("Bu listede henüz anime bulunmuyor.")
                empty.setObjectName("EmptyNotice")
                self.grid_layout.addWidget(empty, 0, 0)
                return

            for i, anime in enumerate(items):
                card = AnimeCard(anime, self.thread_pool)
                card.clicked.connect(self.anime_selected.emit)
                self.grid_layout.addWidget(card, i // self._displayed_columns, i % self._displayed_columns)
        finally:
            self.grid_container.setUpdatesEnabled(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._lists:
            QTimer.singleShot(0, self._reflow_if_needed)

    def _reflow_if_needed(self):
        if self._lists and self._column_count() != self._displayed_columns:
            self._render_selected_list()

    def _sync_lists(self):
        if is_worker_running(self._sync_worker):
            return
        self.sync_btn.setEnabled(False)
        self.sync_btn.setText("Güncelleniyor...")
        self._sync_worker = AnimecixSyncWorker()
        self._sync_worker.finished_with_result.connect(self._on_sync_finished, Qt.QueuedConnection)
        start_background_worker(self, self._sync_worker)

    def _on_sync_finished(self, ok: bool, msg: str, _acc):
        if self.sender() is not self._sync_worker:
            return
        self._sync_worker = None
        self.sync_btn.setEnabled(True)
        self.sync_btn.setText("↻ Listeleri Güncelle")
        if ok:
            self.refresh_lists(force=True)
        else:
            QMessageBox.warning(self, "Liste Güncelleme", msg)
