"""Иконки интерфейса HealthAI: SVG из assets/icons, окраска под тему."""
from __future__ import annotations

import os

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from config.settings import BASE_DIR

_ICON_DIR = os.path.join(BASE_DIR, "assets", "icons")
_CACHE: dict[tuple[str, str, int], QIcon] = {}


def icon_path(name: str) -> str:
    return os.path.join(_ICON_DIR, f"{name}.svg")


def app_icon(name: str, color: str = "#E8F5EF", size: int = 20) -> QIcon:
    key = (name, color, size)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    path = icon_path(name)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    if os.path.isfile(path):
        renderer = QSvgRenderer(path)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor(color))
        painter.end()
    icon = QIcon(pixmap)
    _CACHE[key] = icon
    return icon


def app_pixmap(name: str, color: str = "#E8F5EF", size: int = 20) -> QPixmap:
    return app_icon(name, color, size).pixmap(QSize(size, size))


def clear_icon_cache() -> None:
    _CACHE.clear()
