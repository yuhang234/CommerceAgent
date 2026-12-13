# 设置界面

import json
import os
from PyQt6.QtCore import Qt, pyqtSignal, QTime, QSettings
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QWidget, QLabel,
    QFormLayout, QGridLayout, QMessageBox
)
from PyQt6.QtGui import QFont
from qfluentwidgets import (
    CardWidget, SubtitleLabel, CaptionLabel, BodyLabel,
    PrimaryPushButton, PushButton, StrongBodyLabel,
    LineEdit, ComboBox, ScrollArea, FluentIcon as FIF,
    InfoBar, InfoBarPosition, TextEdit, PasswordLineEdit,
    TimePicker, ToolButton, SwitchButton, setTheme, Theme, qconfig, isDarkTheme
)
from utils.logger_loguru import get_logger
from config import config, config_base
from utils.llm_provider import (
    CapabilityState,
    ProfileValidationError,
    build_llm_profile,
    capability_confirmation_for,
    provider_choices,
    provider_spec,
    resolve_tool_capability,
    requires_tool_trust_confirmation,
)
from ui.theme import (
    get_palette, Radius, Spacing, FontSize, FontWeight,
    refresh_all, get_scroll_area_qss
)
from ui.components import PageHeader


class AppearanceCard(CardWidget):
    """外观与个性化设置卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = QSettings("CommerceAgent", "UI")
        self.setupUI()
        self.loadSettings()

    def setupUI(self):
        p = get_palette()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        title_label = StrongBodyLabel("外观与主题")
        title_label.setFont(QFont("Microsoft YaHei UI", FontSize.SUBTITLE, FontWeight.SEMIBOLD))
        layout.addWidget(title_label)

        form_layout = QFormLayout()
        form_layout.setSpacing(Spacing.SM)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        # 主题选择
        self.theme_combo = ComboBox()
        self.theme_combo.addItems(["跟随系统", "浅色模式", "深色模式"])
        self.theme_combo.setFixedWidth(240)
        self.theme_combo.setFixedHeight(32)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        form_layout.addRow("应用主题:", self.theme_combo)

        # 侧边栏模式
        self.sidebar_switch = SwitchButton("开启侧边栏自动折叠")
        self.sidebar_switch.checkedChanged.connect(self._on_sidebar_changed)
        form_layout.addRow("侧边栏紧凑模式:", self.sidebar_switch)

        layout.addLayout(form_layout)

        description_label = CaptionLabel(
            "支持根据操作系统自动切换深色/浅色高对比主题，并针对 Windows 11 高分屏自动适配缩放。"
        )
        description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self.description_label = description_label
        layout.addWidget(description_label)

    def update_theme(self):
        p = get_palette()
        self.description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

    def loadSettings(self):
        """回填已保存的偏好，不触发变更信号（避免启动时覆盖当前主题）"""
        theme_val = self.settings.value("theme", "AUTO")
        index = 1 if theme_val == "LIGHT" else 2 if theme_val == "DARK" else 0

        self.theme_combo.blockSignals(True)
        self.theme_combo.setCurrentIndex(index)
        self.theme_combo.blockSignals(False)

        compact_val = self.settings.value("compact_sidebar", "false") == "true"
        self.sidebar_switch.blockSignals(True)
        self.sidebar_switch.setChecked(compact_val)
        self.sidebar_switch.blockSignals(False)

    def _on_theme_changed(self, index: int):
        if index == 1:
            setTheme(Theme.LIGHT)
            self.settings.setValue("theme", "LIGHT")
        elif index == 2:
            setTheme(Theme.DARK)
            self.settings.setValue("theme", "DARK")
        else:
            setTheme(Theme.AUTO)
            self.settings.setValue("theme", "AUTO")
        win = self.window()
        if hasattr(win, "sync_theme_chrome"):
            win.sync_theme_chrome()
        else:
            refresh_all()

    def _on_sidebar_changed(self, checked: bool):
        """紧凑模式：真实收起/展开侧边导航（仅切换显示形态，不改任何业务）"""
        self.settings.setValue("compact_sidebar", "true" if checked else "false")
        win = self.window()
        nav = getattr(win, 'navigationInterface', None)
        if nav is None:
            return
        try:
            if checked:
                # NavigationInterface 只暴露 expand()，收起需操作 panel
                nav.panel.collapse()
            else:
                nav.expand(useAni=False)
        except Exception:
            pass


class LLMConfigCard(CardWidget):
    """Provider-aware LLM profile editor."""

    DEFAULT_MODELS = {
        "deepseek": "deepseek-chat",
        "volcengine": "doubao-seed-1-6-flash-250828",
        "openai_compatible": "",
        "kimi": "moonshot-v1-8k",
        "zhipu": "glm-4-flash",
        "qwen": "qwen-plus",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        self._profile_meta = {
            "endpoint_trust_mode": "default",
            "tool_policy": "enabled",
            "capability_confirmation": "",
            "tool_trust_confirmation": "",
        }
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        title_label = StrongBodyLabel("AI 模型网关配置")
        title_label.setFont(QFont("Microsoft YaHei UI", FontSize.SUBTITLE, FontWeight.SEMIBOLD))
        layout.addWidget(title_label)

        form_grid = QGridLayout()
        form_grid.setHorizontalSpacing(Spacing.MD)
        form_grid.setVerticalSpacing(Spacing.SM)
        form_grid.setColumnStretch(0, 1)
        form_grid.setColumnStretch(1, 1)

        def _field_label(text: str) -> CaptionLabel:
            lbl = CaptionLabel(text)
            lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
            self._field_labels.append(lbl)
            return lbl

        self._field_labels = []

        # Provider
        self.provider_combo = ComboBox()
        self.provider_combo.setFixedHeight(32)
        self.provider_combo.setAccessibleName("LLM provider")
        self._provider_values = []
        for provider_value, label in provider_choices():
            self.provider_combo.addItem(label)
            self._provider_values.append(provider_value)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)

        # 端点信任
        self.endpoint_trust_combo = ComboBox()
        self.endpoint_trust_combo.setFixedHeight(32)
        self.endpoint_trust_combo.setAccessibleName("LLM endpoint trust mode")
        self._endpoint_trust_values = ["default", "explicit", "local"]
        self.endpoint_trust_combo.addItems(
            ["供应商默认/远程 HTTPS", "自定义远程 HTTPS", "明确允许本地或私有端点"]
        )

        # API Base URL
        self.api_base_edit = LineEdit()
        self.api_base_edit.setFixedHeight(32)
        self.api_base_edit.setAccessibleName("LLM Base URL")

        # Model Name
        self.model_name_edit = LineEdit()
        self.model_name_edit.setFixedHeight(32)
        self.model_name_edit.setAccessibleName("LLM model name")

        # API Key
        self.api_key_edit = PasswordLineEdit()
        self.api_key_edit.setFixedHeight(32)
        self.api_key_edit.setAccessibleName("LLM API Key")
        self.api_key_edit.setPlaceholderText("输入您的 API Key")

        form_grid.addWidget(_field_label("模型供应商"), 0, 0)
        form_grid.addWidget(_field_label("端点信任模式"), 0, 1)
        form_grid.addWidget(self.provider_combo, 1, 0)
        form_grid.addWidget(self.endpoint_trust_combo, 1, 1)

        form_grid.addWidget(_field_label("API Base URL"), 2, 0)
        form_grid.addWidget(_field_label("模型名称"), 2, 1)
        form_grid.addWidget(self.api_base_edit, 3, 0)
        form_grid.addWidget(self.model_name_edit, 3, 1)

        form_grid.addWidget(_field_label("API Key"), 4, 0, 1, 2)
        form_grid.addWidget(self.api_key_edit, 5, 0, 1, 2)

        layout.addLayout(form_grid)

        action_row = QHBoxLayout()
        self.reset_provider_default_btn = PushButton("恢复供应商默认配置")
        self.reset_provider_default_btn.setFixedHeight(30)
        self.reset_provider_default_btn.clicked.connect(self.reset_to_provider_default)
        action_row.addWidget(self.reset_provider_default_btn)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.status_label = CaptionLabel("")
        self.status_label.setAccessibleName("LLM validation status")
        self.status_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        layout.addWidget(self.status_label)

        description_label = CaptionLabel(
            "配置大语言模型连接参数。支持 LiteLLM 标准路由；OpenAI-compatible 可无缝桥接本地模型或私有服务。"
        )
        description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self.description_label = description_label
        layout.addWidget(description_label)

    def update_theme(self):
        p = get_palette()
        for lbl in getattr(self, "_field_labels", []):
            lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self._on_provider_changed(self.provider_combo.currentIndex())

    def getConfig(self) -> dict:
        provider = self._provider_values[self.provider_combo.currentIndex()]
        return {
            "provider": provider,
            "api_base": self.api_base_edit.text().strip(),
            "endpoint_trust_mode": self._endpoint_trust_values[
                self.endpoint_trust_combo.currentIndex()
            ],
            "api_key": self.api_key_edit.text().strip(),
            "model_name": self.model_name_edit.text().strip(),
            **self._profile_meta,
        }

    def setConfig(self, config: dict):
        provider = str(config.get("provider", "openai_compatible"))
        if provider in self._provider_values:
            self.provider_combo.setCurrentIndex(self._provider_values.index(provider))
        self.api_base_edit.setText(config.get("api_base", ""))
        trust_mode = str(config.get("endpoint_trust_mode", "default"))
        if trust_mode in self._endpoint_trust_values:
            self.endpoint_trust_combo.setCurrentIndex(
                self._endpoint_trust_values.index(trust_mode)
            )
        self.api_key_edit.setText(config.get("api_key", ""))
        self.model_name_edit.setText(config.get("model_name", ""))
        for key in self._profile_meta:
            if key in config:
                self._profile_meta[key] = config[key]
        self._on_provider_changed(self.provider_combo.currentIndex())

    def _on_provider_changed(self, index: int) -> None:
        if index < 0 or index >= len(self._provider_values):
            return
        p = get_palette()
        spec = provider_spec(self._provider_values[index])
        self.api_base_edit.setPlaceholderText(
            spec.default_api_base or "https://your-openai-compatible-host/v1"
        )
        self.model_name_edit.setPlaceholderText(
            self.DEFAULT_MODELS.get(spec.provider.value) or "输入任意兼容模型名称"
        )
        if spec.requires_api_base:
            self.status_label.setText("OpenAI-compatible 必须填写 Base URL")
            self.status_label.setStyleSheet(f"color: {p.warning};")
        elif spec.default_api_base:
            self.status_label.setText(f"默认端点：{spec.default_api_base}（可填写自定义覆盖）")
            self.status_label.setStyleSheet(f"color: {p.info};")
        else:
            self.status_label.setText("")

    def reset_to_provider_default(self) -> None:
        provider = self._provider_values[self.provider_combo.currentIndex()]
        spec = provider_spec(provider)
        self.api_base_edit.setText(spec.default_api_base)
        self.model_name_edit.setText(self.DEFAULT_MODELS.get(provider, ""))


def inspect_llm_draft(config_data: dict) -> dict:
    """Headless validation state used by the UI and its policy tests."""
    try:
        profile = build_llm_profile(
            config_data,
            require_confirmation=False,
        )
    except ProfileValidationError as exc:
        state = "unsupported" if exc.code == "unsupported_tool_capability" else "invalid"
        return {
            "state": state,
            "error": exc,
            "profile": None,
            "fingerprint": "",
            "requires_confirmation": False,
            "requires_tool_trust": False,
        }

    decision = resolve_tool_capability(profile)
    fingerprint = capability_confirmation_for(profile)
    capability_confirmed = config_data.get("capability_confirmation") == fingerprint
    tool_trust_required = requires_tool_trust_confirmation(profile)
    tool_trust_confirmed = config_data.get("tool_trust_confirmation") == fingerprint
    requires_confirmation = (
        decision.state is CapabilityState.UNKNOWN and not capability_confirmed
    ) or (tool_trust_required and not tool_trust_confirmed)
    return {
        "state": decision.state.value,
        "error": None,
        "profile": profile,
        "decision": decision,
        "fingerprint": fingerprint,
        "requires_confirmation": requires_confirmation,
        "requires_tool_trust": tool_trust_required and not tool_trust_confirmed,
    }


class InstructionRow(QWidget):
    """单条可编辑指令行"""

    deleted = pyqtSignal(QWidget)

    def __init__(self, index: int, text: str = "", parent=None):
        super().__init__(parent)
        self.setupUI(index, text)

    def setupUI(self, index: int, text: str):
        p = get_palette()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.XS)

        self.idx_label = CaptionLabel(f"#{index}")
        self.idx_label.setFixedWidth(28)
        self.idx_label.setStyleSheet(f"color: {p.text_secondary}; font-weight: 600;")

        self.edit = LineEdit()
        self.edit.setText(text)
        self.edit.setFixedHeight(32)
        self.edit.setPlaceholderText("输入行为规范指令...")

        self.del_btn = ToolButton(FIF.DELETE, self)
        self.del_btn.setFixedSize(32, 32)
        self.del_btn.clicked.connect(lambda: self.deleted.emit(self))

        layout.addWidget(self.idx_label)
        layout.addWidget(self.edit, 1)
        layout.addWidget(self.del_btn)

    def text(self) -> str:
        return self.edit.text().strip()

    def set_index(self, index: int):
        self.idx_label.setText(f"#{index}")

    def update_theme(self):
        p = get_palette()
        self.idx_label.setStyleSheet(f"color: {p.text_secondary}; font-weight: 600;")


class PromptConfigCard(CardWidget):
    """提示词配置卡片（可编辑条目列表）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[InstructionRow] = []
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        title_label = StrongBodyLabel("AI 提示词与行为规范")
        title_label.setFont(QFont("Microsoft YaHei UI", FontSize.SUBTITLE, FontWeight.SEMIBOLD))
        layout.addWidget(title_label)

        # 隐藏的 instructions_edit 文本框（兼容保留）
        self.instructions_edit = TextEdit()
        self.instructions_edit.setVisible(False)
        layout.addWidget(self.instructions_edit)

        # 条目容器
        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(Spacing.XS)
        layout.addWidget(self.rows_container)

        # 底部操作行
        btn_row = QHBoxLayout()
        self.add_instruction_btn = PushButton("添加一条行为规范", self)
        self.add_instruction_btn.setIcon(FIF.ADD)
        self.add_instruction_btn.setFixedHeight(30)
        self.add_instruction_btn.clicked.connect(lambda: self.add_row(""))
        btn_row.addWidget(self.add_instruction_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        description_label = CaptionLabel(
            "定义客服机器人的应答守则与业务规范。角色身份与工具调用指令由系统引擎全自动注入。"
        )
        description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self.description_label = description_label
        layout.addWidget(description_label)

    def update_theme(self):
        p = get_palette()
        self.description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

    def add_row(self, text: str = ""):
        idx = len(self._rows) + 1
        row = InstructionRow(idx, text, self.rows_container)
        row.deleted.connect(self._remove_row)
        self._rows.append(row)
        self.rows_layout.addWidget(row)

    def _remove_row(self, row: InstructionRow):
        if row in self._rows:
            self._rows.remove(row)
            self.rows_layout.removeWidget(row)
            row.deleteLater()
            for i, r in enumerate(self._rows, 1):
                r.set_index(i)

    def clear_rows(self):
        for r in list(self._rows):
            self.rows_layout.removeWidget(r)
            r.deleteLater()
        self._rows.clear()

    def getConfig(self) -> dict:
        items = [r.text() for r in self._rows if r.text()]
        if not items and self.instructions_edit.toPlainText().strip():
            items = [line.strip() for line in self.instructions_edit.toPlainText().splitlines() if line.strip()]
        return {"instructions": items}

    def setConfig(self, config_dict: dict):
        self.clear_rows()
        instructions = config_dict.get("instructions", [])
        if isinstance(instructions, str):
            instructions = [line.strip() for line in instructions.splitlines() if line.strip()]
        elif not isinstance(instructions, list):
            instructions = []

        self.instructions_edit.setPlainText("\n".join(instructions))
        for line in instructions:
            self.add_row(line)


class BusinessHoursCard(CardWidget):
    """业务时间配置卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        title_label = StrongBodyLabel("客服营业时间")
        title_label.setFont(QFont("Microsoft YaHei UI", FontSize.SUBTITLE, FontWeight.SEMIBOLD))
        layout.addWidget(title_label)

        pickers_row = QHBoxLayout()
        pickers_row.setSpacing(Spacing.LG)

        # 开始时间
        start_box = QWidget()
        start_layout = QVBoxLayout(start_box)
        start_layout.setContentsMargins(0, 0, 0, 0)
        start_layout.setSpacing(Spacing.XXS)
        start_lbl = CaptionLabel("每日开始接待时间:")
        start_lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.start_lbl = start_lbl
        self.start_time_picker = TimePicker()
        self.start_time_picker.setTime(QTime(8, 0))
        start_layout.addWidget(start_lbl)
        start_layout.addWidget(self.start_time_picker)

        # 结束时间
        end_box = QWidget()
        end_layout = QVBoxLayout(end_box)
        end_layout.setContentsMargins(0, 0, 0, 0)
        end_layout.setSpacing(Spacing.XXS)
        end_lbl = CaptionLabel("每日停止接待时间:")
        end_lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.end_lbl = end_lbl
        self.end_time_picker = TimePicker()
        self.end_time_picker.setTime(QTime(23, 0))
        end_layout.addWidget(end_lbl)
        end_layout.addWidget(self.end_time_picker)

        pickers_row.addWidget(start_box)
        pickers_row.addWidget(end_box)
        pickers_row.addStretch()
        layout.addLayout(pickers_row)

        description_label = CaptionLabel(
            "设定机器人自动回复的生效时段。营业时间内收到客户咨询将自动响应；休市时段不触发自动应答。"
        )
        description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self.description_label = description_label
        layout.addWidget(description_label)

    def update_theme(self):
        p = get_palette()
        self.start_lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.end_lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        self.description_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

    def getConfig(self) -> dict:
        start_str = self.start_time_picker.getTime().toString("HH:mm")
        end_str = self.end_time_picker.getTime().toString("HH:mm")
        return {
            "businessHours": {
                "start": start_str,
                "end": end_str
            },
            "business_hours": {
                "start": start_str,
                "end": end_str
            }
        }

    def setConfig(self, config_dict: dict):
        business_hours = config_dict.get("businessHours", config_dict.get("business_hours", {}))
        start_time_str = business_hours.get("start", "08:00")
        start_time = QTime.fromString(start_time_str, "HH:mm")
        if start_time.isValid():
            self.start_time_picker.setTime(start_time)

        end_time_str = business_hours.get("end", "23:00")
        end_time = QTime.fromString(end_time_str, "HH:mm")
        if end_time.isValid():
            self.end_time_picker.setTime(end_time)


class SettingUI(QFrame):
    """设置界面"""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.logger = get_logger("SettingUI")
        self.setupUI()
        self.loadConfig()
        self.setObjectName("设置")

    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 统一 PageHeader
        self.header = PageHeader(
            title="系统设置",
            subtitle="统一管理 AI 模型连接、行为指令、工作时间与界面外观",
            parent=self,
        )

        self.reset_btn = PushButton("重置", self)
        self.reset_btn.setIcon(FIF.UPDATE)
        self.reset_btn.setFixedHeight(32)

        self.save_btn = PrimaryPushButton("保存设置", self)
        self.save_btn.setIcon(FIF.SAVE)
        self.save_btn.setFixedHeight(32)

        self.header.add_action_widget(self.reset_btn)
        self.header.add_action_widget(self.save_btn)

        # 滚动内容区
        self.scroll_area = ScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

        content_wrapper = QWidget()
        wrapper_layout = QHBoxLayout(content_wrapper)
        wrapper_layout.setContentsMargins(0, 0, Spacing.XS, 0)
        wrapper_layout.setSpacing(0)

        content_container = QWidget()
        content_container.setMaximumWidth(1120)
        content_layout = QVBoxLayout(content_container)
        content_layout.setSpacing(Spacing.MD)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 4 大卡片分组
        self.appearance_card = AppearanceCard(content_container)
        self.llm_config_card = LLMConfigCard(content_container)
        self.prompt_config_card = PromptConfigCard(content_container)
        self.business_hours_card = BusinessHoursCard(content_container)

        content_layout.addWidget(self.appearance_card)
        content_layout.addWidget(self.llm_config_card)
        content_layout.addWidget(self.prompt_config_card)
        content_layout.addWidget(self.business_hours_card)
        content_layout.addStretch()

        wrapper_layout.addWidget(content_container, 1)
        wrapper_layout.addStretch()

        content_wrapper.setStyleSheet("background: transparent; border: none;")
        content_container.setStyleSheet("background: transparent; border: none;")
        self.scroll_area.setWidget(content_wrapper)

        main_layout.addWidget(self.header)
        main_layout.addWidget(self.scroll_area, 1)

        self.save_btn.clicked.connect(self.onSaveConfig)
        self.reset_btn.clicked.connect(self.onResetConfig)

    def update_theme(self):
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

    def createHeaderWidget(self):
        return self.header

    def createContentWidget(self):
        return self.scroll_area

    def loadConfig(self):
        """从config模块加载配置"""
        try:
            loaded_config = {
                "llm": {
                    "provider": config.get("llm.provider", "openai_compatible"),
                    "api_base": config.get("llm.api_base", ""),
                    "api_key": config.get("llm.api_key", ""),
                    "model_name": config.get("llm.model_name", ""),
                    "endpoint_trust_mode": config.get("llm.endpoint_trust_mode", "default"),
                    "tool_policy": config.get("llm.tool_policy", "enabled"),
                    "capability_confirmation": config.get("llm.capability_confirmation", ""),
                    "tool_trust_confirmation": config.get("llm.tool_trust_confirmation", ""),
                },
                "prompt": {
                    "instructions": config.get("prompt.instructions", [])
                },
                "business_hours": {
                    "start": config.get("business_hours.start", "08:00"),
                    "end": config.get("business_hours.end", "23:00")
                }
            }

            self._validateAndSetConfig(loaded_config)
            self.logger.info("配置加载成功")

        except Exception as e:
            self.logger.error(f"加载配置失败: error_type={type(e).__name__}")
            QMessageBox.warning(self, "加载失败", "加载配置失败，请检查配置文件后重试")
            self._loadDefaultConfig()

    def _loadDefaultConfig(self):
        default_config = config_base.copy()
        self._validateAndSetConfig(default_config)
        self.logger.info("已加载默认配置")

    def _validateAndSetConfig(self, config_data):
        validated_config = {
            "llm": config_data.get("llm", {
                "provider": "openai_compatible",
                "api_base": "",
                "api_key": "",
                "model_name": "",
                "endpoint_trust_mode": "default",
                "tool_policy": "enabled",
                "capability_confirmation": "",
                "tool_trust_confirmation": "",
            }),
            "prompt": config_data.get("prompt", {
                "instructions": []
            }),
            "business_hours": config_data.get("business_hours", {"start": "08:00", "end": "23:00"})
        }

        business_hours = validated_config["business_hours"]
        if not isinstance(business_hours, dict):
            business_hours = {"start": "08:00", "end": "23:00"}
            validated_config["business_hours"] = business_hours

        if "start" not in business_hours:
            business_hours["start"] = "08:00"
        if "end" not in business_hours:
            business_hours["end"] = "23:00"

        self.llm_config_card.setConfig(validated_config["llm"])
        self.prompt_config_card.setConfig(validated_config["prompt"])
        self.business_hours_card.setConfig({"business_hours": validated_config["business_hours"]})

    def _confirm_llm_profile(self, llm_config: dict, validation: dict) -> bool:
        if not validation["requires_confirmation"]:
            return True
        decision = validation.get("decision")
        provider_name = decision.provider.value if decision else llm_config.get("provider", "")
        model_name = llm_config.get("model_name", "")
        message = (
            f"{provider_name} / {model_name} 的工具调用能力或端点信任尚未验证。\n"
            "只有确认当前供应商、模型、Base URL 和工具策略后，才会启用并保存。\n"
            "取消将保留当前有效配置，编辑内容只作为未确认草稿。"
        )
        reply = QMessageBox.question(
            self,
            "确认模型能力与端点信任",
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            self.llm_config_card.status_label.setText("未确认：当前草稿不会启用")
            return False
        fingerprint = validation["fingerprint"]
        llm_config["capability_confirmation"] = fingerprint
        if validation["requires_tool_trust"]:
            llm_config["tool_trust_confirmation"] = fingerprint
        return True

    def _validate_llm_for_save(self, llm_config: dict) -> dict | None:
        validation = inspect_llm_draft(llm_config)
        if validation["state"] in {"invalid", "unsupported"}:
            error = validation["error"]
            self.llm_config_card.status_label.setText(error.safe_message)
            QMessageBox.warning(self, "LLM 配置错误", error.safe_message)
            return None
        if not self._confirm_llm_profile(llm_config, validation):
            return None
        try:
            profile = build_llm_profile(llm_config)
        except ProfileValidationError as exc:
            self.llm_config_card.status_label.setText(exc.safe_message)
            QMessageBox.warning(self, "LLM 配置错误", exc.safe_message)
            return None
        llm_config.update(
            {
                "provider": profile.provider.value,
                "endpoint_trust_mode": profile.endpoint_trust_mode.value,
                "tool_policy": profile.tool_policy.value,
                "capability_confirmation": profile.capability_confirmation,
                "tool_trust_confirmation": profile.tool_trust_confirmation,
            }
        )
        p = get_palette()
        self.llm_config_card.status_label.setText(
            f"已验证：{profile.provider.value} / {profile.model_name}"
        )
        self.llm_config_card.status_label.setStyleSheet(f"color: {p.success};")
        return llm_config

    def onSaveConfig(self):
        """保存配置"""
        try:
            llm_config = self.llm_config_card.getConfig()
            llm_config = self._validate_llm_for_save(llm_config)
            if llm_config is None:
                return
            prompt_config = self.prompt_config_card.getConfig()
            business_config = self.business_hours_card.getConfig()

            new_config = {
                "llm": llm_config,
                "prompt": prompt_config,
                "business_hours": business_config.get("businessHours", {"start": "08:00", "end": "23:00"}),
                "db_path": config.get("db_path") or "./temp/channel_shop.db"
            }

            start_time = self.business_hours_card.start_time_picker.getTime()
            end_time = self.business_hours_card.end_time_picker.getTime()

            if start_time == end_time:
                QMessageBox.warning(self, "时间设置错误", "开始时间和结束时间不能相同！")
                return

            config.update(new_config, save=True)
            self.logger.info("配置保存成功")

            InfoBar.success(
                title="保存成功",
                content="配置已保存；正在运行的账号将在下次停止并重新启动后使用新模型。",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )

        except Exception as e:
            self.logger.error(f"保存配置失败: error_type={type(e).__name__}")
            safe_message = getattr(e, "safe_message", "配置保存失败，请检查配置后重试")
            QMessageBox.critical(self, "保存失败", safe_message)

    def onResetConfig(self):
        """重置配置"""
        reply = QMessageBox.question(
            self,
            "确认重置",
            "确定要重置所有配置吗？\n这将重新加载配置文件中的原始设置。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                config.reload()
                self.loadConfig()
                self.logger.info("配置已重置")

                InfoBar.success(
                    title="重置成功",
                    content="配置已重置为配置文件中的设置！",
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self
                )
            except Exception as e:
                self.logger.error(f"重置配置失败: error_type={type(e).__name__}")
                QMessageBox.critical(self, "重置失败", "重置配置失败，请检查配置文件后重试")


__all__ = [
    'LLMConfigCard', 'PromptConfigCard', 'BusinessHoursCard',
    'AppearanceCard', 'SettingUI', 'inspect_llm_draft', 'InstructionRow'
]
