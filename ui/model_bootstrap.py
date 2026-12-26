"""Стартовая подготовка моделей внутри приложения."""
from __future__ import annotations

import logging
import os

from PyQt6.QtCore import QObject, QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QProgressDialog, QWidget

from core.ollama_runtime import ensure_app_models

_log = logging.getLogger(__name__)


class _BootstrapWorker(QObject):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(bool, str)

    def run(self) -> None:
        try:
            ensure_app_models(lambda percent, message: self.progress.emit(percent, message))
            self.finished.emit(True, "")
        except Exception as exc:
            _log.exception("Не удалось подготовить модели")
            self.finished.emit(False, str(exc))


def run_model_bootstrap(app: QApplication, parent: QWidget | None = None) -> bool:
    """Показывает прогресс и готовит модели. При ошибке приложение всё равно можно открыть."""
    if (os.environ.get("HEALTHAI_SKIP_MODEL_BOOTSTRAP") or "").strip() in ("1", "true", "yes"):
        return True

    dialog = QProgressDialog("Подготовка моделей HealthAI...", None, 0, 100, parent)
    dialog.setWindowTitle("HealthAI")
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    dialog.setValue(0)
    dialog.show()
    app.processEvents()

    thread = QThread()
    worker = _BootstrapWorker()
    worker.moveToThread(thread)

    state = {"ok": False, "error": ""}

    def on_progress(percent: int, message: str) -> None:
        dialog.setLabelText(message)
        dialog.setValue(percent)

    def on_finished(ok: bool, error: str) -> None:
        state["ok"] = ok
        state["error"] = error
        dialog.setValue(100)
        dialog.close()
        thread.quit()

    worker.progress.connect(on_progress)
    worker.finished.connect(on_finished)
    thread.started.connect(worker.run)
    thread.start()

    while thread.isRunning():
        app.processEvents()
        thread.wait(50)

    thread.wait(2000)
    worker.deleteLater()
    thread.deleteLater()

    if not state["ok"]:
        from ui.components.dialogs import show_warning

        show_warning(
            parent,
            "Модели",
            "Не удалось автоматически подготовить модели.\n"
            f"{state['error']}\n\n"
            "Приложение откроется, чат может работать по правилам без нейросети.",
        )
        return False
    return True
