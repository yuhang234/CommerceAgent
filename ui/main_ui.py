import time
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtGui import QIcon
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, NavigationDisplayMode,
    SubtitleLabel, TeachingTip, TeachingTipTailPosition,
    NavigationAvatarWidget, isDarkTheme, setTheme, Theme,
)
from qfluentwidgets import FluentIcon as FIF
from utils.logger_loguru import get_logger
from utils.runtime_path import get_resource_path
from ui.theme import get_palette, refresh_all, get_navigation_qss
from ui.components import TopBar


class Widget(QFrame):
    """通用占位界面"""

    def __init__(self, text: str, parent=None):
        super().__init__(parent=parent)
        self.label = SubtitleLabel(text, self)
        self.hBoxLayout = QHBoxLayout(self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hBoxLayout.addWidget(self.label, 1, Qt.AlignmentFlag.AlignCenter)
        self.setObjectName(text.replace(' ', '-'))


class MainWindow(FluentWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        t = time.perf_counter()
        self.setWindowTitle('CommerceAgent - 拼多多AI客服助手')
        icon_path = str(get_resource_path("icon/icon.ico"))
        self.setWindowIcon(QIcon(icon_path))
        self.logger = get_logger("MainWindow")
        self.logger.info(f"  基础属性初始化: {time.perf_counter()-t:.2f}s")

        # 尝试开启 Mica / 亚克力效果
        try:
            self.setMicaEffectEnabled(True)
        except Exception as e:
            self.logger.debug(f"Mica 效果不可用，已自动降级: {e}")

        # 延迟加载的视图属性（测试依赖）
        self.overview_view = None
        self.knowledge_view = None
        self.monitor_view = None
        self.keyword_manager_view = None
        self.user_manager_view = None
        self.log_view = None
        self.settingInterface = None

        t = time.perf_counter()
        self.initWindow()
        self.logger.info(f"  initWindow: {time.perf_counter()-t:.2f}s")

        # 延迟加载各个视图，让主窗口秒开显示
        QTimer.singleShot(200, self.lazy_load_views)

    # ------------------------------------------------------------------ 布局
    def initWindow(self):
        """初始化窗口基础几何属性"""
        self.setMinimumWidth(960)
        self.setMinimumHeight(700)
        self.resize(1380, 820)
        self.showMaximized()

    def _install_topbar(self):
        """在标题栏下方插入顶部面包屑栏（设计稿 .topbar）"""
        try:
            container = QWidget(self)
            container.setObjectName("PageContainer")
            layout = QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)

            self.top_bar = TopBar(container)
            self.top_bar.theme_toggled.connect(self._toggle_theme)
            self.top_bar.status_clicked.connect(self._go_to_auto_reply)

            # 把原 stackedWidget 从 widgetLayout 移到新容器
            self.widgetLayout.removeWidget(self.stackedWidget)
            layout.addWidget(self.top_bar)
            layout.addWidget(self.stackedWidget, 1)
            self.widgetLayout.addWidget(container)

            # 标题栏位于侧边导航右侧、顶部工具栏之上
            self.widgetLayout.setContentsMargins(0, 48, 0, 0)
            self._apply_page_background()
        except Exception as e:
            self.logger.warning(f"顶部工具栏安装失败: {e}")
            self.top_bar = None

    def lazy_load_views(self):
        """延迟加载各个视图，提高启动响应速度"""
        t0 = time.perf_counter()

        t = time.perf_counter()
        from ui.auto_reply_ui import AutoReplyUI
        self.logger.info(f"  import AutoReplyUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.keyword_ui import KeywordManagerWidget
        self.logger.info(f"  import KeywordManagerWidget: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.user_ui import UserManagerWidget
        self.logger.info(f"  import UserManagerWidget: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.log_ui import LogUI
        self.logger.info(f"  import LogUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.setting_ui import SettingUI
        self.logger.info(f"  import SettingUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.Knowledge_ui import KnowledgeUI
        self.logger.info(f"  import KnowledgeUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        from ui.overview_ui import OverviewUI
        self.logger.info(f"  import OverviewUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.overview_view = OverviewUI(self)
        self.logger.info(f"  OverviewUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.monitor_view = AutoReplyUI(self)
        self.logger.info(f"  AutoReplyUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.keyword_manager_view = KeywordManagerWidget(self)
        self.logger.info(f"  KeywordManagerWidget: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.user_manager_view = UserManagerWidget(self)
        self.logger.info(f"  UserManagerWidget: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.log_view = LogUI(self)
        self.logger.info(f"  LogUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.knowledge_view = KnowledgeUI(self)
        self.logger.info(f"  KnowledgeUI: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.settingInterface = SettingUI(self)
        self.logger.info(f"  SettingUI: {time.perf_counter()-t:.2f}s")

        # 安装现代侧边栏导航
        self.initNavigation()
        self.logger.info(f"延迟视图初始化耗时: {time.perf_counter() - t0:.2f}s")

        # 定时同步顶部实时服务状态
        self._topbar_timer = QTimer(self)
        self._topbar_timer.timeout.connect(self._sync_topbar_status)
        self._topbar_timer.start(5000)
        QTimer.singleShot(350, self._sync_topbar_status)

    def initNavigation(self):
        """初始化结构化侧边栏导航（设计稿左侧固定导航）"""
        nav = self.navigationInterface
        nav.setExpandWidth(224)
        # 窗口窄于该宽度时 qfluentwidgets 自动收起导航文字
        nav.setMinimumExpandWidth(1000)
        nav.setCollapsible(True)
        try:
            nav.setReturnButtonVisible(False)
        except Exception:
            pass
        nav.setStyleSheet(get_navigation_qss())
        # 面板是独立子控件，需单独设置才能覆盖 qfluentwidgets 默认底色
        nav.panel.setStyleSheet(get_navigation_qss())

        # 1. 侧边栏顶部产品标识
        try:
            icon_path = str(get_resource_path("icon/icon.ico"))
            self.brand_widget = NavigationAvatarWidget(
                name="CommerceAgent",
                avatar=icon_path,
                parent=nav
            )
            self.brand_widget.setFixedHeight(56)
            nav.addWidget(
                routeKey='brand_header',
                widget=self.brand_widget,
                onClick=None,
                position=NavigationItemPosition.TOP
            )
            nav.addSeparator(position=NavigationItemPosition.TOP)
        except Exception as e:
            self.logger.debug(f"添加品牌标头失败: {e}")

        # 2. 工作台业务组（顺序对齐设计稿）
        self.addSubInterface(self.overview_view, FIF.HOME, '状态概览')
        self.addSubInterface(self.monitor_view, FIF.CHAT, '自动回复')
        self.addSubInterface(self.user_manager_view, FIF.PEOPLE, '账号管理')
        self.addSubInterface(self.knowledge_view, FIF.DOCUMENT, '知识库')
        self.addSubInterface(self.keyword_manager_view, FIF.EDIT, '关键词')

        # 3. 底部运维与辅助功能组
        self.addSubInterface(self.log_view, FIF.HISTORY, '运行日志', NavigationItemPosition.BOTTOM)

        # 联系我们二维码
        nav.addItem(
            routeKey='contact_us',
            icon=FIF.QRCODE,
            text='联系我们',
            onClick=self.showQRCode,
            selectable=False,
            position=NavigationItemPosition.BOTTOM
        )

        self.addSubInterface(self.settingInterface, FIF.SETTING, '系统设置', NavigationItemPosition.BOTTOM)

        # 导航文字与选中指示色（设计稿：主色指示条 + 主文字色）
        self._apply_navigation_colors()

        # 安装顶部面包屑栏并同步页面名称
        self._install_topbar()
        self.stackedWidget.currentChanged.connect(self._sync_breadcrumb)
        self._sync_breadcrumb()

        # 启动后应用侧边栏偏好（紧凑模式或展开显示导航文字）
        QTimer.singleShot(120, self._apply_sidebar_preference)

    # 路由 objectName → 顶部面包屑显示名
    PAGE_TITLES = {
        '状态概览': '状态概览',
        '自动回复': '自动回复',
        '账号管理': '账号管理',
        'KnowledgeUI': '知识库',
        '关键词管理': '关键词',
        'log-ui': '运行日志',
        '设置': '系统设置',
        '系统设置': '系统设置',
    }

    def _apply_navigation_colors(self):
        """为导航项设置文字色与选中指示色，跟随主题"""
        p = get_palette()
        for route_key in (
            '状态概览', '自动回复', '账号管理', 'KnowledgeUI', '关键词管理',
            'log-ui', '系统设置',
        ):
            try:
                item = self.navigationInterface.widget(route_key)
            except Exception:
                item = None
            if item is None:
                continue
            try:
                item.setTextColor(p.text_primary, p.text_primary)
                item.setIndicatorColor(p.accent, p.accent)
            except Exception:
                pass

    @staticmethod
    def _compact_sidebar_enabled() -> bool:
        """读取「侧边栏紧凑模式」偏好（与设置页共用同一持久化键）"""
        from PyQt6.QtCore import QSettings
        return QSettings("CommerceAgent", "UI").value("compact_sidebar", "false") == "true"

    def _apply_page_background(self):
        """把内容区底色改成设计稿的页面底色（浅 #F6F7FA / 深 #15171E）"""
        try:
            p = get_palette()
            self.stackedWidget.setStyleSheet(
                f"StackedWidget {{ background-color: {p.bg}; border: none; }}"
            )
        except Exception as e:
            self.logger.debug(f"设置内容区底色失败: {e}")

    def _apply_sidebar_preference(self):
        """按用户偏好初始化侧边栏形态"""
        try:
            if self._compact_sidebar_enabled():
                self.navigationInterface.panel.collapse()
                return
        except Exception as e:
            self.logger.debug(f"应用紧凑模式失败: {e}")
        self._expand_navigation()

    def _expand_navigation(self):
        """展开侧边栏（宽窗口且未开启紧凑模式）或保持紧凑"""
        try:
            if self.width() >= 1180 and not self._compact_sidebar_enabled():
                self.navigationInterface.expand(useAni=False)
        except Exception as e:
            self.logger.debug(f"展开导航失败: {e}")

    def showEvent(self, e):
        super().showEvent(e)
        # 首次显示后确保侧边栏处于展开态（定时器可能早于窗口完成布局）
        if not getattr(self, "_nav_expanded_once", False):
            self._nav_expanded_once = True
            QTimer.singleShot(180, self._apply_sidebar_preference)

    def _sync_breadcrumb(self, *_):
        """同步顶部面包屑当前页名称"""
        if not getattr(self, "top_bar", None):
            return
        try:
            current = self.stackedWidget.currentWidget()
            if current is None:
                return
            object_name = current.objectName() or ""
            display = self.PAGE_TITLES.get(object_name, object_name)
            self.top_bar.set_page(display)
        except Exception as e:
            self.logger.debug(f"更新面包屑失败: {e}")

    def _go_to_auto_reply(self):
        if getattr(self, "monitor_view", None) is not None:
            self.switchTo(self.monitor_view)

    def _sync_topbar_status(self):
        """同步顶部实时运行状态胶囊"""
        if not getattr(self, "top_bar", None):
            return
        try:
            from ui.auto_reply.manager import auto_reply_manager
            from service.account_service import account_service
            running = auto_reply_manager.get_running_count()
            accounts = account_service.get_all_accounts_with_details() or []
            self.top_bar.set_service_status(running, len(accounts))
        except Exception:
            pass

    def sync_theme_chrome(self):
        """主题变化后同步主窗口外壳（内容底色、导航栏与顶部栏）"""
        refresh_all()
        self._apply_page_background()
        self._apply_navigation_colors()
        self.navigationInterface.setStyleSheet(get_navigation_qss())
        self.navigationInterface.panel.setStyleSheet(get_navigation_qss())
        if getattr(self, "top_bar", None):
            self.top_bar.update_theme()

    def _toggle_theme(self):
        """顶部栏主题切换：浅色 ⇄ 深色，并持久化"""
        from PyQt6.QtCore import QSettings
        settings = QSettings("CommerceAgent", "UI")
        new_theme = Theme.LIGHT if isDarkTheme() else Theme.DARK
        setTheme(new_theme)
        settings.setValue("theme", "LIGHT" if new_theme == Theme.LIGHT else "DARK")

        # 同步「系统设置 → 外观与主题」下拉框（若已创建）
        try:
            card = getattr(self.settingInterface, "appearance_card", None)
            combo = getattr(card, "theme_combo", None)
            if combo is not None:
                combo.blockSignals(True)
                combo.setCurrentIndex(1 if new_theme == Theme.LIGHT else 2)
                combo.blockSignals(False)
        except Exception:
            pass

        self.sync_theme_chrome()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # 宽窗口保持侧边栏展开；窄窗口交由 qfluentwidgets 自动收起
        try:
            if self.width() >= 1180 and not self._compact_sidebar_enabled():
                if self.navigationInterface.panel.displayMode != NavigationDisplayMode.EXPAND:
                    self.navigationInterface.expand(useAni=False)
        except Exception:
            pass

    def showQRCode(self):
        """显示二维码 TeachingTip 悬浮弹窗"""
        try:
            tip = TeachingTip.create(
                target=self.navigationInterface,
                image=str(get_resource_path("icon/Customer-Agent-qr.png")),
                icon=FIF.PEOPLE,
                title="联系我们",
                content="扫码关注获取更多支持与最新模型动态",
                isClosable=True,
                duration=-1,
                tailPosition=TeachingTipTailPosition.LEFT,
                parent=self
            )
            tip.show()
        except Exception as e:
            self.logger.error(f"显示二维码失败: {e}")

    def closeEvent(self, a0):
        """窗口关闭事件，安全收尾后台服务"""
        try:
            from ui.auto_reply_ui import auto_reply_manager
            auto_reply_manager.stop_all()
        except Exception:
            pass

        super().closeEvent(a0)


__all__ = ['MainWindow', 'Widget']
