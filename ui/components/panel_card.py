"""
面板容器 (PanelCard)
====================
设计稿 `.panel` 对应物：白底、1px 边框、12px 圆角，带标题栏（标题 + 说明 + 右侧扩展区）
与内容区。用于状态概览页的服务状态 / 最近动态 / 快捷操作等卡片。
"""

from typing import Optional
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget
from PyQt6.QtGui import QFont
from qfluentwidgets import IconWidget
from ui.theme import get_palette, get_panel_qss, FontSize, FontWeight, Spacing, Radius, to_qcolor


class PanelCard(QFrame):
    """统一面板卡片"""

    def __init__(
        self,
        title: str = "",
        description: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("Panel")
        self._title = title
        self._description = description
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(get_panel_qss())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 标题栏
        self.head = QWidget(self)
        head_layout = QHBoxLayout(self.head)
        head_layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.SM)
        head_layout.setSpacing(Spacing.SM)

        self.title_box = QWidget(self.head)
        title_layout = QVBoxLayout(self.title_box)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(Spacing.XXS)

        self.title_label = QLabel(self._title, self.title_box)
        self.title_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_LG, FontWeight.SEMIBOLD))

        self.desc_label = QLabel(self._description, self.title_box)
        self.desc_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))
        self.desc_label.setVisible(bool(self._description))
        self.desc_label.setWordWrap(True)

        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.desc_label)

        self.actions_box = QWidget(self.head)
        self.actions_layout = QHBoxLayout(self.actions_box)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(Spacing.XS)

        head_layout.addWidget(self.title_box, 1)
        head_layout.addWidget(self.actions_box, 0, Qt.AlignmentFlag.AlignTop)

        # 内容区
        self.body_widget = QWidget(self)
        self.body_layout = QVBoxLayout(self.body_widget)
        self.body_layout.setContentsMargins(Spacing.LG, 0, Spacing.LG, Spacing.LG)
        self.body_layout.setSpacing(Spacing.XS)

        outer.addWidget(self.head)
        outer.addWidget(self.body_widget, 1)

        self.apply_theme()

    def set_title(self, title: str):
        self._title = title
        self.title_label.setText(title)

    def set_description(self, description: str):
        self._description = description
        self.desc_label.setText(description)
        self.desc_label.setVisible(bool(description))

    def add_action_widget(self, widget: QWidget):
        self.actions_layout.addWidget(widget)

    def add_body_widget(self, widget: QWidget, stretch: int = 0):
        self.body_layout.addWidget(widget, stretch)

    def add_body_layout(self, layout, stretch: int = 0):
        self.body_layout.addLayout(layout, stretch)

    def apply_theme(self):
        p = get_palette()
        self.setStyleSheet(get_panel_qss())
        self.title_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")
        self.desc_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")

    def update_theme(self):
        self.apply_theme()


class InfoRow(QWidget):
    """面板内的单行信息：图标（矢量或文本） + 标题/说明 + 右侧状态"""

    def __init__(
        self,
        title: str,
        description: str = "",
        right_widget: Optional[QWidget] = None,
        icon_text: str = "",
        parent: Optional[QWidget] = None,
        icon=None,
        icon_tone: str = "accent",
        show_divider: bool = False,
    ):
        super().__init__(parent)
        self._icon_text = icon_text
        self._icon = icon
        self._icon_tone = icon_tone
        self._show_divider = show_divider
        self._setup_ui(title, description, right_widget)

    def _setup_ui(self, title: str, description: str, right_widget: Optional[QWidget]):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if self._show_divider:
            self.divider = QFrame(self)
            self.divider.setFixedHeight(1)
            layout.addWidget(self.divider)
        else:
            self.divider = None

        row_box = QWidget(self)
        row_layout = QHBoxLayout(row_box)
        row_layout.setContentsMargins(0, 6, 0, 6)
        row_layout.setSpacing(Spacing.SM)

        self.icon_badge = None
        self.icon_label = None
        self.icon_widget = None

        if self._icon is not None:
            self.icon_badge = QFrame(row_box)
            self.icon_badge.setFixedSize(30, 30)
            badge_layout = QHBoxLayout(self.icon_badge)
            badge_layout.setContentsMargins(0, 0, 0, 0)
            badge_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_widget = IconWidget(self._icon, self.icon_badge)
            self.icon_widget.setFixedSize(16, 16)
            badge_layout.addWidget(self.icon_widget)
            row_layout.addWidget(self.icon_badge)
        elif self._icon_text:
            self.icon_label = QLabel(self._icon_text, row_box)
            self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_label.setFixedSize(34, 34)
            self.icon_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_LG))
            row_layout.addWidget(self.icon_label)

        text_box = QWidget(row_box)
        text_layout = QVBoxLayout(text_box)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        self.title_label = QLabel(title, text_box)
        self.title_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.SEMIBOLD))
        self.title_label.setWordWrap(True)

        self.desc_label = QLabel(description, text_box)
        self.desc_label.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION, FontWeight.NORMAL))
        self.desc_label.setVisible(bool(description))
        self.desc_label.setWordWrap(True)

        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.desc_label)

        row_layout.addWidget(text_box, 1)
        if right_widget is not None:
            row_layout.addWidget(right_widget, 0, Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(row_box)
        self.apply_theme()

    def apply_theme(self):
        p = get_palette()
        if self.divider is not None:
            self.divider.setStyleSheet(f"background-color: {p.border_subtle}; border: none;")
        self.title_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")
        self.desc_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")

        fg = getattr(p, self._icon_tone, p.accent)
        bg_token = f"{self._icon_tone}_bg" if hasattr(p, f"{self._icon_tone}_bg") else "accent_subtle"
        bg = getattr(p, bg_token, p.surface_2)

        if self.icon_badge is not None:
            self.icon_badge.setStyleSheet(
                f"background-color: {bg}; border: 1px solid {p.border_subtle}; border-radius: {Radius.LG}px;"
            )
            if self.icon_widget is not None and self._icon is not None:
                try:
                    self.icon_widget.setIcon(self._icon.icon(color=to_qcolor(fg, p.accent)))
                except Exception:
                    pass
        if self.icon_label is not None:
            self.icon_label.setStyleSheet(
                f"background-color: {bg}; color: {fg}; border-radius: {Radius.LG}px;"
            )

    def update_theme(self):
        self.apply_theme()


__all__ = ["PanelCard", "InfoRow"]
