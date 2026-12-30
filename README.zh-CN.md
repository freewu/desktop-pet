<div align="center">

<img src="docs/images/logo.png" width="120" alt="桌面宠物 logo">

# 桌面宠物 Desktop Pet

**在桌面上养一只透明、置顶、会自己走动的小宠物。**

加载 **Codex Pet** 精灵图集，会呼吸、会挥手、会蹦跶、会在桌面上散步；
任何本机程序都能通过一个极小的 HTTP 接口让它说话或做动作。

[![Desktop Pet Hub](https://img.shields.io/badge/Desktop%20Pet%20Hub-12%2C000%2B%20Codex%20Pets-FF6B35?style=for-the-badge)](https://pet-hub.bluefrog.vip/)
[![Desktop Pet Skill](https://img.shields.io/badge/Desktop%20Pet%20Skill-Generate%20Codex%20Pets-7C3AED?style=for-the-badge)](https://github.com/freewu/desktop-pet-skill)

<p>🐾 <strong>先逛图库：</strong><a href="https://pet-hub.bluefrog.vip/"><strong>Desktop Pet Hub · Codex Pets 桌面宠物汇总索引</strong></a><br>
<sub>收录来自七个站点的 12,000+ 只 Codex 桌宠，支持搜索、按来源和分类筛选；复制链接回来一键导入。</sub></p>

<p>🧩 <strong>自己生成一只：</strong><a href="https://github.com/freewu/desktop-pet-skill"><strong>Desktop Pet Skill</strong></a><br>
<sub>支持 Pi Agent / Workbuddy 的 Codex Pet 生成 skill：把角色描述（可配参考图）经确定性流水线做成可直接导入的 8×9 精灵图集与 pet.json。</sub></p>

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![平台](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0A66C2)](#下载)
[![测试](https://img.shields.io/badge/tests-539%20passed-2E7D32?logo=pytest&logoColor=white)](tests/)
[![界面语言](https://img.shields.io/badge/UI-5%20languages-7B1FA2)](#界面语言)
[![许可](https://img.shields.io/badge/license-MIT-3DA639)](LICENSE)
[![最新版本](https://img.shields.io/github/v/release/freewu/desktop-pet?color=orange&label=release)](https://github.com/freewu/desktop-pet/releases/latest)

[English](README.md) · **简体中文** · [繁體中文](README.zh-TW.md)

[Pet Hub 图库](https://pet-hub.bluefrog.vip/) ·
[宠物生成 Skill](https://github.com/freewu/desktop-pet-skill) ·
[官网](https://freewu.github.io/desktop-pet/) ·
[下载](https://github.com/freewu/desktop-pet/releases/latest) ·
[本地接口](https://freewu.github.io/desktop-pet/#api) ·
[常见问题](https://freewu.github.io/desktop-pet/#faq)

<img src="docs/images/bubble.png" width="760" alt="宠物站在桌面上，头顶弹出对话气泡">

</div>

## 目录

- [特性](#特性)
- [截图](#截图)
- [下载](#下载)
- [从源码运行](#从源码运行)
- [交互](#交互)
- [宠物与图集](#宠物与图集)
- [本地 HTTP 接口](#本地-http-接口)
- [界面语言](#界面语言)
- [配置、日志与环境变量](#配置日志与环境变量)
- [目录结构](#目录结构)
- [开发命令](#开发命令)
- [打包与发布](#打包与发布)
- [常见问题](#常见问题)
- [许可](#许可)

## 特性

- **Pet Hub 图库**：[Desktop Pet Hub](https://pet-hub.bluefrog.vip/) 收录来自七个站点的
  12,000+ 只 Codex 桌宠，支持搜索与按来源 / 分类筛选；挑中后复制链接，回到「从链接导入…」粘贴即可。
- **自己生成宠物**：[Desktop Pet Skill](https://github.com/freewu/desktop-pet-skill) 是支持 Pi Agent / Workbuddy 的 Codex Pet 生成 skill，把角色描述（可带参考图）经确定性流水线做成 8×9 精灵图集与 `pet.json`，导入就能用。
- **Codex Pet 图集**：v1（8×9，1536×1872）/ v2（8×11，1536×2288），单元格 192×208，
  一行一段动画，帧按宠物包缓存。
- **宠物库**：扫描已导入目录、`~/.codex/pets`、`~/.petdex/pets`、随程序附带的 `pets/`
  以及自定义目录；支持从文件夹导入。
- **链接导入（插件式）**：粘贴宠物站点链接，自动下载精灵图并生成 `pet.json`。已支持
  `petscodex.com`、`codex-pets.net`、`codexpets.org`、`codexpets.net`、`codex-pets.org`、`codexpets.app`、`codingpets.com`、`petdex.dev`；新增站点只需写一个
  插件，设置页与错误提示会自动带上新域名。
- **.zip 导入 / 导出**：把任意一只宠物打包成 `.zip` 发给别人；解包有路径穿越防护、
  大小与文件数上限，并且兼容「外面套了一层文件夹」的压缩包。
- **导入去重**：按精灵图内容指纹（sha256）判断「是不是同一只宠物」——内容一样直接复用
  已有那只，同 id 有新内容则原地升级，重复导入永远只会有一份。
- **桌宠窗口**：无边框透明、置顶（宠物右键菜单或托盘菜单里可直接切换）、鼠标穿透、自由拖拽、空闲漫游（斜向散步 + 移动时倾斜身体）、单击 / 双击反应、滚轮缩放。
- **托盘菜单**：显示 / 隐藏、切换宠物、开关置顶、打开当前宠物所在目录、设置、重置位置、界面语言、退出；
  每项都有彩色图标，切换列表里的每只宠物用自己的 idle 首帧当预览（当前那只带对勾）；
  悬停提示与菜单最底部都显示当前版本号。
- **更新检测**：启动时在后台子线程向 GitHub Releases 查询新版本（设置页「基本 → 启动时自动检查更新」可关），发现新版本时托盘弹一条通知；点通知或 **信息 → 检查更新…** 会下载当前平台的安装包、替换程序并重启（源码运行时只提供下载页）。手动检查会立刻弹出「正在检查更新…」窗口并在结果回来时原地更新，界面从不等网络。可在**设置页 → 基本 → 更新代理**里配置访问 GitHub Release 的 HTTP / HTTPS / SOCKS 代理（支持 http / https / socks4 / socks5）。GitHub API 未登录限流时会自动改用 `releases.atom` 订阅查询。
- **六 tab 设置页**：所有改动即时生效并写入配置，底部不再有「确定 / 取消」按钮；「宠物」（每行最右侧有置顶图钉，单击只预览、双击才切换桌面宠物；实时预览 + 可直接编辑名称 / 介绍并写回 `pet.json` + 彩色状态标签 + 导入 / 导出 + 打开所选宠物目录）、
  「排行榜」（每只宠物的累计展示时长，实时刷新，按从高到低排列）、
  「市场」（八个宠物站点卡片）、「基本」（大小、始终显示在最前面、漫游 / 穿透、开机自启、更新代理、界面语言）、
  「交互」（本地接口、消息队列、对话气泡与提示音、动作执行）、「信息」（版本、项目地址、日志路径）。
- **本地接口 + 对话气泡**：本机程序 POST 一句话（可选临时底色 / 不透明度），宠物头顶弹出
  卡通气泡（头顶放不下时依次改到右侧、左侧，尾巴也跟着指向宠物）；也能 POST 一个动作（挥手 / 跳跃 / 跑步 / 失败 / 思考…）让它动起来。
  只监听 `127.0.0.1`，可选 access token 校验。开启 **设置页 → 交互 → 启用消息队列** 后，
  收到的消息先排队逐条展示，不会互相覆盖；气泡弹出时会播放提示音（设置页「交互」可选音色或「不播放」）。
- **五语言界面**：简体中文 / 繁體中文 / English / 日本語 / Español，默认跟随系统，
  设置页或托盘菜单都能切，不用重启；正开着的设置页也会立刻原地换语言。
- **稳健**：单实例保护、配置持久化、在后台线程异步加载（不阻塞启动）、没有资源时用程序化绘制的内置宠物兜底；
  所有被吞掉的异常（配置、宠物加载、导入、zip、线程）都带堆栈落到
  `logs/<yyyy-mm-dd>.log`。

## 截图

> 截图里是简体中文界面；程序本身支持五种界面语言。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-pets.png" width="430" alt="设置页：宠物">
      <br><sub><b>宠物</b> — 列表（每行最右侧图钉置顶、单击预览 / 双击切换桌面宠物）、实时预览与彩色状态标签、导入 / 导出 / 打开所在目录</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-leaderboard.png" width="430" alt="设置页：排行榜">
      <br><sub><b>排行榜</b> — 每只宠物的累计展示时长，从高到低排列</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-market.png" width="430" alt="设置页：市场">
      <br><sub><b>市场</b> — 八个宠物站点卡片，点一下用浏览器打开</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-basic.png" width="430" alt="设置页：基本">
      <br><sub><b>基本</b> — 大小（±1 px 微调）、始终显示在最前面、漫游 / 穿透、开机自启、更新代理</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-interaction.png" width="430" alt="设置页：交互">
      <br><sub><b>交互</b> — 接口端口与 token、消息队列、提示音、气泡时长 / 底色 / 不透明度、命令下拉选一条现成 curl、选动作立刻执行并生成 curl</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-info.png" width="430" alt="设置页：信息">
      <br><sub><b>信息</b> — 版本、项目地址、提交 Issue、日志路径</sub>
    </td>
  </tr>
</table>

`docs/images/` 里的图全部由 `scripts/screenshots.py` 离屏渲染（`just shots`），**不要手工替换**。
官网会按当前语言自动换成对应语言的截图（`settings-<tab>-<lang>.png`），README 里用的是简体中文版。

## 下载

免安装单文件，不需要 Python 环境：[Releases](https://github.com/freewu/desktop-pet/releases/latest)。

| 平台 | 产物 | 首次运行 |
| --- | --- | --- |
| Windows x86_64 | `DesktopPet-<版本>-windows-x86_64.zip` | 解压后双击 `DesktopPet.exe` |
| macOS arm64 | `DesktopPet-<版本>-macos-arm64.zip` | 未签名：右键 → 打开，或 `xattr -dr com.apple.quarantine DesktopPet.app` |
| Linux x86_64 | `DesktopPet-<版本>-linux-x86_64.zip` | `chmod +x DesktopPet && ./DesktopPet`（需要 `DISPLAY` 或 `WAYLAND_DISPLAY`） |

需要系统托盘；没有托盘环境时，关闭宠物窗口即退出程序。

## 从源码运行

需要 **Python 3.10+**，以及 [uv](https://github.com/astral-sh/uv) 与 [just](https://github.com/casey/just)。

```bash
just doctor   # 自检：just / uv / git、Python 版本、依赖、Qt 离屏加载、配置目录可写
just env      # 创建 .venv 并安装运行 + 开发依赖
just dev      # 前台开发运行，保留控制台输出
just test     # pytest（离屏，不弹窗口）
```

不用 `just` 也可以：

```bash
uv venv && uv pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

Windows 上也可以直接双击 `run.bat` 或执行 `run.ps1`（走 `pythonw`，不弹控制台）。

## 交互

| 操作 | 效果 |
| --- | --- |
| 左键拖动 | 移动宠物（拖动时播 `waiting`，松手回到 `idle`） |
| 左键单击 | 挥手（`waving`） |
| 左键双击 | 蹦一下（`jumping`） |
| 滚轮 | 缩放宠物（80–420 px 高） |
| 右键 | 菜单：切换宠物 / 设置 / 开关置顶 / 打开所在目录 / 隐藏 / 退出 |
| 右键 / 托盘 → 置顶 | 立刻切换是否始终显示在最前面并写配置 |
| 右键 / 托盘 / 设置页 → 宠物 → 打开所在目录 | 用文件管理器打开当前宠物所在目录（内置宠物置灰） |
| 托盘单击 | 显示或隐藏宠物 |
| 设置页 → 宠物 → 宠物列表 | 单击预览并填充右侧编辑区，双击才切换桌面上的宠物；点宠物行最右侧的图钉可以把该宠物置顶到列表最前面 |
| 设置页 → 宠物 → 名称 / 介绍 | 编辑时自动写回宠物目录里的 `pet.json`（输入停顿后保存，内置宠物只读） |
| 设置页 → 宠物 → 彩色标签 | 预览任意动画状态，不影响桌面上的宠物 |
| 设置页 → 基本 → 大小滑块 | 桌面宠物实时缩放并立刻保存 |
| 设置页 → 基本 → `−` / `+` | 每次微调 1 px，按住连续调 |
| 设置页 → 交互 → 预览气泡 | 立刻在宠物头顶显示一条示例气泡（不改配置、不占端口） |
| 设置页 → 交互 → 消息队列 | 开启后接口消息先排队，等上一条气泡消失再显示下一条；关闭则直接显示 |
| 设置页 → 交互 → 提示音 | 下拉选择气泡弹出时播放的声音（清脆 / 警示 / 完成 / 系统蜂鸣 / 风铃声 / 铃铛声 / 电话音 / 气泡音 / 木琴音）或「不播放」；预览气泡也会响一声 |
| 设置页 → 交互 → 动作 | 选一个动作（可勾「循环」）点一下立刻生效，旁边的 curl 示例跟着动作 / 端口 / token 自动生成 |
| 设置页 → 交互 → 命令 | 下拉选一条现成命令（说话 / 链接 / 查健康状态），下面的 curl 只显示这一条 |
| 托盘 → 界面语言 | 立刻切换界面语言并写配置，不用打开设置页 |
| 设置页 → 基本 → 更新代理 | 可选 HTTP / HTTPS / SOCKS 代理地址，仅用于访问 GitHub Releases（留空 = 直连或跟随系统环境变量；socks4 / socks5 由 PySocks 支持） |
| 托盘 / 信息 → 检查更新… | 查询 GitHub Releases；有新版本时对话框显示发行说明，可一键下载并安装 |

## 宠物与图集

一只宠物 = 一个目录，包含精灵图（必需）与清单（可选）：

```
mypet/
  spritesheet.webp    # 或 spritesheet.png / .gif / sheet.png / 任意 *.webp
  pet.json            # 可选：{"id","displayName","name","description","author","spriteVersionNumber"}
```

- 8 列 × 192×208 单元格 → 图宽 1536 px。9 行 = v1，11 行 = v2（多两行注视动画）。
- 没有 `pet.json` 时，目录名同时作为 id 与显示名。
- 搜索优先级：已导入目录 → `$CODEX_HOME/pets`（`~/.codex/pets`）→ `~/.petdex/pets` →
  随程序附带的 `pets/` → 自定义目录。
- 导入入口：**设置页 → 宠物 → 导入…**，三个选项：从文件夹 / 从 `.zip` 文件 / 从链接导入。
- 身份按精灵图内容判定：换个名字的同一张图不会被当成第二只宠物，重导入有新内容则原地升级。

### 从链接导入

| 站点 | 链接示例 | 数据来源 |
| --- | --- | --- |
| Pets Codex | `https://petscodex.com/pets/cozy-roco-abu` | 详情页 HTML + `/pet-image.php` 图集接口 |
| Codex Pets | `https://codex-pets.net/#/pets/shockwave-tfp-04-worn-metal` | `/api/pets/<slug>` JSON（取 `spritesheetUrl`） |
| CodexPets | `https://codexpets.org/pets/otterumells` | `/pets/<slug>/pet.json` + `/pets/<slug>/spritesheet.webp` |
| CodexPets.net | `https://codexpets.net/gallery/bankr` | 图库 / 宠物页 JSON-LD（`#pet` 节点）+ 页面里的 `spritesheet.webp` / `.png` 地址（R2） |
| Codex Pets.org | `https://codex-pets.org/pets/aemeath` | 页面 HTML + 内嵌 JSON-LD / RSC flight 数据（图集走页面 `source.pageUrls` 里的来源站点兜底） |
| CodexPets.app | `https://www.codexpets.app/pets/github-com-stephenqiu30-deepseek` | `/pets/<slug>` RSC flight 里的 `pet` 对象 + Firebase Storage 的 `spritesheetUrl` |
| Coding Pets | `https://codingpets.com/pets/biscuit-wes` | `/pets/<slug>` 页面 JSON-LD（`SoftwareApplication`）+ Convex 存储上的图集地址 |
| Petdex | `https://petdex.dev/pets/deepseek` | 宠物页 JSON-LD（`#pet` 节点）+ `assets.petdex.dev` 上的 `sprite.webp` |

流程：按域名挑插件 → 解析 slug（纯函数，不联网）→ 抓站点数据（名字 / 介绍 / 作者 / 图集地址）
→ 下载图集并校验格式与尺寸，按实测行数推断 v1/v2 → 写入 `<配置目录>/pets/<slug>/`
并生成 `pet.json`（站点自报的额外字段，例如 `author` / `kind`，原样保留）。

下载在后台线程进行（单文件上限 32 MB、超时 20 秒）；失败时保留原有宠物并提示原因。
同一个链接导入两次不会产生第二份副本。

**新增站点**：在 `pet/importers/` 里写一个 `PetSource` 子类，声明 `hosts` / `slug_re` /
`example`，实现 `parse()` 与 `fetch_remote()`，再加进 `pet/importers/__init__.py` 的
`SOURCES`。下载、校验、版本推断与写盘都在 `base.write_pet_folder()` 里共享，
设置页的站点提示会自动带上新域名。

### 分享与备份（.zip）

- **导出**：设置页 → 宠物 → **导出 .zip…**，包里放 `pet.json` + 精灵图
  （忽略 `.DS_Store` / `Thumbs.db` / `__MACOSX` 等系统垃圾）。
- **导入**：设置页 → 宠物 → 导入… → **从 .zip 文件…**，解包到 `<配置目录>/pets/<id>`。
  内容与库里某只宠物完全一致时提示「已经在库里了」而不重复安装；同 id 内容不同则覆盖升级
  （提示「已更新」）。
- **安全**：拒绝绝对路径与 `..`，单包 ≤ 64 MB、解包后 ≤ 128 MB、最多 64 个文件。

## 本地 HTTP 接口

在 **设置页 → 交互 → 启用本地接口** 打开后，宠物在 `127.0.0.1:<端口>` 上监听
（默认 8765，可选 1024–65535，默认开启），本机任何程序都能让它**说话**或**做动作**——
构建完成、下载结束、番茄钟到点、CI 红了……

| 接口 | 用途 |
| --- | --- |
| `POST /say`（别名 `/`、`/bubble`） | 弹一条气泡。字段：`text`（也接受 `message` / `msg` / `say`），可选 `seconds`、`color` / `background` / `bg`、`opacity` / `alpha`，以及生成可点链接行的 `type` / `url` / `link_text` / `link_color` |
| `POST /action` · `GET /action?action=…&loop=1` | 做一个动作。字段：`action`（也接受 `cmd` / `command` / `do` / `state`），可选 `loop` |
| `GET /health` | 版本、可用接口与动作名，不需要 token |

```bash
# 说一句话，样式全用设置里的
curl -X POST http://127.0.0.1:8765/say \
     -H "Content-Type: application/json" \
     -d '{"text": "构建完成 ✅"}'

# 这条消息单独指定时长、底色与不透明度（不改配置）
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"text": "下载完成，共 128 个文件", "seconds": 8, "color": "#1E90FF", "opacity": 60}'

# 链接消息：正文下面多一行可点的链接，点一下用浏览器打开
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"type": "link", "text": "构建 #42 失败了", "url": "https://ci.example.com/42", "link_text": "查看日志", "link_color": "#0B5FFF"}'

# 一直循环，直到下一次动作或点一下宠物
curl -X POST http://127.0.0.1:8765/action \
     -H "Content-Type: application/json" \
     -d '{"action": "running", "loop": true}'
```

- 只监听 `127.0.0.1`，外部机器连不上。
- 开启 **设置页 → 交互 → 消息队列** 后，`/say` 收到的消息按到达顺序排队逐条展示（每条用自己的
  `seconds` 或配置的驻留时长，两条之间留一小段淡出间隔）；关闭时每条消息立刻替换当前气泡。
  关掉消息队列或隐藏宠物会丢弃待展示的消息。
- 可选 token：请求头带 `X-Access-Token: <token>` 或 `Authorization: Bearer <token>`。
- 请求体 ≤ 8 KB，文本 ≤ 500 字（超出截断并追加 `…`）；`opacity` 支持百分比（`60`）
  与小数（`0.6`）；`color` / `opacity` 只对这一条气泡生效。
- 链接消息（`{"type": "link", "url": …}`，`link_text` / `link_color` 可选；链接颜色不传就按气泡
  底色自动选深蓝 / 浅蓝）在正文下面多一行可点的链接，
  只认 `http` / `https` / `mailto`（其余回 `400 invalid link`）。为了让那一行点得动，
  这条气泡会临时接管鼠标——点别的位置什么也不做；普通文本消息仍然完全鼠标穿透。
- 动作名支持别名、大小写与 `_`→`-` 归一，也认中文（`look_a`、`wave`、`挥手`）。
  当前图集没有的动作（v1 宠物没有 `look-a`）仍回 `200`，只写一行日志。
- 状态码：`200` 成功 · `400` 文本为空 / 颜色非法 / 链接非法 / 链接颜色非法 / 动作不认识 / JSON 非法 ·
  `401` token 不对或没带 · `404` 路径不对 · `413` 请求体过大。

完整参考（动作别名表、全部字段、响应体、Bash / PowerShell / Python / Node 现成脚本）
见官网：<https://freewu.github.io/desktop-pet/#api>

## 界面语言

界面支持 **简体中文 / 繁體中文 / English / 日本語 / Español**，默认「跟随系统」
（先问 Qt `QLocale`，再退回 `LANG` / `LC_ALL`），也可以在 **设置页 → 基本 → 界面语言**
或 **托盘 → 界面语言** 里手动指定。托盘或设置页里选完都立刻生效：正开着的设置页会原地
重译，当前标签页、输入内容和选中项都保持不变。

- 源码文案一律写简体中文原文并包一层 `tr()`：中文原文就是 msgid，缺译文时回落原文，
  不会露出键名。
- 译文是普通 Python 模块（`pet/locales/<代码>.py` 里的 `MESSAGES` 字典），不引 `.ts` / `.qm`，
  打包不用带额外数据文件；加一门语言 = 一个字典 + 在 `LANGUAGES` 里登记一行。
- `tr()` 支持 `str.format` 具名占位符；`just i18n` 会报缺键、多余键与占位符写错。

## 配置、日志与环境变量

配置目录里有 `config.json`（窗口位置、大小、当前宠物、各宠物累计展示时长、各项开关、自动检查更新、
更新代理、接口端口 / token、气泡样式、界面语言）与导入的宠物 `pets/`。写入采用「临时文件 + 替换」。
配置在后台线程加载：界面先用默认值启动，读完再热应用，不会阻塞启动。空文件静默按默认值处理；
坏文件回退默认值并异步弹出非模态系统窗口提示错误（不阻塞宠物），随后写回默认配置自愈。

日志写在 `logs/<yyyy-mm-dd>.log`（源码运行时是仓库根目录，打包后是 exe 同目录）：
启动版本、未捕获异常（含线程）、Qt 警告，以及所有被吞掉的异常都带堆栈落盘。

| 变量 | 作用 |
| --- | --- |
| `DESKTOP_PET_HOME` | 覆盖配置目录（默认系统配置目录下的 `DesktopPet`） |
| `CODEX_HOME` | 覆盖 Codex 目录（默认 `~/.codex`），宠物从 `$CODEX_HOME/pets` 读取 |
| `DESKTOP_PET_LOG_DIR` | 覆盖日志目录（默认 `logs/`） |
| `DESKTOP_PET_OFFLINE` | 置 `1` 时市场 tab 与更新检查都不联网 |
| `QT_QPA_PLATFORM` | 设为 `offscreen` 可无窗口运行（测试 / CI） |

## 目录结构

```
main.py                 启动入口（QApplication + 单实例 + 控制器）
logo.png / logo.ico     应用 / 托盘 / 任务栏图标（.ico 用于嵌入 exe）
pet/
  animations.py         图集规范：列数、单元格尺寸、每行动画定义
  package.py            pet.json / spritesheet 解析、帧缓存、内置宠物
  builtin.py            内置宠物「小团子」的程序化绘制（无资源兜底）
  library.py            宠物库：扫描、去重、导入、zip、下载
  config.py             配置读写与开机自启
  resources.py          静态资源定位（兼容 PyInstaller）与 app_icon()
  petwindow.py          宠物窗口：透明、置顶、拖拽、漫游、动画
  bubble.py             宠物头顶的卡通对话气泡（圆角 + 尾巴、自动淡出、鼠标穿透）
  sound.py              气泡提示音（系统提示音 / Qt beep 兜底）
  bridge.py             本地 HTTP 接口（127.0.0.1 + access token）→ 信号
  settingsdialog.py     六 tab 设置页（含展示时长排行榜）
  tray.py               系统托盘图标与菜单
  app.py                控制器：窗口 / 托盘 / 设置页 / 配置的粘合层
  singleinstance.py     QLocalServer 单实例保护
  petzip.py             宠物包 .zip 打包 / 解包（含路径穿越防护）
  favicons.py           站点 favicon 抓取与缓存（市场 tab）
  updater.py            GitHub Release 查询、下载、解压暂存、替换脚本
  updatedialog.py       更新对话框（进度、发行说明、一键安装）
  logs.py               按天日志、异常钩子与 Qt 消息处理
  console.py            Windows 控制台辅助：兜底隐藏私有控制台窗口
  i18n.py               tr() / 语言检测与切换
  theme.py              深色菜单样式、自绘彩色图标、宠物 idle 首帧菜单图标
  locales/              zh_TW / en / ja / es 译文（简体中文即原文）
  importers/            链接导入插件，一站一个模块
scripts/
  tasks.py              just doctor / clean / report / version / release-notes
  build.py              跨平台 PyInstaller + zip 打包（本地与 CI 共用）
  screenshots.py        离屏渲染 docs/images/ 截图
  i18n_check.py         翻译覆盖率检查（just i18n）
docs/                   官网（GitHub Pages，纯静态、无构建步骤）
tests/                  pytest（offscreen）
```

## 开发命令

| 命令 | 说明 |
| --- | --- |
| `just` | 列出所有命令 |
| `just doctor` | 检查环境：just / uv / git、Python 版本、依赖、Qt 离屏、配置目录 |
| `just env` | 用 uv 创建 `.venv` 并安装 `requirements.txt` + `requirements-dev.txt` |
| `just dev` | 前台运行 `main.py`，保留控制台输出 |
| `just test [参数]` | 运行 pytest，参数原样透传（如 `just test -k library`） |
| `just shots` | 重新渲染文档截图到 `docs/images/` |
| `just i18n` | 翻译覆盖率：缺键、多余键、占位符写错 |
| `just release` | 打包当前平台的单文件可执行程序并 zip 到 `dist/` |
| `just release-notes` | 预览 GitHub Release 正文（上个 tag 以来的提交汇总） |
| `just clean` | 清理 `build/`、`dist/`、`*.spec` 与各类缓存 |

justfile 在 Windows 上用 PowerShell、macOS / Linux 上用 bash，命令只调用跨平台工具，
因此三个平台行为一致。

## 打包与发布

`just release` 调 `scripts/build.py`（与 CI 同一份脚本）：

```bash
python -m PyInstaller --onefile --windowed --name DesktopPet \
    --icon logo.ico --add-data "logo.png;." main.py
```

（`--icon` 只在 Windows 传。产物：Windows 为 `dist/DesktopPet.exe`，macOS、Linux 为
`dist/DesktopPet`（macOS 另有 `DesktopPet.app`），并生成
`dist/DesktopPet-<版本>-<平台>-<架构>.zip`；Windows zip 约 39 MB（v0.8.0 实测）。）

把 `pet/__init__.py` 的 `__version__` 改掉并 push 到 `main`，会触发
`.github/workflows/release.yml`：三平台跑测试 + 打包，并把 `v<版本>` 发布到
[Releases](https://github.com/freewu/desktop-pet/releases)。已发布过的版本号整条跳过，
要重发需先删掉对应 Release 与 tag。PyInstaller 不能交叉编译，所以是三个 runner 的矩阵；
macOS 产物未签名。

Release 正文是生成的、不手写：`python scripts/tasks.py release-notes` 会把上一个 tag 到
HEAD 的提交标题逐条列出来，再加上各平台的下载安装说明，CI 用同一份正文发布。

## 常见问题

- **看不到宠物**：先确认 `~/.codex/pets/<名字>/` 里有精灵图，或在设置页点「导入…」。
- **导入 / 切换失败想知道原因**：看 `logs/<yyyy-mm-dd>.log`，里面有完整堆栈。
- **开机自启没生效**：仅 Windows 实现（写 `HKCU\...\Run`），其他平台返回 `False`、复选框置灰；源码运行时自启用 GUI 子系统的 `pythonw` 加生成的 `autostart.py` 启动脚本（打包版直接用 GUI 可执行文件），登录时不会弹出终端窗口；旧版注册表启动项会在启动后自动迁移。
- **Linux 上不显示**：需要图形环境（`DISPLAY` / `WAYLAND_DISPLAY`），`just doctor` 会提示缺什么。
- **开了鼠标穿透点不到宠物**：从托盘菜单或设置页取消勾选。
- **接口端口被占用**：在设置页换一个端口（改完立刻重启接口）；错误也会写日志，
  其余功能照常。

## 许可

[MIT](LICENSE) © bluefrog · <https://github.com/freewu/desktop-pet>
