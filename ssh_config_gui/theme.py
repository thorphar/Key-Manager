"""Application theme and branding."""

from __future__ import annotations

import math
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_ICON_PNG = _ASSETS_DIR / "icon.png"
_ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)

APP_NAME = "Key Manager"
APP_TAGLINE = "SSH & AWS profiles"
THEME_SETTING_KEY = "theme"
ThemePreference = Literal["system", "light", "dark"]
ThemeMode = Literal["light", "dark"]

LIGHT_COLORS = {
    "bg": "#F4F6F8",
    "surface": "#FFFFFF",
    "sidebar": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#64748B",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "accent_soft": "#EFF6FF",
    "danger": "#DC2626",
    "danger_soft": "#FEF2F2",
    "success": "#16A34A",
    "hover": "#F1F5F9",
    "hover_strong": "#F8FAFC",
    "border_strong": "#CBD5E1",
    "alternate": "#F8FAFC",
    "on_accent": "#FFFFFF",
}

DARK_COLORS = {
    "bg": "#0F172A",
    "surface": "#1E293B",
    "sidebar": "#1E293B",
    "border": "#334155",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "accent": "#3B82F6",
    "accent_hover": "#2563EB",
    "accent_soft": "#1E3A5F",
    "danger": "#F87171",
    "danger_soft": "#450A0A",
    "success": "#4ADE80",
    "hover": "#334155",
    "hover_strong": "#293548",
    "border_strong": "#475569",
    "alternate": "#293548",
    "on_accent": "#FFFFFF",
}

COLORS = dict(LIGHT_COLORS)
_current_preference: ThemePreference = "system"
_current_mode: ThemeMode = "light"


def current_theme() -> ThemeMode:
    return _current_mode


def current_theme_preference() -> ThemePreference:
    return _current_preference


def detect_system_theme() -> ThemeMode:
    app = QApplication.instance()
    if app is not None:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
    return "light"


def resolve_theme(preference: ThemePreference) -> ThemeMode:
    if preference == "system":
        return detect_system_theme()
    return preference


def load_theme_preference(settings: QSettings | None = None) -> ThemePreference:
    store = settings if settings is not None else QSettings()
    value = store.value(THEME_SETTING_KEY, "system")
    if isinstance(value, str):
        normalized = value.lower().strip()
        if normalized in ("system", "light", "dark"):
            return normalized  # type: ignore[return-value]
    return "system"


def save_theme_preference(preference: ThemePreference, settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue(THEME_SETTING_KEY, preference)


def make_terminal_icon(size: int = 20) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    margin = max(2, size // 6)
    body = QPainterPath()
    body.addRoundedRect(margin, margin, size - margin * 2, size - margin * 2, 3, 3)
    painter.fillPath(body, QColor(COLORS["muted"]))

    painter.setPen(QColor(COLORS["on_accent"]))
    font = QFont("Consolas", max(7, size // 3))
    font.setWeight(QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, ">_")
    painter.end()
    return QIcon(pix)


def make_star_icon(size: int = 18, *, filled: bool = False) -> QIcon:
    """Favorite star glyph (outline or filled)."""
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)

    color = QColor(COLORS["accent"] if filled else COLORS["muted"])
    cx = cy = size / 2
    outer = size * 0.42
    inner = size * 0.18
    path = QPainterPath()
    for i in range(10):
        angle = math.radians(-90 + i * 36)
        radius = outer if i % 2 == 0 else inner
        point = QPointF(cx + radius * math.cos(angle), cy + radius * math.sin(angle))
        if i == 0:
            path.moveTo(point)
        else:
            path.lineTo(point)
    path.closeSubpath()

    if filled:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPath(path)
    else:
        pen = QPen(color)
        pen.setWidthF(1.4)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
    painter.end()
    return QIcon(pix)


def make_plus_icon(size: int = 16) -> QIcon:
    """Add / plus glyph."""
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)
    pen = QPen(QColor(COLORS["muted"]))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    mid = size / 2
    inset = size * 0.22
    painter.drawLine(QPointF(inset, mid), QPointF(size - inset, mid))
    painter.drawLine(QPointF(mid, inset), QPointF(mid, size - inset))
    painter.end()
    return QIcon(pix)


def make_trash_icon(size: int = 16) -> QIcon:
    """Remove / trash bin glyph."""
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)
    pen = QPen(QColor(COLORS["muted"]))
    pen.setWidthF(1.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    # Lid
    lid_y = size * 0.28
    painter.drawLine(QPointF(size * 0.18, lid_y), QPointF(size * 0.82, lid_y))
    # Handle
    handle_top = size * 0.14
    painter.drawLine(QPointF(size * 0.38, lid_y), QPointF(size * 0.38, handle_top))
    painter.drawLine(QPointF(size * 0.62, lid_y), QPointF(size * 0.62, handle_top))
    painter.drawLine(QPointF(size * 0.38, handle_top), QPointF(size * 0.62, handle_top))
    # Body (slightly tapered)
    body = QPainterPath()
    body.moveTo(QPointF(size * 0.26, lid_y + 1.2))
    body.lineTo(QPointF(size * 0.74, lid_y + 1.2))
    body.lineTo(QPointF(size * 0.68, size * 0.86))
    body.lineTo(QPointF(size * 0.32, size * 0.86))
    body.closeSubpath()
    painter.drawPath(body)
    # Inner lines
    for x in (0.42, 0.50, 0.58):
        painter.drawLine(QPointF(size * x, lid_y + 3.0), QPointF(size * x, size * 0.78))

    painter.end()
    return QIcon(pix)


def _nav_icon_canvas(logical_size: int) -> tuple[QPixmap, QPainter, QColor]:
    """Paint at 2× into a plain pixmap; QListWidget scales via setIconSize."""
    scale = 2
    pix = QPixmap(logical_size * scale, logical_size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)
    return pix, painter, QColor(COLORS["muted"])


def _nav_pen(color: QColor) -> QPen:
    pen = QPen(color)
    pen.setWidthF(1.5)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def make_nav_ssh_icon(size: int = 20) -> QIcon:
    """Terminal / SSH host glyph."""
    pix, painter, color = _nav_icon_canvas(size)
    painter.setPen(_nav_pen(color))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    m = 3.0
    body = QPainterPath()
    body.addRoundedRect(m, m, size - 2 * m, size - 2 * m, 3.0, 3.0)
    painter.drawPath(body)

    cx, cy = size * 0.36, size * 0.52
    painter.drawLine(QPointF(cx, cy - 3.5), QPointF(cx + 4.0, cy))
    painter.drawLine(QPointF(cx + 4.0, cy), QPointF(cx, cy + 3.5))
    painter.drawLine(QPointF(cx + 5.5, cy + 3.5), QPointF(cx + 10.0, cy + 3.5))
    painter.end()
    return QIcon(pix)


def make_nav_aws_config_icon(size: int = 20) -> QIcon:
    """Config / document glyph."""
    pix, painter, color = _nav_icon_canvas(size)
    painter.setPen(_nav_pen(color))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    left, top = 5.0, 3.5
    width, height = 10.0, 13.0
    fold = 3.0
    path = QPainterPath()
    path.moveTo(left, top)
    path.lineTo(left + width - fold, top)
    path.lineTo(left + width, top + fold)
    path.lineTo(left + width, top + height)
    path.lineTo(left, top + height)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(left + width - fold, top), QPointF(left + width - fold, top + fold))
    painter.drawLine(QPointF(left + width - fold, top + fold), QPointF(left + width, top + fold))
    painter.drawLine(QPointF(7.0, 9.0), QPointF(13.0, 9.0))
    painter.drawLine(QPointF(7.0, 11.5), QPointF(13.0, 11.5))
    painter.drawLine(QPointF(7.0, 14.0), QPointF(12.0, 14.0))
    painter.end()
    return QIcon(pix)


def make_nav_aws_credentials_icon(size: int = 20) -> QIcon:
    """Key / credentials glyph."""
    pix, painter, color = _nav_icon_canvas(size)
    painter.setPen(_nav_pen(color))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    painter.drawEllipse(QPointF(7.0, 9.0), 3.5, 3.5)
    painter.drawLine(QPointF(10.5, 9.0), QPointF(16.5, 9.0))
    painter.drawLine(QPointF(14.0, 9.0), QPointF(14.0, 12.5))
    painter.drawLine(QPointF(16.0, 9.0), QPointF(16.0, 11.5))
    painter.end()
    return QIcon(pix)


def make_nav_settings_icon(size: int = 20) -> QIcon:
    """Settings / gear glyph."""
    pix, painter, color = _nav_icon_canvas(size)
    painter.setPen(_nav_pen(color))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    cx = cy = size / 2
    outer = 4.5
    inner = 2.2
    tooth = 1.6
    painter.drawEllipse(QPointF(cx, cy), outer, outer)
    painter.drawEllipse(QPointF(cx, cy), inner, inner)
    for angle in (0, 45, 90, 135, 180, 225, 270, 315):
        rad = math.radians(angle)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        painter.drawLine(
            QPointF(cx + outer * 0.85 * cos_a, cy + outer * 0.85 * sin_a),
            QPointF(cx + (outer + tooth) * cos_a, cy + (outer + tooth) * sin_a),
        )
    painter.end()
    return QIcon(pix)


def make_nav_icons(size: int = 20) -> tuple[QIcon, QIcon, QIcon, QIcon]:
    return (
        make_nav_ssh_icon(size),
        make_nav_aws_config_icon(size),
        make_nav_aws_credentials_icon(size),
        make_nav_settings_icon(size),
    )


def assets_dir() -> Path:
    """Directory containing bundled assets (dev tree or PyInstaller extract)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return _ASSETS_DIR


def icon_png_path() -> Path:
    return assets_dir() / "icon.png"


@lru_cache(maxsize=1)
def make_app_icon() -> QIcon:
    path = icon_png_path()
    if path.is_file():
        source = QPixmap(str(path))
        if not source.isNull():
            icon = QIcon()
            for size in _ICON_SIZES:
                scaled = source.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                icon.addPixmap(scaled)
            return icon
    return _fallback_app_icon()


def _fallback_app_icon(size: int = 64) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    path = QPainterPath()
    path.addRoundedRect(4, 4, size - 8, size - 8, size * 0.22, size * 0.22)
    painter.fillPath(path, QColor(COLORS["accent"]))

    painter.setPen(QColor(COLORS["on_accent"]))
    font = QFont("Segoe UI", int(size * 0.42))
    font.setWeight(QFont.Weight.DemiBold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "K")
    painter.end()
    return QIcon(pix)


def _apply_palette(app: QApplication) -> None:
    c = COLORS
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(c["bg"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(c["text"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(c["surface"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(c["alternate"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(c["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(c["surface"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(c["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(c["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(c["on_accent"]))
    app.setPalette(palette)


def apply_theme(app: QApplication, preference: ThemePreference | None = None) -> ThemeMode:
    global _current_mode, _current_preference

    resolved_preference: ThemePreference = (
        preference if preference is not None else load_theme_preference()
    )
    _current_preference = resolved_preference
    resolved = resolve_theme(resolved_preference)
    _current_mode = resolved
    COLORS.clear()
    COLORS.update(DARK_COLORS if resolved == "dark" else LIGHT_COLORS)

    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    _apply_palette(app)

    c = COLORS
    # Do NOT set background on QWidget globally — it paints child widgets and
    # causes white/gray blocks behind text inside fields and labels.
    app.setStyleSheet(
        f"""
        QMainWindow {{
            background-color: {c['bg']};
            color: {c['text']};
        }}

        QLabel {{
            background: transparent;
            color: {c['text']};
            border: none;
        }}

        #sidebar {{
            background-color: {c['sidebar']};
            border-right: 1px solid {c['border']};
        }}

        #sidebarTitle {{
            font-size: 15px;
            font-weight: 600;
            padding: 4px 0;
        }}

        #sidebarSubtitle {{
            color: {c['muted']};
            font-size: 11px;
        }}

        QListWidget#navList {{
            background: transparent;
            border: none;
            outline: none;
            padding: 4px 2px;
        }}

        QListWidget#navList::item {{
            color: {c['muted']};
            border-radius: 8px;
            padding: 8px 10px;
            margin: 2px 0;
            min-height: 28px;
        }}

        QListWidget#navList::item:selected {{
            background-color: {c['accent_soft']};
            color: {c['accent']};
            font-weight: 600;
        }}

        QListWidget#navList::item:hover:!selected {{
            background-color: {c['hover']};
            color: {c['text']};
        }}

        #headerBar {{
            background-color: {c['surface']};
            border-bottom: 1px solid {c['border']};
        }}

        #headerTitle {{
            font-size: 18px;
            font-weight: 600;
        }}

        #headerSubtitle {{
            font-size: 12px;
            color: {c['muted']};
        }}

        #unsavedBadge {{
            color: {c['danger']};
            font-size: 12px;
            font-weight: 600;
            padding: 0 12px;
            background: {c['danger_soft']};
            border-radius: 8px;
            max-height: 38px;
        }}

        #contentHost {{
            background-color: {c['bg']};
        }}

        QGroupBox#contentCard {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-left: none;
            border-radius: 10px;
            margin-top: 10px;
            padding: 20px 20px 16px 16px;
            font-weight: 600;
        }}

        QGroupBox#contentCard::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 4px;
            color: {c['text']};
        }}

        #formBody {{
            background: transparent;
        }}

        QLabel#formLabel {{
            background: transparent;
            color: {c['muted']};
            padding: 0 4px 0 0;
        }}

        QScrollArea {{
            background: transparent;
            border: none;
        }}

        QLineEdit, QSpinBox, QComboBox {{
            background-color: {c['surface']};
            color: {c['text']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 8px 12px;
            min-height: 22px;
            selection-background-color: {c['accent']};
            selection-color: {c['on_accent']};
        }}

        QListWidget {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 10px;
            padding: 4px;
            outline: none;
        }}

        QListWidget::item {{
            border-radius: 6px;
            padding: 8px 10px;
        }}

        QListWidget#hostList::item {{
            padding: 0;
            margin: 1px 0;
            border-radius: 6px;
        }}

        QListWidget::item:selected {{
            background-color: {c['accent_soft']};
            color: {c['text']};
        }}

        QPushButton {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 10px 16px;
            color: {c['text']};
        }}

        QPushButton:hover {{
            background-color: {c['hover_strong']};
            border-color: {c['border_strong']};
        }}

        QPushButton:pressed {{
            background-color: {c['hover']};
        }}

        QPushButton#primaryButton {{
            background-color: {c['accent']};
            border: 1px solid {c['accent']};
            color: {c['on_accent']};
            font-weight: 600;
            padding: 10px 18px;
        }}

        QPushButton#primaryButton:hover {{
            background-color: {c['accent_hover']};
            border-color: {c['accent_hover']};
        }}

        QPushButton#ghostButton {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            color: {c['text']};
            font-weight: 500;
        }}

        QPushButton#ghostButton:hover {{
            background-color: {c['hover']};
            border-color: {c['border_strong']};
            color: {c['text']};
        }}

        QPushButton#ghostButton:pressed {{
            background-color: {c['hover_strong']};
        }}

        QPushButton#stepButton {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            color: {c['text']};
            font-size: 16px;
            font-weight: 600;
            padding: 0;
            min-width: 40px;
            max-width: 40px;
        }}

        QPushButton#stepButton:hover {{
            background-color: {c['hover']};
            border-color: {c['border_strong']};
        }}

        QPushButton#stepButton:pressed {{
            background-color: {c['hover_strong']};
        }}

        QToolButton#hostTerminalButton {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 0;
            margin: 0;
        }}

        QToolButton#hostTerminalButton:hover {{
            background-color: {c['accent_soft']};
            border-color: {c['accent']};
        }}

        QToolButton#hostTerminalButton:pressed {{
            background-color: {c['accent']};
            border-color: {c['accent']};
        }}

        QToolButton#hostFavoriteButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 6px;
            padding: 0;
            margin: 0;
        }}

        QToolButton#hostFavoriteButton:hover {{
            background-color: {c['hover']};
            border-color: {c['border']};
        }}

        QToolButton#favoritesFilterButton {{
            background-color: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 0;
            margin: 0;
            min-width: 36px;
            max-width: 36px;
            min-height: 36px;
            max-height: 36px;
        }}

        QToolButton#favoritesFilterButton:hover {{
            background-color: {c['hover']};
            border-color: {c['border_strong']};
        }}

        QToolButton#favoritesFilterButton:checked {{
            background-color: {c['accent_soft']};
            border-color: {c['accent']};
        }}

        QToolButton#favoritesFilterButton:checked:hover {{
            background-color: {c['accent_soft']};
            border-color: {c['accent_hover']};
        }}

        QCheckBox {{
            background: transparent;
            spacing: 8px;
            padding: 6px 0 8px 0;
            margin: 2px 0 4px 0;
            min-height: 28px;
        }}

        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border: 1px solid {c['border']};
            background: {c['surface']};
            margin-top: 2px;
        }}

        QCheckBox::indicator:checked {{
            background: {c['accent']};
            border-color: {c['accent']};
        }}

        QStatusBar {{
            background: {c['surface']};
            border-top: 1px solid {c['border']};
            color: {c['muted']};
            font-size: 12px;
        }}

        QSplitter::handle {{
            background: {c['bg']};
            width: 14px;
            margin: 0;
            padding: 0;
            border: none;
        }}

        QSplitter::handle:hover {{
            background: {c['hover']};
        }}

        QLabel#pathLabel, QLabel#hintLabel {{
            color: {c['muted']};
            font-size: 12px;
        }}

        QToolTip {{
            background: {c['text']};
            color: {c['bg']};
            border: none;
            padding: 6px 8px;
            border-radius: 6px;
        }}
        """
    )
    return resolved
