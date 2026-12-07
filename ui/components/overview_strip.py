"""
概览统计条组件 (OverviewStrip)
=============================
横向排列统计卡片（数字 22/700 + 标签 12/secondary + 可选图标），支持动态数值刷新。
"""

from typing import List, Tuple, Optional, Dict
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame
from PyQt6.QtGui import QFont
from qfluentwidgets import IconWidget
from ui.theme import get_palette, FontSize, FontWeight, Spacing, Radius, to_qcolor


class StatCard(QFrame):
    """单个统计块"""

    def __init__(
        self,
        label: str,
        value: str = "0",
        value_color_token: Optional[str] = None,
        parent=None,
        icon=None,
    ):
        super().__init__(parent)
        self.label_text = label
        self.value_text = str(value)
        self.value_color_token = value_color_token
        self._icon = icon
        self.setupUI()

    def setupUI(self):
        self.setObjectName("StatCard")
        self.setMinimumHeight(82)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
        outer.setSpacing(Spacing.SM)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(Spacing.XXS)

        self.tag_label = QLabel(self.label_text, self)
        self.tag_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))

        self.num_label = QLabel(self.value_text, self)
        self.num_label.setFont(QFont("Microsoft YaHei UI", FontSize.TITLE, FontWeight.BOLD))

        text_layout.addWidget(self.tag_label)
        text_layout.addWidget(self.num_label)
        outer.addLayout(text_layout, 1)

        self.icon_badge = None
        self.icon_widget = None
        if self._icon is not None:
            self.icon_badge = QFrame(self)
            self.icon_badge.setFixedSize(36, 36)
            badge_layout = QHBoxLayout(self.icon_badge)
            badge_layout.setContentsMargins(0, 0, 0, 0)
            badge_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_widget = IconWidget(self._icon, self.icon_badge)
            self.icon_widget.setFixedSize(18, 18)
            badge_layout.addWidget(self.icon_widget)
            outer.addWidget(self.icon_badge, 0, Qt.AlignmentFlag.AlignTop)

        self.update_theme()

    def set_value(self, value: str):
        self.value_text = str(value)
        self.num_label.setText(self.value_text)

    def update_theme(self):
        p = get_palette()
        self.setStyleSheet(f"""
            QFrame#StatCard {{
                background-color: {p.surface};
                border: 1px solid {p.border};
                border-radius: {Radius.XL}px;
            }}
        """)
        val_color = (
            getattr(p, self.value_color_token)
            if self.value_color_token and hasattr(p, self.value_color_token)
            else p.text_primary
        )
        self.num_label.setStyleSheet(f"color: {val_color}; background: transparent;")
        self.tag_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
        if self.icon_badge is not None:
            tone = self.value_color_token if self.value_color_token in ("success", "warning", "danger", "accent", "info") else "accent"
            fg = getattr(p, tone, p.accent)
            bg_token = f"{tone}_bg" if hasattr(p, f"{tone}_bg") else "accent_subtle"
            bg = getattr(p, bg_token, p.accent_subtle)
            self.icon_badge.setStyleSheet(
                f"background-color: {bg}; border-radius: {Radius.LG}px; border: none;"
            )
            if self.icon_widget is not None and self._icon is not None:
                try:
                    self.icon_widget.setIcon(self._icon.icon(color=to_qcolor(fg, p.accent)))
                except Exception:
                    pass


class OverviewStrip(QWidget):
    """横向统计概览条"""

    def __init__(self, stats: Optional[List[Tuple[str, str, Optional[str]]]] = None, parent=None):
        super().__init__(parent)
        self._cards: Dict[str, StatCard] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, Spacing.XS)
        layout.setSpacing(Spacing.SM)
        self.layout_ = layout

        if stats:
            for label, val, color_token in stats:
                self.add_stat(label, val, color_token)

    def add_stat(self, label: str, value: str = "0", color_token: Optional[str] = None, icon=None) -> StatCard:
        card = StatCard(label, value, color_token, self, icon=icon)
        self._cards[label] = card
        self.layout_.addWidget(card, 1)
        return card

    def set_stat_value(self, label: str, value: str):
        if label in self._cards:
            self._cards[label].set_value(value)

    def update_theme(self):
        for card in self._cards.values():
            card.update_theme()
