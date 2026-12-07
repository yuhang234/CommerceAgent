# CommerceAgent · 拼多多 AI 客服工作台

> 面向拼多多商家后台的桌面端 AI 客服：自动接管买家消息、调用商品/客服知识库生成回复、命中关键词时自动转人工。
> 多店铺并行、全本地运行、LLM 供应商可切换。

---

## 为什么需要它

拼多多商家客服的工作是**高重复、强时限**的：买家问的都是尺码、发货、退换、优惠券；回复慢了影响店铺分。人力盯盘既费人又漏消息。

CommerceAgent 把这件事拆成三步：**监听消息 → 判断该谁处理 → 有依据地回复**。所有商品知识与客服话术都落在本地 SQLite，模型只负责表达，不负责编造。

---

## 功能

| 模块 | 能力 |
|---|---|
| **自动回复** | 多店铺账号并行挂载 WebSocket，独立线程 + 独立队列，单账号故障不影响其他店铺 |
| **AI 回复** | 多轮会话上下文、图片消息理解（多模态）、Token 超限自动摘要压缩、工具调用循环 |
| **知识库** | 商品知识（从商品列表 + 图片由 LLM 抽取）、客服知识（人工维护 / Excel 批量导入导出） |
| **关键词转人工** | 命中"退款""投诉""开发票"等词自动转接人工客服，支持营业时间窗口 |
| **LLM 工具** | `get_product_knowledge`、`search_customer_service_knowledge`、`get_shop_products`、`send_goods_link`、`transfer_conversation` |
| **账号管理** | Playwright 复用本机 Chrome/Edge 登录，持久化 Profile，免扫码重复登录 |

### 一次消息的处理链路

```
拼多多 WebSocket
      │
      ▼
PDDChannel ──► 消息队列（每账号有界，天然背压）
      │
      ▼
MessageConsumer（固定 worker 池）
      │
      ├─ KeywordDetectionHandler ──► 命中关键词 → 转人工客服
      │
      └─ AIReplyHandler ──► CustomerAgent
                              ├─ 组装 Prompt（知识库 + 历史）
                              ├─ LLM 调用 ⇄ 工具执行（最多 N 轮）
                              └─ ReplySender → 文本 / 图片 / 商品卡片
```

---

## 快速开始

### 环境要求

- Python **3.11+**
- Windows（打包与安装器面向 Windows；源码运行跨平台）
- 本机已安装 **Chrome 或 Edge**（登录拼多多商家后台需要）
- 一个可用的 LLM API（DeepSeek / 火山引擎 / Kimi / 智谱 / 通义 / 任意 OpenAI 兼容端点）

### 安装

```bash
git clone https://github.com/<your-name>/CommerceAgent.git
cd CommerceAgent

uv sync                 # 或 pip install -e .
python app.py           # 启动
```

首次启动会生成 `config.json`。也可直接打包：

```bash
python scripts/build_win_exe.py --clean    # 产出 dist/installer/CommerceAgent-Setup-<ver>.exe
```

### 上手四步

1. **设置** → 填入 LLM 供应商、模型名、API Key、Base URL（保存前会做连通性与能力探测）
2. **账号管理** → 添加店铺账号，走浏览器登录流程，登录态会持久化
3. **知识库** → 同步商品知识（自动抽取）或 Excel 导入客服话术
4. **自动回复** → 选择账号启动，日志页可观察每条消息的处理结果

---

## 架构

```
app.py                  入口：配置 → DI 容器 → 数据库 → 日志 → UI
├── config.py           Pydantic 校验配置，API Key 加密落盘
├── core/               依赖注入容器、连接状态管理、服务注册
├── Channel/            渠道层（当前仅拼多多）：WebSocket、登录、API 封装
├── Message/            消息抽象、有界队列、消费者池、处理器链
├── bridge/             渠道无关的传输层：Context / Reply / ReplySender
├── Agent/              AI 核心：会话管理、LLM 客户端、工具执行器、工具集
├── database/           SQLAlchemy 模型与知识检索
├── service/            UI 与数据层之间的薄封装
├── ui/                 PyQt6 + Fluent Widgets 界面
│   ├── theme/          设计令牌（色板/间距/字号）与深浅主题 QSS
│   ├── components/     通用组件：页面头、状态概览条、空状态、状态胶囊、顶部面包屑
│   ├── overview_ui.py  状态概览（账号/自动回复/知识/关键词的真实汇总）
│   └── *_ui.py         自动回复、账号、知识库、关键词、日志、设置各页面
├── utils/              日志、LLM 传输、密钥存储、运行时路径
└── scripts/            PyInstaller spec、Inno Setup、抓包与调试脚本
```

**分层原则**：`Message` 与 `Agent` 层不 import 任何具体渠道。发送走 `bridge.sender`，新增渠道只需实现 `ReplySender` 并注册。

**数据表**：`channels` → `shops` → `accounts` / `product_knowledge` / `customer_service_knowledge`，级联删除。

**数据目录**：开发态在项目内；打包后落在 `%LOCALAPPDATA%\CommerceAgent`（可写目录，不污染安装目录）。

---

## 开发

```bash
python -m unittest discover -v          # 单元与回归测试
python -m compileall -q Agent Channel Message bridge core database service ui utils
python scripts/capture_pdd_ws.py        # 抓取拼多多 WebSocket 原始报文，排查协议问题
python scripts/capture_ui.py            # 浅色/深色两套界面截图到 temp/ui_shots/，用于视觉回归
```

### CI

- **Pull Request 验证**：`.github/workflows/pull-request-tests.yml` 在 PR 指向 `main` 时自动运行。使用 Windows Runner、Python 3.11 和 `uv sync --locked`，随后执行 `compileall` 与完整 `unittest` 套件。
- **Windows 安装包与 Release**：`.github/workflows/build-windows.yml` 支持手动触发；推送 `v*` 标签时构建安装程序并发布 GitHub Release。

---

## 说明

- 本项目仅作为**商家自有店铺的客服效率工具**，不做任何形式的批量营销或账号操作。
- 商品知识由模型抽取后仍建议人工抽检；客服话术请以自己店铺的真实政策为准。
- 请勿把 `config.json`、`temp/*.db`、浏览器 Profile 提交到版本库（`.gitignore` 已覆盖）。

## License

MIT
