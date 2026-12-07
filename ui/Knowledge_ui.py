"""
知识库管理UI模块
==============

提供产品知识和客服知识管理界面，包含：
- 顶部店铺选择器与操作工具栏
- 两个标签页：产品知识 / 客服知识
- 自动同步产品知识（拼多多API + LLM提取）
- 客服知识人工添加/编辑/删除与 Excel 导入导出
"""
from __future__ import annotations
import asyncio
import os
from datetime import datetime
from typing import TYPE_CHECKING, Optional, List, Dict
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QStackedWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMessageBox, QDialog, QInputDialog,
    QFrame, QFileDialog, QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread
from PyQt6.QtGui import QFont
from qfluentwidgets import (
    PrimaryPushButton, PushButton, LineEdit, TextEdit, CheckBox, SearchLineEdit,
    InfoBar, InfoBarPosition, TableWidget, SegmentedWidget,
    ComboBox, StrongBodyLabel, CaptionLabel, FluentIcon as FIF,
    ProgressBar
)

from core.di_container import container
from database.knowledge_service import KnowledgeService
from database.product_sync import ProductSyncService, SyncProgress
from database.models import ProductKnowledge, CustomerServiceKnowledge, Shop
from service import knowledge_io
from utils.logger_loguru import get_logger
from ui.theme import (
    get_palette, Radius, Spacing, FontSize, FontWeight,
    get_common_table_qss, get_dialog_qss, get_toolbar_card_qss, to_qcolor,
)
from ui.components import PageHeader, EmptyStateWidget, StatusPill

if TYPE_CHECKING:
    from database.knowledge_service import KnowledgeService

logger = get_logger("KnowledgeUI")


class SyncWorker(QThread):
    """同步工作线程"""
    progress_updated = pyqtSignal(int, int, int, int, int, str, str)  # current, total, success, failed, degraded, name, phase
    sync_finished = pyqtSignal(int, int, int, bool)  # success, failed, degraded, cancelled

    def __init__(
        self,
        shop_db_id: int,
        pdd_shop_id: str,
        user_id: str,
        is_full_sync: bool,
        product_sync: ProductSyncService,
        parent=None,
    ):
        super().__init__(parent)
        self.shop_db_id = shop_db_id
        self.pdd_shop_id = pdd_shop_id
        self.user_id = user_id
        self.is_full_sync = is_full_sync
        self.product_sync = product_sync
        self._cancelled = False

    def run(self):
        """运行同步"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        def progress_callback(progress: SyncProgress):
            self.progress_updated.emit(
                progress.current,
                progress.total,
                progress.success,
                progress.failed,
                progress.degraded,
                progress.current_goods_name,
                progress.phase,
            )

        result = loop.run_until_complete(
            self.product_sync.sync_shop(
                shop_id=int(self.pdd_shop_id),
                shop_db_id=self.shop_db_id,
                user_id=self.user_id,
                is_full_sync=self.is_full_sync,
                progress_callback=progress_callback,
            )
        )

        loop.close()
        self.sync_finished.emit(result.success, result.failed, result.degraded, result.cancelled)


class ProductDetailDialog(QDialog):
    """产品知识详情对话框，支持编辑"""

    def __init__(self, product: ProductKnowledge, parent=None):
        super().__init__(parent)
        self.product = product
        self.setWindowTitle("产品知识详情")
        self.resize(680, 500)
        self._init_ui()

    def _init_ui(self):
        p = get_palette()
        self.setStyleSheet(get_dialog_qss())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.MD)

        title_lbl = StrongBodyLabel("编辑商品与提取知识")
        title_lbl.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.SUBTITLE}px;")
        layout.addWidget(title_lbl)

        # 商品名称
        self.name_label = QLabel("商品名称:")
        self.name_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.name_edit = LineEdit(self)
        self.name_edit.setText(self.product.goods_name)
        self.name_edit.setFixedHeight(32)
        layout.addWidget(self.name_label)
        layout.addWidget(self.name_edit)

        # 提取内容
        self.content_label = QLabel("提取知识:")
        self.content_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.content_edit = TextEdit(self)
        self.content_edit.setPlainText(self.product.extracted_content or "")
        self.content_edit.setPlaceholderText("LLM提取的产品知识会显示在这里，你可以手动编辑")
        layout.addWidget(self.content_label)
        layout.addWidget(self.content_edit, 1)

        # 底部按钮
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(Spacing.SM)
        cancel_btn = PushButton("取消")
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(self.reject)
        ok_btn = PrimaryPushButton("确定")
        ok_btn.setFixedHeight(32)
        ok_btn.clicked.connect(self.accept)

        buttons_layout.addStretch()
        buttons_layout.addWidget(cancel_btn)
        buttons_layout.addWidget(ok_btn)
        layout.addLayout(buttons_layout)

    def get_data(self):
        """获取编辑后的数据"""
        return {
            "goods_name": self.name_edit.text().strip(),
            "extracted_content": self.content_edit.toPlainText().strip(),
        }


class CsAddEditDialog(QDialog):
    """客服知识添加/编辑对话框"""

    def __init__(
        self,
        shop_id: int,
        existing: Optional[CustomerServiceKnowledge] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.shop_id = shop_id
        self.existing = existing
        self.default_tags = ["物流", "售后", "支付", "商品规格", "优惠券", "会员", "发货时间", "退换货"]
        self.setWindowTitle("添加客服知识" if not existing else "编辑客服知识")
        self.resize(680, 540)
        self._init_ui()

    def _init_ui(self):
        p = get_palette()
        self.setStyleSheet(get_dialog_qss())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.MD)

        header_lbl = StrongBodyLabel("客服问答话术信息")
        header_lbl.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.SUBTITLE}px;")
        layout.addWidget(header_lbl)

        # 标题
        self.title_label = QLabel("话术标题:")
        self.title_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.title_edit = LineEdit(self)
        self.title_edit.setFixedHeight(32)
        if self.existing:
            self.title_edit.setText(self.existing.title)
        layout.addWidget(self.title_label)
        layout.addWidget(self.title_edit)

        # 内容
        self.content_label = QLabel("话术内容:")
        self.content_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.content_edit = TextEdit(self)
        self.content_edit.setPlaceholderText("输入客服知识内容，例如：退换货政策说明...")
        if self.existing:
            self.content_edit.setText(self.existing.content)
        layout.addWidget(self.content_label)
        layout.addWidget(self.content_edit, 1)

        # 标签 - 预设复选框
        self.tags_label = QLabel("选择预设标签 (可多选):")
        self.tags_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        layout.addWidget(self.tags_label)

        self.tag_checkboxes: List[CheckBox] = []
        existing_tags = []
        if self.existing and self.existing.tags:
            existing_tags = [t.strip() for t in self.existing.tags.split(',') if t.strip()]

        tags_frame = QFrame()
        tags_layout = QHBoxLayout(tags_frame)
        tags_layout.setContentsMargins(0, 0, 0, 0)
        tags_layout.setSpacing(Spacing.SM)

        for tag in self.default_tags:
            cb = CheckBox(tag, tags_frame)
            if tag in existing_tags:
                cb.setChecked(True)
            tags_layout.addWidget(cb)
            self.tag_checkboxes.append(cb)

        layout.addWidget(tags_frame)

        # 自定义标签
        self.custom_label = QLabel("自定义标签 (逗号分隔):")
        self.custom_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.custom_edit = LineEdit(self)
        self.custom_edit.setFixedHeight(32)
        if self.existing and self.existing.tags:
            existing_custom = [
                t for t in existing_tags
                if t not in self.default_tags
            ]
            if existing_custom:
                self.custom_edit.setText(','.join(existing_custom))
        layout.addWidget(self.custom_label)
        layout.addWidget(self.custom_edit)

        # 启用
        self.enabled_cb = CheckBox("启用该客服话术", self)
        self.enabled_cb.setChecked(True)
        if self.existing:
            self.enabled_cb.setChecked(self.existing.enabled)
        layout.addWidget(self.enabled_cb)

        # 校验提示
        self.error_label = QLabel("")
        self.error_label.setStyleSheet(f"color: {p.danger}; font-size: {FontSize.CAPTION}px;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        # 底部按钮
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(Spacing.SM)
        cancel_btn = PushButton("取消")
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(self.reject)
        ok_btn = PrimaryPushButton("确定")
        ok_btn.setFixedHeight(32)
        ok_btn.clicked.connect(self._validate_and_accept)

        buttons_layout.addStretch()
        buttons_layout.addWidget(cancel_btn)
        buttons_layout.addWidget(ok_btn)
        layout.addLayout(buttons_layout)

    def _validate_and_accept(self):
        title = self.title_edit.text().strip()
        content = self.content_edit.toPlainText().strip()
        if not title:
            self.error_label.setText("标题不能为空")
            self.error_label.setVisible(True)
            return
        if not content:
            self.error_label.setText("内容不能为空")
            self.error_label.setVisible(True)
            return
        self.accept()

    def get_data(self):
        """获取数据"""
        title = self.title_edit.text().strip()
        content = self.content_edit.toPlainText().strip()
        enabled = self.enabled_cb.isChecked()

        selected_tags = [
            cb.text() for cb in self.tag_checkboxes
            if cb.isChecked()
        ]

        custom = self.custom_edit.text().strip()
        if custom:
            selected_tags.extend([t.strip() for t in custom.split(',') if t.strip()])

        selected_tags = list(dict.fromkeys(selected_tags))
        tags_str = ','.join(selected_tags) if selected_tags else None

        return {
            "title": title,
            "content": content,
            "tags": tags_str,
            "enabled": enabled,
        }


class KnowledgeUI(QWidget):
    """知识库管理主界面"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName('KnowledgeUI')
        self.resize(960, 720)

        # 从DI容器获取服务
        self.knowledge_service: KnowledgeService = container.get(KnowledgeService)
        self.product_sync = ProductSyncService(self.knowledge_service)

        # 当前选中的店铺
        self.current_shop_id: Optional[int] = None
        # 店铺缓存 {shop_id: shop_name}
        self._shop_cache: Dict[int, str] = {}

        # 懒加载标志
        self._product_loaded = False
        self._cs_loaded = False
        self._last_cs_tags: tuple = ()

        self._init_ui()
        self._load_shops()

    def _init_ui(self):
        """初始化UI"""
        p = get_palette()
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 页面头部
        self.header = PageHeader(
            title="知识库",
            subtitle="维护店铺产品详情知识与人工客服标准问答话术",
            parent=self,
        )

        # 店铺选择器（固定 240px，置于头部右侧操作区）
        self.shop_label = CaptionLabel("当前店铺:")
        self.shop_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.shop_combo = ComboBox(self)
        self.shop_combo.setFixedWidth(240)
        self.shop_combo.setFixedHeight(32)
        self.shop_combo.currentIndexChanged.connect(self._on_shop_changed)

        self.header.add_action_widget(self.shop_label)
        self.header.add_action_widget(self.shop_combo)
        main_layout.addWidget(self.header)

        # 标签切换导航（紧凑宽度，右侧显示当前知识条数概况）
        tab_bar = QHBoxLayout()
        tab_bar.setContentsMargins(0, 0, 0, 0)
        tab_bar.setSpacing(Spacing.SM)

        self.pivot = SegmentedWidget(self)
        self.pivot.setFixedHeight(34)
        self.pivot.setFixedWidth(240)
        self.pivot.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.stacked_widget = QStackedWidget(self)

        # 初始化两个页面
        self._init_product_tab()
        self._init_cs_tab()

        self.stacked_widget.addWidget(self.product_tab)
        self.stacked_widget.addWidget(self.cs_tab)

        self.pivot.addItem(
            routeKey="product",
            text="产品知识",
            onClick=lambda: self._switch_to_product_tab()
        )
        self.pivot.addItem(
            routeKey="customer_service",
            text="客服知识",
            onClick=lambda: self._switch_to_cs_tab()
        )
        self.pivot.setCurrentItem("product")

        self.knowledge_summary_pill = StatusPill("未选择店铺", self)

        tab_bar.addWidget(self.pivot)
        tab_bar.addStretch()
        tab_bar.addWidget(self.knowledge_summary_pill)
        main_layout.addLayout(tab_bar)

        # 统一同步进度卡片
        self.progress_card = QFrame(self)
        self.progress_card.setStyleSheet(f"""
            QFrame {{
                background-color: {p.surface};
                border: 1px solid {p.border};
                border-radius: {Radius.LG}px;
            }}
        """)
        progress_card_layout = QHBoxLayout(self.progress_card)
        progress_card_layout.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
        progress_card_layout.setSpacing(Spacing.MD)

        self.progress_label = QLabel("", self.progress_card)
        self.progress_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM))
        self.progress_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")

        self.progress_bar = ProgressBar(self.progress_card)
        self.progress_bar.setFixedHeight(8)

        self.cancel_sync_btn = PushButton("取消", self.progress_card)
        self.cancel_sync_btn.setFixedHeight(28)
        self.cancel_sync_btn.clicked.connect(self._on_cancel_sync)

        progress_card_layout.addWidget(self.progress_label, 1)
        progress_card_layout.addWidget(self.progress_bar, 2)
        progress_card_layout.addWidget(self.cancel_sync_btn, 0)

        self.progress_card.setVisible(False)
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        self.cancel_sync_btn.setVisible(False)

        main_layout.addWidget(self.progress_card)
        main_layout.addWidget(self.stacked_widget, 1)

        self.setLayout(main_layout)
        logger.info("KnowledgeUI 初始化完成")

    def _load_shops(self):
        """加载店铺列表到下拉框"""
        self.shop_combo.clear()
        self._shop_cache.clear()
        shops = self.knowledge_service.get_all_shops()
        has_shops = bool(shops)
        self._set_shop_dependent_actions_enabled(has_shops)
        if not shops:
            self.current_shop_id = None
            self.shop_combo.addItem("请先在账号管理添加店铺")
            self.shop_combo.setItemData(0, None)
            if hasattr(self, "knowledge_summary_pill"):
                self.knowledge_summary_pill.set_status("尚未添加店铺", "warning")
            # 无店铺时展示空状态，避免页面看起来像加载失败
            if hasattr(self, 'product_empty'):
                self.product_empty.title_label.setText("尚未添加店铺")
                if hasattr(self.product_empty, "desc_label"):
                    self.product_empty.desc_label.setText(
                        "请先在「账号管理」添加并登录店铺，再同步或录入知识内容。"
                    )
                # 无店铺时同步按钮没有可操作目标，隐藏以免产生无效操作
                if hasattr(self.product_empty, "action_btn"):
                    self.product_empty.action_btn.setVisible(False)
                self.product_empty.setVisible(True)
                self.product_table.setVisible(False)
            if hasattr(self, 'cs_empty'):
                self.cs_empty.title_label.setText("尚未添加店铺")
                if hasattr(self.cs_empty, "desc_label"):
                    self.cs_empty.desc_label.setText(
                        "请先在「账号管理」添加并登录店铺，再添加或导入客服标准话术。"
                    )
                if hasattr(self.cs_empty, "action_btn"):
                    self.cs_empty.action_btn.setVisible(False)
                self.cs_empty.setVisible(True)
                self.cs_table.setVisible(False)
            return

        for i, shop in enumerate(shops):
            self.shop_combo.addItem(shop.shop_name)
            self.shop_combo.setItemData(i, shop.id)
            self._shop_cache[shop.id] = shop.shop_name

        if len(shops) > 0:
            self.shop_combo.setCurrentIndex(0)
            self.current_shop_id = shops[0].id
            if self.stacked_widget.currentWidget() == self.product_tab:
                self._refresh_product_table()
                self._product_loaded = True
            else:
                self._refresh_cs_table()
                self._cs_loaded = True

    def _switch_to_product_tab(self):
        self.stacked_widget.setCurrentWidget(self.product_tab)
        if not self._product_loaded and self.current_shop_id is not None:
            self._refresh_product_table()
            self._product_loaded = True

    def _switch_to_cs_tab(self):
        self.stacked_widget.setCurrentWidget(self.cs_tab)
        if not self._cs_loaded and self.current_shop_id is not None:
            self._refresh_cs_table()
            self._cs_loaded = True

    def _on_shop_changed(self, index: int):
        shop_id = self.shop_combo.itemData(index)
        if shop_id is not None:
            self.current_shop_id = shop_id
            self._product_loaded = False
            self._cs_loaded = False
            self._last_cs_tags = ()
            if self.stacked_widget.currentWidget() == self.product_tab:
                self._refresh_product_table()
                self._product_loaded = True
            else:
                self._refresh_cs_table()
                self._cs_loaded = True

    def _set_shop_dependent_actions_enabled(self, enabled: bool):
        tip = "" if enabled else "请先在账号管理添加店铺"
        for btn in (
            getattr(self, "sync_btn", None),
            getattr(self, "clear_btn", None),
            getattr(self, "add_cs_btn", None),
            getattr(self, "batch_import_btn", None),
            getattr(self, "export_cs_btn", None),
        ):
            if btn is not None:
                btn.setEnabled(enabled)
                btn.setToolTip(tip)

    def _update_summary_pill(self):
        if not hasattr(self, "knowledge_summary_pill"):
            return
        if self.current_shop_id is None:
            self.knowledge_summary_pill.set_status("尚未添加店铺", "warning")
            return
        try:
            p_cnt = self.knowledge_service.count_products_by_shop(self.current_shop_id)
            cs_cnt = self.knowledge_service.count_customer_service_by_shop(self.current_shop_id)
            self.knowledge_summary_pill.set_status(f"商品 {p_cnt} · 话术 {cs_cnt}", "accent")
        except Exception:
            pass

    def _init_product_tab(self):
        """初始化产品知识标签页"""
        self.product_tab = QWidget()
        layout = QVBoxLayout(self.product_tab)
        layout.setContentsMargins(0, Spacing.XS, 0, 0)
        layout.setSpacing(Spacing.SM)

        # 工具栏卡片
        self.product_toolbar_card = QFrame(self.product_tab)
        self.product_toolbar_card.setObjectName("ToolbarCard")
        self.product_toolbar_card.setStyleSheet(get_toolbar_card_qss())
        toolbar = QHBoxLayout(self.product_toolbar_card)
        toolbar.setContentsMargins(Spacing.MD, Spacing.XS, Spacing.MD, Spacing.XS)
        toolbar.setSpacing(Spacing.SM)

        self.sync_btn = PrimaryPushButton("同步产品知识", self.product_toolbar_card)
        self.sync_btn.setIcon(FIF.SYNC)
        self.sync_btn.setFixedHeight(32)
        self.sync_btn.clicked.connect(self._on_sync_clicked)

        self.clear_btn = PushButton("清空全部", self.product_toolbar_card)
        self.clear_btn.setIcon(FIF.DELETE)
        self.clear_btn.setFixedHeight(32)
        self.clear_btn.clicked.connect(self._on_clear_clicked)

        self.product_search_edit = SearchLineEdit(self.product_toolbar_card)
        self.product_search_edit.setPlaceholderText("搜索商品ID、名称或知识...")
        self.product_search_edit.setFixedWidth(260)
        self.product_search_edit.setFixedHeight(32)
        self.product_search_edit.textChanged.connect(lambda _: self._refresh_product_table())

        toolbar.addWidget(self.sync_btn)
        toolbar.addWidget(self.clear_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.product_search_edit)
        layout.addWidget(self.product_toolbar_card)

        # 表格
        self.product_table = TableWidget(self.product_tab)
        self.product_table.setColumnCount(5)
        self.product_table.setHorizontalHeaderLabels(["商品ID", "商品名称", "价格", "同步时间", "操作"])
        self.product_table.setAlternatingRowColors(True)
        self.product_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.product_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.product_table.verticalHeader().setVisible(False)
        self.product_table.setStyleSheet(get_common_table_qss())

        header = self.product_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.product_table.setColumnWidth(0, 128)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.product_table.setColumnWidth(2, 96)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.product_table.setColumnWidth(3, 145)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.product_table.setColumnWidth(4, 156)
        self.product_table.verticalHeader().setDefaultSectionSize(40)

        # 空状态
        self.product_empty = EmptyStateWidget(
            icon=FIF.SHOPPING_CART,
            title="暂无产品知识",
            description="点击上方「同步产品知识」从拼多多后台拉取商品并提取问答参数。",
            button_text="立即同步",
            on_button_click=self._on_sync_clicked,
            parent=self.product_tab,
        )
        self.product_empty.setVisible(False)

        layout.addWidget(self.product_empty, 1)
        layout.addWidget(self.product_table, 1)

    def _init_cs_tab(self):
        """初始化客服知识标签页"""
        p = get_palette()
        self.cs_tab = QWidget()
        layout = QVBoxLayout(self.cs_tab)
        layout.setContentsMargins(0, Spacing.XS, 0, 0)
        layout.setSpacing(Spacing.SM)

        # 工具栏卡片
        self.cs_toolbar_card = QFrame(self.cs_tab)
        self.cs_toolbar_card.setObjectName("ToolbarCard")
        self.cs_toolbar_card.setStyleSheet(get_toolbar_card_qss())
        toolbar = QHBoxLayout(self.cs_toolbar_card)
        toolbar.setContentsMargins(Spacing.MD, Spacing.XS, Spacing.MD, Spacing.XS)
        toolbar.setSpacing(Spacing.SM)

        self.add_cs_btn = PrimaryPushButton("添加客服知识", self.cs_toolbar_card)
        self.add_cs_btn.setIcon(FIF.ADD)
        self.add_cs_btn.setFixedHeight(32)
        self.add_cs_btn.clicked.connect(self._on_add_cs_clicked)

        self.batch_import_btn = PushButton("批量导入", self.cs_toolbar_card)
        self.batch_import_btn.setIcon(FIF.FOLDER_ADD)
        self.batch_import_btn.setFixedHeight(32)
        self.batch_import_btn.clicked.connect(self._on_batch_import_clicked)

        self.export_cs_btn = PushButton("导出", self.cs_toolbar_card)
        self.export_cs_btn.setIcon(FIF.SAVE)
        self.export_cs_btn.setFixedHeight(32)
        self.export_cs_btn.clicked.connect(self._on_export_cs_clicked)

        self.template_cs_btn = PushButton("下载模板", self.cs_toolbar_card)
        self.template_cs_btn.setIcon(FIF.DOCUMENT)
        self.template_cs_btn.setFixedHeight(32)
        self.template_cs_btn.clicked.connect(self._on_download_template_clicked)

        toolbar.addWidget(self.add_cs_btn)
        toolbar.addWidget(self.batch_import_btn)
        toolbar.addWidget(self.export_cs_btn)
        toolbar.addWidget(self.template_cs_btn)
        toolbar.addStretch()

        self.cs_search_edit = SearchLineEdit(self.cs_toolbar_card)
        self.cs_search_edit.setPlaceholderText("搜索标题或内容...")
        self.cs_search_edit.setFixedWidth(205)
        self.cs_search_edit.setFixedHeight(32)
        self.cs_search_edit.textChanged.connect(lambda _: self._refresh_cs_table())

        self.tag_label = CaptionLabel("标签:")
        self.tag_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.tag_combo = ComboBox(self.cs_toolbar_card)
        self.tag_combo.setFixedHeight(32)
        self.tag_combo.setMinimumWidth(110)
        self.tag_combo.addItem("全部", None)
        self.tag_combo.currentIndexChanged.connect(self._on_tag_filter_changed)

        toolbar.addWidget(self.cs_search_edit)
        toolbar.addWidget(self.tag_label)
        toolbar.addWidget(self.tag_combo)
        layout.addWidget(self.cs_toolbar_card)

        # 客服知识表格
        self.cs_table = TableWidget(self.cs_tab)
        self.cs_table.setColumnCount(6)
        self.cs_table.setHorizontalHeaderLabels(["标题", "内容", "标签", "状态", "更新时间", "操作"])
        self.cs_table.setAlternatingRowColors(True)
        self.cs_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.cs_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.cs_table.verticalHeader().setVisible(False)
        self.cs_table.setStyleSheet(get_common_table_qss())

        cs_header = self.cs_table.horizontalHeader()
        cs_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.cs_table.setColumnWidth(0, 165)
        cs_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        cs_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.cs_table.setColumnWidth(2, 130)
        cs_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.cs_table.setColumnWidth(3, 72)
        cs_header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.cs_table.setColumnWidth(4, 138)
        cs_header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.cs_table.setColumnWidth(5, 156)
        self.cs_table.verticalHeader().setDefaultSectionSize(40)

        # 空状态
        self.cs_empty = EmptyStateWidget(
            icon=FIF.DOCUMENT,
            title="暂无客服问答知识",
            description="可通过「添加客服知识」单条添加，或使用「批量导入」导入标准 Excel 话术库。",
            button_text="添加第一条知识",
            on_button_click=self._on_add_cs_clicked,
            parent=self.cs_tab,
        )
        self.cs_empty.setVisible(False)

        layout.addWidget(self.cs_empty, 1)
        layout.addWidget(self.cs_table, 1)

    def _refresh_product_table(self):
        """刷新产品知识表格"""
        if self.current_shop_id is None:
            return

        all_products = self.knowledge_service.list_products_by_shop(self.current_shop_id)
        query = (
            self.product_search_edit.text().strip().lower()
            if hasattr(self, "product_search_edit") else ""
        )
        if query:
            products = [
                prod for prod in all_products
                if query in str(prod.goods_id).lower()
                or query in (prod.goods_name or "").lower()
                or query in (prod.extracted_content or "").lower()
            ]
        else:
            products = all_products

        has_items = len(products) > 0
        if hasattr(self, 'product_empty'):
            if not all_products:
                self.product_empty.title_label.setText("暂无产品知识")
                if hasattr(self.product_empty, "desc_label"):
                    self.product_empty.desc_label.setText("点击上方「同步产品知识」从拼多多后台拉取商品并提取问答参数。")
                if hasattr(self.product_empty, "action_btn"):
                    self.product_empty.action_btn.setVisible(True)
            elif not products:
                self.product_empty.title_label.setText("未找到匹配的商品")
                if hasattr(self.product_empty, "desc_label"):
                    self.product_empty.desc_label.setText("请尝试修改搜索关键词。")
                if hasattr(self.product_empty, "action_btn"):
                    self.product_empty.action_btn.setVisible(False)
            self.product_empty.setVisible(not has_items)
            self.product_table.setVisible(has_items)

        self._update_summary_pill()

        self.product_table.setRowCount(len(products))

        for row, product in enumerate(products):
            item = QTableWidgetItem(str(product.goods_id))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.product_table.setItem(row, 0, item)

            item = QTableWidgetItem(product.goods_name)
            self.product_table.setItem(row, 1, item)

            price_str = product.price or ""
            item = QTableWidgetItem(price_str)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.product_table.setItem(row, 2, item)

            dt_str = product.last_extracted_at.strftime("%Y-%m-%d %H:%M") if product.last_extracted_at else ""
            item = QTableWidgetItem(dt_str)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.product_table.setItem(row, 3, item)

            cell_widget = QWidget()
            btn_layout = QHBoxLayout(cell_widget)
            btn_layout.setContentsMargins(4, 2, 4, 2)
            btn_layout.setSpacing(Spacing.XS)

            detail_btn = PushButton("详情")
            detail_btn.setFixedHeight(28)
            detail_btn.clicked.connect(lambda _, r=row: self._view_product(r))
            delete_btn = PushButton("删除")
            delete_btn.setFixedHeight(28)
            delete_btn.clicked.connect(lambda _, r=row: self._on_delete_product(r))

            btn_layout.addWidget(detail_btn)
            btn_layout.addWidget(delete_btn)
            cell_widget.setLayout(btn_layout)
            self.product_table.setCellWidget(row, 4, cell_widget)

    def _refresh_cs_table(self):
        """刷新客服知识表格"""
        if self.current_shop_id is None:
            return

        all_tags = tuple(sorted(self.knowledge_service.get_all_tags(self.current_shop_id)))
        current_selection = self.tag_combo.currentData()
        if all_tags != self._last_cs_tags:
            self._last_cs_tags = all_tags

            self.tag_combo.blockSignals(True)
            self.tag_combo.clear()
            self.tag_combo.addItem("全部")
            self.tag_combo.setItemData(0, None)
            for i, tag in enumerate(all_tags, 1):
                self.tag_combo.addItem(tag)
                self.tag_combo.setItemData(i, tag)
            if current_selection is None:
                self.tag_combo.setCurrentIndex(0)
            else:
                for i in range(self.tag_combo.count()):
                    if self.tag_combo.itemData(i) == current_selection:
                        self.tag_combo.setCurrentIndex(i)
                        break
            self.tag_combo.blockSignals(False)

        if current_selection is None:
            all_cs_list = self.knowledge_service.list_customer_service_with_disabled(self.current_shop_id)
        else:
            all_cs_list = self.knowledge_service.filter_customer_service_by_tag(self.current_shop_id, current_selection)

        query = (
            self.cs_search_edit.text().strip().lower()
            if hasattr(self, "cs_search_edit") else ""
        )
        if query:
            cs_list = [
                cs for cs in all_cs_list
                if query in (cs.title or "").lower()
                or query in (cs.content or "").lower()
                or query in (cs.tags or "").lower()
            ]
        else:
            cs_list = all_cs_list

        has_items = len(cs_list) > 0
        if hasattr(self, 'cs_empty'):
            if not all_cs_list:
                self.cs_empty.title_label.setText("暂无客服问答知识")
                if hasattr(self.cs_empty, "desc_label"):
                    self.cs_empty.desc_label.setText("可通过「添加客服知识」单条添加，或使用「批量导入」导入标准 Excel 话术库。")
                if hasattr(self.cs_empty, "action_btn"):
                    self.cs_empty.action_btn.setVisible(True)
            elif not cs_list:
                self.cs_empty.title_label.setText("未找到匹配话术")
                if hasattr(self.cs_empty, "desc_label"):
                    self.cs_empty.desc_label.setText("请尝试修改搜索词或切换标签筛选。")
                if hasattr(self.cs_empty, "action_btn"):
                    self.cs_empty.action_btn.setVisible(False)
            self.cs_empty.setVisible(not has_items)
            self.cs_table.setVisible(has_items)

        self._update_summary_pill()

        self.cs_table.setRowCount(len(cs_list))

        for row, cs in enumerate(cs_list):
            item = QTableWidgetItem(cs.title)
            item.setData(Qt.ItemDataRole.UserRole, cs.id)
            self.cs_table.setItem(row, 0, item)

            content_preview = cs.content
            if len(content_preview) > 60:
                content_preview = content_preview[:60] + "..."
            item = QTableWidgetItem(content_preview)
            item.setToolTip(cs.content)
            self.cs_table.setItem(row, 1, item)

            item = QTableWidgetItem(cs.tags or "")
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.cs_table.setItem(row, 2, item)

            status_text = "启用" if cs.enabled else "禁用"
            item = QTableWidgetItem(status_text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            p = get_palette()
            item.setForeground(to_qcolor(p.success if cs.enabled else p.text_tertiary))
            self.cs_table.setItem(row, 3, item)

            dt_str = cs.updated_at.strftime("%Y-%m-%d %H:%M") if cs.updated_at else ""
            item = QTableWidgetItem(dt_str)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.cs_table.setItem(row, 4, item)

            cell_widget = QWidget()
            btn_layout = QHBoxLayout(cell_widget)
            btn_layout.setContentsMargins(4, 2, 4, 2)
            btn_layout.setSpacing(Spacing.XS)

            edit_btn = PushButton("编辑")
            edit_btn.setFixedHeight(28)
            edit_btn.clicked.connect(lambda _, r=row: self._on_edit_cs(r))
            delete_btn = PushButton("删除")
            delete_btn.setFixedHeight(28)
            delete_btn.clicked.connect(lambda _, r=row: self._on_delete_cs(r))

            btn_layout.addWidget(edit_btn)
            btn_layout.addWidget(delete_btn)
            cell_widget.setLayout(btn_layout)
            self.cs_table.setCellWidget(row, 5, cell_widget)

            if not cs.enabled:
                for col in range(self.cs_table.columnCount()):
                    if self.cs_table.item(row, col):
                        self.cs_table.item(row, col).setForeground(Qt.GlobalColor.gray)

    def _view_product(self, row: int):
        product_id = self.product_table.item(row, 0).text()
        goods_id = int(product_id)
        product = self.knowledge_service.get_product_by_goods_id(self.current_shop_id, goods_id)
        if not product:
            QMessageBox.warning(self, "错误", "产品不存在")
            return

        dialog = ProductDetailDialog(product, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            if product.extracted_content != data["extracted_content"] or product.goods_name != data["goods_name"]:
                with self.knowledge_service.get_session() as session:
                    prod = session.get(ProductKnowledge, product.id)
                    if prod:
                        prod.goods_name = data["goods_name"]
                        prod.extracted_content = data["extracted_content"]
                        session.commit()
                        self._show_message("success", "更新成功")
                        self._refresh_product_table()

    def _on_delete_product(self, row: int):
        product_id = self.product_table.item(row, 0).text()
        goods_id = int(product_id)
        product = self.knowledge_service.get_product_by_goods_id(self.current_shop_id, goods_id)
        if not product:
            QMessageBox.warning(self, "错误", "产品不存在")
            return

        confirm = QMessageBox.question(
            self, "确认删除",
            f"确定要删除产品 «{product.goods_name}» 吗？\n\n删除后无法恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            success = self.knowledge_service.delete_product(product.id)
            if success:
                self._show_message("success", "删除成功")
                self._refresh_product_table()
            else:
                self._show_message("error", "删除失败")

    def _on_clear_clicked(self):
        if self.current_shop_id is None:
            return

        confirm = QMessageBox.question(
            self, "确认清空",
            "确定要清空当前店铺的所有产品知识吗？\n\n清空后无法恢复，请谨慎操作。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            total_deleted = self.knowledge_service.clear_products_by_shop(self.current_shop_id)
            self._show_message("success", f"已清空，共删除 {total_deleted} 条记录")
            self._refresh_product_table()

    def _on_sync_clicked(self):
        if self.current_shop_id is None:
            self._show_message("warning", "请先选择店铺")
            return

        shop_to_sync = self._get_shop_by_id(self.current_shop_id)
        if not shop_to_sync:
            self._show_message("error", "无法获取店铺信息")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("选择同步模式")
        dialog.setStyleSheet(get_dialog_qss())
        dialog.resize(400, 190)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.MD)

        label = QLabel(f"即将同步店铺 «{shop_to_sync.shop_name}» 的产品知识，请选择同步模式:")
        label.setWordWrap(True)
        layout.addWidget(label)

        incremental_btn = PushButton("增量同步（仅同步本地不存在的商品，推荐）")
        incremental_btn.setFixedHeight(36)
        full_btn = PrimaryPushButton("全量同步（同步所有商品，覆盖已提取知识）")
        full_btn.setFixedHeight(36)

        layout.addWidget(incremental_btn)
        layout.addWidget(full_btn)

        def start_sync(is_full):
            dialog.close()
            self._start_sync(shop_to_sync, is_full)

        incremental_btn.clicked.connect(lambda: start_sync(False))
        full_btn.clicked.connect(lambda: start_sync(True))

        dialog.setLayout(layout)
        dialog.exec()

    def _get_shop_by_id(self, shop_id: int) -> Optional[Shop]:
        with self.knowledge_service.get_session() as session:
            from sqlalchemy import select
            from sqlalchemy.orm import joinedload
            stmt = select(Shop).where(Shop.id == shop_id).options(joinedload(Shop.accounts))
            return session.scalar(stmt)

    def _start_sync(self, shop: Shop, is_full_sync: bool):
        """开始同步"""
        pdd_shop_id = shop.shop_id
        if not shop.accounts:
            self._show_message("error", "店铺没有账号信息")
            return

        if len(shop.accounts) == 1:
            user_id = shop.accounts[0].user_id
        else:
            labels = [f"{account.username} ({account.user_id})" for account in shop.accounts]
            selected, ok = QInputDialog.getItem(
                self,
                "选择同步账号",
                "当前店铺有多个账号，请选择本次同步使用的账号：",
                labels,
                0,
                False,
            )
            if not ok or selected not in labels:
                return
            user_id = shop.accounts[labels.index(selected)].user_id

        if hasattr(self, 'progress_card'):
            self.progress_card.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_label.setVisible(True)
        self.cancel_sync_btn.setVisible(True)
        self.sync_btn.setEnabled(False)

        self._sync_worker = SyncWorker(
            shop_db_id=shop.id,
            pdd_shop_id=pdd_shop_id,
            user_id=user_id,
            is_full_sync=is_full_sync,
            product_sync=self.product_sync,
            parent=self,
        )

        def on_progress(
            current: int, total: int, success: int, failed: int, degraded: int,
            current_name: str, phase: str,
        ):
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
            if phase == "fetching":
                self.progress_label.setText(f"[1/3] 抓取商品列表: {current_name} ({current}/{total})")
            elif phase == "saving_basic":
                self.progress_label.setText(f"[2/3] 保存商品信息: {current_name} ({current}/{total}, 成功 {success})")
                if current == 1 or current % 10 == 0:
                    self._refresh_product_table()
            elif phase == "extracting":
                self.progress_label.setText(
                    f"[3/3] 提取商品知识: {current_name} ({current}/{total}, "
                    f"成功 {success}, 降级 {degraded}, 失败 {failed})"
                )
                if current % 5 == 0:
                    self._refresh_product_table()
            else:
                self.progress_label.setText(f"正在同步: {current_name} ({current}/{total}, 成功 {success})")

        def on_finished(success: int, failed: int, degraded: int, cancelled: bool):
            if hasattr(self, 'progress_card'):
                self.progress_card.setVisible(False)
            self.progress_bar.setVisible(False)
            self.progress_label.setVisible(False)
            self.cancel_sync_btn.setVisible(False)
            self.sync_btn.setEnabled(True)

            self._refresh_product_table()

            if cancelled:
                self._show_message("info", "同步已取消")
            else:
                msg = f"同步完成: 成功 {success}, 降级 {degraded}, 失败 {failed}"
                if degraded:
                    msg += "。降级商品仅补基本信息，已有知识未被覆盖"
                self._show_message("warning" if failed or degraded else "success", msg)

        self._sync_worker.progress_updated.connect(on_progress)
        self._sync_worker.sync_finished.connect(on_finished)
        self._sync_worker.start()

    def _on_cancel_sync(self):
        if hasattr(self, '_sync_worker') and self._sync_worker.isRunning():
            self.product_sync.cancel()
            self.cancel_sync_btn.setEnabled(False)

    def _on_add_cs_clicked(self):
        if self.current_shop_id is None:
            self._show_message("warning", "请先选择店铺")
            return

        dialog = CsAddEditDialog(self.current_shop_id, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            self.knowledge_service.add_customer_service(
                shop_id=self.current_shop_id,
                title=data["title"],
                content=data["content"],
                tags=data["tags"],
                enabled=data["enabled"],
            )
            self._show_message("success", "添加成功")
            self._refresh_cs_table()

    def _on_batch_import_clicked(self):
        if self.current_shop_id is None:
            self._show_message("warning", "请先选择店铺")
            return

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "选择客服话术文件",
            "",
            "Excel 文件 (*.xls *.xlsx)",
        )
        if not filepath:
            return

        try:
            parsed = knowledge_io.parse_workbook(filepath)
        except Exception as e:
            logger.error(f"客服知识导入失败: error_type={type(e).__name__}")
            self._show_message("error", f"文件读取失败: {e}")
            return

        success, duplicated = self.knowledge_service.batch_import_customer_service(
            self.current_shop_id, parsed.rows
        )
        self._refresh_cs_table()
        self._report_import_result(parsed, success, duplicated)

    def _report_import_result(self, parsed, success: int, duplicated: int):
        summary = [f"成功导入 {success} 条"]
        if duplicated:
            summary.append(f"重复跳过 {duplicated} 条")
        if parsed.skipped_count:
            summary.append(f"格式问题跳过 {parsed.skipped_count} 条")

        details = []
        if not parsed.header_recognized:
            details.append(
                "未识别到已知表头，已按默认列顺序（一级分类 / 二级分类 / 话术标题 / 话术内容）解析。\n"
                "建议使用「下载模板」提供的表头。\n"
            )
        if parsed.skipped_count:
            details.append("以下行未导入：\n" + parsed.describe_skipped())

        box = QMessageBox(self)
        box.setWindowTitle("导入结果")
        box.setText("，".join(summary))
        box.setIcon(
            QMessageBox.Icon.Warning
            if (parsed.skipped_count or not parsed.header_recognized)
            else QMessageBox.Icon.Information
        )
        if details:
            box.setDetailedText("\n".join(details))
        box.exec()

    def _on_export_cs_clicked(self):
        if self.current_shop_id is None:
            self._show_message("warning", "请先选择店铺")
            return

        items = self.knowledge_service.list_customer_service_with_disabled(
            self.current_shop_id
        )
        if not items:
            self._show_message("warning", "当前店铺没有客服知识可导出")
            return

        default_name = f"客服知识_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出客服知识", default_name, "Excel 文件 (*.xlsx)"
        )
        if not filepath:
            return

        try:
            count = knowledge_io.export_workbook(filepath, items)
        except Exception as e:
            logger.error(f"客服知识导出失败: error_type={type(e).__name__}")
            self._show_message("error", f"导出失败: {e}")
            return
        self._show_message("success", f"已导出 {count} 条客服知识到: {filepath}")

    def _on_download_template_clicked(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self, "保存导入模板", "客服知识导入模板.xlsx", "Excel 文件 (*.xlsx)"
        )
        if not filepath:
            return

        try:
            knowledge_io.write_template(filepath)
        except Exception as e:
            logger.error(f"客服知识模板生成失败: error_type={type(e).__name__}")
            self._show_message("error", f"模板生成失败: {e}")
            return
        self._show_message("success", f"模板已保存到: {filepath}")

    def _on_edit_cs(self, row: int):
        cs_id = self._get_cs_id_from_row(row)
        cs = self.knowledge_service.get_customer_service_by_id(cs_id)
        if not cs:
            self._show_message("error", "知识不存在")
            return

        dialog = CsAddEditDialog(cs.shop_id, cs, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            updated = self.knowledge_service.update_customer_service(
                cs_id,
                title=data["title"],
                content=data["content"],
                tags=data["tags"],
                enabled=data["enabled"],
            )
            if updated:
                self._show_message("success", "更新成功")
                self._refresh_cs_table()

    def _on_delete_cs(self, row: int):
        cs_id = self._get_cs_id_from_row(row)
        cs = self.knowledge_service.get_customer_service_by_id(cs_id)
        if not cs:
            self._show_message("error", "知识不存在")
            return

        confirm = QMessageBox.question(
            self, "确认删除",
            f"确定要删除客服知识 «{cs.title}» 吗？\n\n删除后无法恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            success = self.knowledge_service.delete_customer_service(cs_id)
            if success:
                self._show_message("success", "删除成功")
                self._refresh_cs_table()
            else:
                self._show_message("error", "删除失败")

    def _get_cs_id_from_row(self, row: int) -> int:
        title_item = self.cs_table.item(row, 0)
        if title_item is None:
            return 0
        stored_id = title_item.data(Qt.ItemDataRole.UserRole)
        if stored_id is not None:
            return int(stored_id)

        title = title_item.text()
        with self.knowledge_service.get_session() as session:
            from sqlalchemy import select
            stmt = select(CustomerServiceKnowledge).where(
                CustomerServiceKnowledge.shop_id == self.current_shop_id,
                CustomerServiceKnowledge.title == title,
            ).order_by(CustomerServiceKnowledge.id.desc())
            cs = session.scalar(stmt)
            if cs:
                return cs.id
        return 0

    def _on_tag_filter_changed(self, index: int):
        self._refresh_cs_table()

    def _show_message(self, level: str, content: str):
        method = getattr(InfoBar, level, InfoBar.info)
        method(
            title="",
            content=content,
            orient=InfoBarPosition.TOP,
            parent=self,
        )

    def update_theme(self):
        p = get_palette()
        self.shop_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.tag_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.product_toolbar_card.setStyleSheet(get_toolbar_card_qss())
        self.cs_toolbar_card.setStyleSheet(get_toolbar_card_qss())
        self.progress_card.setStyleSheet(f"""
            QFrame {{
                background-color: {p.surface};
                border: 1px solid {p.border};
                border-radius: {Radius.LG}px;
            }}
        """)
        self.progress_label.setStyleSheet(f"color: {p.text_primary}; background: transparent;")
        self.product_table.setStyleSheet(get_common_table_qss())
        self.cs_table.setStyleSheet(get_common_table_qss())
        self.knowledge_summary_pill.update_theme()

    def showEvent(self, event):
        super().showEvent(event)
        self._load_shops()


__all__ = ['KnowledgeUI', 'SyncWorker', 'ProductDetailDialog', 'CsAddEditDialog']
