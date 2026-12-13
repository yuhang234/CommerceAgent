"""
顶部面包屑工具栏 (TopBar)
========================
设计稿顶部区域：左侧「工作空间 / 当前页」面包屑，右侧实时服务状态胶囊、主题切换按钮与品牌徽章。
"""

from typing import Optional
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt6.QtGui import QFont
from qfluentwidgets import ToolButton, FluentIcon as FIF, isDarkTheme
from ui.theme import get_palette, get_topbar_qss, FontSize, FontWeight, Spacing
from ui.components.status_pill import StatusPill


class TopBar(QWidget):
    """顶部面包屑与全局操作区"""

    theme_toggled = pyqtSignal()
    status_clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(48)
        self._running_count = 0
        self._total_accounts = 0
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(get_topbar_qss())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(Spacing.XL, 0, Spacing.XL, 0)
        layout.setSpacing(Spacing.SM)

        # 左侧面包屑：工作空间 / 当前页面
        self.crumb_root = QLabel("工作空间", self)
        self.crumb_root.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))

        self.crumb_sep = QLabel("/", self)
        self.crumb_sep.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))

        self.crumb_current = QLabel("状态概览", self)
        self.crumb_current.setObjectName("CrumbCurrent")
        self.crumb_current.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.SEMIBOLD))

        layout.addWidget(self.crumb_root)
        layout.addWidget(self.crumb_sep)
        layout.addWidget(self.crumb_current)
        layout.addStretch()

        # 右侧实时自动回复运行状态指示
        self.service_pill = StatusPill("待命", self)
        self.service_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.service_pill.setToolTip("点击前往自动回复控制台")
        self.service_pill.mousePressEvent = self._on_pill_clicked
        layout.addWidget(self.service_pill)

        # 右侧主题切换按钮
        self.theme_btn = ToolButton(FIF.CONSTRACT, self)
        self.theme_btn.setObjectName("ThemeToggleBtn")
        self.theme_btn.setFixedSize(32, 32)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.theme_toggled.emit)
        layout.addWidget(self.theme_btn)

        # 品牌头像徽章
        self.avatar = QLabel("CA", self)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setFixedSize(30, 30)
        self.avatar.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION, FontWeight.BOLD))
        self.avatar.setToolTip("CommerceAgent AI 客服工作台")
        layout.addWidget(self.avatar)

        self.apply_theme()

    def _on_pill_clicked(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.status_clicked.emit()

    def set_page(self, name: str):
        """更新当前页面面包屑"""
        self.crumb_current.setText(name)

    def set_service_status(self, running_count: int, total_accounts: int):
        """刷新顶部实时服务状态胶囊"""
        self._running_count = max(0, int(running_count))
        self._total_accounts = max(0, int(total_accounts))
        if self._running_count > 0:
            self.service_pill.set_status(f"运行中 · {self._running_count} 账号", "success")
        elif self._total_accounts > 0:
            self.service_pill.set_status("待命 · 未启动", "info")
        else:
            self.service_pill.set_status("未配置账号", "warning")

    def apply_theme(self):
        """刷新主题相关色值"""
        p = get_palette()
        self.setStyleSheet(get_topbar_qss())
        self.crumb_root.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
        self.crumb_sep.setStyleSheet(f"color: {p.text_tertiary}; background: transparent;")
        self.crumb_current.setStyleSheet(
            f"color: {p.text_primary}; font-weight: {FontWeight.SEMIBOLD}; background: transparent;"
        )
        self.avatar.setStyleSheet(
            f"background-color: {p.accent_subtle}; color: {p.accent};"
            f" border: 1px solid {p.border}; border-radius: 8px; font-weight: {FontWeight.BOLD};"
        )
        self.theme_btn.setToolTip("切换为浅色模式" if isDarkTheme() else "切换为深色模式")
        self.service_pill.update_theme()

    def update_theme(self):
        self.apply_theme()


__all__ = ["TopBar"]
