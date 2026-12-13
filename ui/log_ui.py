#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
日志管理界面
"""

import os
import sys
from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import deque
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QAbstractTableModel, QModelIndex
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QWidget,
    QTextEdit, QFileDialog, QMessageBox, QDialog,
    QTableView, QHeaderView, QApplication,
    QStyledItemDelegate, QStyleOptionViewItem, QLabel
)
from PyQt6.QtGui import QFont, QTextCursor, QColor, QTextCharFormat, QBrush, QPainter, QPen
from qfluentwidgets import (
    CardWidget, SubtitleLabel, CaptionLabel, BodyLabel,
    PrimaryPushButton, PushButton, StrongBodyLabel,
    ComboBox, LineEdit, SearchLineEdit, ScrollArea, FluentIcon as FIF,
    InfoBar, InfoBarPosition, ToolButton, CheckBox, TextEdit
)
from utils.logger_loguru import get_logger, logger, UILogHandler
from ui.theme import (
    to_qcolor, get_palette, Radius, Spacing, FontSize, FontWeight,
    qss_for, get_toolbar_card_qss, get_dialog_qss,
)
from ui.components import PageHeader, EmptyStateWidget, StatusPill


class LogHandler:
    """兼容性LogHandler类 - 实际使用UILogHandler"""

    def __init__(self, signal_emitter):
        self.ui_handler = UILogHandler()
        self.ui_handler.log_received.connect(signal_emitter.log_received)
        self.signal_emitter = signal_emitter
        self._installed = False
        self.level = "DEBUG"

    def emit(self, record):
        pass

    def install(self):
        if not self._installed:
            self.ui_handler.install()
            self._installed = True

    def uninstall(self):
        if self._installed:
            self.ui_handler.uninstall()
            self._installed = False

    def setLevel(self, level):
        self.level = level

    def setFormatter(self, formatter):
        pass


class LogSignalEmitter(QWidget):
    """日志信号发射器"""
    log_received = pyqtSignal(str, str, object)


class UILogManager:
    """UI日志管理器 - 适配loguru的日志处理器"""
    _instance = None
    _handlers = []

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def add_handler(self, handler):
        self._handlers.append(handler)
        if hasattr(handler, 'install'):
            handler.install()

    def remove_handler(self, handler):
        if handler in self._handlers:
            self._handlers.remove(handler)
        if hasattr(handler, 'uninstall'):
            handler.uninstall()


class LogItem:
    """日志项数据结构"""
    def __init__(self, level: str, message: str, record):
        self.level = level
        self.message = message
        self.record = record
        self.formatted_text = ""
        self.timestamp = ""
        self.module = ""
        self.file_info = ""
        self._format_log_record()

    def _format_log_record(self):
        try:
            if isinstance(self.record, dict):
                record_data = self.record
                time_obj = record_data.get('time', datetime.now())
                if hasattr(time_obj, 'strftime'):
                    self.timestamp = time_obj.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
                file_info = record_data.get('file', {})
                filename = getattr(file_info, 'name', 'unknown') if hasattr(file_info, 'name') else str(file_info.get('name', 'unknown'))
                function = record_data.get('function', '')
                line = record_data.get('line', '')
                self.file_info = f"{filename}:{function}:{line}" if all([filename, function, line]) else filename
                self.module = record_data.get('extra', {}).get('module', record_data.get('name', ''))
            else:
                time_obj = getattr(self.record, 'created', datetime.now())
                self.timestamp = time_obj.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
                filename = os.path.basename(getattr(self.record, 'filename', 'unknown'))
                function = getattr(self.record, 'funcName', '')
                line = getattr(self.record, 'lineno', '')
                self.file_info = f"{filename}:{function}:{line}" if all([filename, function, line]) else filename
                self.module = getattr(self.record, 'module', getattr(self.record, 'name', 'unknown'))

            self.formatted_text = f"{self.timestamp} | {self.level:8} | {self.file_info} - {self.message}"
        except Exception:
            time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.formatted_text = f"{time_str} | {self.level:8} | - {self.message}"


class LogModel(QAbstractTableModel):
    """日志数据模型"""

    TimestampRole = Qt.ItemDataRole.UserRole + 1
    LevelRole = Qt.ItemDataRole.UserRole + 2
    MessageRole = Qt.ItemDataRole.UserRole + 3
    ModuleRole = Qt.ItemDataRole.UserRole + 4
    FileInfoRole = Qt.ItemDataRole.UserRole + 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logs = deque(maxlen=10000)
        self._filtered_logs = []
        self._headers = ["时间", "级别", "模块", "文件", "消息"]

    def rowCount(self, parent=QModelIndex()):
        return len(self._filtered_logs)

    def columnCount(self, parent=QModelIndex()):
        return len(self._headers)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._filtered_logs):
            return None

        log_item = self._filtered_logs[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return log_item.timestamp
            elif col == 1:
                return log_item.level
            elif col == 2:
                return log_item.module
            elif col == 3:
                return log_item.file_info
            elif col == 4:
                return log_item.message
        elif role == Qt.ItemDataRole.ToolTipRole:
            return log_item.formatted_text
        elif role == self.TimestampRole:
            return log_item.timestamp
        elif role == self.LevelRole:
            return log_item.level
        elif role == self.MessageRole:
            return log_item.message
        elif role == self.ModuleRole:
            return log_item.module
        elif role == self.FileInfoRole:
            return log_item.file_info
        elif role == Qt.ItemDataRole.ForegroundRole:
            p = get_palette()
            level_colors = {
                'DEBUG': QColor(p.text_tertiary),
                'INFO': QColor(p.info),
                'WARNING': QColor(p.warning),
                'ERROR': QColor(p.danger),
                'CRITICAL': QColor(p.danger)
            }
            return level_colors.get(log_item.level, QColor(p.text_primary))

        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self._headers[section]
        return None

    def add_log(self, level: str, message: str, record):
        log_item = LogItem(level, message, record)
        self._logs.append(log_item)

        passes = (not hasattr(self, '_filter') or self._filter is None) or self._filter(log_item)
        if passes:
            row = len(self._filtered_logs)
            self.beginInsertRows(QModelIndex(), row, row)
            self._filtered_logs.append(log_item)
            self.endInsertRows()

        if len(self._filtered_logs) > 1000:
            self.beginRemoveRows(QModelIndex(), 0, 0)
            self._filtered_logs.pop(0)
            self.endRemoveRows()

    def set_filter(self, filter_func=None):
        self._filter = filter_func
        self._filtered_logs = []

        if filter_func is None:
            self._filtered_logs = list(self._logs)
        else:
            for log_item in self._logs:
                if filter_func(log_item):
                    self._filtered_logs.append(log_item)

        self.layoutChanged.emit()

    def clear(self):
        self._logs.clear()
        self._filtered_logs.clear()
        self.layoutChanged.emit()


class LogTableDelegate(QStyledItemDelegate):
    """自定义日志表格项渲染器（级别小徽标 + 搜索高亮 + 等宽字体风格）"""

    # 级别 → (前景色令牌, 背景色令牌)
    LEVEL_TOKENS = {
        'DEBUG': ("text_tertiary", "surface_2"),
        'INFO': ("info", "info_bg"),
        'WARNING': ("warning", "warning_bg"),
        'ERROR': ("danger", "danger_bg"),
        'CRITICAL': ("danger", "danger_bg"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.highlight_text = ""

    def set_highlight(self, text: str):
        self.highlight_text = text.lower().strip()

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        p = get_palette()
        col = index.column()

        # 1. 搜索高亮绘制
        if self.highlight_text and col in (2, 3, 4):
            text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
            if self.highlight_text in text.lower():
                painter.save()
                highlight_brush = QBrush(QColor(p.accent_subtle))
                painter.fillRect(option.rect, highlight_brush)
                painter.restore()

        # 2. 级别徽标定制渲染 (Column 1)
        if col == 1:
            level = str(index.data(Qt.ItemDataRole.DisplayRole) or "INFO")
            fg_token, bg_token = self.LEVEL_TOKENS.get(level, ("text_tertiary", "surface_2"))
            fg_hex = getattr(p, fg_token, p.text_secondary)
            bg_rgba = getattr(p, bg_token, p.surface_2)

            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            rect = option.rect
            badge_w = 64
            badge_h = 20
            badge_x = rect.x() + (rect.width() - badge_w) // 2
            badge_y = rect.y() + (rect.height() - badge_h) // 2

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(to_qcolor(bg_rgba, p.surface_2)))
            painter.drawRoundedRect(badge_x, badge_y, badge_w, badge_h, Radius.SM, Radius.SM)

            font = QFont("Cascadia Mono, Consolas, monospace", 10, FontWeight.SEMIBOLD)
            painter.setFont(font)
            painter.setPen(to_qcolor(fg_hex, p.text_secondary))
            painter.drawText(
                badge_x, badge_y, badge_w, badge_h,
                Qt.AlignmentFlag.AlignCenter, level
            )
            painter.restore()
            return

        super().paint(painter, option, index)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex):
        size = super().sizeHint(option, index)
        size.setHeight(max(size.height(), 28))
        return size


class LogTableView(QTableView):
    """优化的日志表格视图"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModel(LogModel())
        self.setItemDelegate(LogTableDelegate())

        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(28)

        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)

        self.setColumnWidth(0, 195)  # 时间（完整显示 yyyy-MM-dd HH:mm:ss.fff）
        self.setColumnWidth(1, 88)   # 级别
        self.setColumnWidth(2, 155)  # 模块
        self.setColumnWidth(3, 220)  # 文件

        self.setStyleSheet(qss_for("log_table"))

    def update_theme(self):
        self.setStyleSheet(qss_for("log_table"))
        self.viewport().update()

    def set_highlight(self, text: str):
        delegate = self.itemDelegate()
        if isinstance(delegate, LogTableDelegate):
            delegate.set_highlight(text)
            self.viewport().update()


class LogDisplayWidget(QWidget):
    """日志显示组件容器"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all_logs = deque(maxlen=10000)
        self.auto_scroll = True
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.log_table = LogTableView(self)

        # 空状态占位
        self.empty_state = EmptyStateWidget(
            icon=FIF.HISTORY,
            title="暂无日志记录",
            description="系统启动后的所有后台任务、渠道连接与回复日志将实时展示在此。",
            parent=self,
        )
        self.empty_state.setVisible(False)

        layout.addWidget(self.empty_state)
        layout.addWidget(self.log_table, 1)

    def append_log(self, level: str, message: str, record):
        log_item = (level, message, record)
        self.all_logs.append(log_item)

        if self.empty_state.isVisible():
            self.empty_state.setVisible(False)
            self.log_table.setVisible(True)

        self.log_table.model().add_log(level, message, record)

        if self.auto_scroll:
            self.scroll_to_bottom()

    def scroll_to_bottom(self):
        model = self.log_table.model()
        if model.rowCount() > 0:
            last_index = model.index(model.rowCount() - 1, 0)
            self.log_table.scrollTo(last_index, QTableView.ScrollHint.PositionAtBottom)

    def clear_all(self):
        self.all_logs.clear()
        self.log_table.model().clear()
        self.empty_state.setVisible(True)
        self.log_table.setVisible(False)

    def set_filter(self, filter_dict):
        self.auto_scroll = filter_dict.get('auto_scroll', True)
        level_filter = filter_dict.get('level', '全部')

        def filter_func(log_item):
            if level_filter != '全部' and level_filter != log_item.level:
                return False
            search_text = filter_dict.get('search', '').strip()
            if search_text and search_text.lower() not in log_item.formatted_text.lower():
                return False
            return True

        model = self.log_table.model()
        model.clear()

        for level, message, record in self.all_logs:
            model.add_log(level, message, record)

        model.set_filter(filter_func)

        has_logs = model.rowCount() > 0 or len(self.all_logs) > 0
        self.empty_state.setVisible(not has_logs)
        self.log_table.setVisible(has_logs)

        search_text = filter_dict.get('search', '').strip()
        self.log_table.set_highlight(search_text if search_text else "")


class LogFilterWidget(QWidget):
    """日志过滤控制组件 (紧凑横向工具条)"""

    filter_changed = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUI()
        self.connectSignals()

    def setupUI(self):
        p = get_palette()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.SM)

        level_label = CaptionLabel("级别:")
        level_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.level_label = level_label

        self.level_combo = ComboBox()
        self.level_combo.addItems(["全部", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        self.level_combo.setCurrentText("全部")
        self.level_combo.setFixedWidth(110)
        self.level_combo.setFixedHeight(32)

        self.search_edit = SearchLineEdit()
        self.search_edit.setPlaceholderText("过滤日志内容...")
        self.search_edit.setFixedWidth(200)
        self.search_edit.setFixedHeight(32)

        self.auto_scroll_check = CheckBox("自动滚动")
        self.auto_scroll_check.setChecked(True)

        layout.addWidget(level_label)
        layout.addWidget(self.level_combo)
        layout.addWidget(self.search_edit)
        layout.addWidget(self.auto_scroll_check)

    def update_theme(self):
        p = get_palette()
        self.level_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")

    def connectSignals(self):
        self.level_combo.currentTextChanged.connect(self.emit_filter_changed)
        self.search_edit.textChanged.connect(self.emit_filter_changed)
        self.auto_scroll_check.stateChanged.connect(self.emit_filter_changed)

    def emit_filter_changed(self):
        filter_dict = {
            'level': self.level_combo.currentText(),
            'search': self.search_edit.text(),
            'auto_scroll': self.auto_scroll_check.isChecked()
        }
        self.filter_changed.emit(filter_dict)


class LogControlWidget(QWidget):
    """日志控制组件 (清空/导出紧凑操作条)"""

    clear_logs = pyqtSignal()
    export_logs = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.export_format = "txt"
        self.setupUI()
        self.connectSignals()

    def setupUI(self):
        p = get_palette()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.SM)

        format_label = CaptionLabel("格式:")
        format_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.format_label = format_label

        self.format_combo = ComboBox()
        self.format_combo.addItems(["TXT", "JSON", "CSV"])
        self.format_combo.setFixedWidth(80)
        self.format_combo.setFixedHeight(32)
        self.format_combo.setCurrentText("TXT")

        self.clear_btn = PushButton("清空")
        self.clear_btn.setIcon(FIF.DELETE)
        self.clear_btn.setFixedHeight(32)

        self.export_btn = PrimaryPushButton("导出")
        self.export_btn.setIcon(FIF.SAVE)
        self.export_btn.setFixedHeight(32)

        layout.addWidget(format_label)
        layout.addWidget(self.format_combo)
        layout.addWidget(self.clear_btn)
        layout.addWidget(self.export_btn)

    def update_theme(self):
        p = get_palette()
        self.format_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")

    def connectSignals(self):
        self.clear_btn.clicked.connect(self.clear_logs.emit)
        self.export_btn.clicked.connect(self.export_logs.emit)
        self.format_combo.currentTextChanged.connect(self.set_export_format)

    def set_export_format(self, format):
        self.export_format = format.lower()

    def get_export_format(self):
        return self.export_format


class LogUI(QFrame):
    """日志管理界面"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger()
        self.setObjectName('log-ui')

        self.setupUI()
        self.setupLogHandler()
        self.connectSignals()

    def setupUI(self):
        """设置UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 统一 PageHeader
        self.header = PageHeader(
            title="运行日志",
            subtitle="实时捕获服务运行日志、网络状态与异常报告（双击任意行查看完整内容）",
            parent=self,
        )
        self.log_count_pill = StatusPill("0 条日志", self)
        self.header.add_action_widget(self.log_count_pill)

        # 顶部工具条卡片（合并 Filter 与 Control 为一行紧凑布局）
        self.toolbar_card = QFrame(self)
        self.toolbar_card.setObjectName("ToolbarCard")
        self.toolbar_card.setStyleSheet(get_toolbar_card_qss())
        toolbar = QHBoxLayout(self.toolbar_card)
        toolbar.setContentsMargins(Spacing.MD, Spacing.XS, Spacing.MD, Spacing.XS)
        toolbar.setSpacing(Spacing.MD)

        self.filter_widget = LogFilterWidget(self.toolbar_card)
        self.control_widget = LogControlWidget(self.toolbar_card)

        toolbar.addWidget(self.filter_widget)
        toolbar.addStretch()
        toolbar.addWidget(self.control_widget)

        # 日志表格显示容器
        self.log_display = LogDisplayWidget(self)
        self.log_display.log_table.doubleClicked.connect(self._on_row_double_clicked)

        main_layout.addWidget(self.header)
        main_layout.addWidget(self.toolbar_card)
        main_layout.addWidget(self.log_display, 1)

    def _update_log_stats(self):
        if not hasattr(self, "log_count_pill"):
            return
        model = self.log_display.log_table.model()
        total = model.rowCount()
        err_count = sum(
            1 for item in model._filtered_logs
            if item.level in ("ERROR", "CRITICAL")
        )
        if err_count > 0:
            self.log_count_pill.set_status(f"{total} 条 · {err_count} 错误", "danger")
        else:
            self.log_count_pill.set_status(f"{total} 条日志", "info")

    def _on_row_double_clicked(self, index: QModelIndex):
        if not index.isValid():
            return
        model = self.log_display.log_table.model()
        if index.row() >= len(model._filtered_logs):
            return
        item = model._filtered_logs[index.row()]
        p = get_palette()
        dialog = QDialog(self)
        dialog.setWindowTitle("日志详情")
        dialog.setStyleSheet(get_dialog_qss())
        dialog.resize(620, 400)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        layout.setSpacing(Spacing.SM)

        meta = CaptionLabel(
            f"时间: {item.timestamp}  |  级别: {item.level}  |  模块: {item.module}  |  位置: {item.file_info}",
            dialog,
        )
        meta.setWordWrap(True)
        meta.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

        viewer = TextEdit(dialog)
        viewer.setReadOnly(True)
        viewer.setPlainText(item.message)

        btns = QHBoxLayout()
        close_btn = PrimaryPushButton("关闭", dialog)
        close_btn.setFixedHeight(32)
        close_btn.clicked.connect(dialog.accept)
        btns.addStretch()
        btns.addWidget(close_btn)

        layout.addWidget(meta)
        layout.addWidget(viewer, 1)
        layout.addLayout(btns)
        dialog.exec()

    def update_theme(self):
        self.toolbar_card.setStyleSheet(get_toolbar_card_qss())
        self.filter_widget.update_theme()
        self.control_widget.update_theme()
        self.log_display.log_table.update_theme()
        self.log_count_pill.update_theme()

    def setupLogHandler(self):
        self.signal_emitter = LogSignalEmitter(self)
        self.log_handler = LogHandler(self.signal_emitter)
        self.log_handler.setLevel("DEBUG")
        self.log_handler.setFormatter(None)

        self.signal_emitter.log_received.connect(
            self.handle_log_received,
            Qt.ConnectionType.QueuedConnection
        )

        self.ui_log_manager = UILogManager()
        self.ui_log_manager.add_handler(self.log_handler)

    def connectSignals(self):
        self.filter_widget.filter_changed.connect(self.apply_filter)
        self.control_widget.clear_logs.connect(self.clear_logs)
        self.control_widget.export_logs.connect(self.export_logs)

    def handle_log_received(self, level: str, message: str, record):
        self.log_display.append_log(level, message, record)
        self._update_log_stats()

    def apply_filter(self, filter_dict: dict):
        self.log_display.set_filter(filter_dict)
        self._update_log_stats()

    def clear_logs(self):
        reply = QMessageBox.question(
            self,
            "确认清空",
            "确定要清空所有日志记录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.log_display.clear_all()
            self._update_log_stats()
            InfoBar.success(
                title="清空成功",
                content="所有运行日志已清空",
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def export_logs(self):
        format = self.control_widget.get_export_format()

        if format == "json":
            file_filter = "JSON文件 (*.json);;所有文件 (*.*)"
            default_name = f"logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        elif format == "csv":
            file_filter = "CSV文件 (*.csv);;所有文件 (*.*)"
            default_name = f"logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        else:
            file_filter = "文本文件 (*.txt);;所有文件 (*.*)"
            default_name = f"logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出日志",
            default_name,
            file_filter
        )

        if file_path:
            try:
                if format == "json":
                    self._export_json(file_path)
                elif format == "csv":
                    self._export_csv(file_path)
                else:
                    self._export_txt(file_path)

                InfoBar.success(
                    title="导出成功",
                    content=f"日志已导出到: {file_path}",
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
            except Exception as e:
                QMessageBox.critical(self, "导出失败", f"导出日志失败：{str(e)}")

    def _export_txt(self, file_path: str):
        with open(file_path, 'w', encoding='utf-8') as f:
            model = self.log_display.log_table.model()
            for log_item in model._filtered_logs:
                formatted_log = f"{log_item.timestamp} | {log_item.level:8} | {log_item.file_info} - {log_item.message}"
                f.write(formatted_log + '\n')

    def _export_json(self, file_path: str):
        import json
        logs = []
        model = self.log_display.log_table.model()
        for log_item in model._filtered_logs:
            log_data = {
                'timestamp': log_item.timestamp,
                'level': log_item.level,
                'module': log_item.module,
                'message': log_item.message,
                'file_info': log_item.file_info
            }
            logs.append(log_data)

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)

    def _export_csv(self, file_path: str):
        import csv
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['时间', '级别', '模块', '文件', '消息'])
            model = self.log_display.log_table.model()
            for log_item in model._filtered_logs:
                writer.writerow([
                    log_item.timestamp,
                    log_item.level,
                    log_item.module,
                    log_item.file_info,
                    log_item.message
                ])

    def closeEvent(self, event):
        self.ui_log_manager.remove_handler(self.log_handler)
        super().closeEvent(event)


__all__ = [
    'LogUI', 'LogModel', 'LogTableView', 'LogDisplayWidget',
    'LogFilterWidget', 'LogControlWidget', 'UILogManager',
    'LogItem', 'LogTableDelegate', 'LogHandler', 'LogSignalEmitter'
]
