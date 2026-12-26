"""Диалог и фоновая проверка обновлений HealthAI."""
from __future__ import annotations

from PyQt6.QtCore import QObject, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox, QWidget

from core.update_check import RELEASES_PAGE, UpdateCheckResult, check_for_updates
from ui.components.dialogs import show_rich_message


class UpdateCheckWorker(QThread):
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def run(self) -> None:
        try:
            self.finished_ok.emit(check_for_updates())
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateChecker(QObject):
    """Запускает проверку обновлений, не блокируя интерфейс."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._parent = parent
        self._worker: UpdateCheckWorker | None = None
        self._silent = False

    def start(self, silent: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._silent = silent
        worker = UpdateCheckWorker(self)
        worker.finished_ok.connect(self._on_success)
        worker.failed.connect(self._on_failure)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def shutdown(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is None:
            return
        try:
            if worker.isRunning():
                worker.wait(9000)
        except RuntimeError:
            return

    def _on_success(self, result: UpdateCheckResult) -> None:
        if self._silent and not result.update_available:
            return
        self._show_result(result)

    def _on_failure(self, error: str) -> None:
        if self._silent:
            return
        show_rich_message(
            self._parent,
            "Проверка обновлений",
            "Не удалось проверить обновления.<br><br>"
            f"{error}<br><br>"
            "Проверьте интернет и повторите позже.",
            QMessageBox.Icon.Warning,
        )

    def _show_result(self, result: UpdateCheckResult) -> None:
        notes = ""
        if result.notes:
            clipped = result.notes.replace("<", "&lt;").replace(">", "&gt;")
            notes = f"<br><br>{clipped[:800]}"
        text = (
            f"<b>{result.message}</b><br><br>"
            f"Текущая версия: {result.current_version}"
        )
        if result.latest_version:
            text += f"<br>Последняя опубликованная: {result.latest_version}"
        text += notes
        if result.update_available:
            text += "<br><br>Откройте страницу релиза, чтобы скачать обновление."
            box = QMessageBox(self._parent)
            box.setWindowTitle("Доступно обновление")
            box.setTextFormat(Qt.TextFormat.RichText)
            box.setText(text)
            box.setIcon(QMessageBox.Icon.Information)
            open_btn = box.addButton("Открыть страницу", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Позже", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is open_btn:
                QDesktopServices.openUrl(QUrl(result.release_url or RELEASES_PAGE))
            return
        show_rich_message(
            self._parent,
            "Проверка обновлений",
            text,
            QMessageBox.Icon.Information,
        )
