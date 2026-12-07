"""
页面头部组件 (PageHeader)
========================
左侧：标题 (20/600) + 副标题 (12/secondary)
右侧：操作按钮容器 (主按钮 + 次按钮组，高度 32，圆角 8，间距 8)
"""

from typing import Optional
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel
from PyQt6.QtGui import QFont
from ui.theme import get_palette, FontSize, FontWeight, Spacing, Radius


class PageHeader(QWidget):
    """统一规范页面头部"""

    def __init__(self, title: str, subtitle: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("PageHeader")
        self._title_text = title
        self._subtitle_text = subtitle
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        # 左侧标题与描述
        self.title_box = QWidget()
        title_layout = QVBoxLayout(self.title_box)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(Spacing.XXS)

        self.title_label = QLabel(self._title_text)
        self.title_label.setFont(QFont("Microsoft YaHei UI", FontSize.TITLE, FontWeight.SEMIBOLD))
        self.title_label.setStyleSheet(f"color: {p.text_primary};")
        title_layout.addWidget(self.title_label)

        self.subtitle_label = QLabel(self._subtitle_text)
        self.subtitle_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.NORMAL))
        self.subtitle_label.setStyleSheet(f"color: {p.text_secondary};")
        if not self._subtitle_text:
            self.subtitle_label.setVisible(False)
        title_layout.addWidget(self.subtitle_label)

        # 右侧操作按钮组
        self.actions_box = QWidget()
        self.actions_layout = QHBoxLayout(self.actions_box)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(Spacing.XS)
        self.actions_layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(self.title_box, 1)
        layout.addWidget(self.actions_box, 0)

    def set_subtitle(self, text: str):
        self._subtitle_text = text
        self.subtitle_label.setText(text)
        self.subtitle_label.setVisible(bool(text))

    def add_action_widget(self, widget: QWidget):
        """向右侧操作区添加组件"""
        self.actions_layout.addWidget(widget)

    def update_theme(self):
        """刷新主题色"""
        p = get_palette()
        self.title_label.setStyleSheet(f"color: {p.text_primary};")
        self.subtitle_label.setStyleSheet(f"color: {p.text_secondary};")
