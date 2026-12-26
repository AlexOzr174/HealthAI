# ui/pages/settings_notifications.py
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QCheckBox, QTimeEdit, QScrollArea,
                             QPushButton, QGroupBox)
from PyQt6.QtCore import Qt, QTime

try:
    from config.settings import COLORS
except ImportError:
    COLORS = {}

from core.notifications import SmartNotifications


REMINDER_GROUPS = [
    (
        "Приёмы пищи",
        [
            ("breakfast", "Завтрак", "08:00"),
            ("lunch", "Обед", "13:00"),
            ("dinner", "Ужин", "19:00"),
            ("snack", "Перекус", "16:00"),
        ],
    ),
    (
        "Водный баланс",
        [
            ("water_morning", "Пить воду утром", "08:30"),
            ("water_day", "Пить воду днем", "12:00"),
            ("water_evening", "Пить воду вечером", "18:00"),
        ],
    ),
    (
        "Здоровье и активность",
        [
            ("weigh_in", "Взвешивание", "09:00"),
            ("walk", "Прогулка", "18:30"),
            ("sleep", "Сон", "22:30"),
        ],
    ),
    (
        "Мотивация",
        [
            ("motivation_morning", "Утреннее вдохновение", "07:30"),
            ("motivation_evening", "Итоги дня", "21:00"),
        ],
    ),
]


class SettingsNotificationsPage(QWidget):
    """Страница настроек уведомлений"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self._rows = {}
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        title = QLabel("🔔 Настройки уведомлений")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        subtitle = QLabel("Настройте время и типы напоминаний для здорового образа жизни")
        subtitle.setStyleSheet("color: #7F8C8D; font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content_widget = QWidget()
        content_layout = QVBoxLayout()
        content_layout.setSpacing(15)

        for title_text, items in REMINDER_GROUPS:
            content_layout.addWidget(self.create_notification_group(title_text, items))

        content_layout.addStretch()
        content_widget.setLayout(content_layout)
        scroll.setWidget(content_widget)

        layout.addWidget(scroll)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #27AE60; font-size: 13px;")
        layout.addWidget(self.status_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("💾 Сохранить настройки")
        save_btn.setObjectName("primaryBtn")
        save_btn.setFixedWidth(200)
        save_btn.clicked.connect(self.save_settings)
        btn_layout.addWidget(save_btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def create_notification_group(self, title, items):
        group = QGroupBox(title)
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 16px;
                margin-top: 15px;
                padding-top: 15px;
                border: 1px solid #E0E0E0;
                border-radius: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px;
            }
        """)

        layout = QVBoxLayout()
        layout.setSpacing(10)

        for key, label_text, default_time in items:
            row = QHBoxLayout()

            check = QCheckBox(label_text)
            check.setChecked(True)
            check.setStyleSheet("font-weight: normal; font-size: 14px;")

            time_edit = QTimeEdit()
            h, m = map(int, default_time.split(':'))
            time_edit.setTime(QTime(h, m))
            time_edit.setDisplayFormat("HH:mm")
            time_edit.setFixedWidth(100)

            row.addWidget(check)
            row.addStretch()
            row.addWidget(time_edit)

            layout.addLayout(row)
            self._rows[key] = (check, time_edit)

        group.setLayout(layout)
        return group

    def _user_id(self) -> int:
        if self.main_window and getattr(self.main_window, "current_user", None):
            return self.main_window.current_user.id
        return 1

    def _service(self) -> SmartNotifications:
        if self.main_window and getattr(self.main_window, "notification_service", None):
            return self.main_window.notification_service
        return SmartNotifications(self._user_id())

    def _collect_ui_settings(self) -> dict:
        settings = {}
        for key, (check, time_edit) in self._rows.items():
            settings[key] = {
                "enabled": check.isChecked(),
                "time": time_edit.time().toString("HH:mm"),
            }
        return settings

    def _apply_ui_settings(self, settings: dict) -> None:
        for key, (check, time_edit) in self._rows.items():
            item = settings.get(key) or {}
            if "enabled" in item:
                check.setChecked(bool(item["enabled"]))
            time_str = item.get("time")
            if time_str:
                parsed = QTime.fromString(time_str, "HH:mm")
                if parsed.isValid():
                    time_edit.setTime(parsed)

    def _sync_service_config(self, service: SmartNotifications, ui_settings: dict) -> None:
        meals = service.config.setdefault("meal_reminders", {})
        for meal_key in ("breakfast", "lunch", "dinner", "snack"):
            item = ui_settings.get(meal_key, {})
            meals[meal_key] = {
                "enabled": bool(item.get("enabled", True)),
                "time": item.get("time") or meals.get(meal_key, {}).get("time", "08:00"),
            }

        water_items = [
            ui_settings.get(key, {})
            for key in ("water_morning", "water_day", "water_evening")
        ]
        enabled_water = [item for item in water_items if item.get("enabled")]
        water = service.config.setdefault("water_reminders", {})
        water["enabled"] = bool(enabled_water)
        if enabled_water:
            times = sorted(item.get("time") or "08:00" for item in enabled_water)
            water["start_time"] = times[0]
            water["end_time"] = times[-1]

        weigh = ui_settings.get("weigh_in", {})
        weigh_cfg = service.config.setdefault("weigh_in", {})
        weigh_cfg["enabled"] = bool(weigh.get("enabled", True))
        if weigh.get("time"):
            weigh_cfg["time"] = weigh["time"]

        sleep = ui_settings.get("sleep", {})
        sleep_cfg = service.config.setdefault("sleep_reminder", {})
        sleep_cfg["enabled"] = bool(sleep.get("enabled", True))
        if sleep.get("time"):
            sleep_cfg["time"] = sleep["time"]

        motivation_on = any(
            ui_settings.get(key, {}).get("enabled")
            for key in ("motivation_morning", "motivation_evening")
        )
        service.config.setdefault("motivation", {})["enabled"] = motivation_on
        service.config["ui_reminders"] = ui_settings

    def refresh(self):
        service = self._service()
        saved = service.config.get("ui_reminders")
        if isinstance(saved, dict) and saved:
            self._apply_ui_settings(saved)
            return

        defaults = {}
        meals = service.config.get("meal_reminders", {})
        for meal_key in ("breakfast", "lunch", "dinner", "snack"):
            meal = meals.get(meal_key, {})
            defaults[meal_key] = {
                "enabled": meal.get("enabled", True),
                "time": meal.get("time"),
            }
        weigh = service.config.get("weigh_in", {})
        defaults["weigh_in"] = {"enabled": weigh.get("enabled", True), "time": weigh.get("time")}
        sleep = service.config.get("sleep_reminder", {})
        defaults["sleep"] = {"enabled": sleep.get("enabled", True), "time": sleep.get("time")}
        self._apply_ui_settings(defaults)

    def save_settings(self):
        ui_settings = self._collect_ui_settings()
        service = self._service()
        self._sync_service_config(service, ui_settings)
        service.save_config()
        self.status_label.setText("Настройки сохранены")
