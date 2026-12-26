from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPushButton,
)
from PyQt6.QtCore import Qt

from core.calculator import (
    calculate_bmr,
    calculate_target_calories,
    calculate_tdee,
    parse_decimal,
    validate_anthropometrics,
)
from ui.components.press_feedback import attach_press_flash

try:
    from config.settings import COLORS, GOALS
except ImportError:
    COLORS = {
        "text_secondary": "#555555",
        "background": "#F5F7FA",
    }
    GOALS = {
        "lose": {"name": "Похудение"},
        "maintain": {"name": "Поддержание веса"},
        "gain": {"name": "Набор массы"},
        "healthy": {"name": "Здоровое питание"},
    }


class CalculatorPage(QWidget):
    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setup_ui()
        self.load_user_data()

    def setup_ui(self):
        layout = QVBoxLayout()

        title = QLabel("🧮 Калькулятор калорий")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        form = QFormLayout()
        self.gender = QComboBox()
        self.gender.addItem("Мужской", "male")
        self.gender.addItem("Женский", "female")
        self.age = QLineEdit("30")
        self.weight = QLineEdit("70")
        self.height = QLineEdit("175")
        self.activity = QComboBox()
        self.activity.addItem("Сидячий", "sedentary")
        self.activity.addItem("Легкий", "light")
        self.activity.addItem("Средний", "moderate")
        self.activity.addItem("Высокий", "active")
        self.activity.addItem("Экстремальный", "very_active")
        self.goal = QComboBox()
        for goal_id, goal_data in GOALS.items():
            self.goal.addItem(goal_data["name"], goal_id)

        form.addRow("Пол:", self.gender)
        form.addRow("Возраст:", self.age)
        form.addRow("Вес (кг):", self.weight)
        form.addRow("Рост (см):", self.height)
        form.addRow("Активность:", self.activity)
        form.addRow("Цель:", self.goal)

        layout.addLayout(form)

        btn = QPushButton("Рассчитать")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self.calculate)
        attach_press_flash(btn)
        layout.addWidget(btn)

        self.result = QLabel("Результат появится здесь")
        self.result.setWordWrap(True)
        self.result.setStyleSheet("font-size: 16px; font-weight: bold; margin-top: 20px;")
        layout.addWidget(self.result)

        help_lbl = QLabel(
            "<b>BMR</b> — базальный метаболизм (ккал/сутки в покое), оценка по формуле Миффлина — Сан Жеора "
            "с учётом пола, возраста, веса и роста.<br><br>"
            "<b>TDEE</b> — суточный расход энергии: BMR × коэффициент активности. Это ориентир полных суточных "
            "калорий с учётом вашего образа жизни.<br><br>"
            "<b>Цель</b> меняет итоговую норму: похудение −15%, набор массы +15%, "
            "поддержание и здоровое питание без изменений."
        )
        help_lbl.setWordWrap(True)
        help_lbl.setTextFormat(Qt.TextFormat.RichText)
        help_lbl.setStyleSheet(
            f"font-size: 13px; color: {COLORS.get('text_secondary', '#555')}; "
            f"background: {COLORS.get('background', '#F5F7FA')}; border-radius: 10px; "
            "padding: 14px; margin-top: 8px;"
        )
        layout.addWidget(help_lbl)

        layout.addStretch()
        self.setLayout(layout)

    def load_user_data(self):
        """Загрузка данных текущего пользователя для предзаполнения полей"""
        if not self.main_window or not self.main_window.current_user:
            return
        user = self.main_window.current_user
        gender_index = self.gender.findData(user.gender if user.gender in {"male", "female"} else "male")
        if gender_index >= 0:
            self.gender.setCurrentIndex(gender_index)
        self.age.setText(str(user.age))
        self.weight.setText(str(user.weight))
        self.height.setText(str(user.height))
        activity_index = self.activity.findData(user.activity_level)
        self.activity.setCurrentIndex(activity_index if activity_index >= 0 else self.activity.findData("moderate"))
        goal_index = self.goal.findData(user.goal)
        if goal_index >= 0:
            self.goal.setCurrentIndex(goal_index)

    def calculate(self):
        try:
            weight = parse_decimal(self.weight.text())
            height = parse_decimal(self.height.text())
            age = int(parse_decimal(self.age.text()))
            validate_anthropometrics(age, height, weight)
            gender = self.gender.currentData() or "male"
            activity = self.activity.currentData() or "moderate"
            goal = self.goal.currentData() or "maintain"

            bmr = calculate_bmr(gender, age, height, weight)
            tdee = calculate_tdee(bmr, activity)
            target = calculate_target_calories(tdee, goal)

            self.result.setText(
                f"BMR: {int(round(bmr))} ккал\n"
                f"TDEE: {int(round(tdee))} ккал\n"
                f"Цель: {int(round(target))} ккал"
            )
        except ValueError as exc:
            self.result.setText(f"Проверьте данные: {exc}")
        except Exception as exc:
            self.result.setText(f"Не удалось выполнить расчёт: {exc}")
