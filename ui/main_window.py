# ui/main_window.py
import logging
import os
import sys
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStackedWidget, QFrame, \
    QSizePolicy, QApplication, QMenuBar, QMenu, QScrollArea, QButtonGroup
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QFont, QAction, QKeySequence

# Импорт стилей
from ui.styles import Styles, set_theme, reset_child_frame_styles
from ui.components.theme_toggle import ThemeToggle
from ui.icons import app_icon, clear_icon_cache
from ui.update_dialog import UpdateChecker

_log = logging.getLogger(__name__)

# Импорт страниц
try:
    from ui.pages.dashboard import DashboardPage
    from ui.pages.profile_page import ProfilePage
    from ui.pages.calculator import CalculatorPage
    from ui.pages.diary import DiaryPage
    from ui.pages.planner import PlannerPage
    from ui.pages.recipes import RecipesPage
    from ui.pages.products import ProductsPage
    from ui.pages.ai_chat import AIChatPage
    from ui.pages.analytics import AnalyticsPage
    from ui.pages.photo_analysis import PhotoAnalysisPage
    from ui.pages.achievements import AchievementsPage
    from ui.pages.settings_notifications import SettingsNotificationsPage
    from ui.pages.settings_diets import SpecialDietsPage
    from ui.pages.settings_api import APIIntegrationPage
except ImportError as e:
    logging.getLogger(__name__).critical("Не удалось импортировать страницы: %s", e)
    sys.exit(1)

_log.debug("Страницы UI импортированы")

# Импорт сервисов (исправлены на существующие модули)
try:
    from core.notifications import SmartNotifications
    from core.special_diets import SpecialDiets
except ImportError as e:
    _log.warning("Сервисы уведомлений/диет недоступны: %s", e)
    SmartNotifications = None
    SpecialDiets = None

# Импорт операций с БД
try:
    from config.settings import APP_ICON_PATH
except ImportError:
    APP_ICON_PATH = ""

try:
    from database.operations import get_user
except ImportError:
    get_user = None
    _log.warning("database.operations не найден — пользователь не будет загружен из БД")


class MainWindow(QMainWindow):
    def __init__(self):
        _log.debug("MainWindow: init")
        super().__init__()
        self.setWindowTitle("HealthAI - Умный помощник питания")
        self.setMinimumSize(1200, 800)
        if APP_ICON_PATH and os.path.isfile(APP_ICON_PATH):
            self.setWindowIcon(QIcon(APP_ICON_PATH))

        self.current_user = None
        if get_user:
            try:
                self.current_user = get_user(1)
                _log.info("Текущий пользователь: %s", getattr(self.current_user, "name", None))
            except Exception as e:
                _log.warning("Ошибка получения пользователя: %s", e)

        self.notification_service = None
        if SmartNotifications and self.current_user:
            try:
                self.notification_service = SmartNotifications(self.current_user.id)
            except Exception as e:
                _log.warning("SmartNotifications: %s", e)

        self.diets_service = None
        if SpecialDiets:
            try:
                self.diets_service = SpecialDiets()
            except Exception as e:
                _log.warning("SpecialDiets: %s", e)

        self._chat_shutdown_done = False
        self._photo_ml_shutdown_done = False
        self._update_checker = UpdateChecker(self)

        self._setup_menu_bar()
        self.init_ui()
        self.apply_styles()
        _log.debug("MainWindow: готов")

    def _shutdown_chat_workers_once(self) -> None:
        """Один раз при закрытии главного окна — до разрушения дочерних виджетов."""
        if self._chat_shutdown_done:
            return
        self._chat_shutdown_done = True
        try:
            chat_page = self.pages.get(AIChatPage)
            if chat_page is not None and hasattr(chat_page, "shutdown_background_threads"):
                chat_page.shutdown_background_threads()
        except Exception as e:
            _log.warning("Остановка потоков чата при выходе: %s", e)

    def _shutdown_photo_ml_once(self) -> None:
        if self._photo_ml_shutdown_done:
            return
        self._photo_ml_shutdown_done = True
        try:
            photo_page = self.pages.get(PhotoAnalysisPage)
            if photo_page is not None:
                uploader = getattr(photo_page, "uploader", None)
                if uploader is not None and hasattr(uploader, "release_ml_resources"):
                    uploader.release_ml_resources()
        except Exception as e:
            _log.warning("Освобождение ML при выходе (фото): %s", e)

    def prepare_for_quit(self) -> None:
        """QApplication.quit() / Cmd+Q на macOS иногда не вызывают closeEvent — потоки чата иначе рвутся с abort."""
        self._shutdown_chat_workers_once()
        self._shutdown_photo_ml_once()
        self._shutdown_update_checker_once()

    def _setup_menu_bar(self):
        """Файл: выход; Справка: о программе и про регистрацию."""
        from config.settings import APP_NAME, APP_VERSION

        bar = QMenuBar(self)
        self.setMenuBar(bar)

        file_menu = bar.addMenu("Файл")
        act_quit = QAction("Выход", self)
        act_quit.setShortcut(QKeySequence.StandardKey.Quit)
        # Не вызывать QApplication.quit() напрямую: тогда не приходит closeEvent,
        # потоки чата (QThread) уничтожаются «на лету» → abort.
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

        help_menu = bar.addMenu("Справка")
        act_about = QAction("О программе…", self)
        act_about.triggered.connect(self._show_about)
        help_menu.addAction(act_about)
        act_reg = QAction("Учётная запись…", self)
        act_reg.triggered.connect(self._show_account_info)
        help_menu.addAction(act_reg)
        act_updates = QAction("Проверить обновления…", self)
        act_updates.triggered.connect(self.check_for_updates)
        help_menu.addAction(act_updates)

    def _show_about(self):
        from config.settings import APP_NAME, APP_VERSION
        from PyQt6.QtWidgets import QMessageBox

        from ui.components.dialogs import show_rich_message

        show_rich_message(
            self,
            f"О {APP_NAME}",
            f"<b>{APP_NAME}</b> v{APP_VERSION}<br><br>"
            "Приложение для учёта питания и рекомендаций.<br><br>"
            "© HealthAI Team",
            QMessageBox.Icon.NoIcon,
        )

    def check_for_updates(self, silent: bool = False) -> None:
        self._update_checker.start(silent=silent)

    def _show_account_info(self):
        from PyQt6.QtWidgets import QMessageBox

        from ui.components.dialogs import show_rich_message

        show_rich_message(
            self,
            "Учётная запись",
            "<b>Профиль</b><br>"
            "Параметры (рост, вес, активность, цель) можно изменить в любой момент в боковом меню "
            "«Профиль».<br><br>"
            "<b>Первый запуск</b><br>"
            "Мастер настройки заполняет ту же запись в локальной базе.<br><br>"
            "<b>Выход</b><br>"
            "«Файл» → «Выход» или Cmd+Q (macOS). Отдельного входа по паролю нет — один локальный пользователь.",
            QMessageBox.Icon.Information,
        )

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(268)
        sidebar.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setSpacing(4)
        sidebar_layout.setContentsMargins(16, 22, 16, 18)

        brand = QWidget()
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(8, 0, 8, 12)
        brand_layout.setSpacing(10)
        logo_icon = QLabel()
        logo_icon.setPixmap(app_icon("logo", "#7DDBB0", 28).pixmap(28, 28))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        logo_label = QLabel("HealthAI")
        logo_label.setObjectName("brandTitle")
        logo_label.setFont(QFont(".AppleSystemUIFont", 18, QFont.Weight.Bold))
        subtitle = QLabel("Питание и привычки")
        subtitle.setObjectName("brandSubtitle")
        brand_text.addWidget(logo_label)
        brand_text.addWidget(subtitle)
        brand_layout.addWidget(logo_icon)
        brand_layout.addLayout(brand_text)
        brand_layout.addStretch()
        sidebar_layout.addWidget(brand)

        self.nav_buttons = []
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_host = QWidget()
        nav_host.setObjectName("navHost")
        nav_layout = QVBoxLayout(nav_host)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(4)
        sections = [
            ("Обзор", [
                ("dashboard", "Дашборд", DashboardPage),
                ("profile", "Профиль", ProfilePage),
                ("calculator", "Калькулятор", CalculatorPage),
            ]),
            ("Питание", [
                ("diary", "Дневник", DiaryPage),
                ("planner", "Планировщик", PlannerPage),
                ("recipes", "Рецепты", RecipesPage),
                ("products", "Продукты", ProductsPage),
                ("photo", "Фото еды", PhotoAnalysisPage),
            ]),
            ("Помощник", [
                ("chat", "AI нутрициолог", AIChatPage),
                ("analytics", "Аналитика", AnalyticsPage),
                ("achievements", "Достижения", AchievementsPage),
            ]),
            ("Настройки", [
                ("notifications", "Уведомления", SettingsNotificationsPage),
                ("diets", "Диеты", SpecialDietsPage),
                ("api", "Сервисы API", APIIntegrationPage),
            ]),
        ]

        for section_title, items in sections:
            section = QLabel(section_title.upper())
            section.setObjectName("navSection")
            nav_layout.addWidget(section)
            for icon_name, text, page_class in items:
                btn = QPushButton(text)
                btn.setObjectName("navButton")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setProperty("iconName", icon_name)
                btn.setIcon(app_icon(icon_name, "#D7EDE3", 18))
                btn.setIconSize(QSize(18, 18))
                btn.clicked.connect(lambda checked, p=page_class: self.navigate_to(p))
                self.nav_group.addButton(btn)
                nav_layout.addWidget(btn)
                self.nav_buttons.append((btn, page_class))

        nav_layout.addStretch()
        nav_scroll = QScrollArea()
        nav_scroll.setObjectName("navScroll")
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setWidget(nav_host)
        sidebar_layout.addWidget(nav_scroll, 1)

        self.theme_toggle = ThemeToggle()
        self.theme_toggle.theme_changed.connect(self._on_theme_changed)
        sidebar_layout.addWidget(self.theme_toggle, alignment=Qt.AlignmentFlag.AlignCenter)

        content = QWidget()
        content.setObjectName("contentPane")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 18, 20, 18)
        content_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget { background-color: transparent; }")
        content_layout.addWidget(self.stack)

        # Ленивая загрузка: тяжёлые страницы (matplotlib, torch, AIEngine) создаются при первом входе,
        # а не при старте — меньше конфликтов нативных библиотек с Qt на macOS.
        self.pages: dict = {}

        main_layout.addWidget(sidebar)
        main_layout.addWidget(content, 1)

        self.navigate_to(DashboardPage)

    def _ensure_page(self, page_class):
        if page_class in self.pages:
            return self.pages[page_class]
        try:
            try:
                page = page_class(main_window=self)
            except TypeError:
                page = page_class()
        except Exception as e:
            _log.exception("Ошибка создания страницы %s", page_class.__name__)
            err = QLabel(f"Ошибка загрузки страницы: {e}")
            err.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.stack.addWidget(err)
            self.pages[page_class] = err
            return err
        self.stack.addWidget(page)
        self.pages[page_class] = page
        reset_child_frame_styles(page)
        _log.debug("Страница создана: %s", page_class.__name__)
        return page

    def navigate_to(self, page_class):
        page = self._ensure_page(page_class)

        for btn, _ in self.nav_buttons:
            btn.setChecked(False)

        for btn, cls in self.nav_buttons:
            if cls == page_class:
                btn.setChecked(True)
                break

        self.stack.setCurrentIndex(self.stack.indexOf(page))

        if hasattr(page, "refresh") and callable(page.refresh):
            page.refresh()
        reset_child_frame_styles(page)

    def update_calorie_display(self):
        dashboard = self.pages.get(DashboardPage)
        if dashboard and hasattr(dashboard, 'refresh'):
            dashboard.refresh()

    def check_user(self):
        if get_user:
            self.current_user = get_user(1)
            for page in self.pages.values():
                if hasattr(page, 'refresh') and callable(page.refresh):
                    page.refresh()

    def apply_styles(self):
        from ui.styles import (
            Styles,
            sync_config_colors_with_theme,
            THEME_NAME,
            apply_app_light_palette,
            apply_app_dark_palette,
        )

        sync_config_colors_with_theme()
        app = QApplication.instance()
        if app:
            if THEME_NAME == "light":
                apply_app_light_palette(app)
            else:
                apply_app_dark_palette(app)
            app.setStyleSheet(Styles.get_stylesheet())
        self.setStyleSheet("")
        for page in getattr(self, "pages", {}).values():
            reset_child_frame_styles(page)

    def _on_theme_changed(self, _theme_name: str) -> None:
        clear_icon_cache()
        self.apply_styles()
        for btn, _page in self.nav_buttons:
            icon_name = btn.property("iconName")
            if icon_name:
                btn.setIcon(app_icon(str(icon_name), "#D7EDE3", 18))

    def _shutdown_update_checker_once(self) -> None:
        checker = getattr(self, "_update_checker", None)
        if checker is not None and hasattr(checker, "shutdown"):
            checker.shutdown()

    def closeEvent(self, event):
        self._shutdown_chat_workers_once()
        self._shutdown_photo_ml_once()
        self._shutdown_update_checker_once()
        super().closeEvent(event)


if __name__ == "__main__":
    import os

    # Запуск из корня проекта: python ui/main_window.py
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _root not in sys.path:
        sys.path.insert(0, _root)

    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    os.environ.setdefault("OMP_NUM_THREADS", "1")

    from core.gui_platform import ensure_visible_gui_platform, present_window

    ensure_visible_gui_platform()

    from core.app_logging import setup_logging
    from core.qt_lifecycle import (
        exit_after_qt_exec,
        pyqt6_disable_sip_destroy_on_exit,
        qt_safe_teardown,
    )

    setup_logging()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    pyqt6_disable_sip_destroy_on_exit()
    set_theme("light")
    window = MainWindow()
    present_window(window)
    app.aboutToQuit.connect(qt_safe_teardown)
    rc = app.exec()
    exit_after_qt_exec(rc)
