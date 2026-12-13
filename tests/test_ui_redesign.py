"""界面重构（设计稿对齐）回归测试。

只使用 offscreen 控件与现有服务层，不触碰真实店铺数据。
覆盖：
- 设计令牌（主色 / 深浅色板 / 页面底色）
- to_qcolor 对 rgba() 的解析（避免 QColor 静默变黑）
- 顶部面包屑栏与面包屑文案映射
- 状态概览页只使用真实数据（空数据时显示「未配置」）
- 主题切换后组件颜色刷新
"""

import os
import unittest

from PyQt6.QtWidgets import QApplication
from qfluentwidgets import setTheme, Theme, isDarkTheme

from ui.theme import (
    LIGHT_PALETTE,
    DARK_PALETTE,
    BRAND_COLOR,
    get_palette,
    to_qcolor,
    apply_app_palette,
    get_topbar_qss,
    get_panel_qss,
)


class ThemeTokenTests(unittest.TestCase):
    """设计令牌必须与 `ui修改/CommerceAgent_UI.html` 的变量一致。"""

    def test_brand_color_matches_design_draft(self):
        self.assertEqual(BRAND_COLOR.lower(), "#665be8")

    def test_light_palette_matches_design_tokens(self):
        self.assertEqual(LIGHT_PALETTE.bg.lower(), "#f6f7fa")
        self.assertEqual(LIGHT_PALETTE.surface.lower(), "#ffffff")
        self.assertEqual(LIGHT_PALETTE.text_primary.lower(), "#202533")
        self.assertEqual(LIGHT_PALETTE.border.lower(), "#e9ebf0")
        self.assertEqual(LIGHT_PALETTE.accent.lower(), "#665be8")

    def test_dark_palette_matches_design_tokens(self):
        self.assertEqual(DARK_PALETTE.bg.lower(), "#15171e")
        self.assertEqual(DARK_PALETTE.surface.lower(), "#1e212b")
        self.assertEqual(DARK_PALETTE.text_primary.lower(), "#eef0f7")
        self.assertEqual(DARK_PALETTE.border.lower(), "#333744")

    def test_get_palette_follows_qfluent_theme(self):
        app = QApplication.instance() or QApplication([])
        try:
            setTheme(Theme.LIGHT)
            self.assertEqual(get_palette().bg, LIGHT_PALETTE.bg)
            setTheme(Theme.DARK)
            self.assertEqual(get_palette().bg, DARK_PALETTE.bg)
        finally:
            setTheme(Theme.LIGHT)

    def test_rgba_strings_convert_to_valid_qcolor(self):
        """QColor('rgba(...)') 会静默变黑，必须通过 to_qcolor 解析。"""
        color = to_qcolor("rgba(28, 165, 119, 0.11)")
        self.assertTrue(color.isValid())
        self.assertEqual((color.red(), color.green(), color.blue()), (28, 165, 119))
        self.assertGreater(color.alpha(), 0)
        self.assertLess(color.alpha(), 255)

    def test_hex_and_fallback(self):
        self.assertEqual(to_qcolor("#665BE8").name(), "#665be8")
        self.assertTrue(to_qcolor("not-a-color", "#123456").isValid())
        self.assertEqual(to_qcolor("not-a-color", "#123456").name(), "#123456")


class ThemeApplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_apply_palette_sets_window_background_per_theme(self):
        try:
            apply_app_palette(dark=True)
            self.assertEqual(
                self.app.palette().color(self.app.palette().ColorRole.Window).name(),
                DARK_PALETTE.bg.lower(),
            )
            apply_app_palette(dark=False)
            self.assertEqual(
                self.app.palette().color(self.app.palette().ColorRole.Window).name(),
                LIGHT_PALETTE.bg.lower(),
            )
        finally:
            apply_app_palette(dark=False)

    def test_qss_uses_design_colors(self):
        setTheme(Theme.LIGHT)
        try:
            self.assertIn(LIGHT_PALETTE.surface.lower(), get_topbar_qss().lower())
            self.assertIn(LIGHT_PALETTE.border.lower(), get_panel_qss().lower())
        finally:
            setTheme(Theme.LIGHT)


class OverviewDataTests(unittest.TestCase):
    """状态概览必须只表达真实状态，空数据时显示「未配置」。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from ui.overview_ui import OverviewUI
        self.view = OverviewUI()
        self.addCleanup(self.view.deleteLater)
        self.addCleanup(self.view.refresh_timer.stop)

    def test_account_card_reports_unconfigured_without_accounts(self):
        self.view._update_account_card([])
        card = self.view.card_widgets["accounts"]
        self.assertEqual(card.value_label.text(), "未配置")
        self.assertIn("尚未添加", card.hint_label.text())

    def test_account_card_reports_real_online_ratio(self):
        accounts = [{"status": 1}, {"status": 3}, {"status": None}]
        self.view._update_account_card(accounts)
        card = self.view.card_widgets["accounts"]
        self.assertEqual(card.value_label.text(), "1 / 3")

    def test_auto_reply_card_distinguishes_stopped_and_running(self):
        accounts = [{"status": 1}]
        self.view._update_auto_reply_card(accounts, 0)
        self.assertEqual(self.view.card_widgets["auto_reply"].value_label.text(), "已停止")
        self.view._update_auto_reply_card(accounts, 2)
        self.assertEqual(self.view.card_widgets["auto_reply"].value_label.text(), "2")

    def test_knowledge_card_sums_products_and_customer_service(self):
        self.view._update_knowledge_card({"products": 3, "cs": 4, "shops": 1})
        self.assertEqual(self.view.card_widgets["knowledge"].value_label.text(), "7")

    def test_no_hardcoded_demo_numbers(self):
        """关键词卡片必须来自真实计数，不能是原型里的示例值。"""
        self.view._update_keyword_card(0)
        self.assertEqual(self.view.card_widgets["keywords"].value_label.text(), "0")
        self.view._update_keyword_card(5)
        self.assertEqual(self.view.card_widgets["keywords"].value_label.text(), "5")

    def test_service_status_pill_reflects_configuration(self):
        self.view._update_service_status([], 0, {"products": 0, "cs": 0, "shops": 0}, 0)
        self.assertEqual(self.view.service_rows["auto_reply"]._pill.status_text, "未配置")
        self.view._update_service_status(
            [{"status": 1}], 1, {"products": 1, "cs": 0, "shops": 1}, 3
        )
        self.assertEqual(self.view.service_rows["auto_reply"]._pill.status_text, "运行中")
        self.assertEqual(self.view.service_rows["keywords"]._pill.status_text, "3 条")


class CardThemeRefreshTests(unittest.TestCase):
    """卡片类使用内联样式，切换主题时必须重算，否则深色下仍是浅色文字。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_account_card_refreshes_colors_on_theme_change(self):
        from ui.user_ui import AccountCard
        card = AccountCard({"shop_id": "1", "shop_name": "店铺", "username": "u", "status": 1})
        self.addCleanup(card.deleteLater)
        setTheme(Theme.LIGHT)
        card.update_theme()
        light_color = card.shop_name_label.styleSheet()
        self.assertIn(LIGHT_PALETTE.text_primary, light_color)

        setTheme(Theme.DARK)
        self.addCleanup(setTheme, Theme.LIGHT)
        card.update_theme()
        dark_color = card.shop_name_label.styleSheet()
        self.assertIn(DARK_PALETTE.text_primary, dark_color)
        self.assertNotEqual(light_color, dark_color)

    def test_auto_reply_card_refreshes_colors_on_theme_change(self):
        from ui.auto_reply.card import AutoReplyCard
        card = AutoReplyCard({"shop_id": "1", "shop_name": "店铺", "username": "u", "status": 1})
        self.addCleanup(card.deleteLater)
        setTheme(Theme.DARK)
        self.addCleanup(setTheme, Theme.LIGHT)
        card.update_theme()
        self.assertIn(DARK_PALETTE.surface, card.styleSheet())
        self.assertIn(DARK_PALETTE.text_primary, card.shop_name_label.styleSheet())


class SidebarPreferenceTests(unittest.TestCase):
    """「侧边栏紧凑模式」必须真实收起导航，并与持久化键一致。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_compact_flag_reads_persisted_setting(self):
        from PyQt6.QtCore import QSettings
        from ui.main_ui import MainWindow
        settings = QSettings("CommerceAgent", "UI")
        original = settings.value("compact_sidebar", "false")
        try:
            settings.setValue("compact_sidebar", "true")
            self.assertTrue(MainWindow._compact_sidebar_enabled())
            settings.setValue("compact_sidebar", "false")
            self.assertFalse(MainWindow._compact_sidebar_enabled())
        finally:
            settings.setValue("compact_sidebar", original)


class BreadcrumbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_page_title_mapping_covers_every_route(self):
        from ui.main_ui import MainWindow
        # 只读取类常量，不实例化窗口
        titles = MainWindow.PAGE_TITLES
        self.assertEqual(titles["状态概览"], "状态概览")
        self.assertEqual(titles["KnowledgeUI"], "知识库")
        self.assertEqual(titles["log-ui"], "运行日志")
        self.assertEqual(titles["设置"], "系统设置")

    def test_topbar_updates_current_crumb_and_service_status(self):
        from ui.components import TopBar
        bar = TopBar()
        self.addCleanup(bar.deleteLater)
        bar.set_page("运行日志")
        self.assertEqual(bar.crumb_current.text(), "运行日志")
        bar.set_service_status(2, 3)
        self.assertIn("2 账号", bar.service_pill.status_text)
        bar.set_service_status(0, 2)
        self.assertIn("待命", bar.service_pill.status_text)
        bar.set_service_status(0, 0)
        self.assertIn("未配置", bar.service_pill.status_text)


class RuntimeViewThemeAndLayoutTests(unittest.TestCase):
    """验证各页面组件在深浅切换、过滤、列宽与真实状态同步上的行为。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_log_table_columns_do_not_truncate_timestamp_and_refresh_theme(self):
        from ui.log_ui import LogUI
        view = LogUI()
        self.addCleanup(view.deleteLater)
        self.addCleanup(view.ui_log_manager.remove_handler, view.log_handler)
        table = view.log_display.log_table
        self.assertGreaterEqual(table.columnWidth(0), 190)
        self.assertGreaterEqual(table.columnWidth(2), 150)
        self.assertGreaterEqual(table.columnWidth(3), 210)

        setTheme(Theme.DARK)
        self.addCleanup(setTheme, Theme.LIGHT)
        view.update_theme()
        self.assertIn(DARK_PALETTE.surface.lower(), table.styleSheet().lower())

        setTheme(Theme.LIGHT)
        view.update_theme()
        self.assertIn(LIGHT_PALETTE.surface.lower(), table.styleSheet().lower())

    def test_keyword_table_has_four_columns_and_refreshes_theme(self):
        from ui.keyword_ui import KeywordManagerWidget
        view = KeywordManagerWidget()
        self.addCleanup(view.deleteLater)
        self.assertEqual(view.table_widget.columnCount(), 4)

        setTheme(Theme.DARK)
        self.addCleanup(setTheme, Theme.LIGHT)
        view.update_theme()
        self.assertIn(DARK_PALETTE.surface.lower(), view.table_widget.styleSheet().lower())

    def test_auto_reply_card_displays_connection_state(self):
        from ui.auto_reply.card import AutoReplyCard
        card = AutoReplyCard({"shop_id": "10", "shop_name": "测试店", "username": "u1", "status": 1})
        self.addCleanup(card.deleteLater)
        card.setConnectionState("connected")
        self.assertFalse(card.conn_pill.isHidden())
        self.assertIn("已连接", card.conn_pill.status_text)

        card.setConnectionState("error", "Cookie expired")
        self.assertIn("异常", card.conn_pill.status_text)
        self.assertFalse(card.conn_hint_label.isHidden())
        self.assertIn("Cookie expired", card.conn_hint_label.text())

        card.setAutoReplyStatus(False)
        self.assertTrue(card.conn_pill.isHidden())

    def test_auto_reply_and_user_views_filter_accounts(self):
        from ui.auto_reply.ui import AutoReplyUI
        from ui.user_ui import UserManagerWidget

        sample_accounts = [
            {"channel_name": "pinduoduo", "shop_id": "1", "shop_name": "女装旗舰店", "username": "u_women", "status": 1},
            {"channel_name": "pinduoduo", "shop_id": "2", "shop_name": "数码专营店", "username": "u_tech", "status": 3},
        ]

        ar = AutoReplyUI()
        self.addCleanup(ar.deleteLater)
        self.addCleanup(ar.stats_timer.stop)
        self.addCleanup(ar.sync_timer.stop)
        ar.accounts_data = list(sample_accounts)
        ar.search_edit.setText("数码")
        self.assertEqual(len(ar._filtered_accounts()), 1)
        self.assertEqual(ar._filtered_accounts()[0]["shop_id"], "2")

        um = UserManagerWidget()
        self.addCleanup(um.deleteLater)
        um.accounts_data = list(sample_accounts)
        um.status_filter.setCurrentText("在线")
        self.assertEqual(len(um._filtered_accounts()), 1)
        self.assertEqual(um._filtered_accounts()[0]["shop_id"], "1")

    def test_setting_ui_updates_theme_and_keeps_cards(self):
        from ui.setting_ui import SettingUI
        view = SettingUI()
        self.addCleanup(view.deleteLater)
        setTheme(Theme.DARK)
        self.addCleanup(setTheme, Theme.LIGHT)
        view.appearance_card.update_theme()
        view.llm_config_card.update_theme()
        view.prompt_config_card.update_theme()
        view.business_hours_card.update_theme()
        self.assertIn(DARK_PALETTE.text_secondary, view.appearance_card.description_label.styleSheet())


if __name__ == "__main__":
    unittest.main()
