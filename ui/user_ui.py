# 账号管理界面

import asyncio
from typing import Any, Dict, Optional
from PyQt6.QtCore import Qt, pyqtSignal, QThread, pyqtSignal as Signal, QTimer
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QWidget, QLabel,
    QMessageBox, QDialog, QFormLayout
)
from PyQt6.QtGui import QFont, QPixmap, QPainter, QPainterPath
from qfluentwidgets import (
    CardWidget, SubtitleLabel, CaptionLabel, BodyLabel,
    PrimaryPushButton, PushButton, StrongBodyLabel,
    InfoBadge, ScrollArea, FluentIcon as FIF, LineEdit, PasswordLineEdit, ComboBox,
    InfoBar, InfoBarPosition, SearchLineEdit,
)
from service.account_service import account_service
from utils.logger_loguru import get_logger
from utils.safe_image_fetch import fetch_image
from ui.theme import (
    get_palette, Radius, Spacing, FontSize, FontWeight,
    get_scroll_area_qss, get_dialog_qss, get_toolbar_card_qss, to_qcolor,
)
from ui.components import PageHeader, OverviewStrip, EmptyStateWidget, StatusPill

logger = get_logger("UserUI")


class LogoLoaderThread(QThread):
    """异步加载Logo的线程"""
    logo_loaded = pyqtSignal(QPixmap)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            image_data = fetch_image(self.url)
            pixmap = QPixmap()
            pixmap.loadFromData(image_data)

            if pixmap.isNull():
                raise ValueError("Loaded data is not a valid image.")

            size = 44
            rounded = QPixmap(size, size)
            rounded.fill(Qt.GlobalColor.transparent)

            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            path = QPainterPath()
            path.addRoundedRect(0, 0, size, size, Radius.LG, Radius.LG)
            painter.setClipPath(path)

            scaled_pixmap = pixmap.scaled(
                size, size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(0, 0, scaled_pixmap)
            painter.end()

            self.logo_loaded.emit(rounded)
        except Exception as e:
            logger.error(f"Failed to load logo: error_type={type(e).__name__}")
            self.logo_loaded.emit(QPixmap())


class LoginThread(QThread):
    """登录验证线程"""
    login_finished = Signal(object)  # 登录完成信号，传递结果(字典或bool)

    def __init__(self, account_data):
        super().__init__()
        self.account_data = account_data

    def run(self):
        """在后台线程中执行登录"""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            result = loop.run_until_complete(
                account_service.login(
                    name=self.account_data["username"],
                    password=self.account_data["password"]
                )
            )

            loop.close()
            self.login_finished.emit(result)

        except Exception as e:
            logger.error(f"登录线程异常: error_type={type(e).__name__}")
            self.login_finished.emit(False)


class AccountCard(CardWidget):
    """账号卡片组件"""

    edit_clicked = pyqtSignal(dict)
    delete_clicked = pyqtSignal(dict)
    verify_clicked = pyqtSignal(dict)

    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)
        self.account_data = account_data
        self.shop_id = str(account_data.get("shop_id", ""))
        self.shop_name = str(account_data.get("shop_name", ""))
        self.shop_logo = account_data.get("shop_logo")
        self.account_name = str(account_data.get("username", ""))
        self.platform = str(account_data.get("channel_name", ""))
        self.status = self.getStatusText(account_data.get("status", 0))
        self.setupUI()
        self.connectSignals()
        self.loadLogo()

    def getStatusText(self, status_code: int) -> str:
        status_map = {
            0: "休息",
            1: "在线",
            3: "离线",
            None: "未验证"
        }
        return status_map.get(status_code, "未知")

    def setupUI(self):
        """设置卡片UI"""
        p = get_palette()
        self.setFixedHeight(98)
        self.setStyleSheet(f"""
            AccountCard {{
                background-color: {p.surface};
                border: 1px solid {p.border};
                border-radius: {Radius.XL}px;
            }}
            AccountCard:hover {{
                border-color: {p.border_focus};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(Spacing.LG, Spacing.MD, Spacing.LG, Spacing.MD)
        layout.setSpacing(Spacing.MD)

        logo_widget = self.createLogoWidget()
        info_widget = self.createInfoWidget()
        self.action_widget = self.createActionWidget()

        layout.addWidget(logo_widget, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(info_widget, 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.action_widget, 0, Qt.AlignmentFlag.AlignVCenter)

    def createLogoWidget(self):
        """创建Logo显示区域（46x46 圆角8，占位图标）"""
        p = get_palette()
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(46, 46)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setStyleSheet(f"""
            QLabel {{
                border-radius: {Radius.LG}px;
                border: 1px solid {p.border};
                background-color: {p.surface_2};
            }}
        """)
        icon_pixmap = FIF.SHOPPING_CART.icon(color=to_qcolor(p.text_secondary)).pixmap(22, 22)
        self.logo_label.setPixmap(icon_pixmap)
        return self.logo_label

    def loadLogo(self):
        """异步加载Logo"""
        if self.shop_logo:
            def _start():
                self.logo_loader_thread = LogoLoaderThread(self.shop_logo)
                self.logo_loader_thread.logo_loaded.connect(self.setLogo)
                self.logo_loader_thread.start()
            QTimer.singleShot(200, _start)

    def setLogo(self, pixmap: QPixmap):
        if not pixmap.isNull():
            self.logo_label.setPixmap(pixmap)

    def createInfoWidget(self):
        """创建信息显示区域"""
        p = get_palette()
        info_widget = QWidget()
        info_layout = QVBoxLayout(info_widget)
        info_layout.setSpacing(Spacing.XXS)
        info_layout.setContentsMargins(0, 0, 0, 0)

        # 第一行：店铺名称 + 平台标签
        first_row = QWidget()
        first_row_layout = QHBoxLayout(first_row)
        first_row_layout.setContentsMargins(0, 0, 0, 0)
        first_row_layout.setSpacing(Spacing.XS)

        shop_name_label = StrongBodyLabel(self.shop_name)
        shop_name_label.setFont(QFont("Microsoft YaHei UI", FontSize.BODY_LG, FontWeight.BOLD))
        shop_name_label.setStyleSheet(f"color: {p.text_primary};")
        self.shop_name_label = shop_name_label

        platform_badge = InfoBadge.info(self.platform, self)
        platform_badge.setFont(QFont("Microsoft YaHei UI", FontSize.CAPTION))

        first_row_layout.addWidget(shop_name_label)
        first_row_layout.addWidget(platform_badge)
        first_row_layout.addStretch()

        # 第二行：店铺ID 与 账号（并排紧凑展示）
        details_row = QWidget()
        details_layout = QHBoxLayout(details_row)
        details_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.setSpacing(Spacing.MD)

        shop_id_part = self.createCompactMeta("店铺ID", self.shop_id)
        account_part = self.createCompactMeta("账号", self.account_name)

        details_layout.addWidget(shop_id_part)
        details_layout.addWidget(account_part)
        details_layout.addStretch()

        info_layout.addWidget(first_row)
        info_layout.addWidget(details_row)

        return info_widget

    def createCompactMeta(self, label_text: str, value_text: str) -> QWidget:
        p = get_palette()
        container = QWidget()
        h_layout = QHBoxLayout(container)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(Spacing.XXS)

        lbl = CaptionLabel(f"{label_text}:")
        lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")

        val = BodyLabel(value_text)
        val.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.BODY_SM}px;")

        self._meta_labels = getattr(self, "_meta_labels", [])
        self._meta_labels.append((lbl, val))

        h_layout.addWidget(lbl)
        h_layout.addWidget(val)
        return container

    def createInfoRow(self, label_text: str, value_text: str):
        return self.createCompactMeta(label_text.rstrip(":"), value_text)

    def createActionWidget(self):
        """创建操作区域"""
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(Spacing.SM)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.status_badge = self.createStatusBadge()
        action_layout.addWidget(self.status_badge)

        self.verify_btn = PushButton("验证")
        self.verify_btn.setIcon(FIF.SYNC)
        self.verify_btn.setFixedHeight(32)

        self.edit_btn = PushButton("编辑")
        self.edit_btn.setIcon(FIF.EDIT)
        self.edit_btn.setFixedHeight(32)

        self.delete_btn = PushButton("删除")
        self.delete_btn.setIcon(FIF.DELETE)
        self.delete_btn.setFixedHeight(32)

        action_layout.addWidget(self.verify_btn)
        action_layout.addWidget(self.edit_btn)
        action_layout.addWidget(self.delete_btn)

        return action_widget

    def createStatusBadge(self):
        return StatusPill(self.status, self)

    def connectSignals(self):
        self.verify_btn.clicked.connect(lambda: self.verify_clicked.emit(self.account_data))
        self.edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self.account_data))
        self.delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self.account_data))

    def setVerifyStatus(self, is_verifying: bool):
        if is_verifying:
            self.verify_btn.setText("验证中...")
            self.verify_btn.setEnabled(False)
        else:
            self.verify_btn.setText("验证")
            self.verify_btn.setEnabled(True)

    def update_theme(self):
        """主题切换后重刷内联样式"""
        p = get_palette()
        self.setStyleSheet(f"""
            AccountCard {{
                background-color: {p.surface};
                border: 1px solid {p.border};
                border-radius: {Radius.XL}px;
            }}
            AccountCard:hover {{
                border-color: {p.border_focus};
            }}
        """)
        if hasattr(self, "logo_label"):
            self.logo_label.setStyleSheet(f"""
                QLabel {{
                    border-radius: {Radius.LG}px;
                    border: 1px solid {p.border};
                    background-color: {p.surface_2};
                }}
            """)
        if hasattr(self, "shop_name_label"):
            self.shop_name_label.setStyleSheet(f"color: {p.text_primary};")
        for lbl, val in getattr(self, "_meta_labels", []):
            lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
            val.setStyleSheet(f"color: {p.text_primary}; font-size: {FontSize.BODY_SM}px;")
        if hasattr(self, "status_badge") and isinstance(self.status_badge, StatusPill):
            self.status_badge.update_theme()

    def updateStatus(self, new_status: int):
        self.account_data["status"] = new_status
        self.status = self.getStatusText(new_status)
        if hasattr(self, 'status_badge') and isinstance(self.status_badge, StatusPill):
            self.status_badge.set_status(self.status)


class UserManagerWidget(QFrame):
    """用户管理主界面"""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.accounts_data = []
        self._loaded_once = False
        self.setupUI()
        QTimer.singleShot(300, self._maybeLoadOnShow)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded_once:
            self._loaded_once = True
            self.loadAccountsFromDB()
        else:
            QTimer.singleShot(50, self.loadAccountsFromDB)

    def _maybeLoadOnShow(self):
        if not self._loaded_once and self.isVisible():
            self._loaded_once = True
            self.loadAccountsFromDB()

    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.XL)
        main_layout.setSpacing(Spacing.MD)

        # 统一 PageHeader
        self.header = PageHeader(
            title="账号管理",
            subtitle="管理店铺授权账号、在线状态及登录凭证",
            parent=self,
        )

        self.refresh_btn = PushButton("刷新", self)
        self.refresh_btn.setIcon(FIF.UPDATE)
        self.refresh_btn.setFixedHeight(32)

        self.add_btn = PrimaryPushButton("添加账号", self)
        self.add_btn.setIcon(FIF.ADD)
        self.add_btn.setFixedHeight(32)

        self.header.add_action_widget(self.refresh_btn)
        self.header.add_action_widget(self.add_btn)

        # 概览统计条
        self.overview_strip = OverviewStrip(parent=self)
        self.overview_strip.add_stat("账号总数", "0", "text_primary", icon=FIF.PEOPLE)
        self.overview_strip.add_stat("在线有效", "0", "success", icon=FIF.ACCEPT)
        self.overview_strip.add_stat("离线/休息", "0", "warning", icon=FIF.PAUSE)
        self.overview_strip.add_stat("未验证", "0", "danger", icon=FIF.INFO)

        # 搜索与状态筛选栏
        self.filter_bar = QFrame(self)
        self.filter_bar.setObjectName("ToolbarCard")
        self.filter_bar.setStyleSheet(get_toolbar_card_qss())
        filter_layout = QHBoxLayout(self.filter_bar)
        filter_layout.setContentsMargins(Spacing.MD, Spacing.XS, Spacing.MD, Spacing.XS)
        filter_layout.setSpacing(Spacing.SM)

        self.search_edit = SearchLineEdit(self.filter_bar)
        self.search_edit.setPlaceholderText("搜索店铺名称、店铺ID或账号...")
        self.search_edit.setFixedHeight(32)
        self.search_edit.setMinimumWidth(240)
        self.search_edit.textChanged.connect(lambda _: self.refreshAccountList())

        self.status_filter = ComboBox(self.filter_bar)
        self.status_filter.addItems(["全部状态", "在线", "离线/休息", "未验证"])
        self.status_filter.setFixedWidth(130)
        self.status_filter.setFixedHeight(32)
        self.status_filter.currentIndexChanged.connect(lambda _: self.refreshAccountList())

        self.filter_count_label = CaptionLabel("", self.filter_bar)
        filter_layout.addWidget(self.search_edit)
        filter_layout.addWidget(self.status_filter)
        filter_layout.addStretch()
        filter_layout.addWidget(self.filter_count_label)
        self.filter_bar.setVisible(False)

        # 兼容性属性
        self.stats_label = CaptionLabel("共 0 个账号", self)
        self.stats_label.setVisible(False)

        # 滚动区域
        self.scroll_area = ScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

        self.accounts_container = QWidget()
        self.accounts_layout = QVBoxLayout(self.accounts_container)
        self.accounts_layout.setSpacing(Spacing.SM)
        self.accounts_layout.setContentsMargins(0, 0, 0, 0)
        self.accounts_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.accounts_container.setStyleSheet("background: transparent; border: none;")
        self.scroll_area.setWidget(self.accounts_container)

        # 空状态
        self.empty_state = EmptyStateWidget(
            icon=FIF.PEOPLE,
            title="暂无授权账号",
            description="点击上方「添加账号」按钮，登录并绑定拼多多店铺。",
            button_text="立即添加账号",
            on_button_click=self.onAddAccount,
            parent=self,
        )
        self.empty_state.setVisible(False)

        main_layout.addWidget(self.header)
        main_layout.addWidget(self.overview_strip)
        main_layout.addWidget(self.filter_bar)
        main_layout.addWidget(self.empty_state, 1)
        main_layout.addWidget(self.scroll_area, 1)

        self.add_btn.clicked.connect(self.onAddAccount)
        self.refresh_btn.clicked.connect(self.reloadAccounts)

        self.setObjectName("账号管理")

    def createHeaderWidget(self):
        """兼容保留原接口"""
        return self.header

    def createContentWidget(self):
        """兼容保留原接口"""
        return self.scroll_area

    def loadAccountsFromDB(self):
        """从数据库加载账号数据"""
        try:
            self.accounts_data = []
            channels = account_service.get_all_channels()

            for channel in channels:
                channel_name = channel["channel_name"]
                shops = account_service.get_shops_by_channel(channel_name)

                for shop in shops:
                    shop_id = shop["shop_id"]
                    accounts = account_service.get_accounts_by_shop(channel_name, shop_id)

                    for account in accounts:
                        account_data = {
                            "channel_name": channel_name,
                            "shop_id": shop_id,
                            "shop_name": shop["shop_name"],
                            "shop_logo": shop.get("shop_logo"),
                            "user_id": account["user_id"],
                            "username": account["username"],
                            "password": account["password"],
                            "status": account["status"],
                            "cookies": account.get("cookies")
                        }
                        self.accounts_data.append(account_data)

            self.refreshAccountList()
        except Exception as e:
            logger.error(f"加载账号数据失败: error_type={type(e).__name__}")

    def _filtered_accounts(self):
        query = self.search_edit.text().strip().lower() if hasattr(self, "search_edit") else ""
        mode = self.status_filter.currentText() if hasattr(self, "status_filter") else "全部状态"
        items = []
        for acc in self.accounts_data:
            if query:
                hay = f"{acc.get('shop_name', '')} {acc.get('shop_id', '')} {acc.get('username', '')}".lower()
                if query not in hay:
                    continue
            status_val = acc.get("status")
            if mode == "在线" and status_val != 1:
                continue
            elif mode == "离线/休息" and status_val not in (0, 3):
                continue
            elif mode == "未验证" and status_val is not None:
                continue
            items.append(acc)
        return items

    def refreshAccountList(self):
        """刷新账号列表"""
        self.clearAccountList()

        has_accounts = len(self.accounts_data) > 0
        self.filter_bar.setVisible(has_accounts)
        filtered = self._filtered_accounts() if has_accounts else []
        self.filter_count_label.setText(f"显示 {len(filtered)} / {len(self.accounts_data)} 个账号")

        if not has_accounts:
            self.empty_state.title_label.setText("暂无授权账号")
            if hasattr(self.empty_state, "desc_label"):
                self.empty_state.desc_label.setText("点击上方「添加账号」按钮，登录并绑定拼多多店铺。")
            if hasattr(self.empty_state, "action_btn"):
                self.empty_state.action_btn.setVisible(True)
            self.empty_state.setVisible(True)
            self.scroll_area.setVisible(False)
        elif not filtered:
            self.empty_state.title_label.setText("未找到匹配账号")
            if hasattr(self.empty_state, "desc_label"):
                self.empty_state.desc_label.setText("请尝试调整搜索词或状态筛选条件。")
            if hasattr(self.empty_state, "action_btn"):
                self.empty_state.action_btn.setVisible(False)
            self.empty_state.setVisible(True)
            self.scroll_area.setVisible(False)
        else:
            self.empty_state.setVisible(False)
            self.scroll_area.setVisible(True)
            for account_data in filtered:
                account_card = AccountCard(account_data)
                account_card.edit_clicked.connect(self.onEditAccount)
                account_card.delete_clicked.connect(self.onDeleteAccount)
                account_card.verify_clicked.connect(self.onVerifyAccount)
                self.accounts_layout.addWidget(account_card)

            self.accounts_layout.addStretch()

        self.updateStats()

    def update_theme(self):
        p = get_palette()
        self.filter_bar.setStyleSheet(get_toolbar_card_qss())
        self.filter_count_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        self.scroll_area.setStyleSheet(get_scroll_area_qss())

    def clearAccountList(self):
        while self.accounts_layout.count():
            child = self.accounts_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def updateStats(self):
        total = len(self.accounts_data)
        online = sum(1 for acc in self.accounts_data if acc.get("status") == 1)
        unverified = sum(1 for acc in self.accounts_data if acc.get("status") is None)
        other = total - online - unverified

        self.overview_strip.set_stat_value("账号总数", str(total))
        self.overview_strip.set_stat_value("在线有效", str(online))
        self.overview_strip.set_stat_value("离线/休息", str(other))
        self.overview_strip.set_stat_value("未验证", str(unverified))

        self.stats_label.setText(f"共 {total} 个账号")

    def reloadAccounts(self):
        self.loadAccountsFromDB()
        InfoBar.success(
            title="刷新成功",
            content="已同步最新账号与状态",
            position=InfoBarPosition.TOP,
            duration=2000,
            parent=self,
        )

    def onVerifyAccount(self, account_data: dict):
        """验证账号有效性"""
        for i in range(self.accounts_layout.count() - 1):
            widget = self.accounts_layout.itemAt(i).widget()
            if isinstance(widget, AccountCard) and widget.account_data == account_data:
                widget.setVerifyStatus(True)
                break

        thread = LoginThread(account_data)

        def _on_done(result):
            for i in range(self.accounts_layout.count() - 1):
                w = self.accounts_layout.itemAt(i).widget()
                if isinstance(w, AccountCard) and w.account_data == account_data:
                    w.setVerifyStatus(False)
                    break

            # 与改造前保持一致：验证成功写回 cookies 与在线状态，失败标记离线
            try:
                if result:
                    account_service.update_account_cookies(
                        channel_name=account_data["channel_name"],
                        shop_id=account_data["shop_id"],
                        user_id=account_data["user_id"],
                        cookies=result.get("cookies"),
                    )
                    account_service.update_account_status(
                        account_data["channel_name"],
                        account_data["shop_id"],
                        account_data["user_id"],
                        1,
                    )
                    InfoBar.success(
                        title="验证成功",
                        content=f"账号「{account_data['username']}」验证通过",
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self,
                    )
                else:
                    account_service.update_account_status(
                        account_data["channel_name"],
                        account_data["shop_id"],
                        account_data["user_id"],
                        3,
                    )
                    QMessageBox.warning(
                        self,
                        "验证失败",
                        f"账号「{account_data['username']}」验证失败，请检查账号密码！",
                    )
            except Exception as e:
                logger.error(f"更新账号状态失败: error_type={type(e).__name__}")
                QMessageBox.critical(self, "错误", "更新账号状态时发生错误，请稍后重试。")

            self.reloadAccounts()

        thread.login_finished.connect(_on_done)
        thread.start()
        self._active_verify_thread = thread

    def onAddAccount(self):
        """通过登录添加账号"""
        dialog = AddAccountDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            account_info = dialog.getAccountInfo()

            self.add_btn.setEnabled(False)
            self.add_btn.setText("验证中...")

            self.add_account_thread = LoginThread(account_info)
            self.add_account_thread.login_finished.connect(self.onAddAccountLoginFinished)
            self.add_account_thread.start()

    def onAddAccountLoginFinished(self, result: Optional[Dict[str, Any]]):
        self.add_btn.setEnabled(True)
        self.add_btn.setText("添加账号")

        if not result:
            QMessageBox.warning(self, "添加失败", "登录验证失败，请检查账号和密码后重试。")
            return

        try:
            channel_name = result["channel_name"]
            shop_id = result["shop_id"]
            shop_name = result["shop_name"]
            user_id = result["user_id"]
            username = result["username"]

            existing_account = account_service.get_account(channel_name, shop_id, user_id)
            if existing_account:
                QMessageBox.information(self, "提示", f"账号 '{username}' 已存在于店铺 '{shop_name}' 中，无需重复添加。")
                return

            existing_shop = account_service.get_shop(channel_name, shop_id)
            if not existing_shop:
                account_service.add_shop(
                    channel_name=channel_name,
                    shop_id=shop_id,
                    shop_name=shop_name,
                    shop_logo=result.get("shop_logo"),
                    description="由登录自动添加"
                )
                logger.info(f"新店铺 '{shop_name}' 已自动添加。")

            success = account_service.add_account(
                channel_name=channel_name,
                shop_id=shop_id,
                username=username,
                password=result["password"],
                user_id=result.get("user_id"),
                cookies=result.get("cookies")
            )

            if success:
                InfoBar.success(
                    title="添加成功",
                    content=f"账号 '{username}' 已成功绑定到店铺 '{shop_name}'",
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self,
                )
                self.reloadAccounts()
            else:
                QMessageBox.warning(self, "失败", "账号添加失败，数据写入时发生错误。")

        except Exception as e:
            QMessageBox.critical(self, "严重错误", f"添加账号过程中发生严重错误：{str(e)}")
            logger.error(f"添加账号过程中发生错误: error_type={type(e).__name__}")

    def onEditAccount(self, account_data: dict):
        """编辑账号回调"""
        dialog = EditAccountDialog(account_data, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_data = dialog.getAccountData()
            try:
                username_changed = new_data["username"] != account_data["username"]
                password_changed = new_data["password"] != account_data["password"]
                status_changed = new_data["status"] != account_data["status"]

                if not (username_changed or password_changed or status_changed):
                    InfoBar.info(
                        title="提示",
                        content="账号信息未发生变化",
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self,
                    )
                    return

                update_info_success = True
                update_status_success = True

                if username_changed or password_changed:
                    update_info_success = account_service.update_account_info(
                        channel_name=new_data["channel_name"],
                        shop_id=new_data["shop_id"],
                        user_id=new_data["user_id"],
                        username=new_data["username"],
                        password=new_data["password"],
                        cookies=account_data.get("cookies")
                    )

                if status_changed:
                    update_status_success = account_service.update_account_status(
                        channel_name=new_data["channel_name"],
                        shop_id=new_data["shop_id"],
                        user_id=new_data["user_id"],
                        status=new_data["status"]
                    )

                if update_info_success and update_status_success:
                    InfoBar.success(
                        title="更新成功",
                        content="账号信息已更新",
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self,
                    )
                    self.reloadAccounts()
                else:
                    error_parts = []
                    if not update_info_success:
                        error_parts.append("基本信息(用户名/密码)")
                    if not update_status_success:
                        error_parts.append("状态")
                    error_message = f"更新以下信息失败: {', '.join(error_parts)}。\n请检查数据库连接或日志。"
                    QMessageBox.warning(self, "更新失败", error_message)

            except Exception as e:
                QMessageBox.critical(self, "错误", f"更新账号信息时发生错误：{str(e)}")

    def onDeleteAccount(self, account_data: dict):
        """删除账号回调"""
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除账号 '{account_data['username']}' 吗？\n"
            f"店铺：{account_data['shop_name']}\n"
            "此操作不可撤销！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                success = account_service.delete_account(
                    account_data["channel_name"],
                    account_data["shop_id"],
                    account_data["user_id"]
                )

                if success:
                    InfoBar.success(
                        title="删除成功",
                        content=f"账号「{account_data['username']}」已删除",
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self,
                    )
                    self.reloadAccounts()
                else:
                    QMessageBox.warning(self, "失败", "账号删除失败！")

            except Exception as e:
                QMessageBox.critical(self, "错误", f"删除账号时发生错误：{str(e)}")


class EditAccountDialog(QDialog):
    """编辑账号对话框（分区现代表单）"""

    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)
        self.account_data = account_data
        self.setWindowTitle("编辑账号")
        self.setModal(True)
        self.resize(460, 420)
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        self.setStyleSheet(get_dialog_qss())
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        main_layout.setSpacing(Spacing.MD)

        # 1. 基础信息区
        sec1_label = StrongBodyLabel("基础店铺信息")
        sec1_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        main_layout.addWidget(sec1_label)

        form1 = QFormLayout()
        form1.setSpacing(Spacing.SM)
        form1.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.channel_label = QLabel(str(self.account_data["channel_name"]))
        self.channel_label.setStyleSheet(f"color: {p.text_primary}; font-weight: 500;")
        form1.addRow("渠道平台:", self.channel_label)

        shop_info = f"{self.account_data['shop_name']} ({self.account_data['shop_id']})"
        self.shop_label = QLabel(shop_info)
        self.shop_label.setStyleSheet(f"color: {p.text_primary}; font-weight: 500;")
        form1.addRow("所属店铺:", self.shop_label)
        main_layout.addLayout(form1)

        main_layout.addSpacing(Spacing.XS)

        # 2. 登录凭证区
        sec2_label = StrongBodyLabel("登录凭据")
        sec2_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        main_layout.addWidget(sec2_label)

        form2 = QFormLayout()
        form2.setSpacing(Spacing.SM)
        form2.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.username_edit = LineEdit()
        self.username_edit.setText(self.account_data["username"])
        self.username_edit.setPlaceholderText("请输入用户名")
        self.username_edit.setFixedHeight(32)
        form2.addRow("用户名:", self.username_edit)

        self.password_edit = LineEdit()
        self.password_edit.setText(self.account_data["password"])
        self.password_edit.setEchoMode(LineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("输入新密码")
        self.password_edit.setFixedHeight(32)

        self.show_password_btn = PushButton("显示")
        self.show_password_btn.setFixedSize(54, 32)
        self.show_password_btn.clicked.connect(self.togglePasswordVisibility)

        pwd_container = QWidget()
        pwd_layout = QHBoxLayout(pwd_container)
        pwd_layout.setContentsMargins(0, 0, 0, 0)
        pwd_layout.setSpacing(Spacing.XS)
        pwd_layout.addWidget(self.password_edit)
        pwd_layout.addWidget(self.show_password_btn)
        form2.addRow("密码:", pwd_container)
        main_layout.addLayout(form2)

        main_layout.addSpacing(Spacing.XS)

        # 3. 运行状态区
        sec3_label = StrongBodyLabel("运行状态")
        sec3_label.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.BODY_SM}px;")
        main_layout.addWidget(sec3_label)

        form3 = QFormLayout()
        form3.setSpacing(Spacing.SM)
        form3.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.status_combo = ComboBox()
        self.status_combo.setFixedHeight(32)
        status_options = [
            ("休息", 0),
            ("在线", 1),
            ("离线", 3),
            ("未验证", None)
        ]

        current_status_index = 0
        for i, (text, value) in enumerate(status_options):
            self.status_combo.addItem(text)
            self.status_combo.setItemData(i, value)
            if value == self.account_data["status"]:
                current_status_index = i

        self.status_combo.setCurrentIndex(current_status_index)
        form3.addRow("当前状态:", self.status_combo)
        main_layout.addLayout(form3)

        main_layout.addStretch()

        # 底部按钮
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(Spacing.SM)
        self.cancel_btn = PushButton("取消")
        self.cancel_btn.setFixedHeight(32)
        self.ok_btn = PrimaryPushButton("确定")
        self.ok_btn.setFixedHeight(32)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        main_layout.addLayout(buttons_layout)

        self.ok_btn.clicked.connect(self.validateAndAccept)
        self.cancel_btn.clicked.connect(self.reject)

    def togglePasswordVisibility(self):
        if self.password_edit.echoMode() == LineEdit.EchoMode.Password:
            self.password_edit.setEchoMode(LineEdit.EchoMode.Normal)
            self.show_password_btn.setText("隐藏")
        else:
            self.password_edit.setEchoMode(LineEdit.EchoMode.Password)
            self.show_password_btn.setText("显示")

    def validateAndAccept(self):
        if not self.username_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "用户名不能为空！")
            return

        if not self.password_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "密码不能为空！")
            return

        self.accept()

    def getAccountData(self) -> dict:
        return {
            "channel_name": self.account_data["channel_name"],
            "shop_id": self.account_data["shop_id"],
            "shop_name": self.account_data["shop_name"],
            "user_id": self.account_data["user_id"],
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text().strip(),
            "status": self.status_combo.currentData()
        }


class AddAccountDialog(QDialog):
    """添加账号对话框（通过登录）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("通过登录添加账号")
        self.setModal(True)
        self.resize(440, 250)
        self.setupUI()

    def setupUI(self):
        p = get_palette()
        self.setStyleSheet(get_dialog_qss())
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        main_layout.setSpacing(Spacing.MD)

        hint_lbl = CaptionLabel("确定后将启动本地浏览器进行拼多多商家登录验证，登录态自动持久化。")
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet(f"color: {p.text_secondary}; font-size: {FontSize.CAPTION}px;")
        main_layout.addWidget(hint_lbl)

        form = QFormLayout()
        form.setSpacing(Spacing.SM)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.username_edit = LineEdit(self)
        self.username_edit.setPlaceholderText("请输入拼多多账号用户名")
        self.username_edit.setFixedHeight(32)

        self.password_edit = PasswordLineEdit(self)
        self.password_edit.setPlaceholderText("请输入密码")
        self.password_edit.setFixedHeight(32)

        form.addRow("用户名:", self.username_edit)
        form.addRow("密码:", self.password_edit)
        main_layout.addLayout(form)

        main_layout.addStretch()

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(Spacing.SM)
        self.cancel_btn = PushButton("取消")
        self.cancel_btn.setFixedHeight(32)
        self.ok_btn = PrimaryPushButton("确定")
        self.ok_btn.setFixedHeight(32)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        main_layout.addLayout(buttons_layout)

        self.ok_btn.clicked.connect(self.validateAndAccept)
        self.cancel_btn.clicked.connect(self.reject)

    def validateAndAccept(self):
        if not self.username_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "用户名不能为空！")
            return

        if not self.password_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "密码不能为空！")
            return

        self.accept()

    def getAccountInfo(self) -> dict:
        return {
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text().strip()
        }


__all__ = ['AccountCard', 'UserManagerWidget', 'EditAccountDialog', 'AddAccountDialog', 'LoginThread', 'LogoLoaderThread']
