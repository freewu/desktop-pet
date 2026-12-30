# AGENTS.md · Desktop Pet 开发记录

桌面宠物（Codex Pet）应用：在桌面上显示一只可拖动的宠物，播放 Codex Pet
精灵图集里的动画，通过系统托盘 / 设置页切换宠物与调整行为。

> 本文件是项目的「开发记录 + 协作约定」，任何改动请同步更新此处。
> 每次开发完成后必须 commit 并 push（见「7. 提交与推送约定」）。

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

## 2. 目录结构

```
main.py                 启动入口（QApplication + 单实例保护 + 控制器）
README.md               英文 README（**默认门面**，GitHub 仓库首页显示的就是它）
README.zh-CN.md         简体中文 README（结构与英文版一一对应）
README.zh-TW.md         繁體中文 README（台灣用語，术语与 pet/locales/zh_TW.py 一致）
logo.png                应用图标源文件（窗口 / 托盘默认图标，256×256 透明 PNG）
logo.ico                由 logo.png 生成的多尺寸图标，仅给 PyInstaller 嵌入 exe 用
pet/
  __init__.py           APP_NAME / __version__
  animations.py         图集规范：列数、单元格尺寸、每一行的动画定义
  package.py            宠物包解析（pet.json、spritesheet 定位）、帧缓存、内置宠物
  builtin.py            内置宠物「小团子」的程序化绘制（无资源依赖的兜底）
  library.py            宠物库：扫描 Codex 目录 / 已导入目录 / 自定义目录，导入文件夹
  config.py             配置读写（AppSettings，后台线程加载）、开机自启（GUI pythonw + autostart.py）
  resources.py          静态资源定位（_MEIPASS / 仓库根目录）与 app_icon()
  petzip.py             宠物包 .zip 打包 / 解包（路径穿越防护、大小与文件数上限）
  logs.py               本地日志 logs/<yyyy-mm-dd>.log + 全局异常钩子 / Qt 消息
  console.py            Windows 控制台窗口辅助：兜底隐藏私有控制台（自启已改用 GUI 子系统）
  importers/            链接导入插件（按域名匹配，一个站点一个模块）
    base.py             插件基类 PetSource、RemotePet、下载 / 校验 / 写盘
    petscodex.py        petscodex.com 插件（详情页 HTML + 固定图集接口）
    codexpets_net.py    codex-pets.net 插件（hash 路由 SPA + /api/pets/<slug>）
    codexpets_net_gallery.py  codexpets.net 插件（/gallery|/pets/<slug> 页面 JSON-LD → R2 图集）
    codexpets_org.py    codexpets.org 插件（/pets/<slug>/pet.json 标准包）
    codex_pets_org.py   codex-pets.org 插件（/pets/<slug> 内嵌详情 + 来源站图集兜底）
    codexpets_app.py    codexpets.app 插件（/pets/<slug> RSC 数据 → Firebase 图集）
    codingpets.py       codingpets.com 插件（/pets/<slug> JSON-LD → Convex 图集）
    petdex.py           petdex.dev 插件（宠物页 JSON-LD + CDN 图集）
  petwindow.py          宠物窗口：无边框透明、置顶、穿透、拖拽、漫游、右键菜单
  settingsdialog.py     设置页（六个 tab：宠物 / 排行榜 / 市场 / 基本 / 交互 / 信息）
  tray.py               系统托盘图标与菜单
  app.py                控制器：窗口 + 托盘 + 设置页 + 配置的粘合层
  singleinstance.py     QLocalServer 单实例（重复启动时唤出设置页）
  bridge.py             本地 HTTP 接口（127.0.0.1 + access token）→ 气泡消息
  bubble.py             宠物头顶的卡通对话气泡（自绘 + 自动淡出 + 鼠标穿透）
  sound.py              气泡提示音（平台系统提示音 / Qt beep 兜底，离屏静默）
  favicons.py           站点 favicon 抓取与缓存（市场 tab 用）
  updater.py            GitHub Release 查询、下载与解压暂存、自替换脚本（无 Qt 对象）
  updatedialog.py       更新对话框：发行说明、下载进度、一键下载并安装
  i18n.py               界面文案翻译：tr() / 语言检测与切换 / 语言表
  theme.py              菜单深色样式（MENU_STYLE）、自绘彩色图标（menu_icon）、
                        宠物 idle 帧菜单图标（pet_icon，20×20，带对勾徽标）
  locales/              五套译文模块：zh_TW.py / en.py / ja.py / es.py（简体中文即原文）
docs/                  官网（GitHub Pages，纯静态、无外部依赖）
  index.html           首页：特性 / 截图 / 下载 / 本地接口 / 常见问题
  style.css            唯一样式表（浅色 + 系统深色模式）
  404.html             404 页（跳回首页）
  i18n.js              官网五语言文案 + 语言切换（data-i18n 属性驱动）
  .nojekyll            关掉 Jekyll，直接按静态文件发布
  images/              官网图片，**全部由 scripts/screenshots.py 生成，不要手工替换**
                        （设置页五种语言各一套 `settings-<tab>[-<lang>].png`）
  pets/deepseek/       首屏可播放演示用的 DeepSeek 宠物（pet.json + spritesheet.webp）
scripts/tasks.py        just doctor / clean / report / manifest / version / release-notes 的实现
scripts/build.py       跨平台打包（PyInstaller + zip），本地与 CI 共用
scripts/screenshots.py 离屏渲染官网截图（设置页六个 tab × 五语言 + 宠物气泡场景 + 分享封面）
scripts/i18n_check.py 翻译覆盖率检查（just i18n）：缺键 / 多余键 / 占位符写错
.github/workflows/release.yml  改版本号后自动三平台打包发版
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
just shots      # 重新生成官网截图 docs/images/*.png（离屏渲染，需本机有宠物）
just i18n       # 检查五种语言的翻译覆盖率（缺键 / 占位符）
just release    # PyInstaller 单文件打包 + 生成 dist/*.zip，并打印产物大小
just release-notes  # 预览发版正文（上个 tag..HEAD 提交汇总），写 dist/release-notes.md
python scripts/tasks.py version          # 打印当前版本号（CI 用）
python scripts/tasks.py release-notes    # 生成 Release 正文（本版本提交汇总 + 安装说明）
```

`just` 在本仓库不需要额外参数；`just test -k xxx` 可透传 pytest 参数
（`test *ARGS` 目标）。

---

## 4. 运行时行为要点

- **宠物搜索优先级**：`已导入`（`<配置目录>/pets`）→ `Codex`（`$CODEX_HOME/pets`，
  默认 `~/.codex/pets`）→ `Petdex`（`~/.petdex/pets`）→ 仓库 `pets/` →
  `settings.extra_dirs` 里的自定义目录；同路径去重，先到先得。
- **配置目录**：`DESKTOP_PET_HOME` 优先；否则 `QStandardPaths.AppConfigLocation`
  （Windows 为 `%LOCALAPPDATA%/DesktopPet/DesktopPet`）。`config.json` 写入采用
  「临时文件 + 替换」，坏文件（JSON 解析失败或顶层不是对象）自动回退默认值；
  `config.last_load_error()` 记下原因。**空文件**（0 字节或只有空白，例如被外部工具
  截断 / 清空）当作还没写过配置：静默用默认值、不弹窗（`last_load_error()` 为空）。
  - **配置异步加载**：`PetApplication.__init__` 先用 `AppSettings()` 默认值建界面，
    守护线程 `_load_settings_worker` 跑 `AppSettings.load()`，完成后 `settingsLoaded`
    信号回主线程 `_on_settings_loaded` → `_apply_loaded_settings()` 热应用（窗口属性、
    气泡、语言、`extra_dirs` 重新 scan、位置、`switch_pet`、bridge、自动更新检查）。
    `start()` 开头若后台已读完就直接应用（正常情况与同步加载表现一致），没读完就先用
    默认值启动，读完再补；**读完前 `_save_settings()` 不写盘**，防止默认值覆盖用户配置。
  - 配置损坏的提示在 `_schedule_config_warning()` 里用 `QTimer.singleShot(0)` + **非模态**
    `QMessageBox`（`_warn_config_error()` / `_config_warning`），不阻塞主程序也不卡宠物；
    随后 `switch_pet()` 把默认配置写回坏文件，下次启动不再报错。
  - `AppSettings.load()` / `save()` 把 `config_path()` 的 `OSError` 也纳入降级（记日志 +
    默认值 / 跳过写盘），后台线程里出现任何异常都回退默认值并带堆栈记日志。
- **找不到宠物时**：回退到第一只可用宠物；一只都没有才用内置宠物 `__builtin__`。
- **v1 / v2 图集**：按 `rows >= 11` 或文件名含 `v2` 判定为 v2，v2 多两行注视动画。
- **移动有角度（倾斜 + 斜向散步）**（`pet/petwindow.py`）：
  - 窗口绘制不再是纯平移：`PetWindow._tilt`（只读属性 `tilt`，单位度，0 = 正立，
    正 = 顺时针 / 向右倾）在 `paintEvent` 里以**底边中心（脚底）**为轴心 `rotate()`
    旋转精灵图，倾斜时宠物不会「离地」；窗口矩形不变（内置宠物 12° 内实测不掉像素）。
  - 散步：`_start_walk()` 除了选左右方向，还会随机一个相对水平线的偏角
    `_walk_angle ∈ ±WALK_MAX_ANGLE(20°)`，`_walk_step()` 按 `cos/sin` 拆成
    `dx/dy`（浮点余量存在 `_walk_accum_x/_walk_accum_y`，攒够 1 px 再 `move()`），
    所以能斜着走、撞到屏幕上下边缘也会停；走路时 `_tilt = direction * WALK_TILT(6°)
    + WALK_TILT_WOBBLE(3°) * sin(phase)`（朝前进方向倾 + 一摇一摆）。
  - 拖拽：`mouseMoveEvent` 按鼠标横向位移 `dx * DRAG_TILT_PER_PX(1.5)` 倾斜，
    角度钳在 ±`DRAG_TILT(12°)`；开始拖拽会 `_stop_walk()`，松手 `_set_tilt(0)` 回正。
  - `_set_tilt()` 统一钳制并只在角度真的变了时 `update()`；切宠物 / 停散步 / 松手都回 0。
    角度常量（`WALK_TILT` / `WALK_MAX_ANGLE` / `DRAG_TILT` …）都在模块顶部，
    测试直接 import 断言，别在测试里写死数字。

- **设置页可编辑宠物名称 / 介绍并写回 `pet.json`**：`pet/settingsdialog.py` 里「宠物」页的
  名称 / 介绍从只读 QLabel 换成 `QLineEdit#petName` + `QPlainTextEdit#petDesc`，输入停顿
  400ms（`_meta_timer` → `_flush_meta_edit()`）或关闭设置页 / 换宠物时立刻调
  `_save_meta_edit()` → `PetLibrary.update_pet_meta()` → `package.write_manifest_meta()`：
  读原清单（优先已有的 `pet.json` / `pet.jsonc` / `manifest.json`，都没有就建 `pet.json`），
  写 `displayName` / `description`，原清单里若有 `name` 键也同步更新，其余字段（`id` /
  `author` / `version` / `spritesheetPath` / 站点 `extra`）原样保留；临时文件
  `.<name>.tmp` + `replace()` 原子写，坏清单原样保留并报错。
  后台保存不弹窗：名称为空（`宠物名称不能为空`）或写入失败写到 `meta_hint`（红色提示），
  不再阻止关闭（也没有「取消」可回滚）；`show_warning=True` 仅保留给弹窗路径。
  内置宠物（`folder is None`）两个控件置灰，`meta_hint` 显示「内置宠物没有 pet.json，
  无法修改名称与介绍」，其余宠物提示「修改名称 / 介绍会立刻写回宠物目录里的 pet.json。」。
  保存成功后 `_refresh_entry_label()` / `_rebuild_leaderboard()`，并发 `petMetaChanged(id)` →
  `PetApplication._on_pet_meta_changed()`：设置页重扫过宠物库，所以先从 `library.get(id)`
  取回最新条目替换控制器手里的旧 `_current_entry`（同时更新 `window.package.meta`、悬停提示
  与托盘 tooltip / 菜单），否则旧对象会让 `retranslate()` 把名称写回旧值。当前宠物不是编辑
  对象时只 `tray.sync_pets()`。测试见 `tests/test_package.py`（`write_manifest_meta`
  保留字段 / 双键名 / 兜底清单 / 坏清单）、`tests/test_library.py`（`update_pet_meta` 写回
  并更新条目）与 `tests/test_ui.py`（实时写回 + 悬停提示刷新 / 空名拒绝 / 关闭时落盘 /
  内置宠物只读）。
- **设置页宠物列表：每行右侧图钉置顶 + 单击预览 / 双击切换桌面宠物**（`pet/settingsdialog.py`）：
  - 配置 `AppSettings.pinned_pets: list[str]`（有序，顺序即列表顺序）；`load()` 清洗非字符串项
    （记 warning 跳过）、strip、去空、保序去重，非 list 回退 `[]`。
  - 列表每行最右侧画置顶图钉：`_PetListWidget`（`QListWidget` 子类）在 `PIN_HIT_WIDTH` 区域捕获
    左键点击、发 `pinClicked(pet_id)`（不改变当前选中项 / 预览 / 桌面宠物）；`_PetItemDelegate`
    在 `_pin_icon_rect()` 处画图钉（已置顶橙色 `menu_icon("pin")` / 未置顶灰色），状态存在
    `item.setData(PIN_ROLE, bool)`；`QListWidget::item` 右侧留 36px padding 避免图钉压住名字。
  - `_ordered_entries()` 按 `pinned_pets` 索引排序（未置顶键为 `len(order)`，保持扫描顺序），
    `_entry_label()` 只在当前宠物名字后加「（当前）」（置顶用图标表达，不再加文字后缀），
    `_refresh_entry_label()` / `_refresh_list_labels()` 复用。
  - 点图钉走 `_on_pin_clicked(pet_id)`：更新 `_settings.pinned_pets`（移除 / 追加）→
    `_reload_pets(select_id=原选中)` 重排并刷新图钉 → `_emit_settings()` 即时写盘；
    **没有 `pin_check` 复选框**（「宠物」页列表操作区只剩刷新 / 导入 / 导出 / 打开所在目录）。
  - **单击列表项只预览**（`currentItemChanged → _on_item_changed()`：刷新预览 / 状态标签 / 名称介绍
    编辑器，不再改 `_settings.pet_id`、不再发 `petChanged`；仅在初始化且 `pet_id` 为空时把它当作
    默认值）；**双击列表项**（`itemDoubleClicked → _on_item_double_clicked()`）才改
    `_settings.pet_id`、刷新「（当前）」标签、发 `petChanged` 并 `_emit_settings()` 切换桌面宠物。
    列表 tooltip 提示「单击预览，双击切换桌面上的宠物；点右侧图钉置顶」。导入宠物仍由
    `_report_import()` → `_mark_current()` 立刻设为当前并切换。
- **宠物上的悬停提示（tooltip）= 宠物名称**（`PetWindow.set_package()` / `retranslate()` 里 `setToolTip(package.meta.name)`）：
  只显示名字，不再拼 `description` 与「拖动可以移动，单击会招手」提示语；
  切语言时同样只重设名字（宠物名是用户数据，不翻译）。
- **开机自启**：仅 Windows（注册表 `HKCU\...\Run`），其他平台 `set_autostart` 返回 False。
  - **根治不再弹出终端窗口**：uv 等 venv 里的 `pythonw.exe` 是控制台子系统（PE subsystem=3）
    trampoline，会再拉起控制台 `python.exe` 并带出 conhost，关掉终端宠物也跟着退出。
    `config._gui_pythonw()` 按 `sys.executable` 同目录 → `sys._base_executable` 同目录 →
    `sys.base_prefix` 找第一个 **PE subsystem=2（GUI）** 的 `pythonw.exe`（uv 的基础 Python
    是 GUI 子系统，优先选中它）。
  - `_write_autostart_launcher()` 在 `<配置目录>/autostart.py` 生成启动脚本：
    `site.addsitedir(<venv>/Lib/site-packages)` + 插入项目根 + `os.chdir(项目根)` +
    `runpy.run_path(main.py)`（GUI 解释器不在 venv 里，靠脚本补依赖与工作目录）。
    `_launch_command()` 返回 `"<gui pythonw>" "<autostart.py>"`（打包后仍是 `"<DesktopPet.exe>"`），
    没有 GUI pythonw 时才退回旧命令。
  - `sync_autostart_command()` 在 `main.py` 的 `controller.start()` 之后调用，老注册表值
    （指向 venv pythonw）会自动迁移成新命令（**不要放进 `PetApplication.start()`**，否则测试
    会误写本机真实 HKCU 注册表）。本机已迁移，重启登录不再出终端。
  - `pet/console.py` 保留作兜底（`main.py` 导入 PySide6 前调 `hide_private_console()`）：
    `GetConsoleProcessList` 里的进程全是 python/pythonw/DesktopPet 才 `ShowWindow(SW_HIDE)`，
    带 cmd/pwsh/bash 之类用户终端则不动。
- **无托盘环境**：关闭宠物窗口即退出程序（否则用户无法结束进程）。
- **链接导入（插件式）**（`pet/importers/`）：`SOURCES` 是插件注册表，按**域名**挑插件
  （`find_source()`），`can_import()` 再加一层 slug 校验；设置页只用这两个函数，
  不再关心具体站点。每个插件只实现 `parse()`（链接 → `Target`，**纯函数不联网**）
  与 `fetch_remote()`（→ `RemotePet`）；下载图集、校验格式与尺寸、按实测行数推断
  v1/v2、生成 `pet.json`、写盘全部在 `base.write_pet_folder()` 里，插件之间不重复实现。
  - 已支持站点（八个）：
    - `petscodex.com`（`/pets/<slug>`、`/zh/pets/<slug>`）：抓详情页取名字 / 介绍 /
      `Uploaded by` 作者，图集走 `/pet-image.php?pet=<slug>&image=spritesheet.webp`；
      站点自带的 `/download.php` zip 需要 CSRF ticket + IP 限流，不调用。
    - `codex-pets.net`（`https://codex-pets.net/#/pets/<slug>`，hash 路由）：`#` 后面
      不发给服务器，所以图集信息走公开 API `GET /api/pets/<slug>` →
      `{"pet": {"displayName", "description", "spritesheetUrl", "kind", ...}}`
      （`/api/pets?limit=20&search=` 是搜索接口，导入不用）。
    - `codexpets.org`（Next.js，`https://codexpets.org/pets/<slug>`）：站点直接按标准
      Codex Pet 目录发布，取 `/pets/<slug>/pet.json`（`displayName` / `description` /
      `spritesheetPath`，无作者字段）+ `/pets/<slug>/spritesheet.webp`；`pet.json` 里
      的额外字段（`author` / `kind` 等）通过 `RemotePet.extra` 原样写回本地 `pet.json`。
    - `codexpets.net`（`https://codexpets.net/gallery/<slug>` 与 `/pets/<slug>`，Next.js）：
      页面 JSON-LD 里 `@id` 以 `#pet` 结尾的节点给出名字（去掉 ` Codex Pet` 后缀）/
      介绍 / `creator.name` 作者 / `keywords` 等，图集地址从页面里的
      `spritesheet.webp` / `spritesheet.png` 绝对 URL 取（R2，路径带 `imported/petdex`
      或 `pets` 前缀，不能按 slug 拼），没有时用 JSON-LD 预览图同目录的 `spritesheet.*`
      兜底；`extra` 保留 `keywords` / `license` / `version` / `datePublished` /
      `dateModified` / `isBasedOn`。**注意模块名 `codexpets_net_gallery.py`**，
      `codexpets_net.py` 是带连字符的 `codex-pets.net`。
    - `codex-pets.org`（`https://codex-pets.org/pets/<slug>`）：页面内嵌 JSON-LD
      `CreativeWork`（`#pet-reference`）与 RSC flight 记录（`$R[n]` 形如
      `{displayName, description, creator, species, tags, source: {pageUrls, primaryUrl,
      manifestUrl}, image_url/spritesheetUrl}`）；图集直连 `assets.codex-pet.org`，
      Cloudflare 拦截时按 `source.pageUrls` 里已支持站点（如 `codexpets.net/gallery/…`、
      `petdex.dev/pets/…`）经 `RemotePet.fallback_pages` 委托对应插件抓图集并保留原页面
      元数据。**注意模块 `codex_pets_org.py` 是带连字符的 `codex-pets.org`，与
      `codexpets.org` 的 `codexpets_org.py` 不同。**
    - `codexpets.app`（Next.js，`https://www.codexpets.app/pets/<slug>`）：解析
      `self.__next_f.push` 的 RSC flight 数据里 `pet` 对象（`displayName` / `description` /
      `authorName` / `tags` / `spritesheetUrl` / `manifestUrl` / `packageUrl`），图集
      `spritesheetUrl` 在 Firebase Storage（带 token 直链）；本机网络无法连
      `firebasestorage.googleapis.com`，所以实网导入只在可访问 Google 的网络下可用。
    - `codingpets.com`（TanStack Start，`https://codingpets.com/pets/<slug>`）：详情页
      `<script type="application/ld+json">` 里的 `SoftwareApplication` 节点给出
      `name`（去掉 ` Codex Pet` 后缀）/ `alternateName` / `description` /
      `author.name` / `keywords`（去掉 `codex pets`、`codex pet` 通用词）与
      `image`（Convex 存储上的图集直链）；JSON-LD 缺图集地址时退回页面渲染数据里的
      `spritesheet_url` 字段。`downloadUrl` 是站点打包的 zip，不调用。
    - `petdex.dev`（Next.js，`https://petdex.dev/pets/<slug>`）：没有公开的 `pet.json`
      （`/pets/<slug>/pet.json`、`/pets/<slug>/spritesheet.webp` 都是 404，
      `/api/pets/<slug>` 要登录返回 401），所以只解析页面里的
      `<script type="application/ld+json">`：`@id` 以 `#pet` 结尾的节点带
      `name` / `description` / `creator.name` / `contentUrl` / `keywords` / `genre`。
      图集在 CDN `assets.petdex.dev/pets/<slug>-<内容哈希>/sprite.webp`（目录名带哈希，
      所以**不能**用 slug 拼路径，必须从页面里取）；宠物 id 仍用页面 slug。
  - 站点自报的 `spriteVersionNumber` 不采信：版本一律按实测行数推断，因为版本决定
    播放哪几行动画，量出来最准。
  - 按尺寸推断版本（行数 ≥ 11 即 v2）；写 `<配置目录>/pets/<slug>/`
    （`spritesheet.webp|png|gif` + 生成的 `pet.json`）。
  - 下载在 `QThread`（`PetLibrary.download_pet`）里跑：那边**不能**创建 `QPixmap`；
    「能不能播放」的校验由主线程 `register_folder()` 完成。
  - 图片不准入：非 webp/png/gif、尺寸异常、超过 32 MB、超时 20 秒均报错并保留旧宠物。
  - **新增站点**：写一个 `PetSource` 子类（声明 `hosts` / `example` / `slug_re`，
    实现 `parse()` 与 `fetch_remote()`），加进 `pet/importers/__init__.py` 的 `SOURCES`；
    设置页与错误提示会自动带上新域名（`sites_hint()` / `example_links()`），不需要改 UI。
- **导入去重**（`pet/library.py`）：判断「同一只宠物」用**精灵图内容指纹**
  （sha256，带 mtime 缓存，`pet_digest()` / `find_duplicate()`），不靠目录名。
  - 文件夹导入落到 `<宠物库>/<manifest id 净化后的名字>`（`safe_folder_name()`），
    同一只宠物永远进同一个目录；目标目录已存在且是另一只宠物才报错。
  - 内容一致 → 不复制，直接返回已有条目（`ImportOutcome.action == "existing"`）；
    id 相同但内容不同 → 覆盖升级（`"updated"`）；新宠物 → `"added"`。
  - zip 先解到 `<宠物库>/.incoming-*` 暂存目录做指纹比对，重复就整个丢掉；
    链接下载同理，重复的副本会被删掉再复用已有条目。
  - `scan()` 也按 **id** 去重（先到先得，根目录优先级即 `default_roots()` 顺序），
    避免同一只宠物同时出现在 `~/.codex/pets` 与已导入目录时列表里出现两份。
  - 结果放在 `PetLibrary.last_import`，设置页 `_report_import()` 据此提示
    「导入成功 / 已更新 / 已经在库里了」。
- **.zip 导入 / 导出**（`pet/petzip.py`）：`pack_pet()` 把宠物目录（`pet.json` +
  图集 + 其他附带文件，忽略 `.DS_Store` / `Thumbs.db` / `__MACOSX`）打成 zip；
  `unpack_pet()` 先校验成员路径（拒绝绝对路径 / `..`；单包 ≤ 64 MB、解包 ≤ 128 MB、
  ≤ 64 个文件），再兼容「平铺」和「套一层目录」两种布局，落到
  `<配置目录>/pets/<manifest id 或净化后的目录名>`（同 id 覆盖旧目录）。
  设置页「导入…」下拉 + 「导出 .zip…」两个入口；内置宠物没有目录，导出按钮置灰。
- **日志**（`pet/logs.py`）：`main()` 开头 `setup_logging()`，写
  `logs/<yyyy-mm-dd>.log`（`DESKTOP_PET_LOG_DIR` 可覆盖；打包后是 exe 同目录，
  源码运行时是 CWD，`logs/` 已忽略）。安装 `sys.excepthook` / `threading.excepthook` /
  Qt 消息处理器，异常都带堆栈落盘；目录不可写时静默降级（不影响启动）。
  **所有被吞掉的异常都要留痕**：配置读写（`config`）、宠物加载（`package`）、
  扫描跳过坏目录 / 算指纹失败（`library`）、zip 读写（`petzip`）、
  站点解析与下载（`import`）、线程里的导入（`settings`）都用
  `get_logger(...).warning(..., exc_info=exc)` / `.exception(...)` 带堆栈记录，
  不要出现只 `pass` 的 `except`。
- **导入即当前**：文件夹 / `.zip` / 站点链接导入成功后，新宠物立刻成为「当前」
  （`_report_import()` → `_mark_current()`：列表加「（当前）」后缀、预览切过去、
  `petChanged` 信号让桌面直接换过去并写配置）；重复导入已存在的宠物也会切过去。
- **本地接口 + 对话气泡**（`pet/bridge.py` + `pet/bubble.py`）：
  - 只监听 `127.0.0.1`（`BIND_HOST`），端口 `bridge_port`（0 = 不监听，默认 8765）；
    `bridge_token` 为空则不校验，非空时要求 `X-Access-Token` 或 `Authorization: Bearer`，
    比较用 `hmac.compare_digest`。接口在 `PetApplication._sync_bridge()` 里按配置起停，
    端口 / token 变了就重启；`BridgeError`（端口被占）只记录 + 在设置页提示，不抛给用户。
  - 端点：
    - `POST /say`（别名 `/`、`/bubble`）：JSON 里 `text`/`message`/`msg`/`say` + 可选
      `seconds`；**可选 `color`/`background`/`bg` 与 `opacity`/`alpha`**（`0.5` 这种小数按比例
      解释成 50%，整数按百分比；钳到 30–100），不传就用配置里的 `bubble_bg` / `bubble_opacity`。
      颜色写错直接 400 `invalid color`（别静默回退，机器调用要能看出自己传错了）。
    - **链接消息**（同一个 `/say`）：`type`/`kind`/`message_type` 写 `link`（或干脆不写，
      只要给了 `url`/`link`/`href`）就是链接消息，链接走
      `url`/`link`/`href`/`open`/`target`，显示文字走 `link_text`/`linkText`/`label`/`link_label`
      （不传就直接显示链接），链接颜色走 `link_color`/`linkColor`/`link_colour`（不传就按
      气泡底色亮度自动选 `LINK_COLOR_DARK` / `LINK_COLOR_LIGHT`，写错直接 400
      `invalid link color`，与底色 `color` 的 `invalid color` 分开报）。
      `{"type": "link", "text": "https://…"}` 这种只给网址的写法
      会把正文当成链接、正文不再重复画一遍（所以「只有链接、没正文」也是合法的）。
      协议只认 `http` / `https` / `mailto`（`normalize_link()`，见 `pet/bubble.py`），
      写错 / 缺链接直接 400 `invalid link`。
    - `POST /action`：`action`/`cmd`/`command`/`do`/`state` + 可选 `loop`；`GET /action?action=&loop=`
      是给浏览器地址栏用的便捷入口（同样校验 token）。动作名走 `ACTION_ALIASES`
      （小写、`_`→`-` 归一，含中文别名：挥手 / 跳跃 / 失败 / 思考…），不认识就 400 并回全部
      可用动作 `ACTIONS`。图集里没有该行（v1 宠物没有 `look-a`/`look-b`）时接口仍回 200，
      只写日志——不把「宠物版本」泄漏成接口错误。
    - `GET /health`（不需要 token）：版本 + `endpoints` + `actions` + `message_types`
      （`["text", "link"]`）。
  - **回响应前先 drain body**：不读完就回错误码（404 / 401 / 400 / 413）并关连接，
    客户端还在写 body，会看到 `ConnectionReset` / `ConnectionAbortedError` 而不是我们的
    响应（CI 上 Windows 偶发，曾卡住 1.0.0 发版）。现在 `Handler._reply()` 开头自动
    `_drain_body()`，按 `_body_consumed` 只读「还没被 `_read_body()` 读走的那部分」
    （没读的才读，读完的跳过），上限 64 KB；抽干时单次读超时 `BODY_DRAIN_TIMEOUT`（1 秒），
    客户端谎报 `Content-Length` 不会把处理线程挂死；`_reply()` 同时把 `close_connection`
    置 True（因为总是发 `Connection: close`）。
  - 讯号：`messageReceived(str, int, str, int, str, str, str)` = 文本 / 秒数（0=默认）/ 底色
    （空=默认）/ 不透明度（0=默认）/ 链接（空=普通文本消息）/ 链接显示文字（空=显示链接本身）/
    链接颜色（空=按底色自动选）；`actionReceived(str, bool)` = 动作名 / 是否循环。
    少传 `link_text` 曾经导致气泡里只显示 URL，传参一路要接全（`BridgeServer` →
    `PetApplication._on_bridge_message` → `SpeechBubble.show_message`）。
  - 线程：`ThreadingHTTPServer` 跑在守护线程里，收到请求只 `emit` 信号；
    窗口操作（气泡 / 动画）在主线程。`stop()` 走 `shutdown()` + `server_close()` + `join(5)`。
  - 动作执行：`PetApplication._on_bridge_action()` → `PetWindow.perform_action(state, loop)`，
    先 `_stop_walk()` + 停随机小动作再播；`loop=False` 播完由 `_finish_action()` 回待机并恢复
    随机小动作，`loop=True` 会重新 `_schedule_ambient()`，保证下一次点击 / 随机动作能接管。
  - 「单条消息临时样式」：`SpeechBubble._style_bg/_style_opacity` 是配置值，
    `show_message(..., background=, opacity=)` 只覆盖**当前这条**（`_bg`/`_opacity`），
    下一条没传就回到配置值，`set_style()` 同时改两边。
  - 气泡是独立的 `Qt.Tool` 窗口：无边框、透明、置顶、`WA_ShowWithoutActivating` +
    `WA_TransparentForMouseEvents` + `NoFocus`，所以不抢焦点也不挡点击；圆角 + 尾巴自绘，
    位置在宠物正上方；上方空间不够时依次改到**右侧 → 左侧**（两侧都不够才落脚下），
    尾巴（`_bubble_path`）跟着换到靠宠物那一边并指向宠物（`placement` = `top` / `right` /
    `left` / `bottom`）；窗口尺寸与文字 / 链接行矩形由 `_apply_geometry()` 按方位重算，最后再按屏幕边界 clamp。
  - **链接消息是唯一的鼠标穿透例外**（`SpeechBubble._set_interactive()`）：带链接的气泡在
    `show()` 前去掉 `WA_TransparentForMouseEvents` 与 `WindowTransparentForInput`（切换窗口
    标志会收起原生窗口，所以必须在 `show()` 之前做），`mousePressEvent`/`mouseReleaseEvent`
    只在 `link_rect()` 里才调 `open_url()`（模块级函数，测试可 monkeypatch），点气泡别处
    `ignore()`、什么也不做；下一条普通消息重新加回穿透。链接行画在正文下面
    （`LINK_GAP`），颜色按底色亮度取 `LINK_COLOR_LIGHT` / `LINK_COLOR_DARK` 并加下划线。
  - **跟随靠 `PetWindow.moved`**（`moveEvent` 里发），不能挂在 `positionChanged` 上：
    那个信号只在拖拽松手 / 散步结束时发，而且会写配置（不能每像素写盘）。
    散步的每一步都会触发 `moved` → `PetApplication._reposition_bubble()`，气泡才跟得上。
  - 排版（`_layout_text()`）：先用 `QFontMetrics.boundingRect` 量出文字尺寸，
    **宽度与高度都要留余量**（行距 + 边框 + 2 px），否则最后一行会被裁掉；
    单个超长单词（URL、英文长串）先按 `TextWordWrap` 量，超出最大宽度就改用
    `TextWrapAnywhere`，并且**每次都从 WordWrap 重新判断**（沿用上一次的 flags 会漏判）。
  - **阴影必须自绘，不能用 `QGraphicsEffect`**（`SHADOW` 常量）：给顶层透明窗口挂
    `QGraphicsDropShadowEffect` 后，效果会把源图缓存住，气泡**显示中**改底色 / 不透明度时
    `update()` 刷不到屏幕上（实测：一直显示旧的白底；`widget.grab()` 却是新颜色，所以
    offscreen 测试抓不到这个 bug）。现在沿路径一圈圈描边画出渐变阴影，窗口四周留
    `SHADOW` 边距，`body_rect()` / `text_area()` 都基于它计算。
  - 外观：`bubble_bg`（任意 `#RRGGBB`，坏值回退白）+ `bubble_opacity`（30–100%），
    深色底按亮度自动切浅色文字；设置页调色 / 拖不透明度滑块走 `settingsChanged` →
    `apply_settings()` 立刻写配置并应用（没有取消回滚）；`_apply_bubble_style()` 只在应用
    配置时按 `settings.bubble_bg` / `bubble_opacity` 刷新气泡。
  - **提示音**（配置 `bubble_sound`，默认 `chime`；设置页「交互 → 提示音」下拉
    `bubble_sound_combo`）：可选 `off`（不播放）/ `chime`（清脆）/ `alert`（警示）/
    `success`（完成）/ `beep`（系统蜂鸣）/ `wind_chime`（风铃声）/ `bell`（铃铛声）/
    `phone`（电话音）/ `pop`（气泡音）/ `marimba`（木琴音），选项常量在 `pet/config.py`
    （`BUBBLE_SOUND_OFF` / `BUBBLE_SOUND_DEFAULT` / `BUBBLE_SOUND_CHOICES`）；旧配置的布尔值
    自动迁移（`true` → 默认音色，`false` → `off`），非法值回退默认并记日志。
    `SpeechBubble.show_message()` 返回是否真的显示了；`PetApplication._show_bridge_message()` /
    `_on_bubble_preview()` 只在气泡真的显示时调 `_play_bubble_sound()`（`off` 直接跳过；
    `message_queue` 下每条真正出队展示时才响，隐藏宠物 / 空消息不响）。`pet/sound.py` 不依赖
    QtMultimedia：Windows 用 `winsound.MessageBeep` 不同系统音、macOS 用 `afplay` 播
    `Glass/Ping/Hero.aiff`、Linux 用 `canberra-gtk-play -i message|dialog-warning|complete`，
    `beep` 和所有后端不可用 / 失败时退回 `QApplication.beep()`。后五种音色（`SYNTH_SOUND_CHOICES`）
    用纯 Python（`wave` + `math`，22050 Hz 单声道 16-bit）现场合成短 WAV，缓存在
    `<配置目录>/cache/sounds/<choice>.wav` 后再用系统播放器播（Windows
    `winsound.PlaySound(SND_FILENAME|SND_ASYNC)`、macOS `afplay`、Linux 依次找
    `canberra-gtk-play -f` / `paplay` / `pw-play` / `aplay` / `ffplay` / `play`）；
    任何失败只记日志；`QT_QPA_PLATFORM=offscreen` 或 `DESKTOP_PET_SILENT=1` 时静默
    （测试不真发声）。
  - 宠物被用户隐藏时收到的消息直接忽略（只写 debug 日志），`_on_window_hidden()` 也会收起气泡。
  - **消息队列**（配置 `message_queue`，设置页「交互 → 启用消息队列（逐条显示，不互相覆盖）」，
    默认开、和其他 checkbox 一样默认勾选）：开启时 `_on_bridge_message()` 把消息入队
    `_message_queue`，`_show_next_queued_message()` 每次只展示队首，并用单次 `QTimer`
    （`max(1, seconds) * 1000 + QUEUE_GAP_MS`，`QUEUE_GAP_MS = 250` 留给 180ms 淡出）等这条
    驻留够时间再播下一条；关闭时直接把消息交给 `bubble.show_message()` 立刻替换当前气泡。
    关掉队列（`apply_settings()`）、宠物隐藏（`_on_window_hidden()`）或退出会
    `_clear_message_queue()` 丢弃待播消息，避免过一会儿突然冒旧气泡。
- **托盘菜单 / 宠物右键菜单**（`pet/theme.py`）：两边的 QMenu 都套 `MENU_STYLE`（深底 +
  圆角 + 选中行淡蓝底，和设置页同一个色系）。
  - **「切换宠物」的图标 = 这只宠物的 idle 首帧**（`pet_icon(entry, checked)`，20×20）：
    取 `entry.thumbnail()`（idle 首帧）按 2 倍渲染缩进 20px，当前那只右下角叠一个
    **白底深蓝勾 + 深色描边**的小圆徽标（蓝底白勾试过，蓝精灵图上完全看不见）。
    图集坏掉 / 全透明就回落到 `menu_icon("dot" / "check", dot_color(id))`，菜单里不会出现空图标。
  - **图标是懒加载的**：`sync_pets()` / `_build_pet_menu()` 先挂占位圆点 / 对勾，
    真正的精灵图图标接在子菜单 `aboutToShow` → `upgrade_pet_icons(items)` 里现算
    （第一次展开 ~0.25s，之后走 `_PET_ICON_CACHE`，键是 `目录|id + 图集 mtime + 是否当前`）。
    这样启动时**不用**把整库宠物图集都解码一遍（实测切图标前 `start()` 0.28s → 现在 0.10s）。
  - **其它图标全部 QPainter 现画**（`menu_icon(kind, color=None)`，18×18：彩色圆角方块 +
    深色字形，字形有 `eye` / `eye-off` / `gear` / `target` / `power` / `paw` / `globe` /
    `update` / `pin` / `folder` / `check` / `dot`）。**不要用 emoji**：offscreen 平台没有
    字形，会画成方框，也测不了。
  - **图标 pixmap 一律 2 倍渲染**（`ICON_SCALE = 2`）：`QPixmap(size*2, size*2)` +
    `setDevicePixelRatio(2)`，`QPainter` 的坐标就已经是逻辑像素——**不要再 `scale(2,2)`**，
    再乘一次等于放大一倍、只留左上角那一块在 20×20 的图里（实测：对勾徽标被裁到只剩右下角几个点）。
    位图源（精灵图）要缩到设备像素后 `setDevicePixelRatio(2)` 再 `drawPixmap`（用
    `deviceIndependentSize()` 算居中偏移），否则发虚。
  - **勾选状态用图标表达**：QSS 下的原生勾选框经常根本画不出来（实测 Fusion 与
    windowsvista 都不画），所以 `MENU_STYLE` 把 `QMenu::indicator` 收成 0×0，
    “当前宠物 / 当前语言”改用 `menu_icon("check")`（蓝底对勾）或宠物图标上的对勾徽标，
    其余用 `menu_icon("dot", dot_color(名字))` 彩色圆点。
  - 宠物菜单的“隐藏 / 显示宠物”按 `window.isVisible()` 选文字和图标（eye / eye-off）。
  - **窗口置顶开关**（`always_on_top`，与设置页宠物列表的「置顶排序」是两回事）：
    托盘 `_top_action` 与宠物右键菜单都有「始终显示在最前面」可勾选项，设置页的 `top_check`
    放在「基本 → 行为」组；点一下 `PetApplication.set_always_on_top()` 立即调
    `PetWindow.set_always_on_top()`（`raise_()` 保证重新上顶）、同步托盘图标与设置页
    `top_check`（`sync_always_on_top()`，blockSignals 防回写）并 `_save_settings()`。
    菜单勾选态用图标表达：选中 = `check`，未选 = `pin`；`PetWindow.always_on_top` 只读属性
    暴露当前状态。
  - **打开所在目录**：宠物右键菜单 / 托盘菜单 / 设置页「宠物」页都有「打开所在目录」，
    用 `QDesktopServices.openUrl(QUrl.fromLocalFile(entry.meta.folder))` 打开当前（或选中）
    宠物的磁盘目录；内置宠物（`entry.meta.builtin` 或 `folder is None`）按钮 / 菜单项置灰
    （托盘在 `sync_pets()` 里按当前宠物状态启用，设置页在 `_on_item_changed()` 里切换
    `open_folder_button`）。
  - macOS 的托盘菜单是原生菜单，QSS 会被忽略（只是跟随系统外观），功能不受影响。
- **更新检测 / 自更新**（`pet/updater.py` + `pet/updatedialog.py`）：
  - 启动 4 秒后（`PetApplication.AUTO_UPDATE_DELAY_MS`）向 `RELEASES_API_URL`
    （GitHub `releases/latest`）查询；`settings.check_updates` 为 False 或
    `DESKTOP_PET_OFFLINE=1` 时不发请求。用守护线程 + `_UpdateChecker(QObject)` 的
    `checked` / `failed` 信号（`QueuedConnection`）把结果送回主线程，不阻塞退出。
  - **API 限流自动退回 Atom 订阅**：未登录调用 GitHub API 每小时只有 60 次（共享出口 IP
    很容易 403 `rate limit exceeded`）。`_http_get()` 遇到 403 / 429 限流（`X-RateLimit-Remaining: 0`
    或消息含 `rate limit`）抛 `_RateLimited`；`fetch_latest()` 默认实现改抓
    `RELEASES_FEED_URL`（`<PROJECT_URL>/releases.atom`，不计入 API 限额），由 `parse_feed()`
    解析最新 entry：tag 从 `/releases/tag/<tag>` 链接取、说明把 `<content>` HTML 转纯文本、
    下载地址按 `releases/download/<tag>/DesktopPet-<version>-<平台>-<架构>.zip` 的命名规则拼
    （`RELEASES_ASSET_PLATFORMS`，与 `scripts/build.py` 一致，size 未知为 0）。自定义 `fetch`
    不触发回退；API 与订阅都失败时若原因是限流会给出友好文案（「GitHub 接口请求过于频繁」）。
  - 自动检查（`manual=False`）发现新版本只发托盘通知 `tray.notify_update(version)`；
    点通知（`QSystemTrayIcon.messageClicked` → `updateNotificationClicked`）才打开
    `UpdateDialog` 并开始下载。手动检查（托盘 / 宠物右键菜单「检查更新…」、设置页
    「信息 → 检查更新…」）**立刻**弹出「正在检查更新…」窗口并显示结果或错误。
  - **更新代理**（配置字段 `proxy`，设置页「基本 → 更新代理」）：`config.normalize_proxy()`
    校验并规范化（空 = 直连或跟随系统环境变量；缺协议补 `http://`；接受
    `http` / `https` / `socks` / `socks4` / `socks4a` / `socks5` / `socks5h`，socks 缺端口补 1080；
    拒绝空主机 / 坏端口 / 空白 / 带路径查询 / 其他协议），坏值在 `load()` 里记日志后回退空串。
    `AppSettings.proxy` → `_UpdateChecker(proxy)` → `updater.check_for_update(proxy=)` →
    `fetch_latest` 默认 `_http_get(proxy=)`；`UpdateDialog(proxy=)` → `_DownloadWorker(proxy=)` →
    `updater.download_update(proxy=)` → `_open_url(proxy=)`。`updater._proxy_opener()` 非空时：
    http / https 建 `urllib.request.ProxyHandler({"http": addr, "https": addr})` 的 opener；
    socks 用 PySocks（`requirements.txt` 里 `PySocks>=1.7.1`，延迟 import）——
    `_socks_proxy_config()` 解析地址，`_SocksProxyHandler`（自定义 `HTTPConnection` /
    `HTTPSConnection` 子类，`connect()` 走 `socks.socksocket`，支持 `socks4` / `socks4a` /
    `socks5` / `socks5h`、用户名密码、`rdns`）替换默认代理，并附带空 `ProxyHandler({})`
    顶掉环境变量代理；缺 PySocks 抛 `UpdateError(tr("缺少 PySocks 依赖，无法使用 SOCKS 代理"))`。
    地址为空则继续走 `urlopen`（默认 / 系统环境变量）；非法值抛
    `UpdateError(tr("代理地址不合法：{value}"))`。
    设置页输入框实时校验：非法时显示红字且**不发** `settingsChanged`（`result_settings()`
    回落到上一个合法值），合法时立刻发 `settingsChanged` 写配置并应用。
  - **手动检查全程不等主线程**：`check_for_updates(manual=True)` 立刻用
    `UpdateDialog(None, checking=True)` 开「正在检查更新…」窗口（忙碌进度条 + 只有
    「取消」按钮），网络仍在守护线程里跑；结果回来由 `apply_result()` 原地换正文
    （不重建窗口、不闪）。检查中用户关掉窗口由 `_manual_dismissed` 记住，迟到结果
    不再弹出。离线时直接弹错误（不进线程）。
  - 识别平台安装包按 `DesktopPet-<version>-<platform>-<arch>.zip` 的 `platform_tag()`
    （`windows-x86_64` / `macos-arm64` / `linux-x86_64`），与 `scripts/build.py` 一致。
  - 下载在 `_DownloadWorker(QThread)` 里：`updater.download_update()` 写到
    `<配置目录>/updates/<asset>.part`，校验 256 MB 上限 + `zipfile.is_zipfile` 后再
    rename；`stage_update()` 解压到 `staging/`（路径穿越 / 64 个文件 / 512 MB 上限）
    并找出 `DesktopPet.exe`（Windows）、`DesktopPet.app`（macOS）或 `DesktopPet`
    （Linux）。**线程里不建任何 Qt GUI 对象**；`updatedialog._ACTIVE_WORKERS` 持有引用
    防止关闭对话框时 QThread 被销毁。
  - 替换程序靠外部脚本：`schedule_install()` 在 `updates/` 写 `apply-update.ps1`
    （utf-8-sig BOM，PowerShell 5.1 中文路径必需；`Wait-Process -Id <pid> -Timeout 30`
    等旧进程退出后 `Copy-Item` + `File.Copy` 重试覆盖、`Start-Process` 重启、删掉自己）
    或 `apply-update.sh`（`kill -0` 等待、`mv -f`、`nohup` 重启、`chmod 755`），
    然后 `_spawn_detached` 启动它；macOS 目标是 `DesktopPet.app` 整个目录。
  - 源码运行（`sys.frozen` 不存在）不能自替换：对话框禁用「下载并安装」并提示去下载页；
    当前平台没有对应 asset 时同理。按钮「打开下载页」用 `QDesktopServices.openUrl`
    打开 `html_url`。新增文案全部已进 `pet/locales/` 四份译文（`just i18n` 244/244）。
- **设置页「交互 → 动作」**（`actionPreviewed(str, bool)` → `PetApplication._on_action_previewed`
  → `PetWindow.perform_action`）：下拉只列**当前宠物图集里有的**动作（所以 v1 宠物看不到
  `look-a` / `look-b`），可勾「循环」；点按钮立刻让桌面上的宠物做一次，不写配置。
  旁边那条 curl 由 `_refresh_action_hint()` 现拼（动作 / 循环 / 端口 / token 四个值一起变），
  与 `/action` 接口完全等价。宠物被隐藏时点按钮会先把它请出来（用户显式操作，不能没反应）。
  接口那块只留 `/say` 的示例，`/action` 的示例统一放在「动作」里，别两处各写一份。
- **设置页「交互 → 命令」是一个下拉（`command_combo`）**：分类定义在
  `settingsdialog.COMMAND_EXAMPLES`（`(翻译键, 内部标识)` 元组）——「说一句话（文本）」/
  「说一句话（链接）」/「查健康状态」。下拉里选哪一条，`_refresh_bridge_hint()` 就**只**
  生成那一条 curl（端口 / token / 时长一变跟着变），不再把三条命令堆在一个 QLabel 里。
  测试断言的是 `itemData()` 顺序与「切分类只换一条 curl」，别断言 QLabel 里有几条 `curl`。
  命令提示与「动作 → 让它做这个动作」下面的 curl 各带一组「复制」/「执行」按钮
  （`copy_command_button` / `copy_action_button` → `_copy_hint()`，`run_command_button` /
  `run_action_button` → `_run_hint()`），复制的是当前 QLabel 里的整条命令，按钮文字闪
  「已复制」1.2 秒后恢复；「执行」用 `run_curl()`（`QProcess`，`split_curl()` 按 shell
  规则拆参数、跳过 `#` 注释行，超时 5 秒，不是 curl 的命令直接拒绝）把输出（≤ 300 字）
  写到提示下面的 `command_result` / `action_result` 标签（默认隐藏，命令一变就收起来）。
  `test_copy_curl_buttons` / `test_run_curl_buttons` / `test_split_curl_skips_comment_and_handles_quotes`
  锁住（测试里 mock 掉 `run_curl`，不真起进程）。
  链接消息示例里的 `url` 必须是**真链接**（`https://example.com/build/42`）：写 `https://…`
  这种占位符会被 `normalize_link()` 拒掉，点「执行」只拿到 400 `invalid link`。
- **按钮配色分两层**（`settingsdialog.STYLE`）：
  - 主操作（`从链接导入…` / `反馈问题…`）用 `objectName("primary")` —— 实心蓝
    `#3d7cf4` + 白字，一个对话框只该有一两个；
  - 「动手做点什么」的按钮（`导入…`（QToolButton）、`随机生成`、`预览气泡`、
    `让它做这个动作`）用 `objectName("accent")` —— 淡蓝底 `rgba(61,124,244,0.20)` +
    蓝字 `#c3d8ff` + 半透蓝描边，hover 加浓、pressed 再深一档；
  - 工具按钮（刷新 / 导出 / 复制 / 恢复默认 / 打开目录）保持中性灰 `#2c3543`，
    **不要满屏涂蓝**，否则主次分不开。
  - 信息页的链接色不归 QSS 管（QLabel 的 `<a>` 默认画成 `#0000ff`，深色底上刺眼），
    所以用 `settingsdialog._link(url, text)` 拼内联 `style="color:{LINK_COLOR}"`（`#6aa2ff`）；
    新加链接一律走它，别手写裸 `<a href>`。
- **交互页套了 `QScrollArea`**（`widgetResizable`，横向滚动条关闭）：内容比一屏高时出纵向
  滚动条，宁滚不裁控件；设置页最小尺寸已调到 **900×720**，默认尺寸下刚好不出现滚动条。
  往这个页面加控件后要重新量一次（对比 `viewport()` 与内容 `size()`，再看
  `verticalScrollBar().isVisible()`）。
- **多语言**（`pet/i18n.py` + `pet/locales/`）：
  - 源码文案一律写**简体中文原文**，显示的每一处包 `tr("…")`；中文原文就是 msgid，
    也是缺译文时的兜底（所以 zh_CN 没有译文表，`_ensure_catalogs()` 里也不登记它）。
  - 译文是普通 py 模块（`pet/locales/<代码>.py` 里一个 `MESSAGES: dict[str, str]`），
    不引 `.ts/.qm`，打包不用带额外数据文件；**加一门语言** = 加一个模块 + 在 `LANGUAGES`
    与 `_ensure_catalogs()` 里登记 + 照着中文键补满。
  - `tr(text, **kwargs)`：带 kwargs 时走 `str.format`，译文必须保留同名占位符
    （`i18n_check.placeholders()` 校验）；**不带 kwargs 时完全不 format**，正文里的
    `{这种}` 花括号不会被吃掉；译文占位符写坏不抛异常，回落原文。
  - 语言代码容错集中在 `normalize()`：`en-US`→`en`、`zh-Hant-HK`→`zh_TW`、
    `zh_CN`/未知值→`zh_CN`；配置里存 `AUTO_CODE="auto"` 表示跟随系统。
  - `system_language()` 先问 Qt（`_qt_locale_name()` → `QLocale.system().name()`），
    再退回 `LC_ALL` / `LANG` / `locale.getlocale()`；把 Qt 探测抽成模块级函数是为了测试能
    `monkeypatch.setattr(i18n, "_qt_locale_name", lambda: None)`，不依赖本机 locale。
  - 切语言**不用重启**：`PetApplication.apply_settings()` 发现 `changed_language` 就
    `_apply_language()` → `set_language()` + `tray.retranslate()` + `window.retranslate()`
    + `self._dialog.sync_language(...)` + 重设 tooltip。设置页**不重建窗口**（用户正站在
    里面按按钮，重建会跳），而是 `retranslate()` 按 `SETTINGS_TEXTS` 三元组表
    `(翻译键, 控件属性名, 赋值方法)` 逐项重设静态文案、重写动态区域（语言下拉 /
    提示音下拉 / curl 提示 / 动作下拉 / 状态标签 / 列表标签 / 排行榜 / 市场卡片
    `SiteCard.retranslate()`），当前 tab（`tabs.currentIndex()`）、输入内容、选中项与
    滚动位置都保持不变；接口状态 `_bridge_status` 存语言无关的 `""` / `"running:<port>"` /
    `"error:<详情>"`，由 `_bridge_status_text()` 现译，`_bridge_notice == "token_copied"`
    同理。
  - **不翻译**：`objectName` / 配置键名 / 日志（中文更好排查）/ 接口 `error` 字段 /
    curl 示例 / 宠物名等用户数据；`STATE_LABELS` 的值算翻译键（`state_label()` 里过一遍
    `tr()`），`settingsdialog.COMMAND_EXAMPLES` 的第一列也是（`tr(label)` 进下拉），
    `settingsdialog.SETTINGS_TEXTS` 每项第一列与导入器 `PetSource.blurb` 也是。
    这几张表都由 `i18n_check.TRANSLATED_TABLES` 显式列出：`collect_keys()` 除了字面
    `tr("…")`，还会把表里的字符串算进来（字典取值、元组取每项第一个字符串、单个字符串常量），
    否则「用变量传进 `tr()`」的键会被当成多余译文报出来。
  - `just i18n`（`scripts/i18n_check.py`）报缺键 / 多余键 / 占位符不一致，
    `--list` / `--missing <语言>` / `--json` 三种输出。
  - **托盘也能切语言**：菜单里的「界面语言」子菜单（`PetTray._sync_language_menu()`，
    跟随系统 + 五种语言，`QActionGroup` 单选打勾）→ `languageSelected(str)` →
    `PetApplication.select_language()`：立刻 `set_language()` + 写配置 + `_apply_language()`，
    不用打开设置页。点已选中的那项不重复写盘。语言名用各自母语，本身不翻译；
    「跟随系统（{name}）」里的 name 来自 `language_name(system_language())`。
  - 从托盘换语言时如果设置页正开着，`_apply_language()` 调
    `SettingsDialog.sync_language()`：用 `blockSignals` 把下拉拨过去（不触发回写）并
    立刻 `retranslate()` 原地重译页面。
- **排行榜 tab（累计展示时长）**：`AppSettings.pet_display_seconds: dict[str, int]` 记录每只宠物的累计秒数，
  随 `config.json` 持久化（`load()` 清洗：只接受非空字符串键与正整数值，布尔 / 非整数 / 负数跳过并带堆栈记日志，同 id 累加）。
  控制器在窗口可见且已启动、配置已加载、未被用户隐藏时累计当前宠物（`DISPLAY_SAVE_INTERVAL_MS = 60_000`
  定时落盘，`_display_usage_snapshot()` 含尚未落盘的当前会话；切换宠物 / 隐藏 / 停止计时时先结算）。
  `SettingsDialog(usage_provider=...)` 打开「排行榜」时按 `(-seconds, name.lower(), id)` 排序展示
  排名、缩略图（失败退回站点字母徽标）、名字和 `format_display_duration()` 格式化时长（小时 / 分 / 秒），
  该 tab 激活时每秒刷新、离开或关闭对话框时停止计时器；顺序变化才重建行，否则只更新数字。
  配置异步加载完成前不写盘，`apply_settings()` 用控制器手上最新的展示时长而不是旧配置，避免覆盖统计。
- **设置页 checkbox 默认全选**：`AppSettings` 默认值 `always_on_top / wander /
  click_through / autostart / check_updates / message_queue` 都是 `True`，`bridge_port` 默认
  `DEFAULT_BRIDGE_PORT`（8765，本地接口默认开启）；「动作」里的「循环」复选框也默认勾上。
  开机自启复选框 = `self._settings.autostart or is_autostart_enabled()`（配置里关掉且
  注册表里没有才不勾），非 Windows 仍置灰。
- **设置页所有改动即时生效（没有确定 / 取消按钮）**：
  - `SettingsDialog` 底部只有版本号，`button_box` / `ok_button` / `cancel_button` 已删；
    唯一出口是 `settingsChanged = Signal(object)`（携带 `result_settings()` 的完整
    `AppSettings` 快照）→ `PetApplication.apply_settings()`：立刻应用窗口属性、大小、气泡样式、
    语言、接口重启等并写盘；关闭设置页（`_on_dialog_finished`）只 `deleteLater()`，
    不再有取消回滚。
  - `_build_ui()` + `_reload_pets()` 期间 `self._initializing = True`，`_emit_settings()` 短路；
    初始化完成后才 `_connect_live_settings()` 接线，避免程序内回填控件触发写盘。
  - 接线控件：`top_check` / `wander_check` / `through_check` / `update_check` /
    `bridge_check` / `message_queue_check`、`language_combo`、`bridge_port` / `bridge_token` /
    `bubble_seconds`、气泡颜色 / 不透明度（`_preview_style()`）、大小滑块与 `−` / `+`
    （`_on_size_changed()`）、代理输入（合法时）都调 `_emit_settings()`；开机自启
    `autostart_check.toggled → _on_autostart_toggled()` 先 `set_autostart(checked)` 再发信号。
    列表每行右侧图钉的 `pinClicked` → `_on_pin_clicked()` 不在复选框列表里，单独即时写盘。
    `preview` 状态标签、气泡预览（`bubblePreview`）、动作试演（`actionPreviewed`）仍只做预览
    不写配置。
  - 列表选中项变化（`_on_item_changed`）：先 flush 上一只宠物的名称编辑，再切预览 / 状态标签 /
    名称介绍编辑器，**不切换桌面宠物**（初始化时若 `pet_id` 为空才填默认值）；切换桌面宠物要
    **双击**列表项（`_on_item_double_clicked`）：改 `_settings.pet_id`、`_refresh_list_labels()`
    重画「（当前）」后缀、`petChanged.emit(entry.id)` + `_emit_settings()`。
    `_on_pin_clicked()` 只改 `pinned_pets`、重排列表（保留选中项）并 `_emit_settings()`。
  - 名称 / 介绍防抖 400ms（`_meta_timer`），`done()` 与换宠前都会 `_flush_meta_edit()`，
    保证关闭设置页时未落盘的输入也写回。
  - 接口起停后 `PetApplication._sync_bridge_status_to_dialog()` 把状态推给
    `SettingsDialog.sync_bridge_status()`，`bridge_state` 立刻更新；`_on_bridge_toggled` /
    `result_settings()` 里端口按 `bridge_check.isChecked()` 决定（关掉 = 0）。
  - 设置页初始化时控件回填在接线前发生，因此不会误触发即时生效。
- **预览状态标签**：预览卡片底部是一排彩色标签（`FlowLayout` + `state_tags` +
  `QButtonGroup` 单选），按 `package.state_names` 生成：中文名 `state_label()`，
  颜色 `state_color()`（`STATE_COLORS` 一状态一色，未知状态从 `FALLBACK_COLORS` 稳定取色）。
  选中 = 该色填充 + 深色加粗文字，未选中 = 同色描边。点击只换 `PetPreview.set_state()`，
  不碰桌面上的宠物，也不写配置；切宠物时重建标签并回 `idle`。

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
   否则 Qt 定时器会让进程不退出。夹具现在在 `conftest.py`（`test_import.py` /
   `test_import_sources.py` 也用它）。
5. **测试里禁止真联网**：`pet.importers.import_from_url(fetch=...)` 或
   `monkeypatch.setattr(pet.importers, "fetch_bytes", fake)` 换成假的 fetch；
   测试图集用 `QImage` 现造（1536×1872 / 1536×2288），不要提交二进制 fixture。
6. 后台下载线程的测试：`worker.wait()` 后还要 `processEvents()` 让 queued 信号送达；
   同时 mock 掉 `QMessageBox.*`（offscreen 下模态框不会自动关闭）。
7. **透明窗口的「看着对不对」offscreen 测不出来**：`widget.grab()` 是重新渲染一遍 widget，
   走不到平台的合成 / 效果缓存路径（气泡改色不生效就是这么漏掉的）。
   取舍：能用「结构性断言」就别抓像素——例如断言 `bubble.graphicsEffect() is None`
   直接把根因锁住；真要抓像素，用 `QScreen.grabWindow(0, x, y, w, h)` 在真机型上跑
   一次（脚本里 `show()` + `processEvents()` 循环几十帧再截图）。
7. 日志测试用 `DESKTOP_PET_LOG_DIR` 指到临时目录，**别让测试往仓库根目录写 `logs/`**；
   验证线程异常时直接调 `logs._make_thread_excepthook()` 返回的钩子，真起线程会让
   pytest 报 `PytestUnhandledThreadExceptionWarning`。
8. **半透明底色要抓父窗口才看得到混色**：按钮（QSS `rgba(...)` 底）单独 `btn.grab()`
   拿到的是**未混色**的颜色（看起来像实心 `#3d7cf4`），得 `dialog.grab()` 再按
   `btn.mapTo(dialog, …)` 取像素，才是屏幕上真正的 `#283856`。断言配色就断言
   `objectName()` / 样式表里有那条规则，别抓单控件的像素。
8. 新增站点插件必须给 `parse()` / `fetch_remote()` 写**离线**用例（`fake_fetch` +
   假 JSON / 假 HTML），`test_import_sources.py` 已有四个站点的四组用例。
9. 译文改动跑 `tests/test_i18n.py`（`just test -k i18n`）：它用 `importlib` 加载
   `scripts/i18n_check.py`，断言「源码里的键 ⊆ 每种语言的译文」「没有多余键」
   「占位符一一对应」；另有 `tr()` 回落 / 不 format / 坏占位符不崩等用例。
   `autouse` 的 `_restore_language` 夹具会在每个用例后把语言复位，别删。
10. 导入相关改动必须跑 `tests/test_dedup.py`：内容重复 → `existing`、内容更新 →
   `updated`、两个不同 id 撞同一个目录名 → 报错，且宠物库目录里只能留一份。
11. **测试必须钉住界面语言**：`tests/conftest.py` 的 autouse 夹具 `pinned_language` 把
   `_qt_locale_name()` 置空、`LANGUAGE` / `LC_ALL` 清掉、`LANG` 设成 `zh_CN.UTF-8`，
   并在每条用例前后 `set_language("zh_CN")`。断言里写的就是简体 msgid，
   不钉住的话「跟随系统」在 CI 的英文 runner 上会切成 `en`，一批文案断言全挂
   （v0.8.0 首次自动发版就是因为这个红的，本地 zh_CN 机器上一点问题没有）。
   需要测语言探测的用例自己 `monkeypatch` `_qt_locale_name` / 环境变量，会覆盖夹具的设置。
   验证办法：`LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en_US python -m pytest -q`
   也要全绿。
12. **提示音测试不要真发声**：`pet/sound.py` 在 `QT_QPA_PLATFORM=offscreen`（conftest 默认）或
   `DESKTOP_PET_SILENT=1` 时直接返回 `False`，测试用 monkeypatch 替 `_play_*` / `_beep`
   或 `pet.app.play_notification_sound` 断言调用，别真的调系统播放器。
13. **异步配置 / 开机自启测试坑**：测「配置异步加载不阻塞启动」用 `monkeypatch` 把
   `AppSettings.load` 换成 `threading.Event.wait()` 卡住，断言 `start()` 立刻出窗口、
   默认值未写盘，`release.set()` 后 `processEvents()` 等 `_settings_loaded`；损坏配置弹窗
   断言 `controller._config_warning` 是**非模态** `QMessageBox`（`_config_warning` 关了要
   `close()`，否则 offscreen 下残留）。
   **macOS 的 offscreen 平台下 `QMessageBox` 的标题根本拿不到**（构造参数和 `setWindowTitle()`
   都留不住，`windowTitle()` 恒为空），所以 `test_corrupt_config_uses_defaults_and_warns_with_popup`
   只在 `sys.platform != "darwin"` 时断言标题，正文与行为所有平台都验；别为了修 CI 去改
   产品代码的弹窗构造，也别在 macOS 上断言标题。`sync_autostart_command()` 只在 `main.py` 调，
   测试用假 `winreg` 模块 + Windows skipif，**绝不能**在 controller 测试里碰真实注册表。

---

## 6. 打包发布

> **规则：改版本号（`pet/__init__.py` 的 `__version__`）才等于发版——只有用户明确
> 说「改版本号 / 发版」时才动它。日常改动（新功能、修 bug、文档）一律不改版本号，
> 直接提交即可，否则每次 push 都会白跑一轮三平台 Release。**
> 一旦改了版本号，push 到 main 就会自动触发 GitHub Actions，在 Windows / macOS /
> Linux 三个平台各构建一个单文件可执行程序，并发布到 GitHub Release `v<version>`；
> 版本号变更必须和该版本的代码 / 文档写在同一个提交里。
> （工作流：`.github/workflows/release.yml`）
>
> **规则：Release 正文 = 本版本的提交汇总。** 正文由
> `python scripts/tasks.py release-notes` 生成：「Desktop Pet v<version>」标题 +
> 「本版本改动（v<version> 相对 <上一个 tag>，共 N 个提交）」的提交列表
> （短哈希 + 提交标题，按时间正序，跳过 merge 提交）+ 各平台下载安装说明。
> **不要**手写 / 手改 Release 正文，也不要用 `generate_release_notes`
> （GitHub 自动生成的版本不带本项目的提交汇总，两者只能留一个）。
> 所以提交信息要把「这一版做了什么」写清楚：它会原样出现在 Release 里。

- Release 正文也只有一份：`scripts/tasks.py release-notes`（`--output` 指定写入路径，
  默认 `dist/release-notes.md`；`--previous` 可手动指定对比的旧 tag）。
  `previous_tag()` 从 `git tag --list "v*"` 里取「版本号比当前小」的最大值，
  **区间靠 tag 算**，所以 CI 的 `actions/checkout` 必须 `fetch-depth: 0` +
  `fetch-tags: true`（浅克隆算不出上一个版本，正文会退化成最近 50 条提交）；
  publish job 也要 checkout（要读 git 历史），用 `body_path` 交给
  `softprops/action-gh-release`。
- 打包逻辑只有一份：`scripts/build.py`。本地 `just release` 与 CI 都调它，
  避免两条命令逐步跑偏：
  - PyInstaller 参数：`--onefile --windowed --name DesktopPet`；
  - `--icon logo.ico` 只在 Windows 传（macOS 要 `.icns`、Linux 会忽略，
    传了反而可能因为缺少 Pillow 转换而失败）；
  - `--add-data logo.png<;|:>.` 随包带入运行时的托盘 / 窗口图标；
  - 产物：`dist/DesktopPet.exe`（Windows）/ `dist/DesktopPet`（macOS、Linux，
    macOS 额外有 `DesktopPet.app`）+ `dist/DesktopPet-<version>-<平台>-<架构>.zip`。
- **脚本输出必须 UTF-8**：`scripts/tasks.py` / `scripts/build.py` 开头把
  `sys.stdout/stderr` `reconfigure(encoding="utf-8")`。GitHub 的 Windows runner
  控制台是 cp1252，直接 `print` 中文会 `UnicodeEncodeError` 把 job 弄挂。
- CI 流程（`.github/workflows/release.yml`）：`push` 到 `main` 且改动了
  `pet/__init__.py`（或手动 `workflow_dispatch`）→ 读出版本号 → 若 tag `v<version>`
  已存在则整条流水线跳过（幂等）→ 三平台矩阵跑 `pytest` + `scripts/build.py`
  → 上传 zip → `softprops/action-gh-release` 创建 Release。
  - 同一个版本号要重发：先删掉对应 Release 与 tag，再手动跑 workflow。
  - macOS 产物未签名，首次打开需“右键 → 打开”或 `xattr -dr com.apple.quarantine`。
- **图标**：`logo.png` 通过 `--add-data` 随包分发，运行时由 `pet/resources.py`
  在 `sys._MEIPASS` → 仓库根目录里找；`logo.ico` 只用于嵌入 exe（Windows 上
  PyInstaller 用 `.ico` 才不需要 Pillow 转换）。换图标时两张都要更新，
  `logo.ico` 由 `logo.png` 生成（16/24/32/48/64/128/256）。
- Windows 入口设置 AppUserModelID（`DesktopPet.Application`），否则任务栏会显示
  python.exe 的图标，`setWindowIcon` 也归不到「本程序」名下。
- 资源缺失时 `app_icon()` 返回空 `QIcon`，程序照常运行（图标不是硬依赖）。
- PyInstaller **不能交叉编译**：Windows / macOS / Linux 的产物必须各自在对应系统上构建，
  因此矩阵里每个平台用自己的 runner（`windows-latest` / `macos-latest` / `ubuntu-latest`）。
- 打包后的资源路径通过 `getattr(sys, "frozen", False)` 判断：
  自启命令与内置宠物都不依赖外部文件，所以单文件即可运行。
- macOS 产物若要分发为 `.app`，需要再加 `--windowed` 的 bundle 配置（后续可扩展）。
- 实测（Windows 10 / Python 3.11 / PySide6 6.12）：`dist/DesktopPet.exe` 约 32 MB，
  zip 后约 32 MB（Qt 已压缩，zip 收益很小），双击可正常显示宠物与托盘。
- **官网（GitHub Pages）**：源文件就是仓库里的 `docs/`，Pages 设置里选
  「Deploy from a branch → main / docs」即可，不需要构建步骤。
  - `docs/index.html` + `docs/style.css` 是纯静态页（无 CDN、无框架、无依赖，
    只有内联 `script`：首屏桌宠动画、截图点击放大、配色切换、代码块「复制」按钮）；
    `.nojekyll` 关掉 Jekyll，避免 `_` 开头的文件被吞；`404.html` 一行跳回首页。
  - **配色双态（太阳 / 月亮图标）**：没有「跟随系统」选项，只有浅色 / 深色两种；顶栏
    `#theme-toggle` 是纯图标按钮（浅色显示太阳 `theme-icon-sun`，深色显示月亮
    `theme-icon-moon`，无文字），`title` / `aria-label` 用 `theme.toLight` / `theme.toDark`
    随语言与当前态更新；点一下切换并写 `localStorage.theme`。`<head>` 里那段同步脚本先按
    `localStorage.theme` 决定，首次打开按系统偏好初始化，并给 `<html>` 设 `data-theme` +
    同步 `<meta id="theme-color">` 的 `content`，避免深色下先闪白。深色变量只写一份
    `html[data-theme="dark"]`，`:root` 的 `color-scheme: light` 让滚动条 / 表单控件跟主题。
  - 代码块的「复制」按钮是脚本注入的（HTML 里只写 `<pre>`），没有 `navigator.clipboard`
    （例如 `file://`）就整个不加，所以本地双击打开也不会出现点了没反应的按钮。
  - 无障碍 / 细节：`:focus-visible` 描边、`prefers-reduced-motion` 关掉过渡与平滑滚动、
    `<img>` 全局 `max-width: 100%`；新增文字请同步 `og:description` / `meta description`。
  - `docs/images/` **只能由 `scripts/screenshots.py` 生成**（`just shots`）：设置页六个
    tab 按五种语言各一张（简体中文是 `settings-<tab>.png`，其余是
    `settings-<tab>-<lang>.png`）、桌面场景 `bubble.png`（渐变底 + 宠物 + 气泡）、
    分享封面 `cover.png`（1200×630，og:image），`logo.png` 是从仓库根目录复制过去的。
    手册替换的截图会和 UI 走偏，所以改完设置页外观就重跑一次 `just shots`。
    `bubble.png` 现在只给 README 首屏用，官网首屏右侧不再是它。
    - 设置页现在六个 tab，`settings-leaderboard.png` 使用固定样例时长
      （`[189720, 10020, 3900, 2238, 725, 282, 58, 15]`），不读本机统计，保证每次 md5 一致。
    - 官网按当前语言切换截图：`scripts/screenshots.py` 遍历 `SHOT_LANGUAGES`
      （`zh_CN` / `zh_TW` / `en` / `ja` / `es`）逐个 `set_language()` 并换用对应字体
      （`LANGUAGE_FONT_FAMILIES`：YaHei / JhengHei / Yu Gothic / Segoe UI），新建设置页后
      调 `sync_language(code)` 再拍；`docs/index.html` 的截图链接带 `data-shot="<tab>"`，
      `docs/i18n.js` 的 `applyScreenshots(code)` 在切语言时同步换 `href` 与 `<img src>`。
      `README*.md` 仍只嵌简体中文版（`settings-<tab>.png`）。
  - **首屏右侧是可播放的 DeepSeek 宠物**（不是静态截图）：`#pet-canvas` 用原生 canvas
    直接播 `docs/pets/deepseek/spritesheet.webp`（v1 8 列 × 9 行、1536×1872；行号与
    帧时长和 `pet/animations.py` 的 `V1_SPECS` 对齐：`idle` 行 0，8 个动作行 1–8）。
    下方 `data-pet-action` 按钮 = 8 个动作 + 「自动随机」：点指定动作即循环播放该行，
    点回「自动随机」后每隔 1.8–3.6 秒随机挑一个动作演完一轮再回 idle；状态胶囊显示
    当前动作与状态色（配色与 `animations.STATE_COLORS` 一致）。`docs/pets/` 是官网素材
    目录，**不要放进 `docs/images/`**（那个目录只能由 `just shots` 生成）。文案键
    `hero.pet.*` 五语言同步（换语言时状态胶囊跟着重刷），`tests/test_docs.py` 钉住
    按钮顺序 / 图集尺寸 / 四语言译文齐全。
  - 脚本自己设 `DESKTOP_PET_OFFLINE=1`（市场页 favicon 退化成字母徽标）与
    `QT_QPA_PLATFORM=offscreen`，跑完把窗口 / 托盘 / 设置页都关掉再退出，
    不会留下后台进程，也不读写配置。
  - **必坑：offscreen 平台一个字体都没有**（`QFontDatabase.families()` 返回 0），
    截图里的中文 / 英文 / ✅ 全会画成方框「□□□」。所以 `scripts/screenshots.py` 先用
    `QFontDatabase.addApplicationFont()` 把系统字体文件（Windows `msyh.ttc` + `msjh.ttc` +
    `YuGothR.ttc` + `segoeui.ttf` + `seguiemj.ttf`；macOS PingFang / Hiragino；
    Linux Noto CJK / 文泉驿）显式喂进去，再按语言 `_apply_font()` 设成 `Microsoft YaHei UI` /
    `Microsoft JhengHei UI` / `Yu Gothic UI` / `Segoe UI`。没找到字体时脚本会打警告。
    验证办法：渲染几个汉字各取哈希，字符不同 = 字形不同（全一样就是都在画 tofu）；
    或对照 `QT_QPA_PLATFORM=windows` 的渲染看墨迹像素数是否一致。
    脚本自己也会跑一遍 `_glyphs_render()` 自检，字形全都一样就当场警告（无字体时
    自检返回 False，加载后返回 True，可以拿来当回归开关）。
  - **确定性**：`_freeze_pet(window)` 把宠物定在 `idle` 第一帧（碰一下 `_timer` /
    `_index` 这两个私有成员），否则散步 / 随机小动作 / 帧定时器会让 `bubble.png`、
    `cover.png` 每次跑出来都不一样，`git status` 永远是脏的。名称 / 介绍改成可编辑
    输入框后，`shoot_settings()` 还要 `app.setCursorFlashTime(0)` 并在每张截图前
    `focusWidget().clearFocus()`，否则文本光标闪烁会让 `settings-pets.png` 每次不一样。
    还要在 `shoot_settings()` 里把列表缩略图队列 `_icon_queue` 一次补完（1ms 定时器会让不同
    机器 / 速度少几张图标）并把预览卡片 `preview._timer` 停在第 0 帧，否则各语言截图会偶发
    哈希不同。改完连跑两次 `just shots`，全部 33 张图 md5 应该完全一致。
  - 设置页截图按 `SCALE = 2` 超采样（`_grab_scaled()`：`QPainter.scale(2,2)` + `render()`），
    所以文件是 1800×1440 的 2 倍图（设置页最小 900×720），在高分屏上不糊；
    `bubble.png` / `cover.png` 是手工合成的，仍按逻辑尺寸。
  - **必坑：不要给截图的 QPixmap 设 `setDevicePixelRatio(2)`**。DPR 会和
    `QPainter.scale(2,2)` 叠成 4 倍，结果只把窗口左上角放大 4 倍塞进图里——
    文件尺寸还是 1800×1440，看着「挺大」，其实设置页下半截（界面语言、按钮）全被裁掉了
    （用户就是照这个报「截图不是完整的设置窗口」）。诊断办法：给某个分组上
    `QGroupBox#probe { background: #ff00ff; }`，数一下品红像素的包围盒，和
    `widget.mapTo(dialog, QPoint(0,0)) * 2` 对不上就是缩放或偏移错了。
  - **官网也是五语言的**（`docs/i18n.js`）：HTML 里给要翻译的节点加
    `data-i18n`（纯文本）/ `data-i18n-html`（含 `<code>`、`<strong>` 的富文本）/
    `data-i18n-title` / `data-i18n-alt` / `data-i18n-aria`（属性），键名按段落分区
    （`nav.*` / `hero.*` / `hub.*` / `f.<卡片>.title|body` / `shot.*` / `dl.*` / `api.*` /
    `th.*` / `faq.q<n>|a<n>` / `foot.*`）。`i18n.js` 里 `MESSAGES[语言][键] = 译文`，
    **简体中文不建表**（HTML 原文就是简体，也是缺译文的兜底），另有三条只给 JS 用的键
    （`theme.light` / `theme.dark` / `ui.copy*`）。
  - `i18n.apply(code)` 刷 DOM + `<html lang>` + `<title>` / `meta description` / `og:*`
    （`meta.title` 等键），并按 `[data-shot]` 把官网设置页截图换成当前语言的
    `images/settings-<tab>[-<lang>].png`（`applyScreenshots()`）；发 `langchange` 事件让
    主题按钮和复制按钮跟着换文案；
    语言偏好存 `localStorage['lang']`，没存过就按 `navigator.language` 猜，猜不出用英文。
  - 加 / 改官网文案：改 HTML 原文 **和** `docs/i18n.js` 里四份译文，键名保持一致，
    漏了某个键不会报错（回落简体），但 `node --check docs/i18n.js` 与
    「`data-i18n` 键集合 ⊆ 每份译文」这两条要过。
  - **Pet Hub 图库推广**（`https://pet-hub.bluefrog.vip/`，收录七个站点的 12,000+ Codex
    桌宠）：官网顶栏有胶囊链接（`a.hub`，窄屏也不隐藏），首屏上方（`<main>` 开头）有亮色渐变横幅
    `.hub-banner`（`hub.kicker/body/cta`，`data-i18n-html` 五语言同步）；`<meta description>` /
    `og:description` 也提到图库。三份 README 顶部（tagline 下方）放橙色 shields 徽章 +
    引导段落，快捷链接行与「特性 / Highlights」第一条都放显眼入口。
  - 页面上的版本号（hero 的 `v0.8.0`、footer 的 `v0.8.0`、`/health` 示例里的版本）
    与 `pet/__init__.py` 的 `__version__` 一起改，别只改一处。
- 首次自动发版实测（`v0.2.1`）：windows-x86_64 38 MB / macos-arm64 53 MB /
  linux-x86_64 68 MB，三平台测试与打包全绿。注意：工作流生效前已经存在的版本号
  不会自动补发，需要 `gh workflow run release.yml` 手动跑一次。
- `v0.8.0` 实测：windows-x86_64 39.1 MB / macos-arm64 53.8 MB / linux-x86_64 68.7 MB，
  正文正确地取了上一个 tag `v0.7.0`（本机要 `git fetch --tags` 才有这个 tag，
  否则本地预览会退化成 `v0.6.0` 起点——CI 里 `fetch-tags: true` 不受影响）。
- `v0.8.1` 实测：windows-x86_64 39.1 MB / macos-arm64 53.9 MB / linux-x86_64 68.7 MB，
  三平台测试与打包全绿，正文取 `v0.8.0`..`v0.8.1` 共 8 个提交（跟本地
  `python scripts/tasks.py release-notes` 预览一致）。
- `v0.8.2` 实测：windows-x86_64 39.1 MB / macos-arm64 53.9 MB / linux-x86_64 68.7 MB，
  正文取 `v0.8.1`..`v0.8.2` 共 3 个提交（runner 排队 ~6 分钟属正常波动，不是卡住）。
- **发版取 tag 前先 `git fetch --tags`**：`previous_tag()` 只读本地 tag 列表，
  「已发布」判断也是这样，本机看不到新 tag 就会把上一版的内容也卷进正文。

### README（三语言：英 / 简 / 繁）

- **`README.md` 是英文版，也是默认门面**（GitHub 仓库首页展示的就是它）。另有两份译文：
  `README.zh-CN.md`（简体）、`README.zh-TW.md`（繁體，台湾用语：資料夾 / 檔案 / 匯入 /
  連結 / 設定 / 資訊 / 系統匣 / 滑鼠 / 日誌 / 介面 / 埠，与 `pet/locales/zh_TW.py` 保持一致）。
  三份顶部都用同一行语言切换：`**English** · [简体中文] · [繁體中文]`（当前那门加粗）。
- **三份结构必须一一对应**：章节顺序、表格行列、代码块内容、徽章、截图位置全一样，
  只换文字。改一份就三份一起改，漏改一份等于文档不一致。
- **徽章用 shields.io 静态徽章**（技术栈 / 平台 / 测试 / 许可），只有版本号用动态的
  `img.shields.io/github/v/release/freewu/desktop-pet`。技术栈徽章写的是事实而非版本锁定
  （`Python 3.10+`、`PySide6 Qt 6`），不需要跟 `requirements.txt` 同步；
  **测试徽章里的数字（`tests-297 passed`）要跟 `just test` 的实际条数一起改**，
  改测试数量时别忘了三份 README。
- **截图只用 `docs/images/` 里由 `just shots` 生成的那几张**（`bubble.png` 做首屏、
  `settings-*.png` 做两列截图表格、`logo.png` 做头顶图标），不要在 README 里引用外部图片、
  也不要手工截屏替换。设置页截图是 1800×1440 的 2 倍图，README 里统一用
  `width="430"`（表格）+ `width="760"`（首屏）缩放，改尺寸就三份一起改。
- 截图与官网是**同一批文件**，所以改完设置页外观 → `just shots` → 三份 README 与官网各语言截图
  自动跟着变，不用单独维护 README 图片。文案里的锚点链接（`#pets-and-sprite-sheets` /
  `#宠物与图集` 等）用 GitHub 的锚点规则（去标点、空格转 `-`），改了标题记得同时改目录。

---

## 7. 提交与推送约定

- **每次开发完成后必须 `git commit` 并 `git push` 到远程（`origin/main`）**，
  不要把未提交的改动留在工作区过夜 / 交付。
- 提交信息：`<type>: <一句话中文说明>`，type 用 `feat` / `fix` / `docs` / `refactor` /
  `test` / `chore`；例：`feat: logo.png 作为应用图标`、`fix: 切换宠物后宠物消失`。
- 一次提交只做一件事；文档（`AGENTS.md` / 三份 `README*.md`）与对应代码**同一个提交**。
- 提交前先 `just test`，全绿再提交；提交后确认 `git status` 干净、
  `git log --oneline -1` 与 `origin/main` 一致。
- 推送前先 `git pull --rebase`（多机开发时避免无谓的 merge commit）。
- **改版本号 = 发版**：`pet/__init__.py` 的 `__version__` 一改，push 到 main 就会
  自动跑三平台 GitHub Release（见「6. 打包发布」）。**没收到「改版本号 / 发版」
  的指令就不要动它**——常规提交只改代码与文档；收到指令时再把版本号与代码 + 文档
  写进同一个提交，不要在本机手动建 tag / Release。
- **提交信息会变成 Release 正文**：`scripts/tasks.py release-notes` 把上一个 tag 到
  HEAD 的提交标题逐条列进 Release（见「6. 打包发布」）。因此：
  - 提交信息保持 `<type>: <一句话中文说明>` 并写清「做了什么」（别只写 `fix` / `update`）；
  - 发版时把「8. 变更记录」里该版本的条目与提交内容对齐；
  - 本地可先 `python scripts/tasks.py release-notes --output /tmp/notes.md` 预览正文。
- 版本号在两处露脸（方便用户自查是不是最新版）：托盘提示文字与托盘菜单最底部
  「桌面宠物 v<version>」、设置页左下角那行灰色小字（悬停显示日志文件路径）。
- 设置页「市场」tab 直接遍历 `pet.importers.market_sites()`，卡片内容来自每个插件的
  `title` / `home` / `accent` / `blurb`（`market_title()` / `market_home()` /
  `market_host()` 提供兜底）。新增站点只填这几个类属性，市场页会自动多出一张卡片。
- **市场图标 = 站点自己的 favicon**（`pet/favicons.py`）：先读缓存
  `<配置目录>/cache/favicons/<host>.<ico|png|svg|webp|gif>`，没有才在 `QThread` 里抓
  （首页 `<link rel="icon">` 按 `sizes` 从大到小 → `/favicon.ico` → `/favicon.png`，
  单张 ≤ 256 KB）；**字节下载在线程、解码在主线程**（`QPixmap` 不能跨线程），
  解码失败或抓不到就保留本地画的字母徽标（`site_icon()`）。缓存文件删掉即可下次重抓。
  `DESKTOP_PET_OFFLINE=1` 时只读缓存、完全不联网（`tests/conftest.py` 默认置位）。
- 项目元信息（主页 / Issue / 作者 / 协议）集中在 `pet/__init__.py` 的
  `PROJECT_URL` / `ISSUES_URL` / `RELEASES_URL` / `AUTHOR` / `AUTHOR_EMAIL` /
  `LICENSE_NAME`，设置页「信息」tab 直接引用，改地址只改一处。
- 构建产物不入库（`build/`、`dist/`、`*.spec` 已在 `.gitignore`）；
  图标源文件 `logo.png` 与 `logo.ico` 属于源码，必须提交。
- 新功能 / 修复必须同时更新：
  - 本文件「4. 运行时行为要点」（行为变化）和「8. 变更记录」（用户可见变化）
  - `README.md` / `README.zh-CN.md` / `README.zh-TW.md` 三份的功能 / 交互 / 命令表
    （用户可见变化；三份**结构、章节顺序、表格行列必须一致**，只换文字）
  - 对应测试（`tests/`）；新增的坑写进「5. 测试约定」

---

## 8. 变更记录

### 1.2.0（官网设置页截图跟随语言 + 设置页原地换语言 + 气泡提示音 + 气泡方位自适应 + Pet Hub 图库 + Desktop Pet Skill 入口）

- **版本号 → 1.2.0**（`pet/__init__.py`、官网 hero / footer / `/health` 示例三处同步）。

- **官网设置页截图跟随官网语言**：`scripts/screenshots.py` 对五种语言各拍一套设置页截图
  （`settings-<tab>.png` 为简体，`settings-<tab>-<lang>.png` 为繁 / 英 / 日 / 西），按语言切换
  界面字体（`LANGUAGE_FONT_FAMILIES`）；`docs/index.html` 的六张截图链接加
  `data-shot="<tab>"`，`docs/i18n.js` 新增 `applyScreenshots(code)` 在切语言（含首次按浏览器
  语言初始化）时同步换 `href` 与 `<img src>`；README 说明官网会换本地化截图。
  `shoot_settings()` 在截图前补齐列表缩略图队列并钉住预览卡片第 0 帧，连跑两次 33 张图
  sha256 完全一致；`tests/test_docs.py` 新增 1 项（六张截图 × 五语言文件齐全、非中文版与
  默认版不同、HTML / JS 有切换钩子），全量 539 项。

- **设置页切换语言立刻原地生效（不用重新打开设置页）**：`pet/settingsdialog.py` 新增
  `SETTINGS_TEXTS` 三元组表 `(翻译键, 控件属性名, 赋值方法)`（所有静态文案 / 提示 /
  占位符 / 标题集中登记，并加入 `scripts/i18n_check.py::TRANSLATED_TABLES` 计入必译键）；
  `SettingsDialog.retranslate()` 在 `apply_settings()` → `_apply_language()` →
  `sync_language()` 时原地重译：窗口标题、六个 tab 标题、静态文案、语言下拉首项
  「跟随系统（…）」、提示音下拉文案（保留 `currentData`）、curl 提示、动作下拉、
  预览状态标签、列表标签 / tooltip、元信息、排行榜与市场卡片（`SiteCard.retranslate()`
  就地重译标题 / `blurb` / 提示 / tooltip，不重抓 favicon）；当前 tab、输入内容、
  选中宠物与滚动位置全部保留，不重建窗口。接口状态 `_bridge_status` 改成语言无关的
  `""` / `"running:<port>"` / `"error:<详情>"`（`_bridge_status_text()` 现译，
  `_bridge_notice == "token_copied"` 同理），去掉 `== tr("接口未开启")` 这种译文比较。
  8 个导入器站点的 `PetSource.blurb` 纳入翻译键 + 四语言补齐 8 条 blurb 与新的语言提示
  （`语言提示` 改为「…和这个设置页马上换语言。」，现 286/286 全部通过）；三份 README 与
  `pet/i18n.py` 文档同步去掉「需重新打开设置页」说法；`tests/test_ui.py` 新增 1 项
  （切语言后设置页原地重译且保留 tab / 输入 / 音色选择 / 市场卡片），全量 538 项。

- **对话气泡提示音**（`pet/sound.py` + 配置 `bubble_sound`）：设置页「交互 → 提示音」
  下拉可选「不播放 / 清脆提示音 / 警示提示音 / 完成提示音 / 系统蜂鸣 / 风铃声 / 铃铛声 /
  电话音 / 气泡音 / 木琴音」（默认清脆），选完即时生效并写盘；旧配置布尔值自动迁移
  （`true`→默认音色、`false`→不播放），非法值回退默认。接口消息（含消息队列里每条真正
  展示时）与「预览气泡」弹出气泡时按选中音色播放：前三种用系统提示音（Windows
  `winsound.MessageBeep` / macOS `afplay` 播 `Glass/Ping/Hero.aiff` / Linux
  `canberra-gtk-play` 播 `message/dialog-warning/complete`）；后五种（风铃 / 铃铛 / 电话 /
  气泡 / 木琴）用纯 Python 合成 WAV 缓存在 `<配置目录>/cache/sounds/` 再交给系统播放器
  （Windows `winsound.PlaySound` 异步 / macOS `afplay` / Linux 依次找
  `canberra-gtk-play -f`、`paplay`、`pw-play`、`aplay`、`ffplay`、`play`）；`beep` 与
  后端失败时退回 `QApplication.beep()`（失败只写日志）。`SpeechBubble.show_message()` 改为
  返回是否真的显示了；离屏与 `DESKTOP_PET_SILENT=1` 静默；四语言译文删旧 2 条、加新 12 条
  （现 278/278）。`tests/test_sound.py` 13 项 + `tests/test_ui.py` 3 项 +
  `tests/test_config.py` 1 项（迁移 / 清洗），全量 537 项。
- **对话气泡方位自适应**（`pet/bubble.py`）：上方空间不够时不再直接落脚下，而是改到宠物
  右侧；右侧也不够再改到左侧（四个方向都放不下才落脚下），尾巴跟着换到靠宠物那一侧
  并指向宠物；窗口大小、文字区与链接命中区按方位一起重算。`SpeechBubble.placement`
  暴露当前方位。新增 3 项气泡测试（全量 520 项时计入）。
- 三份 README 顶部新增 `Desktop Pet Skill` 徽章与说明段、快捷链接与特性条目；官网特性卡片与页脚新增入口，指向
  `https://github.com/freewu/desktop-pet-skill`（支持 Pi Agent / Workbuddy 的 Codex Pet 生成 skill）。
- 官网五语言补充 `f.skill.title/body/cta` 与 `foot.skill` 译文；`tests/test_docs.py` 新增 1 项校验官网与三份 README
  都含该链接且四语言译文齐全，三份 README 测试徽章同步更新（全量 517 项）。

### 1.1.0（设置页即时生效、宠物编辑与图钉置顶、右键 / 托盘快捷操作、官网双态主题）

- **版本号 → 1.1.0**（`pet/__init__.py`、官网 hero / footer / `/health` 示例三处同步）。

- 去掉设置页「宠物」页的「在宠物列表里置顶」复选框（`pin_check` 及专属信号/回填全部删除），
  改为在**每个宠物行最右侧画置顶图钉**：`_PetListWidget` 捕获右侧 `PIN_HIT_WIDTH` 区域点击并发
  `pinClicked(pet_id)`，`_PetItemDelegate` 按 `PIN_ROLE` 画图钉（已置顶橙色、未置顶灰色）；点一下
  置顶 / 再点取消，立即重排并写盘（`pinned_pets` 配置与清洗保留，标签不再加「（置顶）」文字，
  仅保留当前宠物的「（当前）」后缀；点图钉不改选中项 / 预览 / 桌面宠物）。
- 列表 tooltip 更新为「单击预览，双击切换桌面上的宠物；点右侧图钉置顶」，四语言同步（删掉
  复选框与「（置顶）」标签 3 条旧译文，现 266/266 全部通过）；三份 README、官网五语言与
  设置页截图同步；`tests/test_ui.py` 的置顶用例改为点图钉验证排序 / 持久化 / 不改当前宠物，
  全量 516 项。

#### 官网配色改为太阳 / 月亮图标双态切换

- 官网去掉「跟随系统」配色选项，改为只有浅色 / 深色两态：顶栏按钮只显示图标（浅色 = 太阳、
  深色 = 月亮，内联 SVG），提示 / `aria-label` 随语言与状态更新（`theme.toLight` /
  `theme.toDark`）；首次打开仍按系统偏好初始化并写入 `data-theme`，之后切换记在
  `localStorage.theme`；深色 CSS 变量只保留 `html[data-theme="dark"]` 一份，去掉
  `prefers-color-scheme` 媒体块与三态文案；FAQ / 页脚五语言同步，新增官网结构测试 1 项（全量 516 项）。

#### 宠物列表置顶 + 单击预览 / 双击切换桌面宠物

- 设置页「宠物」页新增「在宠物列表里置顶」复选框（`pin_check`，随后改成每行右侧图钉、去掉复选框）：置顶的宠物按置顶顺序排在
  列表最前面，未置顶的保持扫描顺序；配置新增 `pinned_pets: list[str]`（加载时清洗、保序去重），
  勾选后即时写盘；列表标签先加「（置顶）」再加「（当前）」。
- 宠物列表**单击只预览**（刷新右侧预览、状态标签、名称 / 介绍编辑器），**双击才切换桌面上的
  宠物**（发 `petChanged` 并写配置）；列表 tooltip 提示双击切换；导入宠物仍立刻成为当前。
- 上一版把窗口置顶 `top_check` 移到「宠物」页的做法改回：`top_check` 回到「基本 → 行为」组，
  「宠物」页列表每行右侧是列表置顶图钉（后来取代 `pin_check`），两类「置顶」互不混淆。
- 四语言各补 4 条译文（269/269 全部通过）；三份 README、官网五语言与截图同步；测试新增
  `pinned_pets` 读写清洗 / 列表图钉置顶与持久化 / 单击预览双击切换 3 项，全量 515 项。
  （随后置顶入口改成每行最右侧的图钉图标、去掉复选框，见上一条。）

#### 设置页所有改动即时生效，移除确定 / 取消按钮

- 设置页底部不再有「确定 / 取消」按钮：所有设置改动即时生效并写入配置——
  `SettingsDialog` 新增 `settingsChanged = Signal(object)`（完整 `AppSettings` 快照），
  开关（基本页的窗口置顶 `top_check` / 漫游 / 穿透 /
  自动检查更新、交互页的本地接口 /
  消息队列）、界面语言、
  接口端口与 token、气泡时长 / 底色 / 不透明度、大小滑块与 `−` / `+`、更新代理（合法时）
  改完立刻经 `PetApplication.apply_settings()` 应用并落盘；关闭设置页只收尾不再回滚，
  取消 / 关闭后恢复旧值的「实时预览」机制（`heightPreviewed` / `bubbleStylePreview` /
  `_preview_base_height`）与 `accept()` 一起删除。
- 宠物名称 / 介绍改为输入停顿 400ms 自动写回 `pet.json`（定时器 `_meta_timer`）；
  关闭设置页或切换宠物前先补写未落盘输入；名称为空 / 写盘失败在 `meta_hint` 提示、
  不再弹窗阻塞；内置宠物仍只读。
- 接口起停 / 端口变化后控制器把最新状态推回设置页（`sync_bridge_status`）；
  从托盘切语言时设置页下拉 `blockSignals` 同步。（随后列表切换宠物改为双击才生效，见上一条。）
- （本条目最初把窗口置顶 `top_check` 移到「宠物」页，随后已改回「基本 → 行为」；宠物列表
  的置顶排序后来改成每行最右侧的图钉图标，见上一条。）
- 四语言译文删掉失效的「确定」等旧提示、新增即时生效文案与置顶 tooltip（当前 266/266）；
  三份 README、官网五语言（`f.tray.body` / `shots.sub` / `shot.basic` / `faq.a2`）同步说明；
  测试徽章当前 516；新增 1 项设置开关即时生效用例，原有取消回滚 / 确定保存用例改成
  即时生效断言；重跑 `just shots` 更新 `settings-*.png`。

#### 右键 / 托盘直接切换置顶 + 打开宠物所在目录

- 宠物右键菜单与托盘菜单新增「始终显示在最前面」开关（`always_on_top`）：点一下立刻让
  桌面宠物置顶 / 取消置顶并写入配置，托盘图标和已打开的设置页复选框同步；`PetWindow`
  新增只读 `always_on_top`，重新置顶时 `raise_()`。
- 宠物右键菜单、托盘菜单与设置页「宠物」页新增「打开所在目录」：用系统文件管理器直接打开
  当前 / 选中宠物所在的磁盘目录；内置宠物没有目录，入口置灰。
- 新增 `pin` / `folder` 菜单图标，四语言各补 2 条译文（268/268）；测试新增 3 项
  （设置页按钮与内置禁用 / 右键菜单切换置顶与打开目录 / 托盘入口跟随当前宠物），
  全量 511 项；三份 README、官网五语言与截图同步，测试徽章 508 → 511。

#### 设置页编辑宠物名称 / 介绍并写回 pet.json

- 设置页「宠物」页的名称 / 介绍改为可编辑控件（`QLineEdit` + `QPlainTextEdit`）：点「确定」
  把 `displayName` / `description` 写回宠物目录里的 `pet.json`（`name` 键同步、其它字段保留、
  原子写）；名称为空或写入失败弹窗并阻止关闭，取消不写盘；内置宠物控件置灰只读。
- 保存后发 `petMetaChanged` 刷新桌面宠物悬停提示、托盘 tooltip 与菜单（修复设置页重扫宠物库
  后控制器持有旧条目的问题）；四语言新增 6 条 / 删除 1 条已失效译文（266/266）；
- 测试新增 `write_manifest_meta` 3 项、`update_pet_meta` 1 项、设置页 4 项，全量 508 项；
  三份 README 与官网（五语言 `f.tray.body` / `shots.sub` / `shot.pets`）同步说明，
  测试徽章 500 → 508，并重跑 `just shots` 更新 `settings-*.png`。

### 1.0.0（排行榜 tab：按宠物累计展示时长排序）

- 设置页新增「排行榜」tab（顺序：宠物 / 排行榜 / 市场 / 基本 / 交互 / 信息）：按每只宠物的累计展示时长
  从高到低展示排名、缩略图、名字和格式化时长（`X 小时 Y 分` / `Y 分 Z 秒` / `Z 秒`）；该 tab 激活时每秒刷新，
  空列表显示提示；名次相同时按名字小写和 id 稳定排序。
- `AppSettings` 新增 `pet_display_seconds`（清洗非法值、同 id 累加、随配置持久化）；控制器只在宠物可见、
  已启动、配置已加载且未被隐藏时累计当前宠物，每 60 秒 / 切换 / 隐藏 / 退出时结算并落盘，
  配置异步加载完成前不写盘；`SettingsDialog` 新增可选 `usage_provider` 参数（向后兼容旧构造调用）。
- 四语言各补 8 条排行榜文案，随后空状态再补 1 条（261/261 全部通过）；官网与三份 README 的「五个 tab」同步改成六个，
  截图新增 `settings-leaderboard.png`；测试新增 `tests/test_config.py` 展示时长清洗与往返 1 项、
  `tests/test_ui.py` 展示时长统计 / 排序刷新 / 空状态与统计失败回落 / 格式化 5 项，全量 498 项。
- **版本号 → 1.0.0**（`pet/__init__.py`、官网 hero / footer / `/health` 示例三处同步）。
- 修 macOS CI 红：`QMessageBox` 在 macOS `offscreen` 平台下标题完全读不回来（构造参数与
  `setWindowTitle()` 都留不住，`windowTitle()` 恒为空），弹窗仍显式 `setWindowTitle(title)`
  （真机同样生效），测试改为只在非 macOS 平台断言标题、正文与行为全平台都验；全量测试仍 498 项。
- 修 Windows CI 偶发红：带 body 的错误请求（`test_bridge_rejects_unknown_path` 的 404）
  之前不读 body 就回响应并关连接，客户端写 body 时会收到 `ConnectionAbortedError`；
  现在 `Handler._reply()` 先 `_drain_body()`（按已读计数只补读剩余部分，1 秒读超时，
  不会卡死），404 / 401 / 400 / 413 所有错误分支都受益；新增 2 项测试（带 body 的 404/401
  循环、谎报 `Content-Length` 不挂死），全量 500 项。

### 0.9.7（开机自启不再弹终端 + 配置异步加载 + 空配置/限流修复 + codingpets.com）

- **开机自启不再弹出终端窗口**：源码运行的自启改用 GUI 子系统（PE subsystem=2）的
  `pythonw.exe` + 自动生成的 `<配置目录>/autostart.py`（补 venv 的 `site-packages` /
  切工作目录后运行 `main.py`）；`sync_autostart_command()` 在 `main.py` 启动后把旧注册表
  命令自动迁移，登录后不再出现控制台，关闭终端也不影响宠物；`pet/console.py` 保留兜底。
- **配置后台线程异步加载**：`PetApplication` 先用默认值起界面，守护线程读完配置后经
  `settingsLoaded` 信号热应用；读完前不写盘防止覆盖用户配置；损坏配置提示改成
  `QTimer.singleShot(0)` + 非模态 `QMessageBox`，不阻塞主程序。`AppSettings.load/save`
  把 `config_path()` 的 `OSError` 纳入降级。
- **空配置文件静默回退默认值**：0 字节 / 仅空白的 `config.json` 视为尚未写入，不再弹
  「配置文件损坏」；真正解析失败仍记录原因并提示。
- **检查更新限流自动改用 Atom 订阅**：GitHub API 403/429 限流时改抓 `releases.atom`
  （不计入 API 限额），解析最新 release tag / 说明并按命名规则拼下载地址；仍失败时
  给出友好提示「GitHub 接口请求过于频繁，请稍后再试」（四语言译文同步）。
- 市场与链接导入新增 **codingpets.com** 插件；三份 README 同步说明配置异步加载 / 自启
  机制，测试徽章更新到 492；全量测试 492 项。
- **版本号 → 0.9.7**（`pet/__init__.py`、官网 hero / footer / `/health` 示例三处同步）。

### 0.9.6（Pet Hub 图库推广 + 官网首屏动画 + 市场新增三站）

- **Pet Hub 图库推广**（`https://pet-hub.bluefrog.vip/`）：三份 README 顶部加橙色
  shields 徽章 + 「先逛图库」引导段（含快捷链接与「特性 / Highlights」第一条），
  官网顶栏加 `🐾 Pet Hub ↗` 胶囊链接、首屏上方加亮色渐变推广横幅
  （`docs/index.html` + `docs/style.css`，窄屏不隐藏、支持减少动态效果），五语言
  （`hub.kicker/body/cta` + meta / og 描述）同步；`tests/test_docs.py` 新增 1 项
  校验官网显眼位置与三份 README 均含入口，全量 464 项。
- **版本号 → 0.9.6**（`pet/__init__.py`、官网 hero / footer / `/health` 示例三处同步）。

#### 市场 / 导入新增 codingpets.com

- 设置页「市场」新增第 8 张卡片 **Coding Pets**（`codingpets.com`，accent `#2f7445`）；
  链接导入新增 `pet/importers/codingpets.py`（类 `CodingPets`，`/pets/<slug>`）：
  解析详情页 JSON-LD `SoftwareApplication`（`alternateName` 名字 / `description` /
  `author.name` / `image` 图集 / `keywords` 去掉站点通用词），图集在 Convex 存储上；
  缺 `image` 时退回页面数据里的 `spritesheet_url`。
- 官网 `docs/index.html` + `docs/i18n.js`（五语言站点列表 / 市场 / 截图说明 / FAQ 同步到八站）、
  三份 README 同步；`tests/test_import_sources.py` 新增 codingpets.com 用例，
  `tests/test_ui.py` 市场断言改成八站，`settings-market.png` 重拍；全量测试 482 项，
  三份 README 测试徽章同步到 482。

#### 市场 / 导入新增 codex-pets.org 与 codexpets.app

- 市场与链接导入新增 **codex-pets.org**（模块 `pet/importers/codex_pets_org.py`，类
  `CodexPetsOrgSite`，`/pets/<slug>`）：解析页面内嵌 JSON-LD `CreativeWork` 与 RSC
  flight 记录（`$R[n]`）取名称 / 介绍 / 作者 / 种类 / 关键词；图集直连页面里的
  `assets.codex-pet.org` 地址，Cloudflare 拦截（403）时按 `source.pageUrls` 里已支持
  站点（`codexpets.net/gallery/…`、`petdex.dev/pets/…`）经 `RemotePet.fallback_pages`
  委托对应插件抓图集，元数据仍保留原页面内容；`fallback_pages` 不写入 `pet.json`。
- 市场与链接导入新增 **codexpets.app**（模块 `pet/importers/codexpets_app.py`，类
  `CodexPetsApp`，`/pets/<slug>`）：从 Next.js RSC flight 的 `pet` 对象取名称 /
  介绍 / 作者 / 标签，图集按 `spritesheetUrl` 从 Firebase Storage 直链下载；本机网络
  无法访问 `firebasestorage.googleapis.com`，因此只做离线夹具测试。
- 市场页自动多出第 6、7 张卡片（accent `#ec4899` / `#e11d48`）；官网
  `docs/index.html` + 四份 `docs/i18n.js`（市场 / 来源 / FAQ / 截图说明同步到七站）、
  三份 README（站点列表 / 导入表格 / 截图说明）同步；`tests/test_import_sources.py`
  新增 codex-pets.org 与 codexpets.app 用例，`tests/test_ui.py` 市场断言改成七站，
  `settings-market.png` 重拍；全量测试 463 项；三份 README 测试徽章同步到 463。

#### 官网首屏改为可播放的 DeepSeek 宠物 8 种状态

- 官网首屏右侧原本的静态 `bubble.png` 截图换成 `<canvas>` 直出 DeepSeek 宠物的精灵图
  （`docs/pets/deepseek/spritesheet.webp`，v1 8 列 × 9 行、1536×1872，WebP q85 约 638KB，
  另附 `pet.json`）：默认「自动随机」每 1.8–3.6 秒随机演一个动作再回待机；下面 8 个
  动作按钮（向右跑 / 向左跑 / 挥手 / 跳跃 / 失败 / 等待 / 忙碌 / 审阅）点一下立刻循环
  播放该状态，点回「自动随机」恢复定时随机；状态胶囊显示当前动作与状态色。
- 五语言文案新增 `hero.pet.*`（4 份译文同步，旧 `hero.shot.*` 删除）；切语言时按钮 /
  说明文字与状态胶囊都跟着刷新。
- 测试新增 `tests/test_docs.py` 3 项（首屏控件与 8 动作顺序 / 图集资源尺寸 / 四语言
  译文齐全），全量 407 项；三份 README 测试徽章同步到 407。
- **市场 / 导入新增 codexpets.net（图库 `https://codexpets.net/gallery`）**：新增插件
  `pet/importers/codexpets_net_gallery.py`（类 `CodexPetsNetGallery`），支持
  `/gallery/<slug>` 与 `/pets/<slug>` 两类链接（即使用户粘贴页面上的图集地址也不会误认）；
  解析页面 JSON-LD `#pet` 节点取名称 / 介绍 / 作者 / 关键词，图集地址从页面里的
  `spritesheet.webp|png` URL 取（srcset / 预览 / RSC 里都有），缺失时用预览图同目录
  的 `spritesheet.*` 兜底；站点自带 R2 资源不经 Cloudflare API。
- 市场页自动多出第五张卡片（`market_home` = `https://codexpets.net/gallery`，青蓝色
  accent `#06b6d4`）；官网 `docs/index.html` + 四份 `docs/i18n.js` 的「市场 / 来源 /
  FAQ / 截图说明」同步改成五站；三份 README 的站点列表 / 截图说明 / 导入表格与测试
  徽章同步。`tests/test_import_sources.py` 新增 21 项（路径解析与拒绝 / JSON-LD 解析 /
  页面抓取 / 预览图兜底 / 导入写盘与坏页面），`tests/test_ui.py` 市场断言改成五站，
  全量 428 项；重跑 `just shots` 更新 `settings-market.png`。

#### 修复空配置文件误报 + GitHub API 限流自动改用 Atom 订阅

- **空配置文件不再弹「配置文件损坏」**：`AppSettings.load()` 遇到 0 字节 / 只有空白的
  `config.json`（被外部工具截断或清空）当作还没写过配置，静默回退默认值、
  `last_load_error()` 为空；JSON 解析失败 / 顶层不是对象仍然记日志并系统弹窗。
- **检查更新不再被 GitHub API 限流卡死**：未登录调用 `api.github.com` 每小时 60 次，
  共享出口 IP 实测长期 403 `rate limit exceeded`。`_http_get()` 识别限流（403/429，
  `X-RateLimit-Remaining: 0` 或消息含 `rate limit`）抛 `_RateLimited`；`fetch_latest()`
  默认实现自动改抓 `RELEASES_FEED_URL`（`releases.atom`，不计入 API 限额），
  `parse_feed()` 解析最新 release 的 tag / 纯文本说明 / 按命名规则拼出的平台下载地址。
  限流兜底失败时给出友好文案「GitHub 接口请求过于频繁，请稍后再试」（四语言译文 +1，
  各 253/253）；后台线程日志不再重复拼两层「检查更新失败：」。
- 测试：`tests/test_config.py` 1 项（空文件 / 空白文件静默回退）、`tests/test_update.py`
  4 项（Atom 解析 / 限流回退订阅 / 限流友好错误 / 坏订阅拒绝），全量 487 项；三份 README
  更新检测说明与测试徽章同步到 487。

#### 开机自启不再弹终端 + 配置后台线程异步加载

- **开机自启不再弹出终端窗口（根治）**：此前注册表跑 venv 的 `pythonw.exe`（控制台子系统
  trampoline）会拉起 `python.exe` + conhost，`hide_private_console()` 只是事后隐藏，仍会闪
  终端且关掉它宠物退出。现在：
  - `config._pe_subsystem()` 读 PE subsystem；`_gui_pythonw()` 优先选 GUI 子系统（subsystem=2）
    的 `pythonw.exe`（uv 的基础 Python 解释器）。
  - `_write_autostart_launcher()` 生成 `<配置目录>/autostart.py`：`site.addsitedir` 指向
    `.venv/Lib/site-packages`、插入项目根、`chdir` 到项目根再 `runpy` 跑 `main.py`；
    `_launch_command()` 改为 `"<gui pythonw>" "<autostart.py>"`（打包版仍直接用 exe）。
  - `sync_autostart_command()` 在 `main.py` `controller.start()` 后把旧注册表值自动迁移到新
    命令（本机已更新）；登录后没有控制台窗口，关任何终端都不影响宠物。
  - `pet/console.py` 的私有控制台隐藏保留为兜底（有用户终端时不处理）。
- **配置加载异步化（不阻塞主程序）**：`PetApplication` 先用默认值建界面，守护线程
  `_load_settings_worker` 读 `AppSettings.load()`，完成后经 `settingsLoaded` 信号回主线程
  `_apply_loaded_settings()` 热应用（窗口属性 / 气泡 / 语言 / extra_dirs / 位置 / 切宠物 /
  接口 / 自动检查更新）。加载完成前 `_save_settings()` 不写盘，避免默认值覆盖用户配置；
  后台线程异常也回退默认并带堆栈记录；`AppSettings.load/save` 把 `config_path()` 的
  `OSError` 纳入降级。配置损坏弹窗改为 `QTimer.singleShot(0)` + **非模态** `QMessageBox`，
  不卡主程序也不卡宠物；空文件仍静默。
- 测试：`tests/test_config.py` 新增 PE subsystem / GUI pythonw 启动命令 / 冻结路径 /
  假 winreg 迁移 4 项；`tests/test_ui.py` 新增后台加载不阻塞启动 1 项、改动损坏配置弹窗
  用例验证非模态；全量 492 项。三份 README 测试徽章 487→492 并同步配置异步加载 / 自启说明。

### 0.9.5（开机自启隐藏控制台 + 配置文件损坏弹窗 + 更新代理支持 SOCKS）

- **开机自启隐藏控制台窗口**：修 Windows 开机自启弹出终端窗口（关掉窗口宠物也跟着退出）——
  uv 等 venv 里的 `pythonw.exe` 仍是控制台子系统，Run 项启动时会创建控制台。新增
  `pet/console.py`，启动时若控制台进程列表只有本程序自己的进程（python / pythonw /
  DesktopPet），就用 `ShowWindow(SW_HIDE)` 隐藏窗口；用户在 cmd / pwsh / bash 里手动运行
  则不受影响。测试：`tests/test_console.py` 新增 6 项。
- **配置文件损坏回退默认并系统弹窗**：`AppSettings.load()` 遇到损坏的 `config.json`
  （无法解析、读不了、顶层不是 JSON 对象）回退默认配置，并通过 `config.last_load_error()`
  把原因交给控制器；`PetApplication.start()` 末尾用 `QMessageBox.warning` 系统弹窗告知用户
  （标题「配置文件损坏」，正文含路径与错误）。启动时会写回默认配置，坏文件自动自愈。
  新增 2 条文案（四语言各 251/251）；测试：`tests/test_config.py` 3 项 +
  `tests/test_ui.py` 1 项（弹窗 + 默认配置 + 窗口可见 + 写回自愈）。
- **更新代理支持 SOCKS**：设置页「基本 → 更新代理」新增 **SOCKS 代理**支持：`socks://` /
  `socks4://` / `socks4a://` / `socks5://` / `socks5h://`（可带用户名密码；socks 未写端口
  默认 1080）。`config.normalize_proxy()` 放开这些协议并校验端口 / 主机 / 路径规则，坏值
  照旧记日志回退空串。`pet/updater.py` 为 SOCKS 实现 `_SocksProxyHandler`（自定义
  HTTP / HTTPS 连接走 `socks.socksocket`，按协议区分本地 / 远程 DNS），`_proxy_opener()`
  对 http / https 保持原 `ProxyHandler` 行为，对 socks 建专用 opener 并用空
  `ProxyHandler({})` 屏蔽系统环境变量代理；缺少 PySocks 时抛 `UpdateError`。
  `requirements.txt` 新增 `PySocks>=1.7.1`。设置页提示 / 占位 / 错误文案同步，四语言译文
  各补 1 条（252/252）；三份 README 更新代理说明同步。
- 测试：`tests/test_update.py` 更新既有用例并新增 socks 地址规范化 / `_socks_proxy_config`
  解析 / SOCKS opener 构建 / 缺 PySocks 报错，全量 404 项；三份 README 测试徽章同步到 404。

### 0.9.4（移动时的角度：倾斜 + 斜向散步）

- 宠物移动时不再只有水平平移：
  - **斜向散步**：`_start_walk()` 随机一个相对水平线 ±20° 的偏角，`_walk_step()` 按
    角度拆成 `dx/dy`（浮点余量攒够 1 px 才 `move()`），宠物能斜着走；撞到屏幕左右
    或上下边缘都会停下回待机。
  - **移动时倾斜**：`paintEvent` 以脚底（底边中心）为轴心旋转精灵图。散步时身体朝
    前进方向倾 6° 并左右摇摆 ±3°；拖拽时按鼠标横向速度倾斜（每 px 1.5°、上限 ±12°），
    松手回正；开始拖拽会先停掉散步。`PetWindow.tilt` 只读属性暴露当前角度。
- 三份 README 的「桌宠窗口 / Desktop window」特性行与官网 `f.desktop.body`
  （`docs/index.html` + `docs/i18n.js` 四语言）同步说明；测试徽章同步到 391。
- 测试：`tests/test_ui.py` 新增 6 项（斜向散步 + 倾斜 / `_start_walk` 角度与倾斜方向 /
  撞上下边缘停下 / 拖拽倾斜与上限、松手回正 / 倾斜真的画进画面），全量 391 项。

### 0.9.3（消息队列 + 悬停提示只显示名称 + 更新代理）

- 设置页「交互 → 对话气泡」新增 **启用消息队列（逐条显示，不互相覆盖）** 复选框
  （配置字段 `AppSettings.message_queue`，和其他 checkbox 一样**默认勾选**）：
  - 开启时本地接口收到的消息先入队（`deque`），等上一条气泡按自己的驻留时长消失后，
    再展示下一条（`QTimer` 单次计时，加 250ms 淡出间隔），消息之间不再互相覆盖；
  - 关闭时保持原行为：新消息立刻替换当前气泡；
  - 关掉消息队列（点「确定」应用配置）、隐藏宠物或退出程序会清空待播队列，
    不会过一会儿突然冒出旧消息。
- 四语言各补 2 条译文（总数 249/249）；三份 README 与官网（`docs/index.html` +
  `docs/i18n.js`）同步说明消息队列；`docs/images/settings-*.png` 重拍（连跑两次 md5 一致）。
- 测试：`tests/test_ui.py` 新增 4 项（默认勾选 + 设置往返、开启后逐条展示 / 队列顺序 /
  计时器、关闭后立即替换、关队列或隐藏宠物清空待播队列），全量 386 项；
  同时给 `test_bridge_say_can_override_bubble_style` 关掉队列以保持它测「立即替换」。

- 宠物窗口的悬停提示只显示**宠物名称**，不再显示宠物说明与操作提示语；
  删掉四语言里已无用的「拖动可以移动，单击会招手」译文（总数 247/247）。
- 测试：`tests/test_ui.py` 新增 1 项（tooltip == 宠物名，`retranslate()` 后仍如此），
  三份 README 测试徽章同步到 382。

- 设置页「基本」的「启动」分组里新增**更新代理**输入框（占位示例 `http://127.0.0.1:7890`）：
  可选填 HTTP / HTTPS 代理地址，仅用于访问 GitHub Release（检查更新 / 下载新版）；
  留空 = 直连或跟随系统环境变量。输入时实时校验，非法值（非 http/https、坏端口、
  带路径、空主机等）显示红字并阻止「确定」关闭。
- 配置新增 `proxy`（`AppSettings.proxy`，默认空），`config.normalize_proxy()` 统一规范化，
  配置加载遇到坏值记日志后回退空串。
- 更新链路全面透传代理：后台检查线程 `_UpdateChecker(proxy)` → `check_for_update(proxy=)`、
  `UpdateDialog(proxy=)` → `_DownloadWorker` → `download_update(proxy=)`；`urllib` 用
  `ProxyHandler` 显式走指定代理，空值保持原行为（默认 / 环境变量）。
- 四语言各补 4 条新文案（总数 248/248，旧提示文案合并更新）；三份 README 更新功能 /
  交互表 / 配置说明与测试徽章；`settings-basic.png` 重新生成。
- 测试：`tests/test_update.py` 新增 9 项（`normalize_proxy` 合法与非法值 / `ProxyHandler`
  透传 / 检查更新与下载代理透传 / 配置往返与坏值回退 / 设置页字段校验与保存 /
  控制器检查更新代理 / 更新对话框下载代理），全量 381 项。

### 0.9.2（设置页 checkbox 默认全选 + 检查更新后台异步子线程）

- 设置页所有 checkbox 选项默认选上：`AppSettings` 默认 `wander` / `click_through` /
  `autostart` / `bridge_port = 8765`（本地接口默认开启）全改为开（`always_on_top` /
  `check_updates` 本来就是开）；「动作」里的「循环」也默认勾上。
- 测试：`tests/test_ui.py` 新增 1 项（所有 checkbox 默认勾选），相关默认值断言同步更新，
  当时全量 370 项。

- **检查更新不再看着像卡死**：GitHub 查询本来就在守护线程里，但手动点「检查更新…」
  要等网络回来才弹窗口（实测日志里 TLS 握手超时 ~19 秒），期间界面没有任何反馈。
  现在 `check_for_updates(manual=True)` **立刻**弹出 `UpdateDialog(None, checking=True)`
  「正在检查更新…」窗口：忙碌进度条 + 「取消」按钮；结果回来由 `apply_result()`
  原地换成发行说明 / 已是最新 / 错误，不重建窗口。检查中关掉窗口（`_manual_dismissed`）
  就不再弹迟到结果。
- 新增 2 条文案（「正在检查更新…」/「正在向 GitHub 查询最新版本，请稍候。」），
  四语言各 244/244。测试新增 2 项（后台检查期间主线程事件循环照常转 + 立刻出现忙碌态 /
  关掉检查中窗口丢弃迟到结果 / `UpdateDialog` checking → `apply_result` 原地换结果），
  全量 372 项。三份 README 徽章与更新检测说明同步。

### 0.9.1（交互页 curl 一键复制 / 执行 + 链接消息修复）

- 设置页「交互」的 curl 提示（命令下拉 / 动作）各带一组「复制」/「执行」按钮：
  「复制」把当前提示里的整条命令写进剪贴板（按钮闪「已复制」1.2 秒后恢复）；
  「执行」用 `run_curl()`（`QProcess`，`split_curl()` 按 shell 规则拆参数、跳过 `#` 注释行，
  超时 5 秒，不是 curl 的命令直接拒绝）运行，输出（≤ 300 字）显示在提示下面的结果标签里，
  失败显示「执行失败：…」；命令一变旧结果自动收起。
- 修「说一句话（链接）」示例里的 `"url": "https://…"` 是占位符，点「执行」只会拿到
  400 `invalid link`：改成真链接 `https://example.com/build/42`，示例里也带上 `link_color`。
- **修 `link_text` 不显示**：`BridgeServer.messageReceived` 之前只有 5 个参数，`link_text`
  解析了却没往外传，气泡只能拿 URL 当文字；信号扩成 `Signal(str, int, str, int, str, str, str)`
  （多了链接显示文字与链接颜色），一路接到 `SpeechBubble.show_message()`。
- **新增 API 字段 `link_color`**（`/say`，别名 `linkColor` / `link_colour`）：给这一条气泡的
  链接行指定颜色；不传就按底色亮度自动选 `LINK_COLOR_DARK` / `LINK_COLOR_LIGHT`（与之前一致），
  写错直接 400 `invalid link color`（与底色的 `invalid color` 分开报）。`SpeechBubble` 新增
  只读 `link_color` 属性，下一条没传自动回默认。
- 四语言各补 10 条译文（242/242）；官网 `#api` 字段表补 `link_color`（四语言 +
  `docs/index.html`），三份 README 的接口表 / 示例 / 链接说明同步更新。
- 测试新增 7 项（复制按钮 / 执行按钮与失败提示 / `split_curl` 拆参数 / `link_color` 透传与
  非法值 / 气泡链接色默认与覆盖 / bridge → 气泡的 `link_text` + `link_color` 端到端），
  全量 369 项。

### 0.9.0（更新检测 + 一键自更新）

- **更新检测**：启动 4 秒后向 GitHub Releases 查询最新版本（设置页「基本 → 启动时自动
  检查更新」可关，`DESKTOP_PET_OFFLINE=1` 时跳过）；发现新版本在托盘弹通知，点通知或
  托盘 / 宠物右键 / 设置页「信息」的「检查更新…」打开 `UpdateDialog`。手动检查无新版
  显示「已是最新版本」，失败 / 离线显示错误，均只开对话框。
- **一键下载并安装**：对话框显示发行说明与下载进度，`pet/updater.py` 按平台挑
  `DesktopPet-<ver>-<platform>-<arch>.zip` 下载到 `<配置目录>/updates/`、校验 zip 并
  解压暂存，再写 PowerShell / sh 脚本等本进程退出后替换程序并重启；有大小 / 文件数 /
  路径穿越校验。源码运行时或没有当前平台安装包时禁用安装按钮，只留「打开下载页」。
- 设置页「基本」新增「启动时自动检查更新」（`AppSettings.check_updates`）；
  `pet/theme.py` 新增 `update` 图标；托盘 / 宠物右键菜单新增「检查更新…」；
  `pet/__init__.py` 新增 `RELEASES_API_URL`。
- 新增 `tests/test_update.py`（45 项：版本比较 / Release 解析 / 平台匹配 / 下载取消与
  校验 / 解压防穿越 / 替换脚本 / 对话框状态 / 控制器与托盘接线），全量 362 项；
  四语言各补 42 条译文（232/232）。三份 README 同步更新。

### 0.8.2（切换宠物列表显示宠物 idle 首帧）

- **「切换宠物」的图标换成宠物 idle 首帧**：托盘菜单与宠物右键菜单的宠物条目不再只是
  彩色圆点，而是这只宠物精灵图的 **idle 首帧**（`theme.pet_icon()`，20×20，按 2 倍渲染）；
  当前那只在右下角叠一个白底深蓝勾的徽标（蓝底白勾在蓝精灵图上看不见，所以改成白底 +
  深色描边）。图集坏掉 / 全透明就退回彩色圆点。图标懒加载：先挂占位图标，子菜单
  `aboutToShow` 才解码（启动 0.10s，不再因为合图标而预解码整库图集），按
  `目录|id + mtime + 是否当前` 缓存。菜单图标全部改成 2 倍渲染（高分屏不糊）。
- 测试：`tests/test_ui.py` 新增 3 项（宠物图标 = idle 首帧且带缓存 / 坏图集回落圆点 /
  菜单展开才换成精灵图），全量 317 项。

### 0.8.1（气泡链接消息 + 命令下拉 + 全套配色 + README 三语言）

- **托盘菜单 / 宠物右键菜单上色**：新增 `pet/theme.py` —— `MENU_STYLE`（深底圆角、
  选中行淡蓝底，跟设置页同一套色）与 `menu_icon()`（18×18 彩色圆角方块 + 深色字形，
  全部 QPainter 现画，不依赖图片 / emoji）。托盘与宠物右键菜单的每一项都挂上图标
  （隐藏 / 显示、切换宠物、设置、重置位置、界面语言、退出），宠物与语言条目用彩色圆点，
  **当前项换成蓝底对勾**（QSS 下原生勾选框靠不住，`QMenu::indicator` 直接收成 0×0）。
- 宠物右键菜单拆出 `PetApplication._build_pet_menu()`（方便直接拿菜单做断言，不用真的
  popup），「隐藏 / 显示宠物」的文字与图标跟窗口可见性一致（原来永远写“隐藏宠物”）。
- 测试：`tests/test_ui.py` 新增 3 项（九个图标互不相同 / 宠物菜单样式与图标 / 托盘的
  语言项只有一个勾且图标不同于其他）。

- **信息页链接改用主题浅蓝**：QLabel 里的 `<a>` 不吃 QSS，默认画成 `#0000ff`，在深色底上
  刺眼；新增 `settingsdialog.LINK_COLOR`（`#6aa2ff`）与 `_link(url, text)` 拼内联样式，
  项目地址 / Issue / 下载 / 作者邮箱四处链接统一；`primary` 补了 pressed 态。
  测试：`tests/test_ui.py` 新增 1 项（四个链接都带主题色、无 `#0000ff`）。

- **设置页按钮加颜色**：「动手做点什么」的按钮（`导入…`、`随机生成`、`预览气泡`、
  `让它做这个动作`）改成淡蓝 accent 底 + 蓝字，工具按钮（刷新 / 导出 / 复制 / 恢复默认 /
  打开目录 / 取消）保持中性灰，主操作的实心蓝（确定 / 从链接导入 / 反馈问题）不变；
  所有按钮补了 hover 描边高亮与 pressed 态，大小滑块两侧的 `−` / `+` 悬停时变蓝。
  五张设置页截图重拍（连跑两次 md5 一致）。
- 测试：`tests/test_ui.py` 新增 1 项（accent / 中性 / primary 三类按钮不串）。

- 设置页「交互」的**命令提示改成下拉（select）**：新增 `command_combo`（分类定义在
  `settingsdialog.COMMAND_EXAMPLES`）——「说一句话（文本）」/「说一句话（链接）」/
  「查健康状态」，选哪一条下面就只生成那一条 curl，不再把三条命令（含两行注释）堆在一个
  QLabel 里；端口 / token / 驻留时长变了，选中的那条跟着变。新增 5 个翻译键
  （四语言各 190 条）。
- `scripts/i18n_check.py` 把「键表」从只认 `STATE_LABELS` 改成 `TRANSLATED_TABLES`
  （字典取值、元组取每项第一个字符串），所以 `COMMAND_EXAMPLES` 里的下拉文案也算
  必须翻译的键，不会因为「用变量传进 `tr()`」被报成多余译文。
- 测试：`tests/test_ui.py` 新增 1 项（下拉三项顺序 / 三个分类各自一条 curl / 端口与 token
  变了跟着变），全量 309 项。

- **气泡支持链接消息**：`POST /say` 多了 `type` / `url` / `link_text` 三个字段——
  `{"type": "link", "text": "构建 #42 失败了", "url": "https://…", "link_text": "查看日志"}`
  会在正文下面多画一行带下划线的链接，点一下用系统浏览器打开。协议只认 `http` / `https` /
  `mailto`，写错回 400 `invalid link`；不写 `type`、只给 `url`/`link`/`href` 也当链接消息，
  `{"type": "link", "text": "https://…"}` 会把正文当链接（不再重复画一遍）。
  为了让那一行点得动，**带链接的气泡临时取消鼠标穿透**（点别处什么也不做），
  普通文本消息照旧完全穿透；`/health` 多了 `message_types`。
- 信号 `messageReceived` 多传一个链接参数（`str, int, str, int, str`），
  `PetApplication._on_bridge_message()` 把它透给 `SpeechBubble.show_message(link=…)`。
- 设置页「交互」的命令提示多一行链接消息示例，气泡说明补上「带链接的消息除外，
  那一行能点」；官网 `#api` 补了字段表（`type` / `url` / `link_text`）与链接说明。
- 测试：`tests/test_bridge.py` 新增 5 项（链接消息 / 不写 type / 只给网址 / 只给链接 /
  四种非法链接），`tests/test_bubble.py` 新增 6 项（链接行位置 / 默认文字 / 只有链接 /
  非法链接回落 / 点击打开与点正文不开 / 回到穿透）。

- **README 重写为三语言**：`README.md` 改成英文版（仓库默认门面），新增 `README.zh-CN.md`
  与 `README.zh-TW.md`；三份结构、章节、表格完全对应，顶部一行语言互切。
- **徽章**：用 shields.io 静态徽章展示技术栈与许可——Python 3.10+、PySide6 (Qt 6)、
  Windows / macOS / Linux、测试条数、五语言界面、MIT，另加动态的 GitHub 最新 Release。
- **截图进 README**：首屏用 `docs/images/bubble.png`（桌面场景 + 气泡），设置页五个 tab
  用两列 HTML 表格排版（`width="430"`，第三个跨列居中），并在截图区注明
  「截图是简体中文界面，程序本身支持五种语言」、图片全部由 `just shots` 生成。
- 顺手修掉旧 README 里已经不成立的描述（「骨骼风格 / 点击波纹 / 不透明度 / 动画速度」
  那一段早就不存在了），正文按「特性 / 截图 / 下载 / 从源码跑 / 交互 / 图集与导入 /
  本地接口 / 五语言 / 配置与日志 / 目录结构 / 开发命令 / 打包发布 / FAQ / 许可」重排；
  接口细节（动作别名表、四种语言的现成脚本）不再在 README 里抄一遍，改为链到官网 `#api`。
- 官网 `#api` 补了链接消息字段表（`type` / `url` / `link_text`）与说明；
  官网 hero / footer / `/health` 示例、README 的版本号一同步到 `v0.8.1`，
  设置页按钮上色后五张设置页截图重拍（连跑两次 md5 一致）。
- 测试：气泡链接 6 项、本地接口 5 项、命令下拉 1 项、按钮配色 1 项、
  信息页链接 1 项、菜单图标 3 项，全量 314 项。

### 0.8.0（五语言界面 + 官网 i18n + 托盘切语言）

- 界面支持 **简体中文 / 繁體中文 / English / 日本語 / Español**：新增 `pet/i18n.py`
  （`tr()` + `normalize()` + `system_language()` + `set_language()`）与 `pet/locales/`
  四份译文（各 185 条），默认跟随系统，设置页「基本 → 界面语言」可手动指定并持久化。
  源码文案仍是简体中文原文，缺译文自动回落；切语言后托盘菜单、宠物右键菜单、悬停提示
  立刻刷新，正开着的设置页也会原地重译（当前 tab / 输入 / 选中项 / 滚动位置都不变）。
- 新增 `scripts/i18n_check.py` 与 `just i18n`：报缺键 / 多余键 / 占位符写错；
  新增 `tests/test_i18n.py`（46 项）与 `tests/test_ui.py` 的 9 项语言用例（含托盘 4 项），
  全量 297 项。
- 官网也支持五种语言：`docs/i18n.js` + 133 个 `data-i18n*` 键（另 9 条只给 JS 用的
  `theme.*` / `ui.copy*` / `meta.*`）+ 顶栏语言下拉，
  偏好存 `localStorage`，同时刷新 `<html lang>`、`<title>`、`description` 与 `og:*`。
- **修官网截图不是完整窗口**：`scripts/screenshots.py` 的 `_grab_scaled()` 给 QPixmap
  设了 `devicePixelRatio(2)`，和 `QPainter.scale(2,2)` 叠成 4 倍，只把设置页左上角放大
  4 倍塞进 1800×1440 —— 看着尺寸对，其实下半截（界面语言、确定 / 取消）全被裁掉。
  去掉 DPR 后重拍五张设置页截图，内容完整且两次 md5 一致。
- 设置页截图脚本固定 `set_language("zh_CN")`，避免在别的语言环境里重跑导致截图抖动。
- 托盘菜单也支持切语言：`切换宠物 / 设置 / 重置位置 / 界面语言 ▸ / 退出`，
  子菜单是「跟随系统（当前系统语言）+ 五种语言」，当前那门打勾；选完立刻生效并写配置。
  设置页开着时它的语言下拉会跟着拨过去，点「确定」不会把语言改回去。
- **修官网切回简体中文无效**：`docs/i18n.js` 的 `apply()` 原来只在「有译文」时才改 DOM，
  而简体中文没有译文表（原文即译文），所以从英文切回 `zh_CN` 时节点一动不动，还是英文。
  现在每个被翻译的节点在 `WeakMap` 里留一份原文（`ORIGINALS`），缺译文就还原它；
  文本 / 富文本 / 属性（`title` / `alt` / `aria-label`）三条路都按这个规则走。

### 0.7.0（设置页「动作」+ 官网补内容）

- 设置页「交互」tab 新增「动作」分组：动作下拉（只列当前宠物图集里有的动作）+「循环」
  + 「让它做这个动作」按钮，点一下桌面上的宠物立刻动；旁边的 curl 示例跟着动作 / 循环 /
  端口 / token 实时生成，与 `POST /action` 完全等价。接口那块只留 `/say` 一条 curl，
  避免两处各写一份 /action 示例。宠物被隐藏时点按钮会先把它请出来。
- 设置页最小尺寸 900×660 → **900×720**，交互页套 `QScrollArea`：屏幕不够高时出纵向
  滚动条，宁滚不裁控件（默认尺寸下量过，不出现滚动条）。
- 官网补内容：本地接口加了端点一览 / 鉴权写法 / 返回与错误码表 / Bash、PowerShell、
  Python、Node 四段现成脚本 / CORS 说明； FAQ 扩到 14 条（拖丢了怎么找回、重复导入
  去重、端口被占、开机自启平台差异、官网深色模式…）； 代码块支持一键复制（脚本注入，
  没有 clipboard API 就不加按钮）。
- 官网支持手动切配色：默认跟随系统，顶栏按钮循环「跟随系统 → 浅色 → 深色」并存
  `localStorage`；`<head>` 同步脚本先上 `data-theme` 避免闪白；另加 `color-scheme`、
  `prefers-reduced-motion`、`:focus-visible`、按 `media` 拆分的 `theme-color`。
- `pet/animations.py` 去掉重复定义的 `state_label` / `state_color`（`STATE_LABELS` 前后
  各写了一遍），并把常量放到函数前面。
- 官网截图重拍（900×720 → 1800×1440）； 测试新增 7 项（动作下拉内容 / 只列当前宠物状态 /
  点击执行 / loop 传递 / 隐藏时请出宠物 / curl 随选择变 / 换宠物重建），全量 242 项。

### 0.6.0（官网 + 市场 + 本地接口 + 动作指令 + Release 正文自动化）

- 新增官网 `docs/`（GitHub Pages 静态站）：首屏、特性、截图、下载、本地接口文档、
  常见问题；浅色为主 + 系统深色模式，无外部依赖，截图点击放大。
- 新增 `scripts/screenshots.py`（`just shots`）：离屏渲染设置页五个 tab、桌面场景
  （宠物 + 气泡）与 1200×630 分享封面，输出到 `docs/images/`。
- 修官网截图里的文字全是方框：offscreen 平台没有字体库，脚本现在显式加载系统字体
  （中文 YaHei / PingFang / Noto CJK，emoji 字体让气泡里的 ✅ 也能显示），
  并把设置页截图换成 2 倍超采样（1800×1320）；再拿去重跑渲染产物 md5 一致
  （宠物定格在 idle 第一帧，不再每次换帧）。

Release 正文改为「本版本提交汇总」：`scripts/tasks.py release-notes` 生成
（上一个 tag..HEAD 的提交标题 + 安装说明），工作流用 `body_path` 提交给
`action-gh-release`，不再手写正文、不再用 `generate_release_notes`。


- 设置页新增「交互」tab（tab 顺序：宠物 / 市场 / 基本 / 交互 / 信息）：
  启用本地 HTTP 接口、监听端口（1024–65535，默认 8765）、access token
  （可随机生成 / 复制，留空则不校验）、气泡驻留时长（2–120 秒）、背景色与不透明度、
  命令提示（`/say` 与 `/action` 两条 curl）与「预览气泡」按钮。
- 新增 `pet/bridge.py`（`BridgeServer`：`POST /say` + `GET /health`，只绑 `127.0.0.1`，
  token 用 `hmac.compare_digest` 比较，body ≤ 8 KB、文本 ≤ 500 字）与
  `pet/bubble.py`（`SpeechBubble`：白底圆角 + 尾巴自绘、自动淡出、鼠标穿透、不抢焦点）。
- `PetApplication` 新增 `bubble` 与 `_sync_bridge()`：按配置起停接口、端口冲突只在设置页提示、
  退出时收掉；气泡跟随宠物拖拽 / 散步 / 缩放重新定位，宠物隐藏时忽略消息。
- 配置新增 `bridge_port`（0 = 关闭）/ `bridge_token` / `bubble_seconds` /
  `bubble_bg` / `bubble_opacity`，加载时校验端口、时长、颜色与不透明度范围。
- 本地接口新增 `POST /action`（可 `loop`）：让宠物挥手 / 跳跃 / 跑步 / 等待 / 思考 / 失败 /
  注视，动作名支持别名与中文；`GET /action?action=…` 方便浏览器直接试。
- `/say` 支持临时 `color` 与 `opacity`（小数按比例、整数按百分比），只对这一条气泡生效，
  不传就用设置页的默认样式；颜色写错回 400。
- 修气泡改色 / 改透明度**显示中不生效**：根因是 `QGraphicsDropShadowEffect` 缓存源图，
  改为自绘渐变阴影（`SHADOW=8`，窗口留出边距），并在测试里禁止挂 graphics effect。
- 修气泡文字被裁：`_layout_text()` 之前少算行距、单行文字底部被切掉一像素；超长单词
  （URL / 英文长串）也不换行直接横向裁掉，现在按 `TextWrapAnywhere` 处理。
- 气泡底色与不透明度可调（设置页「交互」：色块按钮 + 30–100% 滑块，实时预览、取消回滚）。
- 气泡跟随改用 `PetWindow.moved`，散步时每一步都跟住（原来只在拖拽松手时定位）。
- 测试新增 `tests/test_bridge.py`（14 项：token 校验、bearer、纯文本、seconds、空 body、
  404、health、截断、无 token、端口占用、stop 后复用端口、body 过大）与
  `tests/test_bubble.py`（8 项：显示 / 忽略空文本 / 位于上方 / 换行 / 跟随 / 自动隐藏 /
  鼠标穿透 / 屏幕内 clamp），`test_ui.py` 再加 7 项（tab 结构、生成 token、配置往返、
  预览气泡、接口消息 → 气泡、端口冲突提示、气泡跟随宠物）。
- 导入宠物后（文件夹 / .zip / 链接，含重复导入）自动把**新导入的宠物设为当前**：
  列表标「（当前）」、预览切过去、桌面立即换过去并保存配置（`SettingsDialog._mark_current`
  → `petChanged` → `PetApplication._on_pet_changed`）。
- 设置页新增「市场」tab：把支持链接导入的四个站点（Pets Codex / Codex Pets /
  CodexPets / PetDex）做成卡片，显示名称、域名、一句话介绍和**站点自己的 favicon**，
  点卡片用浏览器打开站点；底部还有「从链接导入…」直达入口。站点信息来自插件的
  `title` / `home` / `accent` / `blurb` 类属性。
- 新增 `pet/favicons.py`：缓存优先 + 后台抓取 + 首页 `<link rel="icon">` 解析，
  抓不到或解码失败退回本地字母徽标；`DESKTOP_PET_OFFLINE=1` 时离线（只读缓存）。
- 设置页改成三个 tab：「宠物」（列表 + 预览 + 导入 / 导出）、「基本」（大小、行为、
  开机自启、打开宠物 / 日志目录）、「信息」（版本、项目介绍、项目地址、
  提交 Issue、开发者、协议、日志路径；按钮会用浏览器打开对应页面）。
  项目元信息集中在 `pet/__init__.py`。

- 设置页「大小」滑块两侧加了 `−` / `+` 微调按钮（每次 1 px，按住可连续调，
  到上下限自动置灰；滑块翻页为 10 px），拖动滑块仍然是实时预览。
- 版本号显示在托盘提示（`桌面宠物 · <宠物名> · v<version>`）、托盘菜单底部
  「桌面宠物 v<version>」以及设置页左下角灰色小字。
- 约定变更：**只有收到「改版本号 / 发版」指令时才改 `__version__`**，日常改动不发版。

### 0.5.0（导入去重 + 异常全量落盘）

- **导入去重**：用精灵图内容指纹（sha256）判断「同一只宠物」，文件夹导入统一落到
  `<宠物库>/<pet id>`；重复导入返回已有条目（不再报「已经存在」或产生第二份副本），
  同 id 新内容则覆盖升级（`updated`）。zip / 链接导入同样先去重（zip 先解到
  `.incoming-*` 暂存目录，链接下载的重复副本会被删除）。`scan()` 也按 id 去重，
  同一只宠物在多个根目录时只显示优先级最高的那份。设置页据 `last_import.action`
  提示「导入成功 / 已更新 / 已经在库里了」。
- **异常全量落盘**：`config`（读写配置、开机自启）、`package`（pet.json 解析、
  宠物加载）、`library`（扫描跳过坏目录、算指纹）、`petzip`（zip 读写）、
  `importers`（站点解析、下载、写盘）、设置页下载线程，全部改成带堆栈写日志，
  不再有只 `pass` 的 `except`。
- 测试新增 `tests/test_dedup.py`（12 项）+ 日志相关 2 项，全量 161 项。

### 0.4.0（petdex.dev 插件、.zip 导入导出、本地日志）

- **新增 petdex.dev 插件**（`pet/importers/petdex.py`）：只解析宠物页
  `<script type="application/ld+json">` 里的 `#pet` 节点（`name` / `description` /
  `creator.name` / `contentUrl` / `keywords` / `genre`），图集直接从
  `assets.petdex.dev` CDN 下载（目录名带内容哈希，宠物 id 仍用页面 slug）。
  站点既没有 `pet.json`、`/api/pets/<slug>` 又需要登录（401），所以完全不依赖它们。
- **.zip 导入 / 导出**（`pet/petzip.py` + `PetLibrary.import_zip/export_pet`）：
  设置页「导入…」展开成「从文件夹 / 从 .zip 文件 / 从链接导入…」；「导出 .zip…」
  把选中宠物打包（内置宠物禁用）。解包有路径穿越 / 大小 / 文件数校验，兼容套一层
  目录的包，同 id 覆盖旧目录。
- **本地日志**（`pet/logs.py`）：`logs/<yyyy-mm-dd>.log` 记录启动、未捕获异常
  （含线程）、Qt 警告，以及导入 / 导出 / 切换失败的堆栈；`DESKTOP_PET_LOG_DIR`
  可改目录，目录不可写时静默降级。
- 设置页去掉左上角的「宠物」标题，列表与按钮整体上移。
- 测试新增 `tests/test_petzip.py`（13 项）、`tests/test_logs.py`（7 项）与 petdex
  插件 12 项，全量 142 项。

### 0.3.1（预览状态改成彩色标签）

- 设置页的「预览状态」从下拉框换成**一排彩色标签**（`StateTag` 用的普通 `QPushButton`
  + `FlowLayout` 自动换行，`state_tags: dict[状态名, 按钮]` + `QButtonGroup` 单选）：
  每个状态一个颜色（`animations.STATE_COLORS` / `state_color()`，未知状态用
  `FALLBACK_COLORS` 按名字稳定取色），选中的那个用它的颜色填充 + 深色文字 +
  加粗高亮，未选中只留同色描边，hover 加一层同色淡底。
- `_on_state_tag_toggled` → `PetPreview.set_state()`；`_fill_state_tags()` 在切宠物时
  重建标签并把预览回 `idle`（图集没有 idle 就用第一个状态），加载失败的宠物标签为空。
- 删除 `QComboBox` 相关样式与 `_fill_state_combo` / `_on_preview_state_changed`。
- 测试：`test_ui.py` 改为 6 项（标签列表 = `state_names`、点击切换且单选、
  选中标签带自己的颜色且加粗、切宠物重置、坏宠物无标签、`state_color` 互不重复），
  全套 109 项通过。
- 版本 → 0.3.1。

### 0.3.0（多站点导入：插件化 + codex-pets.net / codexpets.org）

- **链接导入改成插件模式**：`pet/importers.py` 拆成包 `pet/importers/`：
  `base.py`（`PetSource` 基类、`RemotePet` / `Target`、`fetch_bytes` /
  `image_suffix` / `sheet_rows` / `write_pet_folder`）+ 一站一个插件模块，
  `__init__.py` 里的 `SOURCES` 是注册表，新增 `find_source()` / `can_import()` /
  `supported_hosts()` / `sites_hint()` / `example_links()`。
- **新增 codex-pets.net 导入**：`https://codex-pets.net/#/pets/<slug>`（hash 路由，
  服务端只看得到首页）→ `GET /api/pets/<slug>` 取 `displayName` / `description` /
  `spritesheetUrl` / `kind`，图集地址可能是 CDN 绝对地址，相对地址按站点补全。
- **新增 codexpets.org 导入**：`https://codexpets.org/pets/<slug>`（Next.js 站点）
  直接发布标准 Codex Pet 包 —— `GET /pets/<slug>/pet.json` +
  `/pets/<slug>/spritesheet.webp`；站点 `pet.json` 里的额外字段通过
  `RemotePet.extra` 原样写回本地 `pet.json`。
- 设置页「从链接导入…」的提示 / 校验改为读注册表（不再写死 petscodex.com），
  错误提示列出所有支持站点的链接示例；裸 slug 仍默认交给 Pets Codex。
- **设置页预览可切换动画状态**：预览卡片底部新增「预览状态」下拉（`state_combo`），
  按当前宠物的 `state_names` 填充（中文名来自 `animations.STATE_LABELS` / `state_label()`），
  选择后 `PetPreview.set_state()` 立即换着播；切宠物时回 `idle`，无法加载的宠物禁用下拉。
  只影响预览，不动桌面上的宠物，也不写配置。（已在 0.3.1 改成彩色标签，见上）
- 列表选中项不再画高亮边框 / 焦点虚线框（`QListWidget::item:selected` 只留淡底色
  `#333c48`、`outline: 0`、`border: none`），选中的宠物「名字」本身不高亮。
- 保持兼容：`pet.importers` 仍导出 `petscodex_slug` / `parse_page` / `sheet_url` /
  `fetch_bytes` / `RemotePet` / `PetImportError`，`monkeypatch.setattr(importers,
  "fetch_bytes", fake)` 依然生效（`import_from_url` 在包命名空间里取这个全局）。
- 测试新增 `tests/test_import_sources.py` 29 项（域名注册表、`.` / 模糊链接拒绝、
  codex-pets.net 与 codexpets.org 的解析 / 写盘 / 坏数据、设置页接收新站点）
  + `tests/test_ui.py` 4 项（预览状态下拉、切宠物重置、坏宠物禁用、状态中文名），
  全套 108 项通过；并用 `codexpets.org/pets/otterumells` 做过一次真实导入验证。
- 版本 → 0.3.0。

### 0.2.1（发版自动化）

- **发版自动化**：新增 `.github/workflows/release.yml`，`pet/__init__.py` 一改
  （push 到 main）就在 Windows / macOS / Linux 上跑测试 + `scripts/build.py`，
  三个单文件 zip 自动发布到 GitHub Release `v<version>`；tag 已存在则整条跳过。
- 新增 `scripts/build.py`：本地与 CI 共用的打包逻辑（平台化 PyInstaller 参数 + zip），
  `just release` 改为调用它；`scripts/tasks.py version` 打印版本号供 CI 使用。
- 约定：**改版本号 = 发版**，且只在用户明确要求时改；日常改动不动版本号
  （见「6. 打包发布」）。
- `v0.2.1` 已发布（windows-x86_64 / macos-arm64 / linux-x86_64 三个 zip）；
  它是首个验证产物，因当时工作流尚未生效，由 `workflow_dispatch` 手动触发。

### 0.2.0（Pets Codex 链接导入）

- 新增 `pet/importers.py`：`petscodex_slug()`（只认 petscodex.com 的 `/pets/<slug>`，
  含 `/zh/` 与裸 slug）、`parse_page()`（h1 / description / Uploaded by / og:image）、
  `fetch_bytes()`（UA、20 秒超时、32 MB 上限）、`image_suffix()` / `sheet_rows()`
  （`QImageReader` 读尺寸，不建 QPixmap）、`import_from_url()` 写盘并生成 `pet.json`。
- `PetLibrary.download_pet()`（后台线程可用）+ `register_folder()`（主线程校验，
  避免跨线程建 `QPixmap`）+ `import_from_url()` 便捷入口。
- 设置页新增「从链接导入…」：`QInputDialog` 收链接 → `_UrlImportWorker`(`QThread`)
  下载 → 回主线程校验并刷新列表；关闭设置页会 `wait()` 线程，避免 QThread 被销毁。
- 测试新增 `tests/test_import.py` 15 项（链接解析、页面解析、v1/v2 推断、重导入覆盖、
  非图片 / 网络错误、库集成、设置页后台导入），`controller` 夹具提到 `conftest.py`。
- 版本 → 0.2.0。

### 0.1.2（应用图标 + 大小实时预览）

- 新增 `pet/resources.py`：`resource_path()`（优先 `sys._MEIPASS`，其次仓库根目录）
  与 `app_icon()`（带缓存，资源缺失时返回空 `QIcon` 而不是崩溃）。
- `main.py` 里 `app.setWindowIcon(app_icon())`，Windows 额外设置
  AppUserModelID `DesktopPet.Application`，任务栏归组并使用本程序图标。
- 设置页窗口带图标；托盘图标在「还没有宠物 / 宠物缩略图不可用」时回退到 `logo.png`。
- `just release` 增加 `--icon`（Windows `logo.ico`，其他平台 `logo.png`）与
  `--add-data "logo.png<sep>."`，`logo.ico` 由 `logo.png` 生成并入库。
- 新增 `tests/test_resources.py`：资源定位优先级、图标可加载、缺资源时降级。
- 设置页拖动「大小」滑块时**实时缩放桌面宠物**：`SettingsDialog.heightPreviewed` →
  `PetApplication._on_height_previewed`（只改窗口，不写 `config.json`）。
  取消 / 直接关闭设置页会回滚到打开前的尺寸，点「确定」才保存。
- 测试新增 2 项：拖动滑块实时生效且取消回滚、确定后尺寸与配置一致。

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
