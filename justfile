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

# 应用图标：Windows 用 .ico（PyInstaller 不依赖 Pillow 即可嵌入），其余平台用 .png
icon_file := if os_family() == "windows" { "logo.ico" } else { "logo.png" }
# --add-data 的分隔符：Windows 是 ';'，POSIX 是 ':'
data_sep := if os_family() == "windows" { ";" } else { ":" }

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

# 打包单个可执行文件（在各平台分别构建本平台产物）
release:
    @echo "==> PyInstaller 打包中"
    @{{ python }} -m PyInstaller --noconfirm --clean --onefile --windowed --name {{ app_name }} --icon {{ icon_file }} --add-data "logo.png{{ data_sep }}." {{ main_script }}
    @{{ bootstrap_python }} scripts/tasks.py report {{ app_name }}
