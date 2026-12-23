"""
状态概览页 (OverviewUI)
======================
对应设计稿「状态概览」：状态卡片、服务状态、最近动态与快捷入口。

设计约束：
- 仅展示现有可靠数据；无数据时显示「暂无数据 / 未配置」，不编造指标。
- 所有数值均实时从既有服务层与配置读取，不使用静态演示数据。
"""

from datetime import datetime
from typing import List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QFrame, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QPushButton,
)
from PyQt6.QtGui import QFont
from qfluentwidgets import PushButton, ScrollArea, IconWidget, FluentIcon as FIF

from utils.logger_loguru import get_logger
from ui.theme import (
    get_palette, Spacing, Radius, FontSize, FontWeight,
    get_scroll_area_qss, get_quick_button_qss, to_qcolor,
)
from ui.components import PageHeader, EmptyStateWidget, StatusPill
from ui.components.panel_card import PanelCard, InfoRow


class OverviewUI(QFrame):
    """工作台状态概览"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.logger = get_logger("OverviewUI")
        self.setObjectName("状态概览")
        self._setup_ui()

        # 定时刷新概览数据（与自动回复状态同步节奏一致）
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(10000)

        QTimer.singleShot(300, self.refresh)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(50, self.refresh)

    # ---------------------------------------------------------------- 构建界面
    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 页面头部
        self.header = PageHeader(
            title="状态概览",
            subtitle="查看客服工作台的账号连接、自动回复、模型配置与知识内容概况。",
            parent=self,
        )
        self.refresh_btn = PushButton("刷新状态", self)
        self.refresh_btn.setIcon(FIF.SYNC)
        self.refresh_btn.setFixedHeight(32)
        self.refresh_btn.clicked.connect(self.refresh)
        self.header.add_action_widget(self.refresh_btn)
        main_layout.addWidget(self.header)

        # 滚动区，保证窄窗口不截断
        self.scroll_area = ScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        content = QVBoxLayout(container)
        content.setContentsMargins(0, 0, Spacing.XS, 0)
        content.setSpacing(Spacing.MD)

        # ---- 状态卡片区（真实数据；未配置时显示占位）----
        self.cards_grid = QGridLayout()
        self.cards_grid.setContentsMargins(0, 0, 0, 0)
        self.cards_grid.setSpacing(Spacing.SM)
        content.addLayout(self.cards_grid)

        self.card_widgets = {}
        card_specs = [
            ("accounts", "账号连接", FIF.PEOPLE, "account"),
            ("auto_reply", "自动回复", FIF.ROBOT, "reply"),
            ("knowledge", "知识内容", FIF.DOCUMENT, "knowledge"),
            ("keywords", "关键词规则", FIF.EDIT, "keywords"),
        ]
        for idx, (key, label, icon, route) in enumerate(card_specs):
            card = self._build_stat_card(key, label, icon, route)
            self.card_widgets[key] = card
            self.cards_grid.addWidget(card, 0, idx)
            self.cards_grid.setColumnStretch(idx, 1)

        # ---- 服务状态面板 + 右侧快捷操作 ----
        columns = QHBoxLayout()
        columns.setSpacing(Spacing.MD)

        self.service_panel = PanelCard(
            title="服务与配置状态",
            description="关键服务运行情况与核心配置校验",
            parent=self,
        )
        self.service_rows = {}
        service_specs = [
            ("auto_reply", "自动回复服务", "智能回复与消息处理", FIF.ROBOT),
            ("accounts", "账号连接", "店铺账号在线情况", FIF.PEOPLE),
            ("knowledge", "知识库", "客服知识与商品知识", FIF.DOCUMENT),
            ("keywords", "关键词转人工", "命中关键词后转接人工", FIF.EDIT),
            ("llm", "AI 模型网关", "大语言模型连接配置", FIF.SETTING),
            ("hours", "营业时间窗口", "自动回复生效时段", FIF.HISTORY),
        ]
        for idx, (key, title, desc, icon) in enumerate(service_specs):
            pill = StatusPill("未配置", self.service_panel)
            row = InfoRow(
                title,
                desc,
                pill,
                parent=self.service_panel,
                icon=icon,
                icon_tone="accent",
                show_divider=(idx > 0),
            )
            row._pill = pill
            self.service_rows[key] = row
            self.service_panel.add_body_widget(row)
        self.service_panel.body_layout.addStretch()
        columns.addWidget(self.service_panel, 3)

        right_column = QVBoxLayout()
        right_column.setSpacing(Spacing.MD)

        self.quick_panel = PanelCard(
            title="快捷操作",
            description="常用功能，一步直达",
            parent=self,
        )
        quick_grid = QGridLayout()
        quick_grid.setContentsMargins(0, 0, 0, 0)
        quick_grid.setSpacing(Spacing.XS)

        self.quick_buttons = {}
        quick_items = [
            ("reply", "自动回复", "启停客服机器人", FIF.ROBOT),
            ("account", "账号管理", "维护店铺账号", FIF.PEOPLE),
            ("knowledge", "知识库", "同步与编辑话术", FIF.DOCUMENT),
            ("logs", "运行日志", "排查事件与异常", FIF.HISTORY),
            ("keywords", "关键词规则", "配置转人工词库", FIF.EDIT),
            ("settings", "系统设置", "模型与营业时间", FIF.SETTING),
        ]
        for idx, (route, label, tip, icon) in enumerate(quick_items):
            btn = QPushButton(f"  {label}", self.quick_panel)
            btn.setIcon(icon.icon())
            btn.setObjectName("QuickAction")
            btn.setToolTip(tip)
            btn.setMinimumHeight(40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, r=route: self._navigate(r))
            btn._fluent_icon = icon
            self.quick_buttons[route] = btn
            quick_grid.addWidget(btn, idx // 2, idx % 2)
        self.quick_panel.add_body_layout(quick_grid)
        right_column.addWidget(self.quick_panel)

        self.tips_panel = PanelCard(
            title="工作台提示",
            description="推荐的日常维护清单",
            parent=self,
        )
        self.tip_rows = [
            InfoRow(
                "保持账号连接",
                "异常或掉线时可在账号管理中重新验证登录",
                None,
                parent=self.tips_panel,
                icon=FIF.ACCEPT,
                icon_tone="success",
            ),
            InfoRow(
                "维护知识内容",
                "定期同步商品知识并核对客服标准话术",
                None,
                parent=self.tips_panel,
                icon=FIF.DOCUMENT,
                icon_tone="accent",
                show_divider=True,
            ),
            InfoRow(
                "核对营业时段与模型",
                "休市时段不触发自动应答；切换模型需保存生效",
                None,
                parent=self.tips_panel,
                icon=FIF.INFO,
                icon_tone="info",
                show_divider=True,
            ),
        ]
        for tip_row in self.tip_rows:
            self.tips_panel.add_body_widget(tip_row)
        self.tips_panel.body_layout.addStretch()
        right_column.addWidget(self.tips_panel, 1)

        columns.addLayout(right_column, 2)
        content.addLayout(columns)

        # ---- 最近动态面板（来源：运行日志）----
        self.activity_panel = PanelCard(
            title="最近动态",
            description="最近的服务事件，来源于运行日志",
            parent=self,
        )
        view_logs_btn = PushButton("查看全部日志", self.activity_panel)
        view_logs_btn.setFixedHeight(28)
        view_logs_btn.clicked.connect(lambda: self._navigate("logs"))
        self.activity_panel.add_action_widget(view_logs_btn)

        self.activity_container = QWidget(self.activity_panel)
        self.activity_layout = QVBoxLayout(self.activity_container)
        self.activity_layout.setContentsMargins(0, 0, 0, 0)
        self.activity_layout.setSpacing(0)
        self.activity_panel.add_body_widget(self.activity_container, 1)

        self.activity_empty = EmptyStateWidget(
            icon=FIF.HISTORY,
            title="暂无运行记录",
            description="启动自动回复或执行账号操作后，最近事件会显示在这里。",
            parent=self.activity_panel,
        )
        self.activity_panel.add_body_widget(self.activity_empty, 1)
        content.addWidget(self.activity_panel, 1)

        self.scroll_area.setWidget(container)
        main_layout.addWidget(self.scroll_area, 1)

        self.apply_theme()

    def _build_stat_card(self, key: str, label: str, icon=None, route: str = "") -> QFrame:
        """构建单个状态卡片"""
        card = QFrame(self)
        card.setObjectName("StatCard")
        card.setMinimumHeight(116)
        card.setProperty("statKey", key)
        if route:
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.mousePressEvent = lambda e, r=route: (
                self._navigate(r) if e.button() == Qt.MouseButton.LeftButton else None
            )

        layout = QVBoxLayout(card)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.XS)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(Spacing.XS)

        title_label = QLabel(label, card)
        title_label.setProperty("role", "statTitle")
        title_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.MEDIUM))
        top.addWidget(title_label, 1)

        badge = QLabel("", card)
        badge.setProperty("role", "statBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedHeight(20)
        badge.setMinimumWidth(20)
        badge.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION, FontWeight.SEMIBOLD))
        badge.setVisible(False)
        top.addWidget(badge, 0)

        icon_box = None
        icon_widget = None
        if icon is not None:
            icon_box = QFrame(card)
            icon_box.setFixedSize(34, 34)
            ib_layout = QHBoxLayout(icon_box)
            ib_layout.setContentsMargins(0, 0, 0, 0)
            ib_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_widget = IconWidget(icon, icon_box)
            icon_widget.setFixedSize(17, 17)
            ib_layout.addWidget(icon_widget)
            top.addWidget(icon_box, 0)

        value_label = QLabel("—", card)
        value_label.setProperty("role", "statValue")
        value_label.setFont(QFont("Microsoft YaHei UI", FontSize.DISPLAY, FontWeight.SEMIBOLD))

        hint_label = QLabel("暂无数据", card)
        hint_label.setProperty("role", "statHint")
        hint_label.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION, FontWeight.NORMAL))
        hint_label.setWordWrap(True)

        layout.addLayout(top)
        layout.addWidget(value_label)
        layout.addWidget(hint_label)

        card.title_label = title_label
        card.value_label = value_label
        card.hint_label = hint_label
        card.badge_label = badge
        card.icon_box = icon_box
        card.icon_widget = icon_widget
        card._fluent_icon = icon
        return card

    # ---------------------------------------------------------------- 数据刷新
    def refresh(self):
        """从既有服务层与配置刷新概览数据"""
        accounts = self._load_accounts()
        running = self._load_running_count()
        knowledge = self._load_knowledge_counts()
        keywords = self._load_keyword_count()

        self._update_account_card(accounts)
        self._update_auto_reply_card(accounts, running)
        self._update_knowledge_card(knowledge)
        self._update_keyword_card(keywords)
        self._update_service_status(accounts, running, knowledge, keywords)
        self._update_activity()

    def _load_accounts(self) -> List[dict]:
        try:
            from service.account_service import account_service
            return account_service.get_all_accounts_with_details() or []
        except Exception as e:
            self.logger.warning(f"加载账号概览失败: {type(e).__name__}")
            return []

    def _load_running_count(self) -> int:
        try:
            from ui.auto_reply.manager import auto_reply_manager
            return auto_reply_manager.get_running_count()
        except Exception as e:
            self.logger.warning(f"读取自动回复运行数失败: {type(e).__name__}")
            return 0

    def _load_knowledge_counts(self) -> dict:
        """统计商品知识与客服知识总量；无店铺时为 0"""
        result = {"products": 0, "cs": 0, "shops": 0}
        try:
            from core.di_container import container
            from database.knowledge_service import KnowledgeService
            service = container.get(KnowledgeService)
            shops = service.get_all_shops()
            result["shops"] = len(shops)
            for shop in shops:
                result["products"] += service.count_products_by_shop(shop.id)
                result["cs"] += service.count_customer_service_by_shop(shop.id)
        except Exception as e:
            self.logger.warning(f"统计知识库失败: {type(e).__name__}")
        return result

    def _load_keyword_count(self) -> int:
        try:
            from service.keyword_service import keyword_service
            return len(keyword_service.get_all_keywords() or [])
        except Exception as e:
            self.logger.warning(f"统计关键词失败: {type(e).__name__}")
            return 0

    @staticmethod
    def _load_llm_and_hours() -> tuple[dict, dict]:
        try:
            from config import config
            llm = config.get("llm", {}) or {}
            hours = config.get("business_hours", {}) or {}
            return llm, hours
        except Exception:
            return {}, {}

    def _set_card(self, key: str, value: str, hint: str, badge: str = ""):
        card = self.card_widgets.get(key)
        if not card:
            return
        card.value_label.setText(value)
        card.hint_label.setText(hint)
        card.badge_label.setText(badge)
        card.badge_label.setVisible(bool(badge))

    def _update_account_card(self, accounts: List[dict]):
        total = len(accounts)
        online = sum(1 for acc in accounts if acc.get("status") == 1)
        if total == 0:
            self._set_card("accounts", "未配置", "尚未添加店铺账号")
        else:
            self._set_card("accounts", f"{online} / {total}", f"共 {total} 个账号，在线 {online} 个")

    def _update_auto_reply_card(self, accounts: List[dict], running: int):
        if not accounts:
            self._set_card("auto_reply", "未配置", "添加账号后可启动自动回复")
        elif running == 0:
            self._set_card("auto_reply", "已停止", "当前没有账号在自动回复")
        else:
            self._set_card("auto_reply", f"{running}", f"正在为 {running} 个账号自动回复")

    def _update_knowledge_card(self, knowledge: dict):
        products = knowledge["products"]
        cs = knowledge["cs"]
        if knowledge["shops"] == 0:
            self._set_card("knowledge", "未配置", "尚未添加店铺")
        elif products + cs == 0:
            self._set_card("knowledge", "0", "知识库尚未录入内容")
        else:
            self._set_card(
                "knowledge", f"{products + cs}",
                f"商品知识 {products} 条，客服知识 {cs} 条",
            )

    def _update_keyword_card(self, count: int):
        if count == 0:
            self._set_card("keywords", "0", "尚未配置转人工关键词")
        else:
            self._set_card("keywords", str(count), "命中后自动转接人工客服")

    def _update_service_status(self, accounts, running, knowledge, keywords):
        total = len(accounts)
        online = sum(1 for acc in accounts if acc.get("status") == 1)

        # 自动回复
        if total == 0:
            self._set_pill("auto_reply", "未配置")
        elif running > 0:
            self._set_pill("auto_reply", "运行中")
        else:
            self._set_pill("auto_reply", "已停止")

        # 账号连接
        if total == 0:
            self._set_pill("accounts", "未配置")
        else:
            self._set_pill("accounts", f"{online} / {total} 在线", "success" if online > 0 else "warning")

        # 知识库
        items = knowledge["products"] + knowledge["cs"]
        if knowledge["shops"] == 0:
            self._set_pill("knowledge", "未配置")
        elif items == 0:
            self._set_pill("knowledge", "空")
        else:
            self._set_pill("knowledge", f"{items} 条", "accent")

        # 关键词
        self._set_pill("keywords", f"{keywords} 条" if keywords else "未配置", "accent" if keywords else None)

        # AI 模型网关与营业时间（如果 rows 中存在）
        llm, hours = self._load_llm_and_hours()
        llm_row = self.service_rows.get("llm")
        if llm_row is not None:
            provider = str(llm.get("provider", "")).strip()
            model_name = str(llm.get("model_name", "")).strip()
            api_key = str(llm.get("api_key", "")).strip()
            if provider and model_name and api_key:
                llm_row.desc_label.setText(f"{provider} · {model_name}")
                self._set_pill("llm", "已配置", "success")
            else:
                llm_row.desc_label.setText("请在系统设置中填写模型与 API Key")
                self._set_pill("llm", "未配置", "warning")

        hours_row = self.service_rows.get("hours")
        if hours_row is not None:
            start_s = str(hours.get("start", "08:00"))
            end_s = str(hours.get("end", "23:00"))
            hours_row.desc_label.setText(f"每日 {start_s} - {end_s} 自动接待")
            in_hours = self._is_within_business_hours(start_s, end_s)
            if in_hours is True:
                self._set_pill("hours", "营业中", "success")
            elif in_hours is False:
                self._set_pill("hours", "休市时段", "info")
            else:
                self._set_pill("hours", f"{start_s}-{end_s}", "info")

    @staticmethod
    def _is_within_business_hours(start_str: str, end_str: str) -> Optional[bool]:
        try:
            now_t = datetime.now().time()
            start_t = datetime.strptime(start_str, "%H:%M").time()
            end_t = datetime.strptime(end_str, "%H:%M").time()
            if start_t < end_t:
                return start_t <= now_t <= end_t
            return now_t >= start_t or now_t <= end_t
        except Exception:
            return None

    def _set_pill(self, key: str, text: str, tone: Optional[str] = None):
        row = self.service_rows.get(key)
        if not row:
            return
        pill = getattr(row, "_pill", None)
        if pill is not None:
            pill.set_status(text, tone)

    def _update_activity(self):
        """最近动态：读取运行日志界面已有的内存日志"""
        rows = self._recent_log_rows()
        while self.activity_layout.count():
            item = self.activity_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        has_rows = bool(rows)
        self.activity_container.setVisible(has_rows)
        self.activity_empty.setVisible(not has_rows)
        if not has_rows:
            return

        icon_map = {
            "INFO": (FIF.INFO, "info"),
            "WARNING": (FIF.RINGER, "warning"),
            "ERROR": (FIF.CANCEL, "danger"),
            "CRITICAL": (FIF.CANCEL, "danger"),
            "DEBUG": (FIF.CODE if hasattr(FIF, "CODE") else FIF.INFO, "accent"),
        }
        for idx, (level, module, message, timestamp) in enumerate(rows[:5]):
            icon, tone = icon_map.get(level, (FIF.INFO, "info"))
            pill = StatusPill(level, self.activity_container)
            pill.set_status(level, tone if tone in ("success", "warning", "danger", "info") else "info")
            subtitle = f"{module} · {timestamp}" if timestamp else f"{module} · {level}"
            self.activity_layout.addWidget(
                InfoRow(
                    message,
                    subtitle,
                    pill,
                    parent=self.activity_container,
                    icon=icon,
                    icon_tone=tone,
                    show_divider=(idx > 0),
                )
            )
        self.activity_layout.addStretch()

    def _recent_log_rows(self):
        try:
            win = self.window()
            log_view = getattr(win, "log_view", None)
            if not log_view:
                return []
            model = log_view.log_display.log_table.model()
            logs = list(model._filtered_logs)
            rows = []
            for item in reversed(logs):
                rows.append((item.level, item.module, item.message, item.timestamp))
                if len(rows) >= 5:
                    break
            return rows
        except Exception:
            return []

    # ---------------------------------------------------------------- 导航与主题
    def _navigate(self, route: str):
        """跳转到既有页面（复用主窗口真实视图）"""
        win = self.window()
        targets = {
            "reply": getattr(win, "monitor_view", None),
            "account": getattr(win, "user_manager_view", None),
            "knowledge": getattr(win, "knowledge_view", None),
            "keywords": getattr(win, "keyword_manager_view", None),
            "logs": getattr(win, "log_view", None),
            "settings": getattr(win, "settingInterface", None),
        }
        view = targets.get(route)
        if view is not None and hasattr(win, "switchTo"):
            win.switchTo(view)

    def apply_theme(self):
        p = get_palette()
        for card in self.card_widgets.values():
            card.setStyleSheet(f"""
                QFrame#StatCard {{
                    background-color: {p.surface};
                    border: 1px solid {p.border};
                    border-radius: {Radius.XL}px;
                }}
                QFrame#StatCard:hover {{
                    border-color: {p.border_focus};
                }}
            """)
            card.title_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
            card.value_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")
            card.hint_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
            card.badge_label.setStyleSheet(
                f"background-color: {p.accent_subtle}; color: {p.accent};"
                f" border-radius: {Radius.MD}px; padding: 0 6px;"
            )
            if getattr(card, "icon_box", None) is not None:
                card.icon_box.setStyleSheet(
                    f"background-color: {p.accent_subtle}; border-radius: {Radius.LG}px; border: none;"
                )
            if getattr(card, "icon_widget", None) is not None and getattr(card, "_fluent_icon", None) is not None:
                try:
                    card.icon_widget.setIcon(card._fluent_icon.icon(color=to_qcolor(p.accent)))
                except Exception:
                    pass

        for btn in self.quick_buttons.values():
            btn.setStyleSheet(get_quick_button_qss())
            if getattr(btn, "_fluent_icon", None) is not None:
                try:
                    btn.setIcon(btn._fluent_icon.icon(color=to_qcolor(p.accent)))
                except Exception:
                    pass
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

    def update_theme(self):
        self.apply_theme()
        for panel in (self.service_panel, self.quick_panel, self.tips_panel, self.activity_panel):
            panel.update_theme()
        for row in self.service_rows.values():
            row.update_theme()
        for tip_row in getattr(self, "tip_rows", []):
            tip_row.update_theme()
        self.activity_empty.update_theme()

    def closeEvent(self, event):
        try:
            self.refresh_timer.stop()
        except Exception:
            pass
        event.accept()


__all__ = ["OverviewUI"]
