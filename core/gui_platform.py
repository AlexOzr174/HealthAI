"""Показ окна HealthAI на экране, даже если процесс унаследовал служебный Qt-режим."""
from __future__ import annotations

import os
import sys


def ensure_visible_gui_platform() -> None:
    """
    QT_QPA_PLATFORM=offscreen рисует интерфейс в памяти и не создаёт окно macOS.
    Для обычного запуска этот режим снимаем. Автотесты могут оставить его через
    HEALTHAI_ALLOW_OFFSCREEN=1.
    """
    allow = (os.environ.get("HEALTHAI_ALLOW_OFFSCREEN") or "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if allow:
        return
    platform = (os.environ.get("QT_QPA_PLATFORM") or "").strip().lower()
    if platform == "offscreen":
        os.environ.pop("QT_QPA_PLATFORM", None)
        if sys.platform == "darwin":
            os.environ["QT_QPA_PLATFORM"] = "cocoa"


def present_window(window) -> None:
    """Показать окно и вывести его на передний план."""
    window.show()
    window.raise_()
    window.activateWindow()
