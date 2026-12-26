"""Диалог: пользователь указывает правильное блюдо после ошибки распознавания."""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from database.operations import get_all_products


class PhotoCorrectionDialog(QDialog):
    def __init__(self, predicted_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Исправить распознавание")
        self._products = get_all_products()
        self._build(predicted_name)

    def _build(self, predicted_name: str) -> None:
        layout = QVBoxLayout(self)
        hint = QLabel(
            f"Модель определила: <b>{predicted_name or 'неизвестно'}</b>.<br>"
            "Укажите правильный продукт или своё название блюда."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        self.product_combo = QComboBox()
        self.product_combo.addItem("Выбрать из базы", None)
        for product in self._products:
            self.product_combo.addItem(product.name, product.id)
        form.addRow("Продукт:", self.product_combo)

        self.custom_name = QLineEdit()
        self.custom_name.setPlaceholderText("Например: куриная грудка с гречкой")
        form.addRow("Или своё название:", self.custom_name)

        self.grams = QDoubleSpinBox()
        self.grams.setRange(1, 5000)
        self.grams.setValue(100)
        self.grams.setSuffix(" г")
        form.addRow("Вес порции:", self.grams)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_product(self):
        product_id = self.product_combo.currentData()
        if product_id is None:
            return None
        for product in self._products:
            if product.id == product_id:
                return product
        return None

    def correct_name(self) -> str:
        custom = self.custom_name.text().strip()
        if custom:
            return custom
        product = self.selected_product()
        return product.name if product is not None else ""

    def portion_grams(self) -> float:
        return float(self.grams.value())
