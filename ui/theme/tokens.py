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
    bg="#F3F5F7",
    surface="#FFFFFF",
    surface_2="#F7F8F9",
    surface_3="#ECEFF1",
    border="#E2E6E8",
    border_subtle="#EDF0F1",
    border_focus="#167D78",
    text_primary="#202B2A",
    text_secondary="#687775",
    text_tertiary="#929E9C",
    text_inverse="#FFFFFF",
    accent="#167D78",
    accent_hover="#126963",
    accent_pressed="#0E5853",
    accent_subtle="#E5F2F0",
    success="#27856D",
    success_bg="rgba(39, 133, 109, 0.11)",
    warning="#B87820",
    warning_bg="rgba(184, 120, 32, 0.11)",
    danger="#BD5360",
    danger_bg="rgba(189, 83, 96, 0.11)",
    info="#167D78",
    info_bg="#E5F2F0",
)

# 深色调色板（对齐设计稿 body.dark 变量）
DARK_PALETTE = ColorPalette(
    bg="#151B1A",
    surface="#1D2624",
    surface_2="#26312F",
    surface_3="#303D3A",
    border="#34413F",
    border_subtle="#2A3533",
    border_focus="#65B9AE",
    text_primary="#EEF3F1",
    text_secondary="#A3B0AD",
    text_tertiary="#7D8B88",
    text_inverse="#151B1A",
    accent="#65B9AE",
    accent_hover="#7CC9BF",
    accent_pressed="#4BA79C",
    accent_subtle="#293F3C",
    success="#70C7A7",
    success_bg="rgba(112, 199, 167, 0.15)",
    warning="#E3B56D",
    warning_bg="rgba(227, 181, 109, 0.15)",
    danger="#E48D96",
    danger_bg="rgba(228, 141, 150, 0.15)",
    info="#65B9AE",
    info_bg="#293F3C",
)


def get_palette() -> ColorPalette:
    """根据当前 Fluent 主题获取调色板"""
    return DARK_PALETTE if isDarkTheme() else LIGHT_PALETTE


def get_color(token_name: str) -> str:
    """安全读取当前调色板颜色"""
    palette = get_palette()
    return getattr(palette, token_name, "#665BE8")


# 品牌主色（深浅主题共用，用于 qfluentwidgets 全局主题色）
BRAND_COLOR = "#167D78"
