# desktop-pet

桌面上养一只小宠物：加载 **Codex Pet** 精灵图集，显示一只透明、无边框、可拖拽的小家伙，
会呼吸、会挥手、会蹦跶，还能通过托盘和设置页切换宠物、调整大小与行为。

- 当前实现：**Python 3.10+ / PySide6（Qt 6）**，PyInstaller 打包成单个可执行文件
- 原始需求：`使用 tauri 2 + react 开发, 桌面宠物应用，使用 Codex Pet` —— 选型经过与理由见
  [AGENTS.md](AGENTS.md) 的「决策 1」（若要回到 Tauri 方案，需要重写 `pet/petwindow.py`、
  `pet/tray.py`、`pet/settingsdialog.py`）

## 功能

- **Codex Pet 图集**：v1（8×9，1536×1872）/ v2（8×11，1536×2288），单元格 192×208，按行播放动画
- **宠物库**：扫描已导入目录、`~/.codex/pets`、`~/.petdex/pets`、随程序附带的 `pets/` 以及自定义目录，支持文件夹导入
- **链接导入（插件式）**：粘贴宠物站点链接自动下载精灵图并生成 `pet.json`；目前支持
  `petscodex.com`、`codex-pets.net`（`#/pets/<slug>`）、`codexpets.org`、`petdex.dev`，
  新增站点只需加一个插件
- **.zip 导入 / 导出**：把任意一只宠物打包成 `.zip` 发给别人，对方在设置页「导入… → 从 .zip 文件…」即可安装
- **导入去重**：按精灵图内容指纹判断「是不是同一只宠物」，重复导入不会多出副本——
  内容一样直接复用已有那只，内容更新则覆盖升级，界面会提示「已经在库里了 / 已更新」
- **本地日志**：未捕获的异常、线程崩溃、被吞掉的错误（配置损坏、宠物加载失败、
  导入 / 导出失败）全部带堆栈写到 `logs/<yyyy-mm-dd>.log`
- **桌宠窗口**：无边框透明、可置顶、可鼠标穿透、拖拽移动、空闲漫游、点击 / 双击反应、滚轮缩放
- **托盘菜单**：显示 / 隐藏、切换宠物、设置、重置位置、退出，最底部显示版本号
  （鼠标悬停在托盘图标上也能看到 `v<version>`）
- **导入即当前**：文件夹 / `.zip` / 链接导入成功后，新宠物会自动成为当前宠物
  （列表标「（当前）」、预览与桌面同步切换并保存）。
- **设置页**：五个 tab ——「宠物」（列表 + 实时预览，点彩色状态标签切换要预览的动画，
  导入 / 导出）、「市场」（四个宠物站点卡片，图标用各站点自己的 favicon，点一下用浏览器打开）、
  「基本」（大小滑块 + `−` / `+` 逐像素微调、置顶 / 漫游 / 穿透 / 开机自启、
  打开宠物 / 日志目录）、「交互」（本地 HTTP 接口 + 对话气泡 + 选一个动作让它立刻做）、
  「信息」（项目介绍、项目地址、开发者、提交 issue、日志路径），左下角显示当前版本号
- **本地接口 + 对话气泡**：开启后别的程序可以 POST 一句话（可选临时底色 / 不透明度），
  宠物头顶弹出卡通气泡显示；还能 POST 一个动作（挥手 / 跳跃 / 跑步 / 失败 / 思考…）让它动起来。
  只监听 `127.0.0.1`，可加 access token 校验
- **多语言界面**：简体中文 / 繁體中文 / English / 日本語 / Español 五套文案，默认跟随系统，
  也能在「基本 → 界面语言」里手动指定；切完点「确定」托盘菜单、宠物右键菜单、悬停提示立刻换语言
- **应用图标**：`logo.png` 作为窗口 / 托盘默认图标，打包时也嵌入可执行文件（`logo.ico`）
- **稳健性**：单实例保护、配置持久化（位置、大小、当前宠物、开关）、内置兜底宠物（无资源也能跑）

> 官网（截图 / 下载 / 本地接口文档）：<https://freewu.github.io/desktop-pet/>
> （源文件就是仓库里的 [`docs/`](docs/)，纯静态页，右上角可切换五种语言；
> 改了设置页外观记得跑 `just shots` 重拍截图）

## 交互

| 操作 | 效果 |
| --- | --- |
| 左键拖动 | 移动宠物（拖动时播放 `waiting`，松手回到 `idle`） |
| 左键单击 | 挥手 `waving` |
| 左键双击 | 蹦一下 `jumping` |
| 滚轮 | 缩放宠物（80–420 px 高） |
| 设置页拖动「大小」 | 桌面宠物实时跟着缩放，点「确定」才保存；取消 / 关闭会回滚 |
| 设置页点「大小」两侧 `−` / `+` | 每次微调 1 px（按住连续调，到上下限自动置灰），同样是实时预览 |
| 设置页「预览状态」 | 点预览卡片下方的彩色状态标签，切换查看待机 / 挥手 / 跳跃等动画（每个状态一个颜色，不影响桌面上的宠物） |
| 设置页「导入…」 | 一个按钮三个入口：从文件夹 / 从 .zip 文件 / 从链接导入 |
| 设置页「导出 .zip…」 | 把选中的宠物打包成 `.zip`（内置宠物没有文件夹，按钮会自动禁用） |
| 右键 | 弹出菜单（切换宠物 / 设置 / 隐藏 / 退出） |
| 托盘单击 | 显示或隐藏宠物 |
| 设置页「交互 → 预览气泡」 | 立刻在宠物头顶显示一条示例气泡（不改配置、不占用端口） |
| 设置页「交互 → 背景色 / 不透明度」 | 实时改气泡外观（点「确定」才保存，取消会回滚） |
| 设置页「交互 → 动作」 | 选一个动作（可勾「循环」）点一下，桌面上的宠物立刻做一次；旁边的 curl 示例跟着动作 / 端口 / token 自动生成 |
| 设置页「基本 → 界面语言」 | 跟随系统 / 简体中文 / 繁體中文 / English / 日本語 / Español；点「确定」后托盘与右键菜单、悬停提示立刻换语言，设置页重新打开一次就是新语言 |
| 托盘菜单「界面语言」 | 同一个下拉的快捷方式：选完立刻生效并写配置，不用打开设置页（设置页正开着时它的下拉也会跟着拨过去） |

## 多语言

界面支持 **简体中文 / 繁體中文 / English / 日本語 / Español**，默认「跟随系统」
（读 `QLocale` 与 `LANG` / `LC_ALL`），也可以在设置页「基本 → 界面语言」或托盘菜单
「界面语言」里手动指定；托盘里选完立刻生效，不用打开设置页。

- 源码里的文案一律写**简体中文原文**，显示处包一层 `tr()`：中文原文就是 msgid，也是缺翻译时的兜底
- 译文是普通 Python 模块（`pet/locales/<代码>.py` 里的 `MESSAGES` 字典），不引入 `.ts/.qm`，
  打包不用带额外数据文件；加一门语言 = 加一个字典 + 在 `LANGUAGES` 里登记
- `tr()` 支持 `str.format` 的具名占位符（`tr("找到 {count} 只宠物", count=n)`），译文里必须保留同名占位符
- 切语言不重启：托盘菜单、宠物右键菜单、悬停提示立刻刷新；设置页本身重新打开一次就是新语言
- `just i18n` 检查覆盖率：缺键、多余键、占位符写错都会列出来

## 快速开始

需要 [uv](https://github.com/astral-sh/uv) 和 [just](https://github.com/casey/just)（`just env` 会用 uv 创建 `.venv`）：

```bash
just doctor   # 自检：just/uv/git、Python 版本、依赖、Qt 离屏加载、配置目录可写
just env      # 创建 .venv 并安装运行 + 开发依赖
just dev      # 开发运行（前台，保留日志）
just test     # pytest（离屏，无窗口）
just release  # 打包单文件可执行程序到 dist/（同时生成 zip）
just shots    # 重新生成官网截图 docs/images/*.png（离屏渲染）
just i18n     # 检查翻译覆盖率：缺哪些键、占位符对不对（五种语言）
just release-notes  # 预览发版正文（本版本提交汇总，CI 发版时用同一份脚本）
just clean    # 清理 build/ dist/ *.spec 与各类缓存
```

Windows 也可以直接双击 `run.bat` 或执行 `run.ps1`（用 `pythonw` 启动，不弹控制台）。

## 命令一览（justfile）

| 命令 | 说明 |
| --- | --- |
| `just` | 列出所有命令 |
| `just doctor` | 检查项目需求与环境（缺什么、怎么补都会打印出来） |
| `just env` | 用 uv 创建 `.venv` 并安装 `requirements.txt` + `requirements-dev.txt` |
| `just dev` | 前台运行 `main.py` |
| `just test [args]` | 运行 pytest，参数原样透传（如 `just test -k library`） |
| `just clean` | 删除构建产物与缓存 |
| `just release` | 用 `scripts/build.py` 打包当前平台的单文件，并生成 `dist/*.zip` |
| `just shots` | 重新生成官网截图（`docs/images/*.png`，离屏渲染设置页五个 tab + 气泡场景 + 分享封面） |
| `just i18n` | 检查 `pet/locales/*.py` 的翻译覆盖率：缺键 / 多余键 / 占位符写错（`--list` / `--missing <语言>` / `--json`） |
| `just release-notes` | 预览 GitHub Release 正文（上个 tag..HEAD 的提交汇总 + 安装说明），写到 `dist/release-notes.md` |

justfile 在 Windows 上用 PowerShell、macOS / Linux 上用 bash 执行，命令只调用跨平台工具，
因此三个平台的行为一致。

## 目录结构

```
main.py                启动入口（QApplication + 单实例 + 控制器）
logo.png               应用图标（窗口 / 托盘默认图标）
logo.ico               PyInstaller 嵌入 exe 用的多尺寸图标（由 logo.png 生成）
pet/
  animations.py        图集规范与每行动画定义
  package.py           pet.json / spritesheet 解析、帧缓存
  builtin.py           内置宠物「小团子」的程序化绘制
  library.py           宠物库：扫描、去重、导入
  config.py            配置读写与开机自启
  resources.py         静态资源定位（兼容 PyInstaller 单文件）与应用图标
  petwindow.py         宠物窗口（透明、置顶、穿透、拖拽、动画）
  settingsdialog.py    设置页
  tray.py              托盘图标与菜单
  app.py               控制器：把窗口 / 托盘 / 设置页 / 配置串起来
  singleinstance.py    单实例保护
  petzip.py            宠物包打包 / 解包（.zip 导入导出，含路径穿越防护）
  logs.py              本地日志（logs/<yyyy-mm-dd>.log）与全局异常钩子
  bridge.py            本地 HTTP 接口（127.0.0.1 + access token），把消息推给回调
  bubble.py            宠物头顶的卡通对话气泡（圆角 + 尾巴，自动淡出，鼠标穿透）
  favicons.py          站点 favicon 抓取与缓存（市场 tab 的图标）
  i18n.py              界面文案翻译（tr() + 语言检测 / 切换，中文原文作 msgid）
  locales/             五套译文：zh_TW.py / en.py / ja.py / es.py（简体中文就是原文，不建表）
  importers/           链接导入插件（按域名匹配，一站一个模块）
    base.py            插件基类、下载 / 校验 / 生成 pet.json / 写盘
    petscodex.py       petscodex.com（详情页 HTML + 固定图集接口）
    codexpets_net.py   codex-pets.net（hash 路由 SPA + /api/pets/<slug>）
    codexpets_org.py   codexpets.org（/pets/<slug>/pet.json 标准包）
    petdex.py          petdex.dev（宠物页 JSON-LD + assets.petdex.dev 图集）
scripts/tasks.py       just doctor / clean / report / version / release-notes 的实现（仅标准库）
scripts/build.py       跨平台打包（PyInstaller + zip），本地与 CI 共用
scripts/screenshots.py 离屏渲染官网截图（设置页五个 tab + 气泡场景 + 分享封面）
scripts/i18n_check.py  翻译覆盖率检查（just i18n）
docs/                  官网（GitHub Pages 静态站，index.html / style.css / i18n.js / images/）
.github/workflows/release.yml  改版本号后三平台自动打包发版
tests/                 pytest，offscreen 后端
```

结构细节与开发约定见 [AGENTS.md](AGENTS.md)。

## 宠物资源格式

一只宠物 = 一个目录，包含精灵图（必需）与清单（可选）：

```
mypet/
  spritesheet.webp    # 或 spritesheet.png / sheet.png / *.webp 等
  pet.json            # 可选：{"id","displayName","name","description","author","spriteVersionNumber"}
```

- 图集为 8 列网格，单元格 192×208；9 行 = v1，11 行 = v2（多两行注视动画）
- 没有 `pet.json` 时用目录名作为 id、作为显示名
- 导入方式：设置页「导入…」选择宠物目录（复制到 `<配置目录>/pets/<目录名>`）、
  `.zip` 文件（解包到 `<配置目录>/pets/<pet.json 里的 id>`）或站点链接（见下）

### 从链接导入（插件式）

设置页「从链接导入…」会按域名挑选对应的站点插件，把宠物下载到
`<配置目录>/pets/<slug>/` 并立即加入列表。目前支持：

| 站点 | 链接示例 | 数据来源 |
| --- | --- | --- |
| Pets Codex | `https://petscodex.com/pets/cozy-roco-abu` | 详情页 HTML + `/pet-image.php` 图集接口 |
| Codex Pets | `https://codex-pets.net/#/pets/shockwave-tfp-04-worn-metal` | `/api/pets/<slug>` JSON（取 `spritesheetUrl`） |
| Codex Pets | `https://codexpets.org/pets/otterumells` | `/pets/<slug>/pet.json` + `/pets/<slug>/spritesheet.webp` |
| Petdex | `https://petdex.dev/pets/deepseek` | 宠物页 JSON-LD（`#pet` 节点）+ `assets.petdex.dev` 上的 `sprite.webp` |

`petscodex.com/zh/pets/<slug>` 中文链接和直接粘贴裸 slug 也照旧可用。流程：

1. 按域名找插件，解析出宠物 slug（纯函数，不联网）；
2. 抓站点数据，拿名字 / 介绍 / 作者 / 图集地址；
3. 下载图集并校验格式与尺寸，按实测行数推断版本（9 行 = v1，≥ 11 行 = v2）；
4. 写入 `<配置目录>/pets/<slug>/`，生成兼容 Codex Pet 的 `pet.json`
   （站点自带的额外字段，例如 `author` / `kind`，会原样保留）。

需要联网访问对应站点。下载在后台线程进行（单文件上限 32 MB、超时 20 秒），
失败时保留原有宠物并提示原因。同一个链接导入两次不会产生第二份（下载结果会先和
库里已有的精灵图比对内容指纹，重复的副本会被丢弃）。新增站点：写一个 `PetSource` 子类（`pet/importers/`），
实现 `parse()` 与 `fetch_remote()`，加进 `importers.SOURCES` 即可，
下载 / 校验 / 写盘由 `base.write_pet_folder()` 统一处理。

### 分享与备份（.zip）

- 导出：设置页选中一只宠物 → 「导出 .zip…」。压缩包里放 `pet.json` + 精灵图
  （顺手忽略 `.DS_Store` / `Thumbs.db` / `__MACOSX` 等系统垃圾）。
- 导入：设置页「导入…」→「从 .zip 文件…」，解包到 `<配置目录>/pets/<id>`；
  内容与库里某只宠物完全一致时不会重复安装（提示「已经在库里了」），
  同 id 但内容不同则覆盖升级（提示「已更新」）。也兼容「外面套了一层文件夹」的压缩包。
- 安全：拒绝绝对路径与 `..`（防路径穿越）、单包 ≤ 64 MB、解包后 ≤ 128 MB、最多 64 个文件。

## 本地接口（对话气泡 + 动作）

设置页「交互」tab 打开「启用本地接口」后，宠物会在 `127.0.0.1:<端口>` 上监听，
任何本机程序都能让它**说话**（构建完成、下载结束、番茄钟到点…）或**做动作**。

> 不想敲命令？设置页「交互 → 动作」里选一个动作、勾不勾「循环」，点「让它做这个动作」
> 就能立刻生效（不写配置），旁边那条 curl 与按钮完全等价。

- 只监听 `127.0.0.1`，外部机器连不上
- 可选的 access token：请求头带 `X-Access-Token: <token>` 或 `Authorization: Bearer <token>`
- 请求体 JSON（≤ 8 KB）；文本最多 500 字，超出截断并追加 `…`
- 气泡中的空白字符会被去掉；`text` 为空按 `400` 处理
- 宠物被「隐藏」时收到的请求会被忽略（日志里留有记录）；但设置页「动作」里的按钮
  会先把宠物请出来（用户显式点的，不能没反应）

### `POST /say` —— 说一句话

让宠物头顶弹出对话气泡。`/bubble` 和 `/` 是同一个接口的别名。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `text` | string | 是 | 要说的话（也接受 `message` / `msg` / `say` 作为键名） |
| `seconds` | number | 否 | 这条消息停留几秒（1–120）；不传用设置页的「驻留时长」 |
| `color` | string | 否 | 气泡底色，如 `#1E90FF` / `red`；也接受 `background` / `bg` / `colour`；不传用设置页的「背景色」 |
| `opacity` | number | 否 | 气泡不透明度：`60` = 60%，`0.6` = 60%（小数按比例解释），范围 30–100；不传用设置页的「不透明度」 |

```bash
# 1) 最简单：说一句话，样式全用设置里的
curl -X POST http://127.0.0.1:8765/say \
     -H "Content-Type: application/json" \
     -d '{"text": "构建完成 ✅"}'

# 2) 带停留时长 + 临时颜色 / 不透明度（只对这一条生效，不改配置）
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" \
     -H "Content-Type: application/json" \
     -d '{"text": "下载完成，共 128 个文件", "seconds": 8, "color": "#1E90FF", "opacity": 60}'

# 3) 小数写不透明度也行（0.45 = 45%）
curl -X POST http://127.0.0.1:8765/say \
     -H "Content-Type: application/json" \
     -d '{"text": "半透明气泡", "color": "#222222", "opacity": 0.45}'

# 4) 纯文本 body（不想写 JSON 时）
curl -X POST http://127.0.0.1:8765/say -H "X-Access-Token: fd9230c673998add56b67cbddd84ecb9" -d "喝水时间到"

# 响应
{"ok": true}
```

### `POST /action` —— 让宠物做个动作

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `action` | string | 是 | 动作名（见下表，也接受 `cmd` / `command` / `do` / `state` 键名） |
| `loop` | bool | 否 | `true` = 一直循环这个动作，直到下一次动作 / 用户点击；默认只播一遍就回到待机 |

| 动作 | 别名 | 说明 |
| --- | --- | --- |
| `idle` | `rest`、`default`、`待机`、`休息` | 待机 |
| `waving` | `wave`、`hello`、`hi`、`挥手`、`招手`、`打招呼` | 挥手 |
| `jumping` | `jump`、`跳跃`、`跳` | 蹦一下 |
| `running` | `run`、`跑步`、`奔跑`、`跑` | 原地跑 |
| `running-left` | `run-left`、`left`、`向左跑` | 向左跑（散步动画） |
| `running-right` | `run-right`、`right`、`向右跑` | 向右跑（散步动画） |
| `waiting` | `wait`、`busy`、`等待`、`忙` | 等待 / 忙（拖拽时也是这个） |
| `review` | `think`、`thinking`、`思考`、`看看` | 思考 / 检查 |
| `failed` | `fail`、`error`、`失败`、`出错` | 失败（构建挂了就用它） |
| `look-a` | `look`、`看` | 朝一侧看一眼（v2 图集才有） |
| `look-b` | — | 朝另一侧看一眼（v2 图集才有） |

动作名大小写、`_` / `-`、中文都认（`LOOK_A`、`wave`、`挥手` 都能用）。
当前宠物图集里没有的动作（比如 v1 宠物没有 `look-a`）会回 `200` 但只写日志不执行。

```bash
# 1) 蹦一下（播一遍自动回到待机）
curl -X POST http://127.0.0.1:8765/action \
     -H "Content-Type: application/json" \
     -d '{"action": "jumping"}'

# 2) 带着 token，循环跑（再用 {"action":"idle"} 或点一下宠物就能停）
curl -X POST http://127.0.0.1:8765/action \
     -H "X-Access-Token: <token>" \
     -H "Content-Type: application/json" \
     -d '{"action": "running", "loop": true}'

# 3) 中文别名
curl -X POST http://127.0.0.1:8765/action -H "Content-Type: application/json" -d '{"action": "挥手"}'

# 4) GET 也行（浏览器地址栏直接敲就能看效果）
curl "http://127.0.0.1:8765/action?action=waving&loop=1" -H "X-Access-Token: <token>"

# 响应
{"ok": true, "action": "jumping", "loop": false}
```

### `GET /health` —— 看接口活没活

不需要 token，顺便列出可用接口与动作名：

```bash
curl http://127.0.0.1:8765/health

{"ok": true, "app": "DesktopPet", "version": "0.7.0",
 "endpoints": ["POST /say", "POST /action"], "actions": ["idle", "waving", ...]}
```

### 状态码

| 情况 | 状态码 | 响应体 |
| --- | --- | --- |
| 成功 | `200` | `{"ok": true, ...}` |
| 文本为空 | `400` | `{"ok": false, "error": "empty text"}` |
| 颜色写错（如 `"color": "nope"`） | `400` | `{"ok": false, "error": "invalid color"}` |
| 动作不认识 / 没传 | `400` | `{"ok": false, "error": "unknown action", "actions": [...]}` |
| `/action` 的 body 不是 JSON 对象 | `400` | `{"ok": false, "error": "invalid json"}` |
| token 不对 / 没带 | `401` | `{"ok": false, "error": "invalid token"}` |
| 路径不对 | `404` | `{"ok": false, "error": "unknown path"}` |
| body 超过 8 KB | `413` | `{"ok": false, "error": "请求体太大"}` |

### 其他约定

| 项 | 说明 |
| --- | --- |
| 监听地址 | 固定 `127.0.0.1`，外部机器连不上（不做公网暴露） |
| 端口 | 设置页可选 1024–65535，默认 8765；改完点「确定」自动重启接口 |
| 气泡位置 | 宠物正上方（上方放不下就落脚下），不抢焦点、鼠标穿透；宠物拖拽 / 散步时**每一步**都跟着走；到「驻留时长」后淡出 |
| 气泡外观 | 默认取设置页的「背景色 / 不透明度」（30–100%，默认白 + 96%）；`/say` 传的 `color` / `opacity` 只对那一条消息生效，不改配置；深色底自动换浅色文字，长文本按字数换行不裁切 |
| 动作打断 | 收到动作请求会先停下散步与随机小动作，播完自动回到待机并恢复随机小动作 |
| 端口冲突 | 设置页会提示「启动失败：端口 xxx 无法监听」，其余功能不受影响 |

## 日志

运行时日志写在 `logs/<yyyy-mm-dd>.log`（源码运行时是仓库根目录，打包后是 exe 同目录；
`logs/` 不入库）。记录内容：启动版本、未捕获异常（含线程）、Qt 自身警告，
以及所有被吞掉的异常——配置读写失败、宠物加载失败、扫到坏目录、导入 / 导出失败、
开机自启失败都带堆栈落盘。想换目录时设 `DESKTOP_PET_LOG_DIR`。

## 环境变量

| 变量 | 作用 |
| --- | --- |
| `DESKTOP_PET_HOME` | 覆盖配置目录（默认系统配置目录下的 `DesktopPet`；测试也用它隔离） |
| `CODEX_HOME` | 覆盖 Codex 目录（默认 `~/.codex`），宠物从 `$CODEX_HOME/pets` 读取 |
| `DESKTOP_PET_LOG_DIR` | 覆盖日志目录（默认 `logs/`，测试也用它隔离） |
| `DESKTOP_PET_OFFLINE` | 置 `1` 时市场 favicon 只读缓存不联网（测试默认置位） |
| `QT_QPA_PLATFORM` | 设为 `offscreen` 可无窗口运行（测试 / CI 用） |

## 官网

<https://freewu.github.io/desktop-pet/>。源文件在 `docs/`（GitHub Pages 直接发布这个
目录，纯静态、无外部依赖、无构建步骤），内容：首屏、特性、截图、下载、本地接口文档、
常见问题。

截图不要手工替换——`docs/images/` 全部由脚本离屏渲染：

```bash
just shots   # 设置页五个 tab + 桌面场景（宠物 + 气泡）+ 1200×630 分享封面
```

改了设置页外观就重跑一次，`logo.png` 也随之从仓库根目录同步过去。脚本跑在
`QT_QPA_PLATFORM=offscreen` 下，**离屏平台默认没有任何字体**，所以它自己把系统字体
（中文 YaHei / PingFang / Noto CJK + emoji 字体）显式加载进去，否则截图里全是方框；
设置页截图是 2 倍超采样（1800×1440），高分屏下不糊；宠物定格在 `idle` 第一帧，
所以连跑两次 `just shots` 八张图的 md5 完全一致（不会每次因为散步 / 换帧把 diff 弄脏）。

## 打包与发布

本地：`just release` 调用 `scripts/build.py`，用
`python -m PyInstaller --onefile --windowed --name DesktopPet --icon logo.ico
--add-data "logo.png;." main.py` 打包（`--icon` 只在 Windows 传），产物：

- `dist/DesktopPet.exe`（Windows）/ `dist/DesktopPet`（macOS、Linux，macOS 另有 `.app`）
- `dist/DesktopPet-<version>-<平台>-<架构>.zip`，实测 Windows 约 32 MB

自动发版：**改完 `pet/__init__.py` 的 `__version__` 并 push 到 main，GitHub Actions
会自动在 Windows / macOS / Linux 三个平台构建单文件，并发布到
[GitHub Releases](https://github.com/freewu/desktop-pet/releases)（tag `v<version>`）**。
同一版本号已发布过则跳过（幂等）；要重发需先删掉对应 Release 与 tag。

Release 正文不是手写的：`python scripts/tasks.py release-notes` 会把**上一个 tag 到
HEAD 的提交标题**逐条列出来（短哈希 + 标题，按时间正序），再加上各平台的下载安装说明，
CI 用 `body_path` 交 `action-gh-release`。想先看效果就在本地跑：

```bash
python scripts/tasks.py release-notes --output /tmp/notes.md && cat /tmp/notes.md
```

图标说明：

- `logo.png` 由 `pet/resources.py` 在运行时定位（开发态读仓库根目录，打包后读 PyInstaller
  解包目录），缺失时只是没有图标，不会影响启动。
- `logo.ico` 只用于嵌入 exe 文件 / 任务栏图标（16–256 px 多尺寸），由 `logo.png` 生成；
  改了图标记得同步重新生成，否则 Windows 上会继续显示旧图标。
- Windows 上入口还会设置 AppUserModelID（`DesktopPet.Application`），让任务栏归组并使用
  本程序的图标，而不是 python.exe 的图标。

PyInstaller **不能交叉编译**：Windows / macOS / Linux 的产物必须分别在对应系统上构建，
所以 CI 用三平台矩阵（`.github/workflows/release.yml`）。macOS 产物未签名，首次打开需
“右键 → 打开”，或 `xattr -dr com.apple.quarantine DesktopPet.app`。

## 常见问题

- **找不到宠物**：先确认 `~/.codex/pets/<名字>/` 里有精灵图；也可以在设置页点「导入…」。
- **导入 / 切换失败想知道原因**：看 `logs/<yyyy-mm-dd>.log`，里面有完整堆栈。
- **设置了开机自启但没生效**：目前仅 Windows 实现（写 `HKCU\...\Run`），其他平台返回 False。
- **Linux 上不显示**：需要图形环境（`DISPLAY` / `WAYLAND_DISPLAY`），`just doctor` 会提示。
- **鼠标穿透后点不到**：托盘菜单里关掉「鼠标穿透」，或从设置页取消勾选。

## 许可

[MIT](LICENSE)
