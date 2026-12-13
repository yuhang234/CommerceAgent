"""
颜色工具
========
把设计令牌里的 CSS 颜色字符串（#RRGGBB / rgba(r,g,b,a)）转成 QColor，
避免 QColor() 无法解析 rgba() 时静默退化为黑色。
"""

import re
from PyQt6.QtGui import QColor


_RGBA_RE = re.compile(
    r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([0-9.]+)\s*)?\)",
    re.IGNORECASE,
)


def to_qcolor(value: str, fallback: str = "#665BE8") -> QColor:
    """将 CSS 颜色字符串转换为 QColor。

    支持 #RGB / #RRGGBB / #AARRGGBB / rgb() / rgba() / 颜色名。
    解析失败时返回 fallback（而不是黑色），便于问题可见。
    """
    if isinstance(value, QColor):
        return QColor(value)

    text = str(value or "").strip()
    if not text:
        return QColor(fallback)

    match = _RGBA_RE.match(text)
    if match:
        r, g, b = (int(match.group(i)) for i in (1, 2, 3))
        alpha_raw = match.group(4)
        alpha = 255 if alpha_raw is None else int(float(alpha_raw) * 255)
        color = QColor(r, g, b)
        color.setAlpha(max(0, min(255, alpha)))
        return color

    color = QColor(text)
    if color.isValid():
        return color

    return QColor(fallback)


__all__ = ["to_qcolor"]
