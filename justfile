# Desktop Pet · 跨平台开发命令
#
# 支持 Windows / macOS / Linux：
#   - Windows 上由 just 用 PowerShell 执行
#   - macOS / Linux 上由 just 用 bash 执行
# 每条命令只调用跨平台工具（uv / python / pytest / PyInstaller），
# 因此同一份 justfile 在三个平台行为一致。

set windows-shell := ["powershell", "-NoProfile", "-NoLogo", "-Command"]
set shell := ["bash", "-uc"]

app_name       := "DesktopPet"
python_version := "3.11"
venv           := ".venv"
main_script    := "main.py"

# 应用图标（logo.ico / logo.png）由 scripts/build.py 按平台自动选用，这里不再重复声明
# --add-data 分隔符同理：Windows 是 ';'，POSIX 是 ':'

# 虚拟环境里的解释器路径（Windows 与 POSIX 目录布局不同）
venv_python := if os_family() == "windows" {
    venv / "Scripts" / "python.exe"
} else {
    venv / "bin" / "python"
}

# 引导解释器：虚拟环境还没创建时也能用（uv 自带 Python，无需预装）
bootstrap_python := "uv run --no-project python"

# 项目脚本使用的解释器：优先 venv，其次引导解释器
python := if path_exists(venv_python) == "true" { venv_python } else { bootstrap_python }

# ───────────────────────────── 入口 ─────────────────────────────

# 列出可用命令
default:
    @just --list

# ───────────────────────────── 环境 ─────────────────────────────

# 检查项目需求：uv、Python 版本、虚拟环境、依赖、图形环境
doctor:
    @{{ bootstrap_python }} scripts/tasks.py doctor

# 创建虚拟环境并安装运行 / 开发依赖
env:
    @echo "==> 创建虚拟环境 {{ venv }} (Python {{ python_version }})"
    @uv venv {{ venv }} --python {{ python_version }} --allow-existing
    @echo "==> 安装依赖"
    @uv pip install --python {{ venv_python }} -r requirements.txt -r requirements-dev.txt
    @echo "==> 完成：just doctor 可复查环境"

# ───────────────────────────── 开发 ─────────────────────────────

# 开发调试：前台运行，保留控制台输出
dev:
    @{{ python }} {{ main_script }}

# 运行测试（离屏渲染，不弹窗）
test *ARGS:
    @{{ python }} -m pytest -q {{ ARGS }}

# 清理构建产物与缓存
clean:
    @{{ bootstrap_python }} scripts/tasks.py clean

# ───────────────────────────── 发布 ─────────────────────────────

# 重新生成官网截图（docs/images/*.png，离屏渲染）
shots:
    @{{ python }} scripts/screenshots.py

# 检查界面文案的翻译覆盖率（缺哪条、占位符对不对）
i18n:
    @{{ python }} scripts/i18n_check.py

# 生成 GitHub Release 正文（上一个 tag..HEAD 的提交汇总 + 安装说明，仅预览不发布）
release-notes:
    @{{ bootstrap_python }} scripts/tasks.py release-notes
    @echo "==> 正文已写入 dist/release-notes.md（发版时 CI 会用同一份脚本生成）"

# 打包单个可执行文件 + zip（各平台分别构建本平台产物；CI 也用同一脚本）
release:
    @{{ python }} scripts/build.py
    @{{ bootstrap_python }} scripts/tasks.py report {{ app_name }}
