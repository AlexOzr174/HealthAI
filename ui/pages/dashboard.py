# ui/pages/dashboard.py
# Страница главного дашборда
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QFrame, QGridLayout, QPushButton, QProgressBar,
                             QSpacerItem, QSizePolicy, QListWidget, QListWidgetItem,
                             QScrollArea)
from PyQt6.QtCore import Qt
from datetime import datetime, date

from ui.styles import card_stylesheet

# Импорт конфигурации (если COLORS нет, создадим fallback)
try:
    from config.settings import COLORS
except ImportError:
    COLORS = {
        'primary': '#3498DB',
        'primary_light': '#5DADE2',
        'primary_dark': '#2980B9',
        'primary_hover': '#2980B9',
        'surface': '#FFFFFF',
        'background': '#F0F2F5',
        'text_primary': '#2C3E50',
        'text_secondary': '#7F8C8D',
        'text_hint': '#95A5A6',
        'error': '#E74C3C',
        'error_light': '#FADBD8',
        'warning': '#F39C12',
        'warning_light': '#FDEBD0',
        'secondary': '#27AE60',
        'secondary_light': '#D5F5E3',
        'border': '#E0E0E0',
        'success': '#27AE60',
        'success_hover': '#229954'
    }

from core.calculator import calculate_macros
from database.operations import (
    get_today_meals,
    get_user_stats,
    get_recipes_by_diet,
    get_user,
    sync_water_glasses,
    update_water_glasses,
    unlock_achievement,
)


class DashboardPage(QWidget):
    """Страница главного дашборда"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self.main_window = main_window  # Сохраняем ссылку на главное окно
        self.setup_ui()

    def setup_ui(self):
        """Настройка интерфейса"""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(20)

        # Верхняя панель с приветствием
        greeting_frame = self.create_greeting_frame()
        layout.addWidget(greeting_frame)

        # Основной контент
        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)

        # Левая колонка - статистика
        left_layout = QVBoxLayout()
        left_layout.setSpacing(16)

        # Карточки статистики
        stats_frame = self.create_stats_cards()
        stats_frame.setMinimumHeight(280)
        stats_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        left_layout.addWidget(stats_frame)

        water_frame = self.create_water_frame()
        water_frame.setMinimumHeight(72)
        left_layout.addWidget(water_frame)

        # График БЖУ
        macro_frame = self.create_macro_chart()
        macro_frame.setMinimumHeight(140)
        left_layout.addWidget(macro_frame)
        left_layout.addStretch()

        content_layout.addLayout(left_layout, stretch=1)

        # Правая колонка - рекомендации и активность
        right_layout = QVBoxLayout()
        right_layout.setSpacing(16)

        # Рекомендации рецептов
        recommendations_frame = self.create_recommendations_frame()
        recommendations_frame.setMinimumHeight(220)
        right_layout.addWidget(recommendations_frame, stretch=1)

        # Последние приёмы пищи
        meals_frame = self.create_recent_meals_frame()
        meals_frame.setMinimumHeight(220)
        right_layout.addWidget(meals_frame, stretch=1)

        content_layout.addLayout(right_layout, stretch=1)

        layout.addLayout(content_layout)
        scroll.setWidget(body)
        outer.addWidget(scroll)

    def refresh(self):
        """Обновление данных страницы"""
        # Получаем пользователя из главного окна
        user = self.main_window.current_user if self.main_window else None
        if not user:
            # Если нет пользователя, показываем заглушку
            self.greeting_label.setText("Добро пожаловать в HealthAI!")
            self.calories_consumed.setText("0")
            self.calories_target.setText("/ 0 ккал")
            self.calorie_progress.setValue(0)
            self.protein_value.setText("0г")
            self.fat_value.setText("0г")
            self.carbs_value.setText("0г")
            self.recommendations_list.clear()
            self.meals_list.clear()
            if hasattr(self, "water_label"):
                self.water_label.setText("0 / 8")
            return

        # Обновляем приветствие
        hour = datetime.now().hour
        if 6 <= hour < 12:
            greeting = "Доброе утро"
        elif 12 <= hour < 18:
            greeting = "Добрый день"
        elif 18 <= hour < 22:
            greeting = "Добрый вечер"
        else:
            greeting = "Доброй ночи"

        self.greeting_label.setText(f"{greeting}, {user.name}! 👋")

        # Получаем статистику
        stats = get_user_stats(user.id)
        today = stats.get('today', {'calories': 0, 'protein': 0, 'fat': 0, 'carbs': 0})

        # Обновляем калории
        self.calories_consumed.setText(f"{int(today['calories'])}")
        self.calories_target.setText(f"/ {int(user.target_calories)} ккал")

        # Прогресс калорий
        percent = min(100, (today['calories'] / user.target_calories) * 100) if user.target_calories > 0 else 0
        self.calorie_progress.setValue(int(percent))

        # Обновляем БЖУ
        self.protein_value.setText(f"{int(today['protein'])}г")
        self.fat_value.setText(f"{int(today['fat'])}г")
        self.carbs_value.setText(f"{int(today['carbs'])}г")

        glasses = sync_water_glasses(user.id)
        self.water_label.setText(f"{glasses} / 8")

        macros = calculate_macros(float(user.target_calories or 0))
        protein_goal = macros["protein"] or 1
        fat_goal = macros["fat"] or 1
        carbs_goal = macros["carbs"] or 1
        self.protein_progress.setValue(min(100, int((today['protein'] / protein_goal) * 100)))
        self.fat_progress.setValue(min(100, int((today['fat'] / fat_goal) * 100)))
        self.carbs_progress.setValue(min(100, int((today['carbs'] / carbs_goal) * 100)))

        # Обновляем рекомендации
        self.update_recommendations()

        # Обновляем последние приёмы пищи
        self.update_recent_meals()

    def create_greeting_frame(self) -> QFrame:
        """Создание рамки приветствия"""
        frame = QFrame()
        frame.setObjectName("greetingCard")
        frame.setStyleSheet(card_stylesheet(
            "greetingCard",
            """
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #146B4C,
                    stop:1 #1F8A64
                );
                border-radius: 20px;
                padding: 24px;
            """,
        ))

        layout = QHBoxLayout(frame)

        self.greeting_label = QLabel("Добро пожаловать!")
        self.greeting_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            color: white;
        """)

        layout.addWidget(self.greeting_label)
        layout.addStretch()

        # Кнопка быстрого добавления
        add_meal_btn = QPushButton("+ Добавить еду")
        add_meal_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #FFFFFF;
                color: #1a1a1a;
                border: 2px solid #1a1a1a;
                border-radius: 8px;
                padding: 12px 24px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLORS['background']};
            }}
        """)
        if self.main_window:
            try:
                from ui.pages.diary import DiaryPage

                add_meal_btn.clicked.connect(lambda: self.main_window.navigate_to(DiaryPage))
            except ImportError:
                add_meal_btn.setEnabled(False)
        else:
            add_meal_btn.setEnabled(False)
        layout.addWidget(add_meal_btn)

        return frame

    def create_stats_cards(self) -> QFrame:
        """Создание карточек статистики"""
        frame = QFrame()
        frame.setObjectName("statsCard")
        frame.setStyleSheet(card_stylesheet(
            "statsCard",
            f"""
                background-color: {COLORS['surface']};
                border-radius: 12px;
                padding: 16px;
            """,
        ))

        layout = QGridLayout(frame)
        layout.setSpacing(12)

        # Калории
        calories_card = self.create_stat_card(
            "🔥", "Калории", "0", "#1F8A64", "#E7F6EF"
        )
        layout.addWidget(calories_card, 0, 0, 1, 2)

        # Белки
        protein_card = self.create_stat_card(
            "🥩", "Белки", "0г", "#C4473A", "#FDECEA"
        )
        layout.addWidget(protein_card, 1, 0)

        # Жиры
        fat_card = self.create_stat_card(
            "🥑", "Жиры", "0г", "#C47B12", "#FFF4E5"
        )
        layout.addWidget(fat_card, 1, 1)

        # Углеводы
        carbs_card = self.create_stat_card(
            "🍚", "Углеводы", "0г", "#C45B32", "#FDEDE6"
        )
        layout.addWidget(carbs_card, 1, 2)

        return frame

    def create_water_frame(self) -> QFrame:
        """Карточка учёта воды за день"""
        frame = QFrame()
        frame.setObjectName("waterCard")
        frame.setStyleSheet(card_stylesheet(
            "waterCard",
            f"""
                background-color: {COLORS['surface']};
                border-radius: 12px;
                padding: 16px;
            """,
        ))
        layout = QHBoxLayout(frame)
        layout.setSpacing(12)

        title = QLabel("💧 Вода")
        title.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {COLORS['text_primary']};")
        layout.addWidget(title)

        self.water_label = QLabel("0 / 8")
        self.water_label.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {COLORS['primary']};")
        layout.addWidget(self.water_label)
        layout.addStretch()

        minus_btn = QPushButton("−")
        minus_btn.setFixedSize(40, 40)
        minus_btn.setStyleSheet("""
            QPushButton {
                padding: 0px;
                min-width: 40px;
                min-height: 40px;
                font-size: 20px;
                font-weight: 700;
            }
        """)
        minus_btn.clicked.connect(lambda: self._change_water(-1))
        layout.addWidget(minus_btn)

        plus_btn = QPushButton("+ стакан")
        plus_btn.setObjectName("primaryBtn")
        plus_btn.setMinimumSize(120, 40)
        plus_btn.clicked.connect(lambda: self._change_water(1))
        layout.addWidget(plus_btn)

        return frame

    def _change_water(self, delta: int) -> None:
        user = self.main_window.current_user if self.main_window else None
        if not user:
            return
        glasses = max(0, sync_water_glasses(user.id) + delta)
        update_water_glasses(user.id, glasses)
        if glasses >= 8:
            unlock_achievement(user.id, "water_master")
        fresh = get_user(user.id)
        if fresh and self.main_window:
            self.main_window.current_user = fresh
        self.refresh()

    def create_stat_card(self, icon: str, title: str, value: str,
                         accent_color: str, bg_color: str) -> QFrame:
        """Создание карточки статистики"""
        card = QFrame()
        card.setObjectName("statTile")
        card.setMinimumHeight(108 if title != "Калории" else 132)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        card.setStyleSheet(f"""
            QFrame#statTile {{
                background-color: {bg_color};
                border-radius: 14px;
                border: 1px solid #E1EAE5;
            }}
            QLabel {{
                background: transparent;
                color: #163028;
                padding: 0px;
                border: none;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        icon_label = QLabel(icon)
        icon_label.setMinimumHeight(26)
        icon_label.setStyleSheet("font-size: 22px; color: #163028; background: transparent;")
        layout.addWidget(icon_label)

        title_label = QLabel(title)
        title_label.setMinimumHeight(18)
        title_label.setStyleSheet("""
            font-size: 12px;
            color: #3D5248;
            font-weight: 600;
            background: transparent;
        """)
        layout.addWidget(title_label)

        if title == "Калории":
            self.calories_consumed = QLabel(value)
            self.calories_consumed.setMinimumHeight(36)
            self.calories_consumed.setStyleSheet("""
                font-size: 28px;
                font-weight: bold;
                color: #163028;
                background: transparent;
            """)
            self.calories_target = QLabel("/ 0 ккал")
            self.calories_target.setMinimumHeight(18)
            self.calories_target.setStyleSheet("""
                font-size: 12px;
                color: #3D5248;
                background: transparent;
            """)
            calorie_layout = QVBoxLayout()
            calorie_layout.addWidget(self.calories_consumed)
            calorie_layout.addWidget(self.calories_target)
            layout.addLayout(calorie_layout)

            self.calorie_progress = QProgressBar()
            self.calorie_progress.setStyleSheet(f"""
                QProgressBar {{
                    background-color: white;
                    border: none;
                    border-radius: 6px;
                    height: 8px;
                }}
                QProgressBar::chunk {{
                    background-color: {accent_color};
                    border-radius: 6px;
                }}
            """)
            self.calorie_progress.setMinimumHeight(10)
            self.calorie_progress.setValue(0)
            layout.addWidget(self.calorie_progress)
        else:
            value_label = QLabel(value)
            value_label.setMinimumHeight(28)
            value_label.setStyleSheet("""
                font-size: 20px;
                font-weight: bold;
                color: #163028;
                background: transparent;
            """)
            layout.addWidget(value_label)

            if title == "Белки":
                self.protein_value = value_label
            elif title == "Жиры":
                self.fat_value = value_label
            elif title == "Углеводы":
                self.carbs_value = value_label

        return card

    def create_macro_chart(self) -> QFrame:
        """Создание визуализации БЖУ"""
        frame = QFrame()
        frame.setObjectName("macroCard")
        frame.setStyleSheet(card_stylesheet(
            "macroCard",
            f"""
                background-color: {COLORS['surface']};
                border-radius: 12px;
                padding: 16px;
            """,
        ))

        layout = QVBoxLayout(frame)

        title = QLabel("📊 Баланс БЖУ")
        title.setStyleSheet(f"""
            font-size: 16px;
            font-weight: bold;
            color: {COLORS['text_primary']};
        """)
        layout.addWidget(title)

        layout.addSpacing(12)

        # Прогресс-бары БЖУ
        macro_layout = QHBoxLayout()

        # Белки
        protein_layout = QVBoxLayout()
        protein_layout.addWidget(QLabel("Белки"))
        self.protein_progress = QProgressBar()
        self.protein_progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS['error_light']};
                border: none;
                border-radius: 6px;
                height: 10px;
            }}
            QProgressBar::chunk {{
                background-color: {COLORS['error']};
                border-radius: 6px;
            }}
        """)
        self.protein_progress.setValue(0)
        protein_layout.addWidget(self.protein_progress)

        # Жиры
        fat_layout = QVBoxLayout()
        fat_layout.addWidget(QLabel("Жиры"))
        self.fat_progress = QProgressBar()
        self.fat_progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS['warning_light']};
                border: none;
                border-radius: 6px;
                height: 10px;
            }}
            QProgressBar::chunk {{
                background-color: {COLORS['warning']};
                border-radius: 6px;
            }}
        """)
        self.fat_progress.setValue(0)
        fat_layout.addWidget(self.fat_progress)

        # Углеводы
        carbs_layout = QVBoxLayout()
        carbs_layout.addWidget(QLabel("Углеводы"))
        self.carbs_progress = QProgressBar()
        self.carbs_progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS['secondary_light']};
                border: none;
                border-radius: 6px;
                height: 10px;
            }}
            QProgressBar::chunk {{
                background-color: {COLORS['secondary']};
                border-radius: 6px;
            }}
        """)
        self.carbs_progress.setValue(0)
        carbs_layout.addWidget(self.carbs_progress)

        macro_layout.addLayout(protein_layout)
        macro_layout.addLayout(fat_layout)
        macro_layout.addLayout(carbs_layout)

        layout.addLayout(macro_layout)

        return frame

    def create_recommendations_frame(self) -> QFrame:
        """Создание рамки рекомендаций"""
        frame = QFrame()
        frame.setObjectName("recsCard")
        frame.setStyleSheet(card_stylesheet(
            "recsCard",
            f"""
                background-color: {COLORS['surface']};
                border-radius: 12px;
                padding: 16px;
            """,
        ))

        layout = QVBoxLayout(frame)

        title = QLabel("💡 Рекомендации на сегодня")
        title.setStyleSheet(f"""
            font-size: 16px;
            font-weight: bold;
            color: {COLORS['text_primary']};
        """)
        layout.addWidget(title)

        layout.addSpacing(8)

        self.recommendations_list = QListWidget()
        self.recommendations_list.setStyleSheet(f"""
            QListWidget {{
                background-color: transparent;
                border: none;
            }}
            QListWidget::item {{
                background-color: {COLORS['background']};
                border-radius: 8px;
                padding: 12px;
                margin-bottom: 8px;
            }}
        """)
        layout.addWidget(self.recommendations_list)

        return frame

    def create_recent_meals_frame(self) -> QFrame:
        """Создание рамки последних приёмов пищи"""
        frame = QFrame()
        frame.setObjectName("mealsCard")
        frame.setStyleSheet(card_stylesheet(
            "mealsCard",
            f"""
                background-color: {COLORS['surface']};
                border-radius: 12px;
                padding: 16px;
            """,
        ))

        layout = QVBoxLayout(frame)

        title = QLabel("🍽️ Сегодняшние приёмы пищи")
        title.setStyleSheet(f"""
            font-size: 16px;
            font-weight: bold;
            color: {COLORS['text_primary']};
        """)
        layout.addWidget(title)

        layout.addSpacing(8)

        self.meals_list = QListWidget()
        self.meals_list.setStyleSheet(f"""
            QListWidget {{
                background-color: transparent;
                border: none;
            }}
        """)
        layout.addWidget(self.meals_list)

        # Кнопка перехода к дневнику
        view_all_btn = QPushButton("Открыть дневник →")
        view_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['surface']};
                border: 2px solid #2C3E50;
                color: #1a1a1a;
                padding: 8px 12px;
                border-radius: 8px;
                text-align: left;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {COLORS['background']};
            }}
        """)
        if self.main_window:
            # Импортируем DiaryPage для навигации (чтобы избежать циклического импорта, делаем локально)
            try:
                from ui.pages.diary import DiaryPage
                view_all_btn.clicked.connect(lambda: self.main_window.navigate_to(DiaryPage))
            except ImportError:
                view_all_btn.setEnabled(False)
        else:
            view_all_btn.setEnabled(False)
        layout.addWidget(view_all_btn)

        return frame

    def update_recommendations(self):
        """Обновление рекомендаций"""
        self.recommendations_list.clear()
        user = self.main_window.current_user if self.main_window else None
        if not user:
            self.recommendations_list.addItem("Войдите или создайте профиль")
            return

        try:
            from core.recommender import SimpleRecommender
        except ImportError:
            self.recommendations_list.addItem("Модуль рекомендаций недоступен")
            return

        # Получаем рекомендации в зависимости от типа диеты
        recipes = SimpleRecommender.get_quick_recommendations(
            diet_type=user.diet_type,
            category='lunch',
            count=3
        )

        if not recipes:
            self.recommendations_list.addItem("Рекомендации пока отсутствуют")
            return

        for recipe in recipes:
            item = QListWidgetItem()
            item.setText(
                f"🍳 {recipe.name}\n   {int(recipe.calories)} ккал | Б:{int(recipe.protein)} Ж:{int(recipe.fat)} У:{int(recipe.carbs)}")
            self.recommendations_list.addItem(item)

    def update_recent_meals(self):
        """Обновление списка последних приёмов пищи"""
        self.meals_list.clear()
        user = self.main_window.current_user if self.main_window else None
        if not user:
            self.meals_list.addItem("Нет данных о пользователе")
            return

        meals = get_today_meals(user.id)

        if not meals:
            item = QListWidgetItem()
            item.setText("Сегодня вы ещё не добавили ни одного приёма пищи")
            self.meals_list.addItem(item)
            return

        meal_icons = {
            'breakfast': '🌅',
            'lunch': '☀️',
            'dinner': '🌙',
            'snack': '🍪',
        }

        for meal in meals[-5:]:  # Показываем последние 5
            icon = meal_icons.get(meal.meal_type, '🍽️')
            item = QListWidgetItem()
            item.setText(f"{icon} {meal.name} - {int(meal.calories)} ккал\n   {meal.meal_time.strftime('%H:%M')}")
            self.meals_list.addItem(item)
