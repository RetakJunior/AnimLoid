"""Detail View for AnimLoid GUI."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QScrollArea, QFrame, QListWidget, QListWidgetItem, 
    QDialog, QComboBox, QMessageBox, QProgressBar, QLineEdit
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QPixmap, QCursor

from weeb_cli.config import config
from weeb_cli.services.scraper import scraper
from weeb_cli.services.progress import progress_tracker
from weeb_cli.services.downloader import queue_manager
from weeb_cli.gui.workers import (
    DetailsWorker, StreamsWorker, PlayWorker, ImageLoaderWorker, SearchWorker,
    start_background_worker, start_image_worker,
)


class ServerSelectDialog(QDialog):
    def __init__(self, streams, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yayın Sunucusu Seç")
        self.setFixedSize(380, 200)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        info_label = QLabel("Kullanılabilir sunucular arasından seçim yapın:")
        layout.addWidget(info_label)

        self.server_combo = QComboBox()
        for s in streams:
            server_name = s.get("server", "Bilinmeyen Sunucu").upper()
            quality = s.get("quality", "Auto")
            self.server_combo.addItem(f"{server_name} ({quality})", s)
        layout.addWidget(self.server_combo)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("İptal")
        cancel_btn.setProperty("class", "SecondaryButton")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        play_btn = QPushButton("Oynat")
        play_btn.setProperty("class", "PrimaryButton")
        play_btn.clicked.connect(self.accept)
        btn_layout.addWidget(play_btn)

        layout.addLayout(btn_layout)

    def get_selected_stream(self):
        return self.server_combo.currentData()


class EpisodeRowWidget(QFrame):
    play_requested = pyqtSignal(dict)
    download_requested = pyqtSignal(dict)

    def __init__(self, episode_data: dict, is_watched: bool = False):
        super().__init__()
        self.episode_data = episode_data
        self.setObjectName("EpisodeRow")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(12)

        # Watched Status Icon
        status_icon = QLabel("✓" if is_watched else "●")
        if is_watched:
            status_icon.setObjectName("StatusSuccess")
            status_icon.setToolTip("İzlendi")
        else:
            status_icon.setObjectName("MutedLabel")
            status_icon.setToolTip("İzlenmedi")
        layout.addWidget(status_icon)

        # Episode Number & Title
        ep_num = episode_data.get("number") or episode_data.get("ep_num") or 1
        ep_title = episode_data.get("title") or episode_data.get("name") or f"Bölüm {ep_num}"
        
        label_text = f"<b>Bölüm {ep_num}</b>: {ep_title}"
        self.title_label = QLabel(label_text)
        self.title_label.setObjectName("SecondaryLabel")
        layout.addWidget(self.title_label, stretch=1)

        # Download Button
        dl_btn = QPushButton("⇩ İndir")
        dl_btn.setProperty("class", "SecondaryButton")
        dl_btn.setCursor(QCursor(Qt.PointingHandCursor))
        dl_btn.clicked.connect(lambda: self.download_requested.emit(self.episode_data))
        layout.addWidget(dl_btn)

        # Play Button
        play_btn = QPushButton("▶ İzle")
        play_btn.setProperty("class", "PrimaryButton")
        play_btn.setCursor(QCursor(Qt.PointingHandCursor))
        play_btn.clicked.connect(lambda: self.play_requested.emit(self.episode_data))
        layout.addWidget(play_btn)


class DetailView(QWidget):
    back_clicked = pyqtSignal()
    episode_watched = pyqtSignal(str, int)

    def __init__(self):
        super().__init__()
        self.current_anime = None
        self.details_data = None
        self.details_worker = None
        self.streams_worker = None
        self.play_worker = None
        self.alternate_worker = None
        self.current_source = config.get("scraping_source", "animecix")
        self._pending_source = None
        self._expected_cover_url = None
        self._all_episodes = []
        self._filtered_episodes = []
        self._completed_eps = set()
        self._rendered_count = 0
        self._chunk_size = 60
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 16, 24, 20)
        main_layout.setSpacing(14)

        # Top Navigation Row
        top_row = QHBoxLayout()
        self.back_btn = QPushButton("← Geri Dön")
        self.back_btn.setProperty("class", "SecondaryButton")
        self.back_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.back_btn.clicked.connect(self.back_clicked.emit)
        top_row.addWidget(self.back_btn)

        self.header_title = QLabel("Anime Detayları")
        self.header_title.setObjectName("ViewTitle")
        top_row.addWidget(self.header_title)
        top_row.addStretch()

        main_layout.addLayout(top_row)

        # Loading Indicator
        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setFixedHeight(3)
        self.loading_bar.hide()
        main_layout.addWidget(self.loading_bar)

        # Scroll Content
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(16)

        # Header Info Card
        self.header_card = QFrame()
        self.header_card.setProperty("class", "Card")
        header_card_layout = QHBoxLayout(self.header_card)
        header_card_layout.setContentsMargins(16, 16, 16, 16)
        header_card_layout.setSpacing(20)

        # Poster Image
        self.poster_label = QLabel()
        self.poster_label.setFixedSize(160, 230)
        self.poster_label.setAlignment(Qt.AlignCenter)
        self.poster_label.setObjectName("PosterPlaceholder")
        self.poster_label.setText("Yükleniyor...")
        header_card_layout.addWidget(self.poster_label)

        # Info Section
        info_layout = QVBoxLayout()
        info_layout.setSpacing(8)

        self.title_label = QLabel("Anime Başlığı")
        self.title_label.setObjectName("DetailTitle")
        self.title_label.setWordWrap(True)
        info_layout.addWidget(self.title_label)

        # Meta tags
        self.tags_layout = QHBoxLayout()
        self.tags_layout.setSpacing(6)
        info_layout.addLayout(self.tags_layout)

        # Synopsis
        self.desc_label = QLabel("Açıklama yükleniyor...")
        self.desc_label.setObjectName("SecondaryLabel")
        self.desc_label.setWordWrap(True)
        self.desc_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        info_layout.addWidget(self.desc_label, stretch=1)

        header_card_layout.addLayout(info_layout, stretch=1)
        self.content_layout.addWidget(self.header_card)

        # Episodes Section Title
        ep_header = QHBoxLayout()
        self.episodes_count_label = QLabel("Bölümler")
        self.episodes_count_label.setObjectName("SectionTitle")
        ep_header.addWidget(self.episodes_count_label)
        ep_header.addStretch()

        source_label = QLabel("Kaynak")
        source_label.setObjectName("MutedLabel")
        ep_header.addWidget(source_label)
        self.source_combo = QComboBox()
        self.source_combo.setMinimumWidth(150)
        for provider in scraper.get_available_sources():
            flag = "🇹🇷" if provider.get("lang") == "tr" else "🌐"
            self.source_combo.addItem(f"{flag} {provider['name'].capitalize()}", provider["name"])
        ep_header.addWidget(self.source_combo)

        self.retry_button = QPushButton("↻ Yeniden yükle")
        self.retry_button.setProperty("class", "SecondaryButton")
        self.retry_button.setCursor(QCursor(Qt.PointingHandCursor))
        self.retry_button.clicked.connect(self._retry_current_anime)
        ep_header.addWidget(self.retry_button)

        self.content_layout.addLayout(ep_header)

        # Episode Filter Bar (Season + Quick Episode Search)
        self.filter_bar = QHBoxLayout()
        self.filter_bar.setSpacing(8)
        self.season_filter = QComboBox()
        self.season_filter.addItem("Tüm Sezonlar", None)
        self.season_filter.currentIndexChanged.connect(self._apply_episode_filters)
        self.filter_bar.addWidget(self.season_filter)

        self.ep_search_input = QLineEdit()
        self.ep_search_input.setPlaceholderText("Bölüm no veya isim ara...")
        self.ep_search_input.setClearButtonEnabled(True)
        self.ep_search_input.textChanged.connect(self._apply_episode_filters)
        self.filter_bar.addWidget(self.ep_search_input, stretch=1)
        self.content_layout.addLayout(self.filter_bar)

        # Episodes Container
        self.episodes_container = QVBoxLayout()
        self.episodes_container.setSpacing(8)
        self.content_layout.addLayout(self.episodes_container)

        # Load More Episodes Row (for long series like One Piece)
        self.ep_more_row = QHBoxLayout()
        self.ep_more_btn = QPushButton("Sonraki Bölümleri Göster")
        self.ep_more_btn.setProperty("class", "SecondaryButton")
        self.ep_more_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.ep_more_btn.clicked.connect(self._render_next_episode_chunk)
        self.ep_more_btn.hide()
        self.ep_more_row.addWidget(self.ep_more_btn)

        self.ep_all_btn = QPushButton("Tümünü Göster")
        self.ep_all_btn.setProperty("class", "SecondaryButton")
        self.ep_all_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.ep_all_btn.clicked.connect(self._render_all_remaining_episodes)
        self.ep_all_btn.hide()
        self.ep_more_row.addWidget(self.ep_all_btn)
        self.ep_more_row.addStretch()
        self.content_layout.addLayout(self.ep_more_row)

        self.scroll_area.setWidget(self.content_widget)
        main_layout.addWidget(self.scroll_area, stretch=1)

    def load_anime(self, anime_data: dict, source_name: str = None, force_refresh: bool = False):
        # Ignore a slower source-switch search if the user opened another title.
        self.alternate_worker = None
        self._pending_source = None
        self._all_episodes = []
        self._filtered_episodes = []
        self._rendered_count = 0
        self.ep_more_btn.hide()
        self.ep_all_btn.hide()
        self.ep_search_input.blockSignals(True)
        self.ep_search_input.clear()
        self.ep_search_input.blockSignals(False)
        self.season_filter.blockSignals(True)
        self.season_filter.clear()
        self.season_filter.addItem("Tüm Sezonlar", None)
        self.season_filter.blockSignals(False)
        self.current_anime = anime_data
        self.current_source = source_name or anime_data.get("source") or config.get("scraping_source", "animecix")
        config.set("scraping_source", self.current_source)
        source_index = self.source_combo.findData(self.current_source)
        if source_index >= 0:
            self.source_combo.setCurrentIndex(source_index)
        self.details_data = None
        self._expected_cover_url = None
        title = anime_data.get("title") or anime_data.get("name") or "Anime"
        self.title_label.setText(title)
        self.header_title.setText(title)
        self.desc_label.setText("Detaylar yükleniyor...")
        self.poster_label.setText("Yükleniyor...")
        self.loading_bar.show()
        self.episodes_count_label.setText("Bölümler yükleniyor…")

        # Clear tags
        while self.tags_layout.count():
            item = self.tags_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Clear episodes
        while self.episodes_container.count():
            item = self.episodes_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Load cover immediately if available
        cover_url = anime_data.get("cover")
        if cover_url:
            self._expected_cover_url = cover_url
            self._image_worker1 = ImageLoaderWorker(cover_url, self.poster_label.size(), parent=self)
            self._image_worker1.signals.image_loaded.connect(self._on_image_loaded, Qt.QueuedConnection)
            self._image_worker1.signals.image_failed.connect(self._on_image_failed, Qt.QueuedConnection)
            start_image_worker(self._image_worker1)
        else:
            self.poster_label.setText("Afiş bulunamadı")

        # Fetch details
        slug = anime_data.get("slug") or anime_data.get("id")
        source = self.current_source

        self.details_worker = DetailsWorker(slug, source, force_refresh=force_refresh)
        self.details_worker.details_ready.connect(self._on_details_ready, Qt.QueuedConnection)
        self.details_worker.error_occurred.connect(self._on_details_error, Qt.QueuedConnection)
        start_background_worker(self, self.details_worker)

    def _on_image_loaded(self, url, image):
        if url != self._expected_cover_url:
            return
        if not image.isNull():
            self.poster_label.setPixmap(QPixmap.fromImage(image))

    def _on_image_failed(self, url):
        if url == self._expected_cover_url:
            self.poster_label.setText("Afiş yüklenemedi")

    def _retry_current_anime(self):
        if not self.current_anime:
            return
        source = self.source_combo.currentData() or self.current_source
        if source != self.current_source:
            self._search_in_alternate_source(source)
            return
        self.load_anime(self.current_anime, source, force_refresh=True)

    def _search_in_alternate_source(self, source):
        title = self.current_anime.get("title") or self.current_anime.get("name") or ""
        if not title:
            return
        self._pending_source = source
        self.loading_bar.show()
        self.desc_label.setText(f"{source.capitalize()} kaynağında aranıyor…")
        self.episodes_count_label.setText("Kaynak değiştiriliyor…")
        while self.episodes_container.count():
            item = self.episodes_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.alternate_worker = SearchWorker(title, source)
        self.alternate_worker.results_ready.connect(self._on_alternate_results, Qt.QueuedConnection)
        self.alternate_worker.error_occurred.connect(self._on_alternate_error, Qt.QueuedConnection)
        start_background_worker(self, self.alternate_worker)

    def _on_alternate_results(self, results):
        if self.sender() is not self.alternate_worker:
            return
        self.alternate_worker = None
        self.loading_bar.hide()
        if not results:
            source = self._pending_source or self.current_source
            self._show_alternate_error(f"{source.capitalize()} kaynağında bu anime bulunamadı.")
            return
        anime = next((item for item in results if item.get("playable") is True), None)
        if anime is None:
            anime = next((item for item in results if item.get("playable") is not False), None)
        if anime is None:
            source = self._pending_source or self.current_source
            self._show_alternate_error(f"{source.capitalize()} kaynağında izlenebilir bölüm bulunamadı.")
            return
        source = self._pending_source or self.current_source
        self._pending_source = None
        anime["source"] = source
        self.load_anime(anime, source)

    def _on_alternate_error(self, message):
        if self.sender() is not self.alternate_worker:
            return
        self.alternate_worker = None
        self._show_alternate_error(message)

    def _show_alternate_error(self, message):
        self._pending_source = None
        source_index = self.source_combo.findData(self.current_source)
        if source_index >= 0:
            self.source_combo.setCurrentIndex(source_index)
        self.loading_bar.hide()
        self.episodes_count_label.setText("Kaynak yanıt vermedi")
        unavailable = QLabel(f"{message}\nFarklı bir kaynak seçip yeniden deneyebilirsin.")
        unavailable.setWordWrap(True)
        unavailable.setObjectName("EpisodeNotice")
        while self.episodes_container.count():
            item = self.episodes_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.episodes_container.addWidget(unavailable)

    def _on_details_ready(self, details: dict):
        if self.sender() is not self.details_worker:
            return
        self.details_worker = None
        self.loading_bar.hide()
        self.details_data = details

        # Description
        desc = details.get("description") or details.get("synopsis") or "Açıklama bulunmuyor."
        self.desc_label.setText(desc)

        # Tags
        while self.tags_layout.count():
            item = self.tags_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        year = details.get("year")
        if year:
            yb = QLabel(f"• {year}")
            yb.setProperty("class", "Badge")
            self.tags_layout.addWidget(yb)

        status = details.get("status")
        if status:
            sb = QLabel(f"● {status}")
            sb.setProperty("class", "BadgeSuccess")
            self.tags_layout.addWidget(sb)

        genres = details.get("genres", [])
        for g in genres[:4]:
            gb = QLabel(str(g))
            gb.setProperty("class", "BadgeAccent")
            self.tags_layout.addWidget(gb)

        self.tags_layout.addStretch()

        # Update cover if details had a better one
        cover_url = details.get("cover")
        if cover_url and cover_url != self._expected_cover_url:
            self._expected_cover_url = cover_url
            self._image_worker2 = ImageLoaderWorker(cover_url, self.poster_label.size(), parent=self)
            self._image_worker2.signals.image_loaded.connect(self._on_image_loaded, Qt.QueuedConnection)
            self._image_worker2.signals.image_failed.connect(self._on_image_failed, Qt.QueuedConnection)
            start_image_worker(self._image_worker2)

        # Episodes
        episodes = details.get("episodes", [])
        self.episodes_count_label.setText(f"Bölümler ({len(episodes)} Bölüm)")

        if not episodes:
            unavailable = QLabel(
                "Bu kaynakta bölüm bulunamadı ya da kaynak şu anda yanıt vermiyor. "
                "Yukarıdan başka bir kaynak seçip Yeniden yükle'ye bas."
            )
            unavailable.setWordWrap(True)
            unavailable.setObjectName("EpisodeNotice")
            self.episodes_container.addWidget(unavailable)
            return

        slug = details.get("slug") or details.get("id") or self.current_anime.get("slug")
        progress = progress_tracker.get_anime_progress(slug)
        self._completed_eps = set(progress.get("completed", []))
        self._all_episodes = episodes

        seasons = sorted({int(ep.get("season") or 1) for ep in episodes})
        self.season_filter.blockSignals(True)
        self.season_filter.clear()
        self.season_filter.addItem(f"Tüm Sezonlar ({len(episodes)})", None)
        for s in seasons:
            count_s = sum(1 for ep in episodes if int(ep.get("season") or 1) == s)
            self.season_filter.addItem(f"Sezon {s} ({count_s})", s)
        self.season_filter.blockSignals(False)
        self.season_filter.setVisible(len(seasons) > 1)

        self._apply_episode_filters()

    def _clear_episode_rows(self):
        while self.episodes_container.count():
            item = self.episodes_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _apply_episode_filters(self):
        if not self._all_episodes:
            return
        selected_season = self.season_filter.currentData()
        query = self.ep_search_input.text().strip().lower()

        filtered = []
        for ep in self._all_episodes:
            if selected_season is not None and int(ep.get("season") or 1) != int(selected_season):
                continue
            if query:
                ep_num = str(ep.get("number") or ep.get("ep_num") or "")
                ep_title = str(ep.get("title") or ep.get("name") or "").lower()
                if query not in ep_num and query not in ep_title:
                    continue
            filtered.append(ep)

        self._filtered_episodes = filtered
        self._rendered_count = 0
        self._clear_episode_rows()
        self._render_next_episode_chunk()

    def _render_next_episode_chunk(self):
        end = min(len(self._filtered_episodes), self._rendered_count + self._chunk_size)
        self._append_episode_range(self._rendered_count, end)

    def _render_all_remaining_episodes(self):
        self._append_episode_range(self._rendered_count, len(self._filtered_episodes))

    def _append_episode_range(self, start: int, end: int):
        if start >= end:
            self._update_more_buttons()
            return
        self.content_widget.setUpdatesEnabled(False)
        try:
            for ep in self._filtered_episodes[start:end]:
                ep_num = ep.get("number") or ep.get("ep_num") or 1
                is_watched = ep_num in self._completed_eps
                row = EpisodeRowWidget(ep, is_watched=is_watched)
                row.play_requested.connect(self._on_play_requested)
                row.download_requested.connect(self._on_download_requested)
                self.episodes_container.addWidget(row)
            self._rendered_count = end
        finally:
            self.content_widget.setUpdatesEnabled(True)
        self._update_more_buttons()

    def _update_more_buttons(self):
        remaining = len(self._filtered_episodes) - self._rendered_count
        if remaining > 0:
            next_batch = min(remaining, self._chunk_size)
            self.ep_more_btn.setText(f"Sonraki {next_batch} Bölümü Göster ({remaining} kaldı)")
            self.ep_more_btn.show()
            self.ep_all_btn.setText(f"Tümünü Göster (+{remaining})")
            self.ep_all_btn.show()
        else:
            self.ep_more_btn.hide()
            self.ep_all_btn.hide()

    def _on_details_error(self, err_msg):
        if self.sender() is not self.details_worker:
            return
        self.details_worker = None
        self.loading_bar.hide()
        self.desc_label.setText(f"Hata: {err_msg}")
        self.episodes_count_label.setText("Bölümler yüklenemedi")
        unavailable = QLabel(
            f"{err_msg}\nBiraz sonra yeniden deneyebilir veya başka bir kaynak seçebilirsin."
        )
        unavailable.setWordWrap(True)
        unavailable.setObjectName("EpisodeNotice")
        self.episodes_container.addWidget(unavailable)

    def _on_play_requested(self, episode_data: dict):
        if not self.details_data:
            return
        anime_id = self.details_data.get("id") or self.current_anime.get("id") or self.current_anime.get("slug")
        ep_id = episode_data.get("id")
        
        self.loading_bar.show()
        source = self.current_source

        self.streams_worker = StreamsWorker(anime_id, ep_id, source)
        self.streams_worker.streams_ready.connect(self._on_streams_ready, Qt.QueuedConnection)
        self.streams_worker.error_occurred.connect(self._on_streams_error, Qt.QueuedConnection)
        self.streams_worker.setProperty("episode_data", episode_data)
        start_background_worker(self, self.streams_worker)

    def _on_streams_ready(self, links: list):
        worker = self.sender()
        if worker is not self.streams_worker:
            return
        self.streams_worker = None
        episode_data = worker.property("episode_data") or {}
        self.loading_bar.hide()
        if not links:
            QMessageBox.warning(self, "Yayın Hatası", "Bu bölüm için oynatılabilir bir yayın bağlantısı bulunamadı.")
            return

        selected_stream = links[0]
        if len(links) > 1:
            dialog = ServerSelectDialog(links, self)
            if dialog.exec_() == QDialog.Accepted:
                selected_stream = dialog.get_selected_stream()
            else:
                return

        url = selected_stream.get("url")
        headers = selected_stream.get("headers", {})
        anime_title = self.details_data.get("title") or self.current_anime.get("title")
        ep_num = episode_data.get("number") or 1
        total_eps = self.details_data.get("total_episodes") or len(self.details_data.get("episodes", []))

        # Mark as watched
        slug = self.details_data.get("slug") or self.current_anime.get("slug")
        progress_tracker.mark_watched(slug, ep_num, title=anime_title, total_episodes=total_eps)
        self.episode_watched.emit(slug, ep_num)

        # Launch Player in Background
        self.play_worker = PlayWorker(
            url=url,
            title=f"{anime_title} - Bölüm {ep_num}",
            headers=headers,
            anime_title=anime_title,
            episode_number=ep_num,
            total_episodes=total_eps
        )
        start_background_worker(self, self.play_worker)

    def _on_streams_error(self, err_msg):
        if self.sender() is not self.streams_worker:
            return
        self.streams_worker = None
        self.loading_bar.hide()
        QMessageBox.warning(self, "Yayın Hatası", f"Yayın alınırken hata oluştu: {err_msg}")

    def _on_download_requested(self, episode_data: dict):
        anime_title = self.details_data.get("title") or self.current_anime.get("title")
        slug = self.details_data.get("slug") or self.current_anime.get("slug")
        
        episodes_to_add = [episode_data]
        added = queue_manager.add_to_queue(anime_title, episodes_to_add, slug)
        
        if added > 0:
            queue_manager.start_queue()
            QMessageBox.information(self, "İndirme Eklendi", f"'{anime_title} - Bölüm {episode_data.get('number')}' indirme kuyruğuna eklendi.")
        else:
            QMessageBox.information(self, "Bilgi", "Bu bölüm zaten indirme kuyruğunda yer alıyor.")
