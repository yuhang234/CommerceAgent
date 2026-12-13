"""
统一样式与 QSS 生成器
====================
为各个 UI 角色提供集中计算的 QSS，支持深浅色无缝重刷。
"""

from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtGui import QColor, QPalette
from qfluentwidgets import isDarkTheme
from .tokens import (
    get_palette, Radius, Spacing, FontSize, FontWeight,
    LIGHT_PALETTE, DARK_PALETTE,
)
from .colors import to_qcolor
from typing import Optional


def get_common_table_qss() -> str:
    """生成统一表格样式 (无重边框、行高规整、优雅选中与斑马纹)"""
    p = get_palette()
    return f"""
    QTableView, TableWidget {{
        background-color: {p.surface};
        alternate-background-color: {p.surface_2};
        color: {p.text_primary};
        gridline-color: transparent;
        border: 1px solid {p.border};
        border-radius: {Radius.LG}px;
        outline: none;
        selection-background-color: {p.accent_subtle};
        selection-color: {p.text_primary};
    }}
    QTableView::item, TableWidget::item {{
        padding: 4px 8px;
        border-bottom: 1px solid {p.border_subtle};
    }}
    QTableView::item:selected, TableWidget::item:selected {{
        background-color: {p.accent_subtle};
        color: {p.accent};
        font-weight: 500;
    }}
    QHeaderView::section {{
        background-color: {p.surface_2};
        color: {p.text_secondary};
        font-size: {FontSize.BODY_SM}px;
        font-weight: {FontWeight.SEMIBOLD};
        padding: 8px 10px;
        border: none;
        border-bottom: 1px solid {p.border};
    }}
    """


def get_card_qss() -> str:
    """生成卡片边框与圆角样式"""
    p = get_palette()
    return f"""
    CardWidget {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: {Radius.XL}px;
    }}
    CardWidget:hover {{
        border: 1px solid {p.border_focus};
    }}
    """


def get_scroll_area_qss() -> str:
    """透明无边框滚动区"""
    return """
    ScrollArea, SingleDirectionScrollArea, SmoothScrollArea {
        border: none;
        background-color: transparent;
    }
    """


def get_navigation_qss() -> str:
    """侧边导航面板：与设计稿一致的固定导航栏、紫色激活态"""
    p = get_palette()
    return f"""
    NavigationPanel, NavigationPanel[menu=false], NavigationPanel[menu=true] {{
        background-color: {p.surface};
        border: none;
        border-right: 1px solid {p.border};
        border-top-right-radius: 0px;
        border-bottom-right-radius: 0px;
    }}
    NavigationInterface {{
        background-color: {p.surface};
        border: none;
    }}
    NavigationInterface #scrollWidget, NavigationInterface QScrollArea {{
        background-color: {p.surface};
        border: none;
    }}
    """


def get_topbar_qss() -> str:
    """顶部面包屑工具栏：白色面板 + 底部分割线 + 操作按钮微交互"""
    p = get_palette()
    return f"""
    QWidget#TopBar {{
        background-color: {p.surface};
        border-bottom: 1px solid {p.border};
    }}
    QWidget#TopBar QLabel {{
        color: {p.text_secondary};
        font-size: {FontSize.BODY_SM}px;
        background: transparent;
    }}
    QWidget#TopBar QLabel#CrumbCurrent {{
        color: {p.text_primary};
        font-weight: {FontWeight.SEMIBOLD};
    }}
    QWidget#TopBar ToolButton#ThemeToggleBtn {{
        background-color: {p.surface_2};
        border: 1px solid {p.border};
        border-radius: {Radius.LG}px;
    }}
    QWidget#TopBar ToolButton#ThemeToggleBtn:hover {{
        background-color: {p.accent_subtle};
        border-color: {p.accent};
    }}
    """


def get_dialog_qss() -> str:
    """统一对话框样式（适配深浅主题）"""
    p = get_palette()
    return f"""
    QDialog {{
        background-color: {p.surface};
        color: {p.text_primary};
    }}
    QDialog QLabel {{
        color: {p.text_primary};
        background: transparent;
    }}
    QDialog QFrame#DialogSection {{
        background-color: {p.surface_2};
        border: 1px solid {p.border};
        border-radius: {Radius.LG}px;
    }}
    """


def get_toolbar_card_qss() -> str:
    """紧凑工具条容器卡片"""
    p = get_palette()
    return f"""
    QFrame#ToolbarCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: {Radius.XL}px;
    }}
    """


def get_panel_qss() -> str:
    """面板容器：白底、1px 边框、12px 圆角（对齐设计稿 .panel）"""
    p = get_palette()
    return f"""
    QFrame#Panel {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: {Radius.XL}px;
    }}
    QFrame#Panel QLabel {{
        background: transparent;
    }}
    """


def get_quick_button_qss() -> str:
    """快捷入口按钮：边框卡片式、悬停紫色"""
    p = get_palette()
    return f"""
    QPushButton#QuickAction {{
        background-color: {p.surface};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: {Radius.LG}px;
        padding: 10px 12px;
        text-align: left;
        font-size: {FontSize.BODY_SM}px;
    }}
    QPushButton#QuickAction:hover {{
        border-color: {p.accent};
        color: {p.accent};
        background-color: {p.accent_subtle};
    }}
    QPushButton#QuickAction:focus {{
        border-color: {p.accent};
        outline: none;
    }}
    """


def get_chip_qss() -> str:
    """标签/Chip 样式"""
    p = get_palette()
    return f"""
    QLabel.KeywordChip {{
        background-color: {p.surface_2};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: {Radius.FULL}px;
        padding: 4px 12px;
        font-size: {FontSize.BODY_SM}px;
    }}
    QLabel.KeywordChip:hover {{
        background-color: {p.accent_subtle};
        border-color: {p.accent};
        color: {p.accent};
    }}
    """


def qss_for(role: str, **kwargs) -> str:
    """获取指定角色的 QSS"""
    p = get_palette()
    if role == "table":
        return get_common_table_qss()
    elif role == "card":
        return get_card_qss()
    elif role == "scroll":
        return get_scroll_area_qss()
    elif role == "navigation":
        return get_navigation_qss()
    elif role == "topbar":
        return get_topbar_qss()
    elif role == "panel":
        return get_panel_qss()
    elif role == "quick_button":
        return get_quick_button_qss()
    elif role == "chip":
        return get_chip_qss()
    elif role == "stat_card":
        return f"""
        QFrame.StatCard {{
            background-color: {p.surface};
            border: 1px solid {p.border};
            border-radius: {Radius.LG}px;
            padding: 12px 16px;
        }}
        """
    elif role == "page_header":
        return f"""
        QWidget#PageHeader {{
            background-color: transparent;
            border-bottom: 1px solid {p.border_subtle};
        }}
        """
    elif role == "log_table":
        # 日志专用表格（等宽字体风格、紧凑行距、无网格线）
        return f"""
        QTableView {{
            background-color: {p.surface};
            alternate-background-color: {p.surface_2};
            color: {p.text_primary};
            gridline-color: transparent;
            border: 1px solid {p.border};
            border-radius: {Radius.LG}px;
            outline: none;
            selection-background-color: {p.accent_subtle};
            selection-color: {p.text_primary};
            font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
            font-size: 12px;
        }}
        QTableView::item {{
            padding: 2px 6px;
            border-bottom: 1px solid {p.border_subtle};
        }}
        QTableView::item:selected {{
            background-color: {p.accent_subtle};
            color: {p.text_primary};
        }}
        QHeaderView::section {{
            background-color: {p.surface_2};
            color: {p.text_secondary};
            font-size: 11px;
            font-weight: 600;
            padding: 6px 8px;
            border: none;
            border-bottom: 1px solid {p.border};
        }}
        """
    return ""


def apply_app_palette(dark: Optional[bool] = None):
    """同步 QApplication 的 QPalette。

    qfluentwidgets 的 setTheme() 只切换样式表，不会改 QPalette；
    普通 QWidget/QFrame 的默认底色因此仍停在旧主题（深色下出现白底）。
    这里显式设置 Window/Base/Text 等角色，保证自绘容器也跟随主题。
    """
    if dark is None:
        dark = isDarkTheme()
    app = QApplication.instance()
    if app is None:
        return

    p = DARK_PALETTE if dark else LIGHT_PALETTE
    pal = app.palette()

    role_colors = [
        (QPalette.ColorRole.Window, p.bg),
        (QPalette.ColorRole.WindowText, p.text_primary),
        (QPalette.ColorRole.Base, p.surface),
        (QPalette.ColorRole.AlternateBase, p.surface_2),
        (QPalette.ColorRole.Text, p.text_primary),
        (QPalette.ColorRole.Button, p.surface),
        (QPalette.ColorRole.ButtonText, p.text_primary),
        (QPalette.ColorRole.Highlight, p.accent),
        (QPalette.ColorRole.HighlightedText, "#FFFFFF"),
        (QPalette.ColorRole.ToolTipBase, p.surface),
        (QPalette.ColorRole.ToolTipText, p.text_primary),
        (QPalette.ColorRole.PlaceholderText, p.text_tertiary),
    ]
    for role, value in role_colors:
        pal.setColor(role, to_qcolor(value))

    # 禁用态文字
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        pal.setColor(QPalette.ColorGroup.Disabled, role, to_qcolor(p.text_tertiary))

    app.setPalette(pal)


def refresh_all(app: QApplication = None):
    """主题切换后刷新所有顶层窗口样式

    1. 逐个调用子控件上的 update_theme()（组件自行重新计算色值）
    2. 重新 polish 样式表，使 QSS 中的新色值生效
    """
    if app is None:
        app = QApplication.instance()
    if not app:
        return
    # 先同步 QPalette，让自绘容器的底色也跟着变
    apply_app_palette(isDarkTheme())
    for window in app.topLevelWidgets():
        # 先让组件重算颜色（标签的 setStyleSheet 需要在 polish 之前完成）
        for child in [window] + window.findChildren(QWidget):
            updater = getattr(child, "update_theme", None)
            if callable(updater):
                try:
                    updater()
                except Exception:
                    pass
        window.style().unpolish(window)
        window.style().polish(window)
        window.update()
        for child in window.findChildren(QWidget):
            child.style().unpolish(child)
            child.style().polish(child)
            child.update()
