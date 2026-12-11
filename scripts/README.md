# Windows 构建与辅助脚本指南

本文档以当前仓库的 `pyproject.toml`、PyInstaller spec、Inno Setup 脚本和 GitHub Actions 工作流为准。Windows 发布构建的入口是 `scripts/build_win_exe.py`。

## 当前 Windows 发布流程

构建环境：
- Windows x64
- Python 3.11
- 已安装 `uv`
- Inno Setup 6（脚本可通过 `winget` 尝试安装；也可手动安装并设置 `ISCC` 环境变量）

在仓库根目录执行：

```powershell
uv venv --python 3.11 .venv
uv sync
.venv\Scripts\python.exe scripts\build_win_exe.py --clean
```

脚本会：
1. 检查 Windows 平台和 `uv`。
2. 创建虚拟环境（若尚不存在），执行 `uv sync`，并安装 PyInstaller 构建工具。
3. 使用 `scripts/agent_customer.spec` 构建 `dist/AgentCustomer/` onedir 目录。
4. 默认调用 Inno Setup 6 编译安装程序。

主要产物：
- `dist/AgentCustomer/AgentCustomer.exe`：PyInstaller onedir 主程序。
- `dist/installer/Agent-Customer-Setup-<version>.exe`：可分发的安装程序。

版本号优先读取 `APP_VERSION`，其次读取最近 Git tag（去掉前缀 `v`），均不可用时使用 `0.0.0-dev`。

### 常用参数

| 参数 | 作用 |
|---|---|
| `--python 3.11` | 指定创建虚拟环境时使用的 Python 版本 |
| `--clean` | 构建前删除 `dist/` 和 `build/` |
| `--skip-installer` | 只生成 PyInstaller onedir 目录，不调用 Inno Setup |

仅构建 onedir：

```powershell
.venv\Scripts\python.exe scripts\build_win_exe.py --clean --skip-installer
```

### Inno Setup 定位

构建脚本按以下顺序查找 `ISCC.exe`：
1. 环境变量 `ISCC` 指定的路径；
2. `PATH`；
3. 常见的 Inno Setup 6 用户或 Program Files 安装目录。

如果未找到且系统有 `winget`，脚本会尝试安装 Inno Setup 6。也可以从 Inno Setup 官方网站手动安装，并将 `ISCC` 设置为实际的 `ISCC.exe` 路径。

安装脚本为 `scripts/installer.iss`。安装程序默认安装到当前用户的 LocalAppData 程序目录，不要求管理员权限。应用配置、数据库、日志和浏览器登录数据存放在用户数据目录；卸载时不应擅自清理这些用户数据。

## CI 构建与发布

工作流：`.github/workflows/build-windows.yml`。

- 可通过 GitHub Actions 的 `workflow_dispatch` 手动触发。
- 推送 `v*` 标签时触发构建，并在成功后创建 GitHub Release。
- 工作流使用 Windows Runner、Python 3.11、`uv sync`、编译检查和完整 unittest，然后构建安装程序并上传 Artifact。
- 标签触发时，工作流将标签名作为 `APP_VERSION` 传给构建脚本。

PR 的常规验证使用另一个工作流：`.github/workflows/pull-request-tests.yml`。它执行锁定依赖安装、`compileall` 和完整 unittest，不构建安装包。

## 其他脚本

### `install_playwright.py`

这是独立的 Playwright 浏览器安装辅助脚本，不是当前 Windows 安装包构建流程的必需步骤。它会安装 Chromium、Firefox，并尝试安装系统依赖；开发环境的浏览器目录为项目根目录下的 `.browsers/`，冻结程序环境则使用可执行文件旁的 `ms-playwright/`。

运行前请确认网络、磁盘空间及目标平台的浏览器系统依赖条件。该脚本会访问外部站点进行浏览器安装和简单连通性验证。

### 抓包与解码

- `capture_pdd_ws.py`：在已登录的浏览器会话中捕获拼多多 WebSocket 帧。
- `decode_pdd_ws.py`：离线解码捕获文件，不负责建立网络连接。

抓包文件可能包含买家昵称、商品信息和会话内容。即使脚本对部分令牌做了脱敏，也应将原始文件视为敏感业务数据；分享前先检查并按需脱敏，不要提交到仓库。

## 关于 `build_exe.py`

`scripts/build_exe.py` 是历史打包脚本，包含旧的 NSIS 流程和旧分发命名。当前 README 与 Windows CI 使用的是 `build_win_exe.py` + `installer.iss` 的 Inno Setup 流程。除非正在维护旧流程，否则新构建和发布请使用 `build_win_exe.py`；不要将旧脚本中的参数、产物名称或 NSIS 步骤当作当前发布说明。

## 常见问题

**找不到 uv**

安装 uv 后重新打开终端，并确认 `uv --version` 可执行。

**找不到 Inno Setup 编译器**

安装 Inno Setup 6，或将 `ISCC` 环境变量指向 `ISCC.exe`。只需要 onedir 时可使用 `--skip-installer`。

**找不到 PyInstaller 产物**

检查构建日志和 `scripts/agent_customer.spec`，确认依赖安装完成、构建过程无错误，再检查 `dist/AgentCustomer/`。

**不要把配置或运行数据打入安装包**

配置可能包含 LLM API Key；数据库和浏览器 Profile 可能包含会话或登录凭据。当前 Inno Setup 脚本不把运行时 `config.json` 放入安装包，维护构建流程时也必须保持这一边界。
