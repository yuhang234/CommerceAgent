"""
界面截图与自检脚本
==================
在真实平台（可用 QT_QPA_PLATFORM=offscreen 覆盖）下启动 MainWindow，
分别截取浅色/深色主题下各页面视图，保存到 temp/ui_shots/。

用法：
    .venv\\Scripts\\python.exe scripts/capture_ui.py
    QT_QPA_PLATFORM=offscreen .venv\\Scripts\\python.exe scripts/capture_ui.py
"""

import os
import sys
import time
from pathlib import Path

# 默认使用真实平台，保证中文字体与 DPI 和用户实际一致；CI 可显式设 offscreen
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont
from qfluentwidgets import setTheme, Theme, setThemeColor

# 必须先初始化配置与 DI
from config import config
from core.di_container import configure_standard_services

configure_standard_services(config)

from ui.theme import refresh_all, BRAND_COLOR

# 页面清单：(文件名, 主窗口属性名)
PAGES = [
    ("01_overview", "overview_view"),
    ("02_auto_reply", "monitor_view"),
    ("03_accounts", "user_manager_view"),
    ("04_knowledge", "knowledge_view"),
    ("05_keywords", "keyword_manager_view"),
    ("06_logs", "log_view"),
    ("07_settings", "settingInterface"),
]

WINDOW_SIZE = (1440, 900)


def capture():
    output_dir = Path("temp/ui_shots")
    output_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("CommerceAgent-Capture")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    setThemeColor(BRAND_COLOR)

    from ui.main_ui import MainWindow

    settings = QSettings("CommerceAgent", "UI")
    original_theme = settings.value("theme", "AUTO")

    failed = []
    for theme_name, theme_enum in [("light", Theme.LIGHT), ("dark", Theme.DARK)]:
        print(f"\n--- 正在截取 {theme_name.upper()} 主题 ---")
        # 同步持久化设置，让「系统设置 → 外观与主题」下拉框与本轮主题一致
        settings.setValue("theme", "LIGHT" if theme_enum == Theme.LIGHT else "DARK")
        settings.sync()
        setTheme(theme_enum)

        window = MainWindow()
        window.show()
        window.resize(*WINDOW_SIZE)
        # Mica 在 grab() 下会变成透明黑底，截图时关闭以获得真实色彩
        try:
            window.setMicaEffectEnabled(False)
        except Exception:
            pass

        # 等待延迟加载的视图构建完成
        for _ in range(40):
            app.processEvents()
            time.sleep(0.05)

        refresh_all(app)
        app.processEvents()

        for name, attr in PAGES:
            view = getattr(window, attr, None)
            if view is None:
                failed.append(f"{theme_name}:{name}")
                continue
            window.switchTo(view)
            for _ in range(10):
                app.processEvents()
                time.sleep(0.05)

            shot_path = output_dir / f"{theme_name}_{name}.png"
            pixmap = window.grab()
            pixmap.save(str(shot_path), "PNG")
            print(f"已保存: {shot_path} ({pixmap.width()}x{pixmap.height()})")

        window.close()
        app.processEvents()

    # 还原用户的主题偏好，避免截图脚本改动个人设置
    settings.setValue("theme", original_theme)
    settings.sync()

    if failed:
        print(f"\n[警告] 以下页面未截图: {', '.join(failed)}")
        return 1

    print("\n全部截图完成！")
    return 0


if __name__ == "__main__":
    sys.exit(capture())
