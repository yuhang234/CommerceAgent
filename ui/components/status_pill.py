"""
状态胶囊徽标组件 (StatusPill)
============================
统一语义色（在线/运行中=success, 离线/已停止=danger, 未验证/未配置=warning, 休息/空=info），
带 6px 彩色圆点。状态同时用文字和颜色表达，不只依赖颜色区分。
"""

from typing import Optional
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt6.QtGui import QFont, QPainter, QBrush, QColor
from ui.theme import get_palette, FontSize, FontWeight, Radius, Spacing, to_qcolor


class StatusDot(QWidget):
    """6px 状态指示圆点"""

    def __init__(self, color_token: str = "success", parent=None):
        super().__init__(parent)
        self.color_token = color_token
        self.setFixedSize(8, 8)

    def paintEvent(self, event):
        p = get_palette()
        color_hex = getattr(p, self.color_token, p.info)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(to_qcolor(color_hex, p.info)))
        painter.drawEllipse(1, 1, 6, 6)


class StatusPill(QWidget):
    """状态胶囊指示器"""

    # 状态文本 → (前景色令牌, 背景色令牌)
    STATUS_CONFIG = {
        # 账号状态
        "在线": ("success", "success_bg"),
        "离线": ("danger", "danger_bg"),
        "未验证": ("warning", "warning_bg"),
        "休息": ("info", "info_bg"),
        # 服务状态
        "运行中": ("success", "success_bg"),
        "已停止": ("danger", "danger_bg"),
        "未配置": ("warning", "warning_bg"),
        "空": ("info", "info_bg"),
        "未知": ("info", "info_bg"),
        # 结果状态
        "已完成": ("success", "success_bg"),
        "待处理": ("warning", "warning_bg"),
    }

    def __init__(self, status_text: str = "未知", parent=None):
        super().__init__(parent)
        self.status_text = status_text
        self._explicit_token: Optional[str] = None
        self.setupUI()

    def setupUI(self):
        self._resolve_tokens()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 10, 3)
        layout.setSpacing(6)

        self.dot = StatusDot(self.color_token, self)
        self.text_label = QLabel(self.status_text, self)
        self.text_label.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION, FontWeight.MEDIUM))

        layout.addWidget(self.dot)
        layout.addWidget(self.text_label)

        self.apply_style()

    def _resolve_tokens(self):
        """解析前景/背景色令牌；未知文本回退到 info"""
        if self._explicit_token:
            token = self._explicit_token
            self.color_token, self.bg_token = token, f"{token}_bg"
            return
        self.color_token, self.bg_token = self.STATUS_CONFIG.get(
            self.status_text, ("info", "info_bg")
        )

    def set_status(self, status_text: str, color_token: Optional[str] = None):
        """更新状态文本；可显式指定语义色令牌（用于动态计数类状态）"""
        self.status_text = status_text
        self._explicit_token = color_token
        self._resolve_tokens()
        self.dot.color_token = self.color_token
        self.text_label.setText(status_text)
        self.dot.update()
        self.apply_style()

    def apply_style(self):
        p = get_palette()
        fg_color = getattr(p, self.color_token, p.text_primary)
        bg_color = getattr(p, self.bg_token, p.surface_2)
        self.setStyleSheet(f"""
            StatusPill {{
                background-color: {bg_color};
                border: 1px solid {p.border_subtle};
                border-radius: {Radius.FULL}px;
            }}
        """)
        self.text_label.setStyleSheet(f"color: {fg_color}; background: transparent; border: none;")

    def update_theme(self):
        self.apply_style()
        self.dot.update()
