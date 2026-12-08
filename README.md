# desktop-pet

桌面宠物应用：加载 Codex Pet 精灵图集（8 列 × 9/11 行，单元格 192×208），
在桌面上显示一只可拖拽、会呼吸、能挥手的小宠物，并通过系统托盘 / 设置页切换宠物与调整行为。

实现基于 **Python 3.10+ / PySide6（Qt 6）**，Electron/Tauri 的方案对比与取舍记录在
[AGENTS.md](AGENTS.md)。开发约定、目录结构与踩坑记录同样见 AGENTS.md。

## 快速开始

```bash
just env      # 创建 .venv 并安装依赖（需要 uv）
just doctor   # 检查项目需求与环境
just dev      # 开发运行
just test     # 离屏跑测试
just release  # 打包单个可执行文件（当前平台，产物在 dist/）
```

Windows 上也可以直接双击 `run.bat` / 运行 `run.ps1`（无控制台窗口）。

## 功能

- Codex Pet 图集解析：v1（9 行动画）/ v2（11 行，多两行注视动画），自动按行播放
- 宠物库：扫描 `~/.codex/pets`、`~/.petdex/pets`、已导入目录与自定义目录，支持文件夹导入
- 窗口：无边框透明、可置顶、可鼠标穿透、拖拽移动、空闲漫游、点击挥手反应
- 托盘菜单：显示/隐藏、切换宠物、设置、重置位置、退出
- 设置页：宠物列表 + 预览、大小滑块、置顶/漫游/穿透/开机自启
- 单实例保护、配置持久化（位置、大小、当前宠物、开关），内置兜底宠物离线可用

## 环境变量

| 变量 | 作用 |
| --- | --- |
| `DESKTOP_PET_HOME` | 覆盖配置目录（默认系统配置目录下的 `DesktopPet`），测试也用它隔离 |
| `CODEX_HOME` | 覆盖 Codex 目录（默认 `~/.codex`），宠物从这里找 |
| `QT_QPA_PLATFORM` | 设为 `offscreen` 时可无窗口运行（测试用） |

## 打包

`just release` 用 PyInstaller 生成单文件可执行程序（Windows：`dist/DesktopPet.exe`，约 32 MB）。
PyInstaller 不能交叉编译，Windows / macOS / Linux 需分别在对应系统上构建。
