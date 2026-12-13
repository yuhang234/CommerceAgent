# 关键词管理界面

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QWidget, QLabel,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
    QInputDialog, QMessageBox, QStyledItemDelegate, QStyle,
    QDialog,
)
from PyQt6.QtGui import QFont, QPainter, QBrush, QColor, QPen
from qfluentwidgets import (
    CaptionLabel, PrimaryPushButton, PushButton, SearchLineEdit,
    FluentIcon as FIF, TableWidget, InfoBar, InfoBarPosition,
    IconWidget, LineEdit, TextEdit, StrongBodyLabel,
)
from service.keyword_service import keyword_service
from ui.theme import (
    get_palette, Radius, Spacing, FontSize, FontWeight,
    get_common_table_qss, get_toolbar_card_qss, get_dialog_qss, to_qcolor,
)
from ui.components import PageHeader, OverviewStrip, EmptyStateWidget


class KeywordChipDelegate(QStyledItemDelegate):
    """关键词以现代化 Chip/Pill 标签形式绘制"""

    def paint(self, painter: QPainter, option, index):
        if index.column() == 1:
            text = index.data(Qt.ItemDataRole.DisplayRole)
            if not text:
                return

            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            p = get_palette()
            rect = option.rect

            font = QFont("Microsoft YaHei UI", FontSize.BODY_SM, FontWeight.MEDIUM)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            text_width = metrics.horizontalAdvance(text)
            chip_width = min(max(text_width + 24, 56), max(rect.width() - Spacing.LG, 64))
            chip_height = 26

            chip_x = rect.x() + Spacing.SM
            chip_y = rect.y() + (rect.height() - chip_height) // 2

            is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
            bg_color = QColor(p.accent_subtle if is_selected else p.surface_2)
            border_color = QColor(p.accent if is_selected else p.border)

            painter.setPen(QPen(border_color, 1))
            painter.setBrush(QBrush(bg_color))
            painter.drawRoundedRect(chip_x, chip_y, chip_width, chip_height, Radius.FULL, Radius.FULL)

            text_color = QColor(p.accent if is_selected else p.text_primary)
            painter.setPen(text_color)
            elided = metrics.elidedText(text, Qt.TextElideMode.ElideRight, chip_width - 16)
            painter.drawText(
                chip_x, chip_y, chip_width, chip_height,
                Qt.AlignmentFlag.AlignCenter, elided
            )

            painter.restore()
        else:
            super().paint(painter, option, index)


class KeywordTableWidget(TableWidget):
    """关键词表格组件"""

    edit_clicked = pyqtSignal(str)
    delete_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupTable()

    def setupTable(self):
        """设置表格"""
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(['序号', '关键词', '匹配规则', '操作'])

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.verticalHeader().setVisible(False)
        self.setStyleSheet(get_common_table_qss())

        self.setItemDelegateForColumn(1, KeywordChipDelegate(self))

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 68)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(2, 160)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(3, 180)
        self.verticalHeader().setDefaultSectionSize(44)

    def update_theme(self):
        self.setStyleSheet(get_common_table_qss())
        p = get_palette()
        for row in range(self.rowCount()):
            idx_item = self.item(row, 0)
            if idx_item:
                idx_item.setForeground(to_qcolor(p.text_secondary))
            rule_item = self.item(row, 2)
            if rule_item:
                rule_item.setForeground(to_qcolor(p.text_secondary))
        self.viewport().update()

    def addKeyword(self, keyword: str):
        """添加关键词到表格"""
        p = get_palette()
        row = self.rowCount()
        self.insertRow(row)

        idx_item = QTableWidgetItem(f"{row + 1:02d}")
        idx_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        idx_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        idx_item.setForeground(to_qcolor(p.text_secondary))
        self.setItem(row, 0, idx_item)

        keyword_item = QTableWidgetItem(keyword)
        keyword_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 1, keyword_item)

        rule_item = QTableWidgetItem("包含匹配 · 转人工")
        rule_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        rule_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        rule_item.setForeground(to_qcolor(p.text_secondary))
        self.setItem(row, 2, rule_item)

        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(4, 2, 4, 2)
        action_layout.setSpacing(Spacing.XS)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        edit_btn = PushButton("编辑")
        edit_btn.setIcon(FIF.EDIT)
        edit_btn.setFixedHeight(28)
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(keyword))

        delete_btn = PushButton("删除")
        delete_btn.setIcon(FIF.DELETE)
        delete_btn.setFixedHeight(28)
        delete_btn.clicked.connect(lambda: self.delete_clicked.emit(keyword))

        action_layout.addWidget(edit_btn)
        action_layout.addWidget(delete_btn)
        self.setCellWidget(row, 3, action_widget)

    def clearTable(self):
        self.setRowCount(0)


class KeywordManagerWidget(QFrame):
    """关键词管理主界面"""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.keywords_data = []
        self._filter_keyword = ""
        self.setupUI()
        self.loadKeywordsFromDB()

    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 统一 PageHeader
        self.header = PageHeader(
            title="关键词",
            subtitle="配置触发转人工或优先处理的敏感词与意图关键词",
            parent=self,
        )

        # 搜索过滤框
        self.search_edit = SearchLineEdit(self)
        self.search_edit.setPlaceholderText("快速搜索关键词...")
        self.search_edit.setFixedWidth(210)
        self.search_edit.setFixedHeight(32)
        self.search_edit.textChanged.connect(self._on_search_changed)

        self.import_btn = PushButton("批量导入", self)
        self.import_btn.setIcon(FIF.FOLDER_ADD)
        self.import_btn.setFixedHeight(32)

        self.add_btn = PrimaryPushButton("添加关键词", self)
        self.add_btn.setIcon(FIF.ADD)
        self.add_btn.setFixedHeight(32)

        self.header.add_action_widget(self.search_edit)
        self.header.add_action_widget(self.import_btn)
        self.header.add_action_widget(self.add_btn)

        # 概览统计条（全部来自真实关键词数据）
        self.overview_strip = OverviewStrip(parent=self)
        self.overview_strip.add_stat("关键词总数", "0", "text_primary", icon=FIF.EDIT)
        self.overview_strip.add_stat("当前显示", "0", "accent", icon=FIF.SEARCH)
        self.overview_strip.add_stat("匹配方式", "包含匹配", "info", icon=FIF.INFO)

        # 规则说明条
        self.rule_banner = QFrame(self)
        self.rule_banner.setObjectName("ToolbarCard")
        banner_layout = QHBoxLayout(self.rule_banner)
        banner_layout.setContentsMargins(Spacing.MD, Spacing.XS, Spacing.MD, Spacing.XS)
        banner_layout.setSpacing(Spacing.SM)

        self.banner_icon = IconWidget(FIF.INFO, self.rule_banner)
        self.banner_icon.setFixedSize(16, 16)
        self.banner_text = QLabel(
            "匹配机制：买家消息包含以下任意关键词（不区分大小写）时，将自动跳过 AI 回复并转接人工客服。",
            self.rule_banner,
        )
        self.banner_text.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_SM))
        self.banner_text.setWordWrap(True)
        banner_layout.addWidget(self.banner_icon)
        banner_layout.addWidget(self.banner_text, 1)

        # 兼容性统计标签
        self.stats_label = CaptionLabel("共 0 个关键词", self)
        self.stats_label.setVisible(False)

        # 表格
        self.table_widget = KeywordTableWidget(self)
        self.table_widget.edit_clicked.connect(self.onEditKeyword)
        self.table_widget.delete_clicked.connect(self.onDeleteKeyword)

        # 空状态提示
        self.empty_state = EmptyStateWidget(
            icon=FIF.EDIT,
            title="暂无任何关键词",
            description="您可以添加常用关键词，或一键导入系统推荐的标准客服关键词。",
            button_text="填充示例关键词",
            on_button_click=self.initializeSampleKeywords,
            parent=self,
        )
        self.empty_state.setVisible(False)

        main_layout.addWidget(self.header)
        main_layout.addWidget(self.overview_strip)
        main_layout.addWidget(self.rule_banner)
        main_layout.addWidget(self.empty_state, 1)
        main_layout.addWidget(self.table_widget, 1)

        self.add_btn.clicked.connect(self.onAddKeyword)
        self.import_btn.clicked.connect(self.onImportKeywords)

        self.setObjectName("关键词管理")
        self.update_theme()

    def update_theme(self):
        p = get_palette()
        self.rule_banner.setStyleSheet(get_toolbar_card_qss())
        self.banner_text.setStyleSheet(f"color: {p.text_secondary}; background: transparent;")
        try:
            self.banner_icon.setIcon(FIF.INFO.icon(color=to_qcolor(p.accent)))
        except Exception:
            pass
        self.table_widget.update_theme()

    def createHeaderWidget(self):
        """兼容保留原接口"""
        return self.header

    def _on_search_changed(self, text: str):
        self._filter_keyword = text.strip().lower()
        self.refreshKeywordList()

    def loadKeywordsFromDB(self):
        """从数据库加载关键词数据"""
        try:
            keywords = keyword_service.get_all_keywords()
            self.keywords_data = [{"keyword": kw["keyword"]} for kw in keywords]

            if not self.keywords_data:
                self.initializeSampleKeywords()

            self.refreshKeywordList()
        except Exception as e:
            print(f"加载关键词失败: {e}")
            self.initializeSampleKeywords()

    def initializeSampleKeywords(self):
        """初始化示例关键词到数据库"""
        sample_keywords = [
            "转人工", "人工客服", "真人", "客服", "人工", "工单", "好评",
            "取消订单", "改地址", "转售后客服", "转售后", "返现", "过敏",
            "退款", "没有效果", "骗人", "投诉", "纠纷", "开发票", "开票",
            "烂", "取消", "备注"
        ]

        for keyword in sample_keywords:
            if keyword_service.add_keyword(keyword):
                self.keywords_data.append({"keyword": keyword})

        self._reload_runtime_keywords()
        self.refreshKeywordList()

    def refreshKeywordList(self):
        """刷新关键词列表"""
        self.table_widget.clearTable()

        filtered = [
            item for item in self.keywords_data
            if not self._filter_keyword or self._filter_keyword in item["keyword"].lower()
        ]

        has_items = len(filtered) > 0
        if not self.keywords_data:
            self.empty_state.title_label.setText("暂无任何关键词")
            if hasattr(self.empty_state, "desc_label"):
                self.empty_state.desc_label.setText("您可以添加常用关键词，或一键导入系统推荐的标准客服关键词。")
            if hasattr(self.empty_state, "action_btn"):
                self.empty_state.action_btn.setVisible(True)
        elif not filtered:
            self.empty_state.title_label.setText("未找到匹配关键词")
            if hasattr(self.empty_state, "desc_label"):
                self.empty_state.desc_label.setText("请尝试修改搜索关键词。")
            if hasattr(self.empty_state, "action_btn"):
                self.empty_state.action_btn.setVisible(False)

        self.empty_state.setVisible(not has_items)
        self.table_widget.setVisible(has_items)

        for keyword_data in filtered:
            self.table_widget.addKeyword(keyword_data["keyword"])

        self.updateStats()

    def updateStats(self):
        """更新统计信息（基于真实关键词列表与当前过滤结果）"""
        total_count = len(self.keywords_data)
        visible_count = len([
            item for item in self.keywords_data
            if not self._filter_keyword or self._filter_keyword in item["keyword"].lower()
        ])
        self.overview_strip.set_stat_value("关键词总数", str(total_count))
        self.overview_strip.set_stat_value("当前显示", str(visible_count))
        self.stats_label.setText(f"共 {total_count} 个关键词")

    @staticmethod
    def _reload_runtime_keywords():
        try:
            from Message import reload_keywords
            reload_keywords()
        except Exception:
            pass

    def _prompt_single_keyword(self, title: str, prompt: str, initial: str = "") -> tuple[str, bool]:
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setStyleSheet(get_dialog_qss())
        dialog.resize(400, 160)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.MD)

        lbl = StrongBodyLabel(prompt, dialog)
        edit = LineEdit(dialog)
        edit.setText(initial)
        edit.setFixedHeight(32)
        edit.setPlaceholderText("例如：退款、开发票、人工客服")
        edit.selectAll()

        btns = QHBoxLayout()
        btns.setSpacing(Spacing.SM)
        cancel_btn = PushButton("取消", dialog)
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(dialog.reject)
        ok_btn = PrimaryPushButton("确定", dialog)
        ok_btn.setFixedHeight(32)
        ok_btn.clicked.connect(dialog.accept)
        btns.addStretch()
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)

        layout.addWidget(lbl)
        layout.addWidget(edit)
        layout.addLayout(btns)
        ok = dialog.exec() == QDialog.DialogCode.Accepted
        return edit.text(), ok

    def onEditKeyword(self, keyword: str):
        text, ok = self._prompt_single_keyword('编辑关键词', '请修改关键词:', initial=keyword)

        if ok and text.strip():
            new_keyword = text.strip()
            if new_keyword == keyword:
                return

            if self.updateKeyword(keyword, new_keyword):
                InfoBar.success(
                    title="修改成功",
                    content=f'"{keyword}" -> "{new_keyword}"',
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self,
                )
            else:
                QMessageBox.warning(self, '失败', f'关键词修改失败!\n新关键词 "{new_keyword}" 可能已存在或为空')

    def onDeleteKeyword(self, keyword: str):
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定要删除关键词 "{keyword}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                if keyword_service.delete_keyword(keyword):
                    self.keywords_data = [k for k in self.keywords_data if k["keyword"] != keyword]
                    self._reload_runtime_keywords()
                    self.refreshKeywordList()
                    InfoBar.success(
                        title="删除成功",
                        content=f'关键词 "{keyword}" 已删除',
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self,
                    )
                else:
                    QMessageBox.warning(self, '失败', f'删除关键词 "{keyword}" 失败!')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除关键词时出错: {str(e)}')

    def addKeyword(self, keyword: str):
        try:
            if not keyword.strip():
                return False

            if keyword_service.add_keyword(keyword.strip()):
                self.keywords_data.append({"keyword": keyword.strip()})
                self._reload_runtime_keywords()
                self.refreshKeywordList()
                return True
            else:
                return False
        except Exception as e:
            print(f"添加关键词出错: {e}")
            return False

    def removeKeyword(self, keyword: str):
        try:
            if keyword_service.delete_keyword(keyword):
                self.keywords_data = [k for k in self.keywords_data if k["keyword"] != keyword]
                self._reload_runtime_keywords()
                self.refreshKeywordList()
                return True
            else:
                return False
        except Exception as e:
            print(f"移除关键词出错: {e}")
            return False

    def updateKeyword(self, old_keyword: str, new_keyword: str):
        try:
            if not new_keyword.strip():
                return False

            if old_keyword == new_keyword.strip():
                return True

            if keyword_service.update_keyword(old_keyword, new_keyword.strip()):
                for i, kw_data in enumerate(self.keywords_data):
                    if kw_data["keyword"] == old_keyword:
                        self.keywords_data[i]["keyword"] = new_keyword.strip()
                        break

                self._reload_runtime_keywords()
                self.refreshKeywordList()
                return True
            else:
                return False
        except Exception as e:
            print(f"更新关键词出错: {e}")
            return False

    def reloadKeywords(self):
        self.loadKeywordsFromDB()

    def onAddKeyword(self):
        text, ok = self._prompt_single_keyword('添加关键词', '请输入关键词:')
        if ok and text.strip():
            if self.addKeyword(text.strip()):
                InfoBar.success(
                    title="添加成功",
                    content=f'关键词 "{text.strip()}" 已生效',
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self,
                )
            else:
                QMessageBox.warning(self, '失败', f'关键词 "{text.strip()}" 添加失败，可能已存在!')

    def onImportKeywords(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("批量导入关键词")
        dialog.setStyleSheet(get_dialog_qss())
        dialog.resize(460, 340)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.MD)

        lbl = StrongBodyLabel("请输入关键词（每行一个，空行自动忽略）:", dialog)
        editor = TextEdit(dialog)
        editor.setPlaceholderText("退款\n投诉\n开发票")

        btns = QHBoxLayout()
        btns.setSpacing(Spacing.SM)
        cancel_btn = PushButton("取消", dialog)
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(dialog.reject)
        ok_btn = PrimaryPushButton("开始导入", dialog)
        ok_btn.setFixedHeight(32)
        ok_btn.clicked.connect(dialog.accept)
        btns.addStretch()
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)

        layout.addWidget(lbl)
        layout.addWidget(editor, 1)
        layout.addLayout(btns)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            text = editor.toPlainText()
            if text.strip():
                keywords = [line.strip() for line in text.split('\n') if line.strip()]
                success_count = 0
                duplicate_count = 0

                for keyword in keywords:
                    if self.addKeyword(keyword):
                        success_count += 1
                    else:
                        duplicate_count += 1

                message = f'导入完成!\n成功: {success_count} 个\n重复/失败: {duplicate_count} 个'
                QMessageBox.information(self, '导入结果', message)


__all__ = ['KeywordTableWidget', 'KeywordManagerWidget', 'KeywordChipDelegate']
