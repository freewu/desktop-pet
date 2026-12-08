# AGENTS.md · Desktop Pet 开发记录

桌面宠物（Codex Pet）应用：在桌面上显示一只可拖动的宠物，播放 Codex Pet
精灵图集里的动画，通过系统托盘 / 设置页切换宠物与调整行为。

> 本文件是项目的「开发记录 + 协作约定」，任何改动请同步更新此处。

---

## 1. 技术栈与关键决策

| 项目 | 选择 | 说明 |
| --- | --- | --- |
| 语言 / GUI | **Python 3.10+ / PySide6（Qt 6）** | 见下方「决策 1」 |
| 动画资源 | Codex Pet 图集（8 列 × 9/11 行，单元格 192×208） | v1 = 1536×1872，v2 = 1536×2288 |
| 测试 | pytest（Qt `offscreen` 后端，无窗口） | `just test` |
| 打包 | PyInstaller `--onefile --windowed` | `just release`，各平台各自构建 |
| 任务管理 | justfile（Windows 走 PowerShell，macOS/Linux 走 bash） | `just --list` |
| 环境管理 | uv 创建 `.venv` 并安装依赖 | `just env` |

### 决策 1：为什么不是 Tauri 2 + React

README 最初写的是「Tauri 2 + React」。实际实现选了 **PySide6**，原因：

1. 需求是「发布单个可执行文件」+ 三平台一致体验：PyInstaller onefile 一条命令即可，
   Tauri 需要 Rust 工具链 + Node 工具链 + 各平台打包链，`just doctor/env` 的
   自检会重得多。
2. 宠物窗口的关键需求（无边框、置顶、鼠标穿透、逐帧动画、托盘、局部透明）
   Qt 全都有原生支持，实现量比 WebView 方案小。
3. Codex Pet 资源是精灵图集，Qt 的 `QPixmap` 直接裁切即可，不需要 canvas/WebGL。

如果后续要回到 Tauri 方案，需要重写 `pet/petwindow.py`、`pet/tray.py`、
`pet/settingsdialog.py`，并替换 justfile 的 env/release 两个目标。

---

## 2. 目录结构

```
main.py                 启动入口（QApplication + 单实例保护 + 控制器）
pet/
  __init__.py           APP_NAME / __version__
  animations.py         图集规范：列数、单元格尺寸、每一行的动画定义
  package.py            宠物包解析（pet.json、spritesheet 定位）、帧缓存、内置宠物
  builtin.py            内置宠物「小团子」的程序化绘制（无资源依赖的兜底）
  library.py            宠物库：扫描 Codex 目录 / 已导入目录 / 自定义目录，导入文件夹
  config.py             配置读写（AppSettings）、开机自启
  petwindow.py          宠物窗口：无边框透明、置顶、穿透、拖拽、漫游、右键菜单
  settingsdialog.py     设置页：宠物列表、预览、大小、行为开关
  tray.py               系统托盘图标与菜单
  app.py                控制器：窗口 + 托盘 + 设置页 + 配置的粘合层
  singleinstance.py     QLocalServer 单实例（重复启动时唤出设置页）
scripts/tasks.py        just doctor / clean / report / manifest 的实现（仅标准库）
tests/                  pytest（offscreen）
justfile                入口命令定义
run.bat / run.ps1       Windows 无控制台双击启动
```

---

## 3. 常用命令

```bash
just doctor     # 自检：just/uv/git、Python 版本、venv、依赖、Qt 离屏加载、配置目录可写
just env        # 创建 .venv 并安装 requirements.txt + requirements-dev.txt
just dev        # 前台开发运行（保留控制台输出）
just test       # pytest 离屏跑全部测试
just clean      # 清理 build/ dist/ *.spec 与各类缓存
just release    # PyInstaller 单文件打包，并打印产物大小
```

`just` 在本仓库不需要额外参数；`just test -k xxx` 可透传 pytest 参数
（`test *ARGS` 目标）。

---

## 4. 运行时行为要点

- **宠物搜索优先级**：`已导入`（`<配置目录>/pets`）→ `Codex`（`$CODEX_HOME/pets`，
  默认 `~/.codex/pets`）→ `Petdex`（`~/.petdex/pets`）→ 仓库 `pets/` →
  `settings.extra_dirs` 里的自定义目录；同路径去重，先到先得。
- **配置目录**：`DESKTOP_PET_HOME` 优先；否则 `QStandardPaths.AppConfigLocation`
  （Windows 为 `%APPDATA%/DesktopPet/DesktopPet`）。`config.json` 写入采用
  「临时文件 + 替换」，坏文件自动回退默认值。
- **找不到宠物时**：回退到第一只可用宠物；一只都没有才用内置宠物 `__builtin__`。
- **v1 / v2 图集**：按 `rows >= 11` 或文件名含 `v2` 判定为 v2，v2 多两行注视动画。
- **开机自启**：仅 Windows（注册表 `HKCU\...\Run`），其他平台 `set_autostart` 返回 False。
- **无托盘环境**：关闭宠物窗口即退出程序（否则用户无法结束进程）。

---

## 5. 测试约定（踩过的坑）

1. `tests/conftest.py` 的 `isolated_home` 会把 `DESKTOP_PET_HOME`、`CODEX_HOME`
   和 `Path.home()` 全部指向临时目录。**必须这样做**：开发机上 `~/.codex/pets`
   真实存在宠物，否则扫描类断言会依赖运行环境而随机失败。
2. Qt 相关测试统一 `QT_QPA_PLATFORM=offscreen`（conftest 里 `setdefault`），
   测试期间不要弹真实窗口。
3. 不要在测试路径里走**模态** `QMessageBox`：offscreen 下模态框不会自动关闭，
   测试会挂死（曾因导入失败弹出 `QMessageBox.warning` 导致 pytest 超时）。
   需要提示时 mock 掉 `QMessageBox.*`。
4. `test_ui.py` 的 `controller` 夹具必须在 teardown 里 `hide()` 窗口 / 托盘 / 设置页，
   否则 Qt 定时器会让进程不退出。

---

## 6. 打包发布

- `just release` 调用 `python -m PyInstaller --onefile --windowed --name DesktopPet main.py`，
  随后 `scripts/tasks.py report` 打印 `dist/` 产物大小。
- PyInstaller **不能交叉编译**：Windows / macOS / Linux 的产物必须各自在对应系统上构建
  （因此 `release` 目标只构建当前平台，CI 用三平台矩阵）。
- 打包后的资源路径通过 `getattr(sys, "frozen", False)` 判断：
  自启命令与内置宠物都不依赖外部文件，所以单文件即可运行。
- macOS 产物若要分发为 `.app`，需要再加 `--windowed` 的 bundle 配置（后续可扩展）。
- 实测（Windows 10 / Python 3.11 / PySide6 6.12）：`dist/DesktopPet.exe` 约 32 MB，
  双击可正常显示宠物与托盘。

---

## 7. 变更记录

### 0.1.0（首个可用版本）

- 完成 PySide6 桌宠：无边框透明窗口、置顶、鼠标穿透、拖拽、漫游、点击反应。
- Codex Pet 图集解析（v1/v2）、帧缓存、缩略图、内置兜底宠物。
- 宠物库扫描 + 文件夹导入（导入后立即加入扫描范围）。
- 设置页：列表 / 预览 / 高度滑块 / 置顶 / 漫游 / 穿透 / 自启。
- 系统托盘：显示隐藏、切换宠物、设置、重置位置、退出。
- 单实例保护；配置持久化（位置、大小、宠物、开关）。
- justfile 跨平台任务：`doctor/env/dev/test/clean/release`。
- 修复：`pets_dir()`（已导入目录）此前不在扫描根里，导致导入的宠物无法被识别。
- 修复：测试未隔离 `~/.codex/pets` 与 `Path.home()`，断言随本机资源变化。

### 0.1.1（修复“切换宠物后宠物消失”）

- `PetPackage.is_blank()` / `first_visible_state()`：检测空行 / 空图集（全透明精灵图、裁切位置不对）。
- `switch_pet()` 现在先校验宠物包：加载失败或图集无可见画面时保留当前宠物并提示，
  不再把桌面换成「一片空气」；启动阶段无可用宠物才回退内置宠物。
- 切换后调用 `_refresh_window()`：`ensure_on_screen()` + `refresh_native_window()`，
  重新确认窗口可见、在屏幕内并保持置顶（`setWindowFlag` 会隐藏原生窗口，必须紧接 `show()`）。
- 新增 `_hidden_by_user` 状态：用户主动隐藏宠物后，切换宠物不会把窗口强行弹出来。
- `play()` 遇到空状态时自动换成第一个有画面的状态。
- 配置目录健壮性：无应用名的入口（脚本 / 未命名的 QApplication）拿到的只是基础目录，
  现在会自己补上 `DesktopPet` 一级，避免把 `config.json` 倒到公共目录。
- 测试新增 7 项：全透明 / 无法解码的宠物不会顶掉当前宠物、切换后窗口仍在屏幕内、
  隐藏状态不被切换破坏、空图集与空行的包级检测、配置目录名补全。
