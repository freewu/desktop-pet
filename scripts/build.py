"""跨平台打包：本地 ``just release`` 与 GitHub Actions 共用同一份逻辑。

只依赖标准库（PyInstaller 由调用方的解释器提供），支持 Python 3.8+：

    python scripts/build.py             # 打包当前平台并生成 zip
    python scripts/build.py --no-zip    # 只出可执行文件

产物：
    dist/DesktopPet.exe | dist/DesktopPet          （单文件可执行程序）
    dist/DesktopPet.app                            （macOS 追加的 .app 包）
    dist/DesktopPet-<version>-<平台>-<架构>.zip     （上传 Release 用）
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "DesktopPet"
MAIN_SCRIPT = "main.py"
VERSION_FILE = ROOT / "pet" / "__init__.py"

# Windows 控制台默认 cp936 / cp1252，日志里有中文会 UnicodeEncodeError（CI 上直接失败），
# 统一改成 UTF-8 输出。
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def app_version() -> str:
    """从 ``pet/__init__.py`` 读版本号（不 import pet，避免拉起 Qt）。"""
    match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', VERSION_FILE.read_text(encoding="utf-8"))
    if match is None:  # pragma: no cover - 文件被改坏才会发生
        raise SystemExit(f"[FAIL] 无法从 {VERSION_FILE} 读取 __version__")
    return match.group(1)


def platform_tag() -> str:
    """产物名里用的平台标签，例如 windows-x86_64 / macos-arm64 / linux-x86_64。"""
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    machine = platform.machine().lower() or "unknown"
    if machine in {"amd64", "x86_64"}:
        machine = "x86_64"
    elif machine in {"arm64", "aarch64"}:
        machine = "arm64"
    return f"{system}-{machine}"


def pyinstaller_command() -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_NAME,
    ]
    # 只有 Windows 能直接用 .ico；macOS 需要 .icns、Linux 会忽略图标，
    # 因此其他平台不传 --icon（避免依赖 Pillow 做格式转换）。
    if os.name == "nt" and (ROOT / "logo.ico").is_file():
        cmd += ["--icon", "logo.ico"]
    # 运行时要能从 sys._MEIPASS 取到 logo.png（托盘 / 窗口图标）。
    if (ROOT / "logo.png").is_file():
        cmd += ["--add-data", f"logo.png{';' if os.name == 'nt' else ':'}."]
    return cmd + [MAIN_SCRIPT]


def executable_path() -> Path:
    return ROOT / "dist" / (APP_NAME + ".exe" if os.name == "nt" else APP_NAME)


def bundle_path() -> Path:
    return ROOT / "dist" / f"{APP_NAME}.app"


def make_zip(version: str) -> Path:
    """把 dist 里的产物压成一个 zip（.app 目录会整体打包进去）。"""
    target = ROOT / "dist" / f"{APP_NAME}-{version}-{platform_tag()}.zip"
    target.unlink(missing_ok=True)
    items: list[Path] = [executable_path()]
    if bundle_path().is_dir():
        items.append(bundle_path())
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in items:
            if item.is_dir():
                for path in sorted(item.rglob("*")):
                    archive.write(path, path.relative_to(ROOT / "dist"))
            else:
                archive.write(item, item.name)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PyInstaller 打包（单文件）")
    parser.add_argument("--no-zip", action="store_true", help="不生成 zip")
    args = parser.parse_args(argv)

    version = app_version()
    print(f"==> 打包 {APP_NAME} {version}（{platform_tag()}，Python {platform.python_version()}）")
    cmd = pyinstaller_command()
    print("==> " + " ".join(cmd))
    completed = subprocess.run(cmd, cwd=str(ROOT))
    if completed.returncode != 0:
        print("[FAIL] PyInstaller 打包失败")
        return completed.returncode

    exe = executable_path()
    if not exe.is_file():
        print(f"[FAIL] 未找到产物 {exe}")
        return 1
    print(f"==> {exe.relative_to(ROOT)}  {exe.stat().st_size / 1024 / 1024:.1f} MB")
    if bundle_path().is_dir():
        print(f"==> {bundle_path().relative_to(ROOT)}/（macOS 应用包）")
    if not args.no_zip:
        archive = make_zip(version)
        print(f"==> {archive.relative_to(ROOT)}  {archive.stat().st_size / 1024 / 1024:.1f} MB")
    print("==> 提示：PyInstaller 不能交叉编译，其他平台需在对应系统上构建")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
