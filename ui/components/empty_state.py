"""
空状态提示组件 (EmptyStateWidget)
===============================
展示无数据占位：居中图标容器 + 标题 + 说明文案 + 可选操作按钮。
"""

from typing import Optional, Callable
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel
from PyQt6.QtGui import QFont
from qfluentwidgets import IconWidget, PrimaryPushButton, FluentIcon as FIF
from ui.theme import get_palette, FontSize, FontWeight, Spacing, Radius, to_qcolor


class EmptyStateWidget(QWidget):
    """现代极简空状态组件"""

    def __init__(
        self,
        icon=FIF.INFO,
        title: str = "暂无数据",
        description: str = "",
        button_text: str = "",
        on_button_click: Optional[Callable] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._icon = icon
        self._title = title
        self._description = description
        self._button_text = button_text
        self._on_button_click = on_button_click
        self.setupUI()

    def setupUI(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.XL, Spacing.XXL, Spacing.XL, Spacing.XXL)
        layout.setSpacing(Spacing.SM)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 图标圆角容器
        self.icon_badge = QFrame(self)
        self.icon_badge.setFixedSize(64, 64)
        badge_layout = QVBoxLayout(self.icon_badge)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_widget = IconWidget(self._icon, self.icon_badge)
        self.icon_widget.setFixedSize(28, 28)
        badge_layout.addWidget(self.icon_widget)
        layout.addWidget(self.icon_badge, 0, Qt.AlignmentFlag.AlignCenter)

        # 标题
        self.title_label = QLabel(self._title, self)
        self.title_label.setFont(QFont("Microsoft YaHei UI", FontSize.SUBTITLE, FontWeight.SEMIBOLD))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label, 0, Qt.AlignmentFlag.AlignCenter)

        # 说明文案
        if self._description:
            self.desc_label = QLabel(self._description, self)
            self.desc_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))
            self.desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.desc_label.setWordWrap(True)
            self.desc_label.setMaximumWidth(460)
            layout.addWidget(self.desc_label, 0, Qt.AlignmentFlag.AlignCenter)

        # 可选操作按钮
        if self._button_text and self._on_button_click:
            self.action_btn = PrimaryPushButton(self._button_text, self)
            self.action_btn.setMinimumHeight(34)
            self.action_btn.clicked.connect(self._on_button_click)
            layout.addSpacing(Spacing.XS)
            layout.addWidget(self.action_btn, 0, Qt.AlignmentFlag.AlignCenter)

        self.update_theme()

    def update_theme(self):
        p = get_palette()
        self.icon_badge.setStyleSheet(
            f"background-color: {p.accent_subtle}; border: 1px solid {p.border}; border-radius: {Radius.XL}px;"
        )
        try:
            self.icon_widget.setIcon(self._icon.icon(color=to_qcolor(p.accent)))
        except Exception:
            pass
        self.title_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")
        if hasattr(self, 'desc_label'):
            self.desc_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
