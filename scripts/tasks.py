"""项目辅助脚本：``just doctor`` / ``just clean`` / ``just release`` 收尾。

只依赖标准库，且兼容 Python 3.8+，这样在没有虚拟环境、没有安装任何
第三方包的情况下也能运行（``just`` 用 ``uv run --no-project python`` 调用它）。

子命令：
    doctor      检查项目需求与环境是否满足
    clean       清理构建产物与缓存
    report      打印 release 产物信息
    manifest    输出项目元信息（JSON）
    version     打印版本号
    release-notes  生成 GitHub Release 正文（本版本提交汇总 + 安装说明）
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_PYTHON = (3, 10)
APP_NAME = "DesktopPet"

# Windows 控制台默认 cp936 / cp1252，中文日志会 UnicodeEncodeError（CI 上直接失败）
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

OK = "[ OK ]"
WARN = "[WARN]"
FAIL = "[FAIL]"


def app_version() -> str:
    """从 ``pet/__init__.py`` 读版本号，避免 import pet（会拉起 Qt）。"""
    text = (ROOT / "pet" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', text)
    if match is None:
        raise SystemExit("[FAIL] 无法从 pet/__init__.py 读取 __version__")
    return match.group(1)


def venv_python() -> Path:
    """虚拟环境解释器路径（Windows / POSIX 布局不同）。"""
    if os.name == "nt":
        return ROOT / ".venv" / "Scripts" / "python.exe"
    return ROOT / ".venv" / "bin" / "python"


def run(cmd: list[str]) -> tuple[int, str]:
    """执行命令并合并输出，失败不抛异常。"""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            capture_output=True,
            # 显式 UTF-8：Windows 默认按 cp936 / cp1252 解码，git 输出的中文提交信息会炸
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - 环境相关
        return 1, str(exc)
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or "")).strip()


def module_version(python: str, module: str) -> str | None:
    """返回模块版本；未安装返回 None。"""
    code = f"import {module} as m; print(getattr(m, '__version__', 'unknown'))"
    rc, out = run([python, "-c", code])
    if rc != 0:
        return None
    return out.splitlines()[-1].strip() if out else "unknown"


class Report:
    """收集检查结果并统一输出。"""

    def __init__(self) -> None:
        self.failures = 0
        self.warnings = 0

    def ok(self, label: str, detail: str = "") -> None:
        print(f"{OK} {label}{f'  {detail}' if detail else ''}")

    def warn(self, label: str, detail: str = "") -> None:
        self.warnings += 1
        print(f"{WARN} {label}{f'  {detail}' if detail else ''}")

    def fail(self, label: str, detail: str = "") -> None:
        self.failures += 1
        print(f"{FAIL} {label}{f'  {detail}' if detail else ''}")


def check_platform(rep: Report) -> None:
    print("── 平台 ──")
    rep.ok("系统", f"{platform.system()} {platform.release()} / {platform.machine()}")
    print(f"        Python 引导解释器: {sys.executable} ({platform.python_version()})")
    if sys.version_info < MIN_PYTHON:
        rep.fail(
            "Python 版本",
            f"需要 >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}，当前 {platform.python_version()}",
        )
    else:
        rep.ok("Python 版本", f">= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")

    if shutil.which("just") is None:
        # 能跑到这里说明 just 本身可用（多半是 PATH 差异），仅提示
        rep.warn("just", "未在 PATH 中找到，但 justfile 已生效")
    else:
        rc, out = run(["just", "--version"])
        rep.ok("just", out if rc == 0 else "已安装")

    if shutil.which("uv") is None:
        rep.warn("uv", "未安装：just env 需要 uv（或手动 python -m venv .venv）")
    else:
        rc, out = run(["uv", "--version"])
        rep.ok("uv", out if rc == 0 else "已安装")

    if shutil.which("git") is None:
        rep.warn("git", "未安装：无法提交代码")
    else:
        rep.ok("git", "已安装")


def check_display(rep: Report) -> None:
    """Linux 上无显示服务器时无法真正弹出宠物窗口。"""
    if platform.system() != "Linux":
        return
    if os.environ.get("QT_QPA_PLATFORM"):
        rep.ok("图形后端", f"QT_QPA_PLATFORM={os.environ['QT_QPA_PLATFORM']}")
    elif os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        rep.ok("图形后端", os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY", ""))
    else:
        rep.warn("图形后端", "未检测到 DISPLAY/WAYLAND_DISPLAY：just dev 需图形环境")


def check_project(rep: Report) -> None:
    print("── 项目 ──")
    for name in ("requirements.txt", "requirements-dev.txt", "main.py", "pet", "tests"):
        if (ROOT / name).exists():
            rep.ok(name)
        else:
            rep.fail(name, "缺失")

    real = ROOT / "requirements.txt"
    if real.exists():
        text = real.read_text(encoding="utf-8")
        if "PySide6" in text:
            rep.ok("运行依赖声明", "PySide6")
        else:
            rep.fail("运行依赖声明", "requirements.txt 未声明 PySide6")


def check_venv(rep: Report) -> None:
    print("── 虚拟环境 ──")
    py = venv_python()
    if not py.exists():
        rep.warn("虚拟环境", f"{py.relative_to(ROOT)} 不存在：先运行 just env")
        return
    rep.ok("虚拟环境", str(py.relative_to(ROOT)))

    rc, out = run([str(py), "-c", "import sys; print(sys.version.split()[0])"])
    if rc == 0:
        rep.ok("venv Python", out.splitlines()[-1] if out else "?")
    else:
        rep.fail("venv Python", out)
        return

    for module, label in (("PySide6", "PySide6"), ("pytest", "pytest"), ("PyInstaller", "PyInstaller")):
        version = module_version(str(py), module)
        if version is None:
            rep.fail(label, "未安装：运行 just env")
        else:
            rep.ok(label, version)

    # Qt 插件可用性：离屏加载一次，验证依赖是否完整
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    code = (
        "from PySide6.QtWidgets import QApplication;"
        "app = QApplication([]);"
        "print('qt-ok')"
    )
    proc = subprocess.run(
        [str(py), "-c", code], cwd=str(ROOT), capture_output=True, text=True, env=env
    )
    if proc.returncode == 0 and "qt-ok" in proc.stdout:
        rep.ok("Qt 离屏加载")
    else:
        rep.fail("Qt 离屏加载", (proc.stderr or proc.stdout).strip()[-300:])

    rc, out = run([str(py), "-c", "import pet; print(pet.__version__)"])
    if rc == 0:
        rep.ok("pet 包", f"v{out.splitlines()[-1]}")
    else:
        rep.fail("pet 包", out[-300:])


def check_config_dir(rep: Report) -> None:
    print("── 运行环境 ──")
    if os.environ.get("DESKTOP_PET_HOME"):
        rep.ok("配置目录", f"DESKTOP_PET_HOME={os.environ['DESKTOP_PET_HOME']}")
        return
    if os.name == "nt":
        base = os.environ.get("APPDATA", str(Path.home()))
        hint = Path(base) / "DesktopPet"
    elif platform.system() == "Darwin":
        hint = Path.home() / "Library" / "Preferences" / "DesktopPet"
    else:
        hint = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "DesktopPet"
    try:
        hint.mkdir(parents=True, exist_ok=True)
        probe = hint / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        rep.ok("配置目录可写", str(hint))
    except OSError as exc:
        rep.fail("配置目录可写", f"{hint}: {exc}")


def cmd_doctor(_args: argparse.Namespace) -> int:
    rep = Report()
    check_platform(rep)
    check_project(rep)
    check_venv(rep)
    check_config_dir(rep)
    check_display(rep)

    print("── 结论 ──")
    if rep.failures:
        print(f"{FAIL} {rep.failures} 项未满足（{rep.warnings} 个警告），请修复后重试")
        return 1
    if rep.warnings:
        print(f"{OK} 满足开发需求，另有 {rep.warnings} 个警告")
        return 0
    print(f"{OK} 一切就绪")
    return 0


CLEAN_TARGETS = (
    "build",
    "dist",
    "*.spec",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "pet/__pycache__",
    "tests/__pycache__",
    ".tmp",
)


def cmd_clean(_args: argparse.Namespace) -> int:
    removed = 0
    for pattern in CLEAN_TARGETS:
        for path in ROOT.glob(pattern):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
            print(f"==> 删除 {path.relative_to(ROOT)}")
            removed += 1
    print(f"==> 清理完成（{removed} 项）")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    dist = ROOT / "dist"
    app_name = args.app or APP_NAME
    if not dist.is_dir():
        print(f"{FAIL} 未找到 {dist}，打包可能失败")
        return 1
    entries = sorted(p for p in dist.iterdir())
    if not entries:
        print(f"{FAIL} {dist} 为空，打包可能失败")
        return 1
    print("==> 打包产物：")
    for entry in entries:
        size = entry.stat().st_size if entry.is_file() else 0
        if entry.suffix == ".app" and entry.is_dir():  # macOS 应用包
            print(f"    {entry.relative_to(ROOT)}/（macOS .app 包）")
        else:
            print(f"    {entry.relative_to(ROOT)}  {size / 1024 / 1024:.1f} MB")
    print("==> 提示：PyInstaller 产物只适用于当前平台，跨平台需分别在对应系统上构建")
    return 0


def cmd_manifest(_args: argparse.Namespace) -> int:
    """输出项目元信息，便于 CI 复用。"""
    meta = {
        "app": APP_NAME,
        "platform": platform.system(),
        "python": platform.python_version(),
        "venv": str(venv_python().relative_to(ROOT)),
        "requirements": (ROOT / "requirements.txt").read_text(encoding="utf-8").split(),
    }
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


def git(*args: str) -> str:
    """跑一条 git 命令，取 stdout（失败返回空串，不抛异常）。"""
    code, output = run(["git", *args])
    return output.strip() if code == 0 else ""


def _version_key(tag: str) -> tuple[int, ...]:
    """``v1.2.3`` -> ``(1, 2, 3)``，便于按版本号排序。"""
    parts = re.findall(r"\d+", tag)
    return tuple(int(part) for part in parts) or (0,)


def previous_tag(version: str) -> str:
    """上一个正式 tag（比当前版本号小的最大值）；没有就返回空串。"""
    current = _version_key(version)
    candidates = [
        tag
        for tag in git("tag", "--list", "v*").splitlines()
        if _version_key(tag) < current
    ]
    if not candidates:
        return ""
    return max(candidates, key=_version_key)


def commits_since(tag: str) -> list[tuple[str, str, str]]:
    """``tag..HEAD`` 的提交（(短哈希, 标题, 作者)），按时间正序；无 tag 时取最近 50 条。"""
    rev = f"{tag}..HEAD" if tag else "HEAD"
    limit = [] if tag else ["-50"]
    raw = git("log", "--no-merges", "--reverse", "--pretty=format:%h\x1f%s\x1f%an", *limit, rev)
    result: list[tuple[str, str, str]] = []
    for line in raw.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3 and parts[1].strip():
            result.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    return result


INSTALL_SECTION = """## 下载与安装

- `*-windows-*.zip` → 解压得到 `DesktopPet.exe`，双击运行
- `*-macos-*.zip` → 解压得到 `DesktopPet` / `DesktopPet.app`
  （未签名：首次打开需“右键 → 打开”，或 `xattr -dr com.apple.quarantine`）
- `*-linux-*.zip` → 解压 `chmod +x DesktopPet` 后运行

各平台产物均由对应系统的 PyInstaller 构建（不能交叉编译）。
"""


def release_notes(version: str, previous: str, commits: list[tuple[str, str, str]]) -> str:
    """拼出 Release 正文：本版本提交汇总（AGENTS.md 约定）+ 安装说明。"""
    if previous:
        title = f"## 本版本改动（v{version} 相对 {previous}，共 {len(commits)} 个提交）"
    else:
        title = f"## 本版本改动（v{version}，共 {len(commits)} 个提交）"
    lines = [f"Desktop Pet v{version}", "", title, ""]
    if commits:
        lines.extend(f"- {subject} (`{sha}`)" for sha, subject, _author in commits)
    else:
        lines.append("- 本次只有版本号变更，没有其它提交")
    lines.extend(["", INSTALL_SECTION])
    return "\n".join(lines).rstrip() + "\n"


def cmd_release_notes(args: argparse.Namespace) -> int:
    """生成 GitHub Release 正文：**本版本的提交汇总** + 各平台安装说明。"""
    version = app_version()
    previous = args.previous or previous_tag(version)
    commits = commits_since(previous)
    notes = release_notes(version, previous, commits)
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(notes, encoding="utf-8")
    base = previous or "（没有更早的 tag）"
    shown = output.relative_to(ROOT) if output.is_relative_to(ROOT) else output
    print(f"==> Release 正文已生成：{shown}")
    print(f"    v{version} 相对 {base} 共 {len(commits)} 个提交")
    return 0


def cmd_version(_args: argparse.Namespace) -> int:
    """打印 ``pet/__init__.py`` 里的版本号（供 CI / 本地发布使用）。"""
    print(app_version())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Desktop Pet 项目辅助脚本")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("doctor", help="检查项目需求与环境").set_defaults(func=cmd_doctor)
    sub.add_parser("clean", help="清理构建产物与缓存").set_defaults(func=cmd_clean)
    report = sub.add_parser("report", help="打印打包产物信息")
    report.add_argument("app", nargs="?", default=APP_NAME, help="应用名（默认 DesktopPet）")
    report.set_defaults(func=cmd_report)
    sub.add_parser("manifest", help="输出项目元信息（JSON）").set_defaults(func=cmd_manifest)
    sub.add_parser("version", help="打印版本号（触发 GitHub Release 用）").set_defaults(func=cmd_version)
    notes = sub.add_parser(
        "release-notes", help="生成 GitHub Release 正文（本版本提交汇总 + 安装说明）"
    )
    notes.add_argument(
        "--output", default="dist/release-notes.md", help="写入路径（默认 dist/release-notes.md）"
    )
    notes.add_argument(
        "--previous", default="", help="指定对比的旧 tag（默认自动找上一个版本）"
    )
    notes.set_defaults(func=cmd_release_notes)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
