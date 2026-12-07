"""
设计系统令牌 (Design Tokens)
===========================
定义间距、圆角、字号、字重与深浅语义色板。
提供动态根据当前主题解析色值的能力。

色值来源：`ui修改/CommerceAgent_UI.html` 视觉原型。
主色 #665BE8；浅色背景 #F6F7FA / 面板 #FFFFFF / 文字 #202533 / 边框 #E9EBF0；
深色背景 #15171E / 面板 #1E212B / 文字 #EEF0F7 / 边框 #333744。
"""

from dataclasses import dataclass
from typing import Dict
from qfluentwidgets import isDarkTheme


# ============================================================================
# 基础度量令牌
# ============================================================================

class Spacing:
    """间距阶梯（以 4/8 为基准）"""
    XXS = 4
    XS = 8
    SM = 12
    MD = 16
    LG = 20
    XL = 24
    XXL = 32


class Radius:
    """圆角阶梯"""
    SM = 4
    MD = 6
    LG = 8
    XL = 12
    FULL = 999


class FontSize:
    """字号阶梯（QSS 中按 px 使用，QFont 中按 pt 使用）"""
    CAPTION = 11      # 辅助说明 ≈12px
    BODY_SM = 12      # 次要正文 ≈12px
    BODY = 13         # 正文 ≈13px
    BODY_LG = 14      # 强调正文 ≈14px
    SUBTITLE = 16     # 面板标题
    TITLE = 20        # 页面标题
    DISPLAY = 24      # 页面大标题


class FontWeight:
    """字重阶梯"""
    NORMAL = 400
    MEDIUM = 500
    SEMIBOLD = 600
    BOLD = 700


# ============================================================================
# 语义色板定义 (深浅两套)
# ============================================================================

@dataclass(frozen=True)
class ColorPalette:
    # 页面与表面层级
    bg: str                  # 页面底色（卡片之外的背景）
    surface: str             # 卡片/面板底色
    surface_2: str           # 二级背景（表头、标签底色、输入框底色）
    surface_3: str           # 三级背景（Hover 态）

    # 边框与分割线
    border: str              # 默认边框
    border_subtle: str       # 浅细分割线
    border_focus: str        # 聚焦边框

    # 文字层级
    text_primary: str        # 主标题/主要正文
    text_secondary: str      # 副标题/次要标签/辅助说明
    text_tertiary: str       # 占位符/极弱文本/失效状态
    text_inverse: str        # 反色文本（在主色背景上）

    # 品牌主强调色
    accent: str              # 主操作按钮/激活态
    accent_hover: str        # 悬停态
    accent_pressed: str      # 点击态
    accent_subtle: str       # 浅底色（选中行/Chip 底色/导航激活）

    # 语义状态色
    success: str             # 成功 / 在线 / 正常
    success_bg: str          # 成功浅底
    warning: str             # 警告 / 未验证 / 降级
    warning_bg: str          # 警告浅底
    danger: str              # 错误 / 离线 / 危险操作
    danger_bg: str           # 错误浅底
    info: str                # 信息 / 休息 / 提示
    info_bg: str             # 信息浅底


# 浅色调色板（对齐设计稿 :root 变量）
LIGHT_PALETTE = ColorPalette(
    bg="#F6F7FA",
    surface="#FFFFFF",
    surface_2="#F4F5F8",
    surface_3="#EDEEF3",
    border="#E9EBF0",
    border_subtle="#F0F1F5",
    border_focus="#665BE8",
    text_primary="#202533",
    text_secondary="#858B9B",
    text_tertiary="#A7ADBC",
    text_inverse="#FFFFFF",
    accent="#665BE8",
    accent_hover="#564BD6",
    accent_pressed="#463CBE",
    accent_subtle="#EFEDFF",
    success="#1CA577",
    success_bg="rgba(28, 165, 119, 0.11)",
    warning="#D99924",
    warning_bg="rgba(217, 153, 36, 0.11)",
    danger="#DC6471",
    danger_bg="rgba(220, 100, 113, 0.11)",
    info="#665BE8",
    info_bg="#EFEDFF",
)

# 深色调色板（对齐设计稿 body.dark 变量）
DARK_PALETTE = ColorPalette(
    bg="#15171E",
    surface="#1E212B",
    surface_2="#282C38",
    surface_3="#313644",
    border="#333744",
    border_subtle="#2A2E3A",
    border_focus="#A49CFF",
    text_primary="#EEF0F7",
    text_secondary="#9BA2B4",
    text_tertiary="#767E92",
    text_inverse="#15171E",
    accent="#A49CFF",
    accent_hover="#B6AFFF",
    accent_pressed="#8E85F5",
    accent_subtle="#373352",
    success="#59D6A6",
    success_bg="rgba(89, 214, 166, 0.15)",
    warning="#EFBF64",
    warning_bg="rgba(239, 191, 100, 0.15)",
    danger="#F18D97",
    danger_bg="rgba(241, 141, 151, 0.15)",
    info="#A49CFF",
    info_bg="#373352",
)


def get_palette() -> ColorPalette:
    """根据当前 Fluent 主题获取调色板"""
    return DARK_PALETTE if isDarkTheme() else LIGHT_PALETTE


def get_color(token_name: str) -> str:
    """安全读取当前调色板颜色"""
    palette = get_palette()
    return getattr(palette, token_name, "#665BE8")


# 品牌主色（深浅主题共用，用于 qfluentwidgets 全局主题色）
BRAND_COLOR = "#665BE8"
