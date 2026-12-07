# 账号卡片组件模块
from typing import Optional
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QLabel, QWidget, QHBoxLayout, QVBoxLayout
from PyQt6.QtGui import QFont, QPixmap, QPainter, QPainterPath
from qfluentwidgets import (
    CardWidget, StrongBodyLabel, CaptionLabel, BodyLabel,
    PushButton, PrimaryPushButton, InfoBadge, FluentIcon as FIF
)
from ui.theme import get_palette, Radius, Spacing, FontSize, FontWeight, to_qcolor
from ui.components.status_pill import StatusPill
from .threads import LogoLoaderThread


class AutoReplyCard(CardWidget):
    """自动回复卡片组件"""

    # 定义信号 - PyQt6 正确方式：类级别定义
    online_clicked = pyqtSignal(dict)
    offline_clicked = pyqtSignal(dict)
    auto_reply_clicked = pyqtSignal(dict)

    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)

        self.account_data = account_data
        self.shop_id = str(account_data.get("shop_id", ""))
        self.shop_name = str(account_data.get("shop_name", ""))
        self.shop_logo = account_data.get("shop_logo")
        self.account_name = str(account_data.get("username", ""))
        self.platform = str(account_data.get("channel_name", ""))
        self.status = self.getStatusText(account_data.get("status", 0))
        self.auto_reply_status = False  # 自动回复状态
        self._conn_state_text = ""
        self._conn_error_text = ""
        self.setupUI()
        self.connectSignals()
        self.loadLogo()

    @staticmethod
    def getStatusText(status_code: int) -> str:
        """将状态码转换为文本"""
        status_map = {
            0: "休息",
            1: "在线",
            3: "离线",
            None: "未验证"
        }
        return status_map.get(status_code, "未知")

    def setupUI(self):
        """设置卡片UI"""
        self.setMinimumHeight(98)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        logo_widget = self.createLogoWidget()
        info_widget = self.createInfoWidget()
        self.action_widget = self.createActionWidget()

        layout.addWidget(logo_widget, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(info_widget, 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.action_widget, 0, Qt.AlignmentFlag.AlignVCenter)

        self.update_theme()

    def createLogoWidget(self):
        """创建Logo显示区域（46x46 圆角8，占位图标）"""
        p = get_palette()
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(46, 46)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_pixmap = FIF.SHOPPING_CART.icon(color=to_qcolor(p.text_secondary)).pixmap(22, 22)
        self.logo_label.setPixmap(icon_pixmap)
        return self.logo_label

    def createInfoWidget(self):
        """创建信息显示区域"""
        p = get_palette()
        info_widget = QWidget()
        info_layout = QVBoxLayout(info_widget)
        info_layout.setSpacing(Spacing.XXS)
        info_layout.setContentsMargins(0, 0, 0, 0)

        # 第一行：店铺名称 + 平台标签 + 运行态标签
        first_row = QWidget()
        first_row_layout = QHBoxLayout(first_row)
        first_row_layout.setContentsMargins(0, 0, 0, 0)
        first_row_layout.setSpacing(Spacing.XS)

        shop_name_label = StrongBodyLabel(self.shop_name)
        shop_name_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_LG, FontWeight.BOLD))
        shop_name_label.setStyleSheet(f"color: {p.text_primary};")
        self.shop_name_label = shop_name_label

        platform_badge = InfoBadge.info(self.platform, self)
        platform_badge.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION))

        self.conn_pill = StatusPill("未启动", self)
        self.conn_pill.setVisible(False)

        first_row_layout.addWidget(shop_name_label)
        first_row_layout.addWidget(platform_badge)
        first_row_layout.addWidget(self.conn_pill)
        first_row_layout.addStretch()

        # 第二行：店铺ID 与 账号 + 可选异常提示
        details_row = QWidget()
        details_layout = QHBoxLayout(details_row)
        details_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.setSpacing(Spacing.MD)

        shop_id_part = self.createCompactMeta("店铺ID", self.shop_id)
        account_part = self.createCompactMeta("账号", self.account_name)

        self.conn_hint_label = CaptionLabel("")
        self.conn_hint_label.setVisible(False)

        details_layout.addWidget(shop_id_part)
        details_layout.addWidget(account_part)
        details_layout.addWidget(self.conn_hint_label, 1)
        details_layout.addStretch()

        info_layout.addWidget(first_row)
        info_layout.addWidget(details_row)

        return info_widget

    def createCompactMeta(self, label_text: str, value_text: str) -> QWidget:
        """创建紧凑元信息对 (label + value)"""
        p = get_palette()
        container = QWidget()
        h_layout = QHBoxLayout(container)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(Spacing.XXS)

        lbl = CaptionLabel(f"{label_text}:")
        lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

        val = BodyLabel(value_text)
        val.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.BODY_SM}px;")

        self._meta_labels = getattr(self, "_meta_labels", [])
        self._meta_labels.append((lbl, val))

        h_layout.addWidget(lbl)
        h_layout.addWidget(val)
        return container

    def createInfoRow(self, label_text: str, value_text: str):
        """兼容保留原接口"""
        return self.createCompactMeta(label_text.rstrip(":"), value_text)

    def createActionWidget(self):
        """创建操作区域"""
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(Spacing.SM)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.status_badge = self.createStatusBadge()
        action_layout.addWidget(self.status_badge)

        self.online_btn = PushButton("上线")
        self.online_btn.setIcon(FIF.PLAY)
        self.online_btn.setFixedHeight(32)

        self.offline_btn = PushButton("离线")
        self.offline_btn.setIcon(FIF.PAUSE)
        self.offline_btn.setFixedHeight(32)

        self.auto_reply_btn = PrimaryPushButton("开始回复")
        self.auto_reply_btn.setIcon(FIF.ROBOT)
        self.auto_reply_btn.setFixedHeight(32)
        self.auto_reply_btn.setMinimumWidth(104)

        action_layout.addWidget(self.online_btn)
        action_layout.addWidget(self.offline_btn)
        action_layout.addWidget(self.auto_reply_btn)

        return action_widget

    def createStatusBadge(self):
        """创建状态徽标（使用 StatusPill 统一语义色）"""
        return StatusPill(self.status, self)

    def connectSignals(self):
        """连接信号"""
        self.online_btn.clicked.connect(lambda: self.online_clicked.emit(self.account_data))
        self.offline_btn.clicked.connect(lambda: self.offline_clicked.emit(self.account_data))
        self.auto_reply_btn.clicked.connect(lambda: self.auto_reply_clicked.emit(self.account_data))

    def _card_border_qss(self) -> str:
        p = get_palette()
        border_color = p.accent if self.auto_reply_status else p.border
        return f"""
            AutoReplyCard {{
                background-color: {p.surface};
                border: 1px solid {border_color};
                border-radius: {Radius.XL}px;
            }}
            AutoReplyCard:hover {{
                border-color: {p.border_focus};
            }}
        """

    def _apply_auto_reply_btn_style(self):
        """区分「开始回复」(品牌主色) 与「停止回复」(危险描边警示色)"""
        p = get_palette()
        if self.auto_reply_status:
            self.auto_reply_btn.setStyleSheet(f"""
                PrimaryPushButton {{
                    background-color: {p.danger_bg};
                    color: {p.danger};
                    border: 1px solid {p.danger};
                    border-radius: {Radius.MD}px;
                    padding: 4px 12px;
                    font-weight: {FontWeight.SEMIBOLD};
                }}
                PrimaryPushButton:hover {{
                    background-color: {p.danger};
                    color: #FFFFFF;
                }}
            """)
        else:
            self.auto_reply_btn.setStyleSheet("")

    def update_theme(self):
        """主题切换后重刷内联样式"""
        p = get_palette()
        self.setStyleSheet(self._card_border_qss())
        if hasattr(self, "logo_label"):
            self.logo_label.setStyleSheet(f"""
                QLabel {{
                    border-radius: {Radius.LG}px;
                    border: 1px solid {p.border};
                    background-color: {p.surface_2};
                }}
            """)
        if hasattr(self, "shop_name_label"):
            self.shop_name_label.setStyleSheet(f"color: {p.text_primary};")
        for lbl, val in getattr(self, "_meta_labels", []):
            lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
            val.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.BODY_SM}px;")
        if hasattr(self, "status_badge") and isinstance(self.status_badge, StatusPill):
            self.status_badge.update_theme()
        if hasattr(self, "conn_pill") and isinstance(self.conn_pill, StatusPill):
            self.conn_pill.update_theme()
        if hasattr(self, "conn_hint_label"):
            tone = p.danger if self._conn_error_text else p.text_secondary
            self.conn_hint_label.setStyleSheet(f"color: {tone}; font-size: {FontSize.CAPTION}px;")
        if hasattr(self, "auto_reply_btn"):
            self._apply_auto_reply_btn_style()

    def setButtonsEnabled(self, enabled: bool):
        """设置按钮是否可用"""
        self.online_btn.setEnabled(enabled)
        self.offline_btn.setEnabled(enabled)

    def setButtonLoading(self, button_type: str, loading: bool):
        """设置按钮加载状态"""
        if button_type == "online":
            if loading:
                self.online_btn.setText("设置中...")
                self.online_btn.setEnabled(False)
            else:
                self.online_btn.setText("上线")
                self.online_btn.setEnabled(True)
        elif button_type == "offline":
            if loading:
                self.offline_btn.setText("设置中...")
                self.offline_btn.setEnabled(False)
            else:
                self.offline_btn.setText("离线")
                self.offline_btn.setEnabled(True)

    def setAutoReplyStatus(self, is_running: bool):
        """设置自动回复状态"""
        self.auto_reply_status = is_running
        if is_running:
            self.auto_reply_btn.setText("停止回复")
            self.auto_reply_btn.setIcon(FIF.CANCEL)
            if not self._conn_state_text:
                self.setConnectionState("connecting")
        else:
            self.auto_reply_btn.setText("开始回复")
            self.auto_reply_btn.setIcon(FIF.ROBOT)
            self.setConnectionState(None)
        self.auto_reply_btn.setEnabled(True)
        self.setStyleSheet(self._card_border_qss())
        self._apply_auto_reply_btn_style()

    def setConnectionState(self, state_value: Optional[str], last_error: Optional[str] = None):
        """同步 WebSocket 真实连接状态到卡片"""
        p = get_palette()
        state_map = {
            "connected": ("WebSocket 已连接", "success"),
            "connecting": ("正在连接...", "info"),
            "reconnecting": ("断线重连中...", "warning"),
            "error": ("连接异常", "danger"),
            "disconnected": ("已断开", "info"),
        }
        if not state_value or state_value not in state_map:
            self._conn_state_text = ""
            self._conn_error_text = ""
            self.conn_pill.setVisible(False)
            self.conn_hint_label.setVisible(False)
            return

        label, tone = state_map[state_value]
        self._conn_state_text = label
        self.conn_pill.set_status(label, tone)
        self.conn_pill.setVisible(True)

        if last_error and state_value in ("error", "reconnecting"):
            short_err = last_error if len(last_error) <= 36 else last_error[:36] + "..."
            self._conn_error_text = last_error
            self.conn_hint_label.setText(f"异常: {short_err}")
            self.conn_hint_label.setToolTip(last_error)
            self.conn_hint_label.setStyleSheet(f"color: {p.danger}; font-size: {FontSize.CAPTION}px;")
            self.conn_hint_label.setVisible(True)
        else:
            self._conn_error_text = ""
            self.conn_hint_label.setVisible(False)

    def updateStatus(self, new_status: int):
        """更新账号状态"""
        self.account_data["status"] = new_status
        self.status = self.getStatusText(new_status)
        if hasattr(self, 'status_badge') and isinstance(self.status_badge, StatusPill):
            self.status_badge.set_status(self.status)

    def loadLogo(self):
        """异步加载Logo"""
        if self.shop_logo:
            def _start():
                self.logo_loader_thread = LogoLoaderThread(self.shop_logo)
                self.logo_loader_thread.logo_loaded.connect(self.setLogo)
                self.logo_loader_thread.start()
            QTimer.singleShot(200, _start)

    def setLogo(self, pixmap: QPixmap):
        """设置Logo（以圆角矩形渲染）"""
        if not pixmap.isNull():
            target_size = 46
            rounded = QPixmap(target_size, target_size)
            rounded.fill(Qt.GlobalColor.transparent)

            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, target_size, target_size, Radius.LG, Radius.LG)
            painter.setClipPath(path)

            scaled = pixmap.scaled(
                target_size, target_size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(0, 0, scaled)
            painter.end()
            self.logo_label.setPixmap(rounded)
