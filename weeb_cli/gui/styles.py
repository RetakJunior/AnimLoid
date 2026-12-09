"""Multi-theme stylesheet builder for AnimLoid GUI."""

from typing import Dict, List, Tuple

DEFAULT_THEME = "orange_black"

THEME_OPTIONS: List[Tuple[str, str]] = [
    ("orange_black", "Turuncu - Siyah (Varsayılan)"),
    ("yellow_black", "Sarı - Siyah"),
    ("light", "Açık Ton"),
    ("dark", "Koyu Ton"),
    ("blue_black", "Mavi - Siyah"),
]

THEMES: Dict[str, Dict[str, str]] = {
    "orange_black": {
        "name": "Turuncu - Siyah",
        "bg_primary": "#09090b",
        "bg_sidebar": "#0e0e11",
        "bg_surface": "#141418",
        "bg_surface_alt": "#1b1b21",
        "bg_hover": "#231a14",
        "border": "#2a2521",
        "border_hover": "#f97316",
        "text_primary": "#f8fafc",
        "text_secondary": "#e4e4e7",
        "text_muted": "#9ca3af",
        "accent": "#ea580c",
        "accent_hover": "#f97316",
        "accent_pressed": "#c2410c",
        "accent_bright": "#fb923c",
        "accent_soft_bg": "#2a1608",
        "accent_soft_text": "#fdba74",
        "accent_soft_border": "#9a3412",
        "on_accent": "#ffffff",
        "success": "#10b981",
        "success_soft": "#34d399",
        "danger": "#ef4444",
        "danger_hover": "#f87171",
        "warning": "#f59e0b",
    },
    "yellow_black": {
        "name": "Sarı - Siyah",
        "bg_primary": "#09090b",
        "bg_sidebar": "#0e0e11",
        "bg_surface": "#141417",
        "bg_surface_alt": "#1c1b16",
        "bg_hover": "#262316",
        "border": "#2e2b20",
        "border_hover": "#eab308",
        "text_primary": "#fafafa",
        "text_secondary": "#e4e4e7",
        "text_muted": "#a1a1aa",
        "accent": "#eab308",
        "accent_hover": "#facc15",
        "accent_pressed": "#ca8a04",
        "accent_bright": "#fde047",
        "accent_soft_bg": "#272006",
        "accent_soft_text": "#fde047",
        "accent_soft_border": "#854d0e",
        "on_accent": "#09090b",
        "success": "#10b981",
        "success_soft": "#34d399",
        "danger": "#ef4444",
        "danger_hover": "#f87171",
        "warning": "#f59e0b",
    },
    "light": {
        "name": "Açık Ton",
        "bg_primary": "#f4f5f7",
        "bg_sidebar": "#ffffff",
        "bg_surface": "#ffffff",
        "bg_surface_alt": "#f1f5f9",
        "bg_hover": "#e2e8f0",
        "border": "#cbd5e1",
        "border_hover": "#ea580c",
        "text_primary": "#0f172a",
        "text_secondary": "#334155",
        "text_muted": "#64748b",
        "accent": "#ea580c",
        "accent_hover": "#f97316",
        "accent_pressed": "#c2410c",
        "accent_bright": "#ea580c",
        "accent_soft_bg": "#ffedd5",
        "accent_soft_text": "#9a3412",
        "accent_soft_border": "#fdba74",
        "on_accent": "#ffffff",
        "success": "#059669",
        "success_soft": "#047857",
        "danger": "#dc2626",
        "danger_hover": "#ef4444",
        "warning": "#d97706",
    },
    "dark": {
        "name": "Koyu Ton",
        "bg_primary": "#111215",
        "bg_sidebar": "#16181c",
        "bg_surface": "#1b1d22",
        "bg_surface_alt": "#22252b",
        "bg_hover": "#2a2e36",
        "border": "#323640",
        "border_hover": "#94a3b8",
        "text_primary": "#f8fafc",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "accent": "#475569",
        "accent_hover": "#64748b",
        "accent_pressed": "#334155",
        "accent_bright": "#cbd5e1",
        "accent_soft_bg": "#1e293b",
        "accent_soft_text": "#e2e8f0",
        "accent_soft_border": "#475569",
        "on_accent": "#ffffff",
        "success": "#10b981",
        "success_soft": "#34d399",
        "danger": "#ef4444",
        "danger_hover": "#f87171",
        "warning": "#f59e0b",
    },
    "blue_black": {
        "name": "Mavi - Siyah",
        "bg_primary": "#0b0c0e",
        "bg_sidebar": "#101114",
        "bg_surface": "#12151b",
        "bg_surface_alt": "#17191d",
        "bg_hover": "#202436",
        "border": "#292b30",
        "border_hover": "#3b82f6",
        "text_primary": "#f8fafc",
        "text_secondary": "#d8dadd",
        "text_muted": "#94a3b8",
        "accent": "#2563eb",
        "accent_hover": "#3b82f6",
        "accent_pressed": "#1d4ed8",
        "accent_bright": "#60a5fa",
        "accent_soft_bg": "#172554",
        "accent_soft_text": "#93c5fd",
        "accent_soft_border": "#1e3a8a",
        "on_accent": "#ffffff",
        "success": "#10b981",
        "success_soft": "#34d399",
        "danger": "#ef4444",
        "danger_hover": "#f87171",
        "warning": "#f59e0b",
    },
}


def get_theme_tokens(theme_key: str = DEFAULT_THEME) -> Dict[str, str]:
    """Return color tokens for a theme key, falling back to default."""
    return THEMES.get(theme_key, THEMES[DEFAULT_THEME])


def build_stylesheet(theme_key: str = DEFAULT_THEME) -> str:
    """Generate the complete Qt stylesheet for the requested theme."""
    t = get_theme_tokens(theme_key)
    return f"""
/* Global Application Styles */
QWidget {{
    background-color: {t['bg_primary']};
    color: {t['text_secondary']};
    font-family: 'Inter', 'Segoe UI', 'Ubuntu', 'Noto Sans', sans-serif;
    font-size: 13px;
    selection-background-color: {t['accent']};
    selection-color: {t['on_accent']};
}}

QMainWindow, QDialog {{
    background-color: {t['bg_primary']};
}}

QDialog {{
    border: 1px solid {t['border']};
}}

QMessageBox {{
    background-color: {t['bg_surface']};
}}

QLabel {{
    background-color: transparent;
}}

/* Sidebar */
QFrame#Sidebar {{
    background-color: {t['bg_sidebar']};
    border-right: 1px solid {t['border']};
    min-width: 196px;
    max-width: 196px;
}}

QFrame#SidebarInfoCard {{
    background-color: {t['bg_surface_alt']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 10px;
}}

QLabel#LogoTitle {{
    color: {t['text_primary']};
    font-size: 18px;
    font-weight: bold;
    padding-left: 5px;
}}

QLabel#LogoSubtitle {{
    color: {t['accent_bright']};
    font-size: 11px;
    font-weight: 600;
    padding-left: 5px;
}}

QLabel#ViewTitle {{
    color: {t['text_primary']};
    font-size: 18px;
    font-weight: bold;
}}

QLabel#DetailTitle {{
    color: {t['text_primary']};
    font-size: 20px;
    font-weight: bold;
}}

QLabel#HomeTitle {{
    color: {t['text_primary']};
    font-size: 24px;
    font-weight: 750;
}}

QLabel#HomeSubtitle, QLabel#MutedLabel {{
    color: {t['text_muted']};
    font-size: 12px;
}}

QLabel#SecondaryLabel {{
    color: {t['text_secondary']};
    font-size: 13px;
}}

QLabel#SectionTitle {{
    color: {t['text_primary']};
    font-size: 16px;
    font-weight: 700;
}}

QLabel#CardTitle {{
    color: {t['text_primary']};
    font-size: 14px;
    font-weight: bold;
}}

QLabel#AnimeCardTitle {{
    color: {t['text_primary']};
    font-weight: 600;
    font-size: 13px;
}}

QLabel#PosterPlaceholder {{
    background-color: {t['bg_surface_alt']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    color: {t['text_muted']};
}}

QLabel#PathBox {{
    color: {t['text_muted']};
    background-color: {t['bg_surface_alt']};
    padding: 6px 12px;
    border-radius: 6px;
    border: 1px solid {t['border']};
}}

QLabel#InfoTitle {{
    color: {t['text_primary']};
    font-size: 11px;
    font-weight: bold;
}}

QLabel#InfoSub {{
    color: {t['text_muted']};
    font-size: 10px;
}}

QLabel#StatTitle {{
    color: {t['text_muted']};
    font-size: 11px;
    font-weight: 500;
}}

QLabel#StatValue {{
    color: {t['text_primary']};
    font-size: 18px;
    font-weight: bold;
}}

QLabel#StatusSuccess {{
    color: {t['success']};
    font-weight: bold;
}}

QLabel#StatusDanger {{
    color: {t['danger']};
    font-weight: bold;
}}

QLabel#EmptyNotice {{
    color: {t['text_muted']};
    font-size: 14px;
    padding: 36px;
}}

QPushButton#ContinueButton {{
    text-align: left;
    color: {t['text_secondary']};
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 9px;
    padding: 8px 12px;
    font-size: 12px;
}}

QPushButton#ContinueButton:hover {{
    background-color: {t['bg_hover']};
    border-color: {t['border_hover']};
    color: {t['text_primary']};
}}

QLabel#EpisodeNotice {{
    color: {t['text_secondary']};
    background-color: {t['bg_surface_alt']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 14px;
}}

/* Nav Buttons */
QPushButton.NavButton {{
    background-color: transparent;
    color: {t['text_muted']};
    border: none;
    border-radius: 6px;
    padding: 9px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton.NavButton:hover {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
}}

QPushButton.NavButton:checked, QPushButton.NavButton[active="true"] {{
    background-color: {t['accent']};
    color: {t['on_accent']};
    font-weight: bold;
}}

/* Header & Top Bar */
QFrame#TopBar {{
    background-color: {t['bg_sidebar']};
    border-bottom: 1px solid {t['border']};
    padding: 8px 16px;
}}

/* Input Fields */
QLineEdit, QPlainTextEdit {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    color: {t['text_primary']};
    padding: 8px 12px;
    font-size: 13px;
}}

QLineEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {t['accent']};
    background-color: {t['bg_surface_alt']};
}}

QLineEdit::placeholder {{
    color: {t['text_muted']};
}}

/* SpinBox */
QSpinBox {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    color: {t['text_primary']};
    padding: 5px 10px;
}}

QSpinBox:focus {{
    border-color: {t['accent']};
}}

/* Buttons */
QPushButton.PrimaryButton {{
    background-color: {t['accent']};
    color: {t['on_accent']};
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: bold;
    font-size: 13px;
}}

QPushButton.PrimaryButton:hover {{
    background-color: {t['accent_hover']};
}}

QPushButton.PrimaryButton:pressed {{
    background-color: {t['accent_pressed']};
}}

QPushButton.PrimaryButton:disabled {{
    background-color: {t['border']};
    color: {t['text_muted']};
}}

QPushButton.SecondaryButton {{
    background-color: {t['bg_surface_alt']};
    color: {t['text_secondary']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 500;
}}

QPushButton.SecondaryButton:hover {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
    border-color: {t['border_hover']};
}}

QPushButton.SecondaryButton:pressed {{
    background-color: {t['bg_surface']};
}}

QPushButton.RecentSearchChip {{
    background-color: {t['bg_surface_alt']};
    color: {t['text_muted']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
}}

QPushButton.RecentSearchChip:hover {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
    border-color: {t['border_hover']};
}}

QPushButton.DangerButton {{
    background-color: {t['danger']};
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: bold;
}}

QPushButton.DangerButton:hover {{
    background-color: {t['danger_hover']};
}}

QPushButton.SuccessButton {{
    background-color: {t['success']};
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: bold;
}}

QPushButton.SuccessButton:hover {{
    background-color: {t['success_soft']};
}}

/* ComboBox */
QComboBox {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    color: {t['text_primary']};
    padding: 6px 12px;
    min-width: 130px;
}}

QComboBox:hover {{
    border-color: {t['border_hover']};
}}

QComboBox:focus {{
    border-color: {t['accent']};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {t['text_muted']};
    margin-right: 8px;
}}

QComboBox QAbstractItemView,
QComboBox QListView,
QComboBoxPrivateContainer,
QListView {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    selection-background-color: {t['accent']};
    selection-color: {t['on_accent']};
    color: {t['text_primary']};
    padding: 4px;
    outline: none;
}}

QComboBoxPrivateContainer {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
}}

QComboBox QAbstractItemView::viewport {{
    background-color: {t['bg_surface']};
}}

QComboBox QAbstractItemView::item,
QComboBox QListView::item {{
    background-color: {t['bg_surface']};
    color: {t['text_primary']};
    padding: 6px 10px;
    min-height: 24px;
    border-radius: 4px;
}}

QComboBox QAbstractItemView::item:selected,
QComboBox QAbstractItemView::item:hover,
QComboBox QListView::item:selected,
QComboBox QListView::item:hover {{
    background-color: {t['accent']};
    color: {t['on_accent']};
}}

/* Cards & Frames */
QFrame.Card, QFrame#SettingsCard, QFrame#StatCard, QFrame#ProfileCard {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}

QFrame.Card:hover {{
    border: 1px solid {t['border_hover']};
}}

QFrame#HistoryCard {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 10px;
    padding: 12px;
}}

QFrame#HistoryCard:hover {{
    border-color: {t['border_hover']};
    background-color: {t['bg_hover']};
}}

QFrame#EpisodeRow {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 4px;
}}

QFrame#EpisodeRow:hover {{
    border-color: {t['border_hover']};
    background-color: {t['bg_hover']};
}}

QFrame.AnimeCard {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}

QFrame.AnimeCard:hover {{
    border: 1px solid {t['border_hover']};
    background-color: {t['bg_hover']};
}}

QFrame#RecentWatchCard {{
    background-color: {t['bg_surface_alt']};
    border: 1px solid {t['border']};
    border-radius: 8px;
}}

QFrame#RecentWatchCard:hover {{
    border-color: {t['border_hover']};
    background-color: {t['bg_hover']};
}}

/* Tab Widget (Dialogs) */
QTabWidget::pane {{
    border: 1px solid {t['border']};
    border-radius: 8px;
    background-color: {t['bg_surface']};
    padding: 8px;
}}

QTabBar::tab {{
    background-color: {t['bg_surface_alt']};
    color: {t['text_muted']};
    border: 1px solid {t['border']};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 7px 14px;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    background-color: {t['accent']};
    color: {t['on_accent']};
    font-weight: bold;
}}

/* ScrollBars */
QScrollBar:vertical {{
    background-color: {t['bg_primary']};
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background-color: {t['border']};
    min-height: 25px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {t['accent']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
    background: none;
}}

QScrollBar:horizontal {{
    background-color: {t['bg_primary']};
    height: 8px;
    margin: 0px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal {{
    background-color: {t['border']};
    min-width: 25px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {t['accent']};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
    background: none;
}}

/* ScrollArea */
QScrollArea {{
    background-color: transparent;
    border: none;
}}

/* Table Widget */
QTableWidget {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    gridline-color: {t['border']};
    color: {t['text_primary']};
}}

QTableWidget::item {{
    padding: 8px;
    border-bottom: 1px solid {t['border']};
}}

QTableWidget::item:selected {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
}}

QHeaderView::section {{
    background-color: {t['bg_surface_alt']};
    color: {t['text_muted']};
    padding: 8px;
    font-weight: bold;
    border: none;
    border-bottom: 1px solid {t['border']};
}}

/* Progress Bar */
QProgressBar {{
    background-color: {t['bg_surface_alt']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    text-align: center;
    color: {t['text_primary']};
    font-size: 11px;
    font-weight: bold;
    height: 14px;
}}

QProgressBar::chunk {{
    background-color: {t['accent']};
    border-radius: 5px;
}}

/* Badges / Tags */
QLabel.Badge {{
    background-color: {t['bg_surface_alt']};
    color: {t['text_muted']};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel.BadgeAccent {{
    background-color: {t['accent_soft_bg']};
    color: {t['accent_soft_text']};
    border: 1px solid {t['accent_soft_border']};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
}}

QLabel.BadgeSuccess {{
    background-color: rgba(16, 185, 129, 0.18);
    color: {t['success_soft']};
    border: 1px solid rgba(16, 185, 129, 0.4);
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
}}

/* CheckBox */
QCheckBox {{
    color: {t['text_secondary']};
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border: 1px solid {t['border']};
    border-radius: 4px;
    background-color: {t['bg_surface']};
}}

QCheckBox::indicator:checked {{
    background-color: {t['accent']};
    border-color: {t['accent']};
}}

/* List Widget */
QListWidget {{
    background-color: {t['bg_surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 4px;
}}

QListWidget::item {{
    border-radius: 6px;
    padding: 8px 12px;
    margin: 2px 0px;
}}

QListWidget::item:hover {{
    background-color: {t['bg_hover']};
}}

QListWidget::item:selected {{
    background-color: {t['accent']};
    color: {t['on_accent']};
}}

/* Status Bar */
QStatusBar {{
    background-color: {t['bg_sidebar']};
    border-top: 1px solid {t['border']};
    color: {t['text_muted']};
    font-size: 12px;
}}
"""


DARK_THEME_QSS = build_stylesheet(DEFAULT_THEME)


def apply_app_theme(app, theme_key: str = DEFAULT_THEME) -> None:
    """Apply both QPalette and QSS stylesheet so native popups match the theme."""
    if app is None:
        return
    t = get_theme_tokens(theme_key)
    try:
        from PyQt5.QtGui import QColor, QPalette

        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(t["bg_primary"]))
        palette.setColor(QPalette.WindowText, QColor(t["text_primary"]))
        palette.setColor(QPalette.Base, QColor(t["bg_surface"]))
        palette.setColor(QPalette.AlternateBase, QColor(t["bg_surface_alt"]))
        palette.setColor(QPalette.ToolTipBase, QColor(t["bg_surface_alt"]))
        palette.setColor(QPalette.ToolTipText, QColor(t["text_primary"]))
        palette.setColor(QPalette.Text, QColor(t["text_primary"]))
        palette.setColor(QPalette.Button, QColor(t["bg_surface_alt"]))
        palette.setColor(QPalette.ButtonText, QColor(t["text_primary"]))
        palette.setColor(QPalette.Highlight, QColor(t["accent"]))
        palette.setColor(QPalette.HighlightedText, QColor(t["on_accent"]))
        app.setPalette(palette)
    except Exception:
        pass
    app.setStyleSheet(build_stylesheet(theme_key))

