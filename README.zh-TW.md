<div align="center">

<img src="docs/images/logo.png" width="120" alt="桌面寵物 logo">

# 桌面寵物 Desktop Pet

**在桌面上養一隻透明、置頂、會自己走動的小寵物。**

讀取 **Codex Pet** 精靈圖集，會呼吸、會揮手、會跳、會在桌面上散步；
任何本機程式都能透過一個極小的 HTTP 介面讓它說話或做動作。

[![Desktop Pet Hub](https://img.shields.io/badge/Desktop%20Pet%20Hub-12%2C000%2B%20Codex%20Pets-FF6B35?style=for-the-badge)](https://pet-hub.bluefrog.vip/)
[![Desktop Pet Skill](https://img.shields.io/badge/Desktop%20Pet%20Skill-Generate%20Codex%20Pets-7C3AED?style=for-the-badge)](https://github.com/freewu/desktop-pet-skill)

<p>🐾 <strong>先逛圖庫：</strong><a href="https://pet-hub.bluefrog.vip/"><strong>Desktop Pet Hub · Codex Pets 桌面寵物彙整索引</strong></a><br>
<sub>收錄來自七個站點的 12,000+ 隻 Codex 桌寵，支援搜尋、依來源與分類篩選；複製連結回來一鍵匯入。</sub></p>

<p>🧩 <strong>自己產生一隻：</strong><a href="https://github.com/freewu/desktop-pet-skill"><strong>Desktop Pet Skill</strong></a><br>
<sub>支援 Pi Agent / Workbuddy 的 Codex Pet 產生 skill：把角色描述（可附參考圖）經確定性流水線做成可直接匯入的 8×9 精靈圖集與 pet.json。</sub></p>

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![平台](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0A66C2)](#下載)
[![測試](https://img.shields.io/badge/tests-539%20passed-2E7D32?logo=pytest&logoColor=white)](tests/)
[![介面語言](https://img.shields.io/badge/UI-5%20languages-7B1FA2)](#介面語言)
[![授權](https://img.shields.io/badge/license-MIT-3DA639)](LICENSE)
[![最新版本](https://img.shields.io/github/v/release/freewu/desktop-pet?color=orange&label=release)](https://github.com/freewu/desktop-pet/releases/latest)

[English](README.md) · [简体中文](README.zh-CN.md) · **繁體中文**

[Pet Hub 圖庫](https://pet-hub.bluefrog.vip/) ·
[寵物產生 Skill](https://github.com/freewu/desktop-pet-skill) ·
[官網](https://freewu.github.io/desktop-pet/) ·
[下載](https://github.com/freewu/desktop-pet/releases/latest) ·
[本機介面](https://freewu.github.io/desktop-pet/#api) ·
[常見問題](https://freewu.github.io/desktop-pet/#faq)

<img src="docs/images/bubble.png" width="760" alt="寵物站在桌面上，頭頂彈出對話氣泡">

</div>

## 目錄

- [特色](#特色)
- [截圖](#截圖)
- [下載](#下載)
- [從原始碼執行](#從原始碼執行)
- [互動](#互動)
- [寵物與圖集](#寵物與圖集)
- [本機 HTTP 介面](#本機-http-介面)
- [介面語言](#介面語言)
- [設定、日誌與環境變數](#設定日誌與環境變數)
- [目錄結構](#目錄結構)
- [開發指令](#開發指令)
- [封裝與發佈](#封裝與發佈)
- [常見問題](#常見問題)
- [授權](#授權)

## 特色

- **Pet Hub 圖庫**：[Desktop Pet Hub](https://pet-hub.bluefrog.vip/) 收錄來自七個站點的
  12,000+ 隻 Codex 桌寵，支援搜尋與依來源 / 分類篩選；挑中後複製連結，回到「從連結匯入…」貼上即可。
- **自己產生寵物**：[Desktop Pet Skill](https://github.com/freewu/desktop-pet-skill) 是支援 Pi Agent / Workbuddy 的 Codex Pet 產生 skill，把角色描述（可附參考圖）經確定性流水線做成 8×9 精靈圖集與 `pet.json`，匯入就能用。
- **Codex Pet 圖集**：v1（8×9，1536×1872）/ v2（8×11，1536×2288），儲存格 192×208，
  一列一段動畫，影格按寵物包快取。
- **寵物庫**：掃描已匯入目錄、`~/.codex/pets`、`~/.petdex/pets`、隨程式附帶的 `pets/`
  以及自訂目錄；支援從資料夾匯入。
- **連結匯入（外掛式）**：貼上寵物網站連結，自動下載精靈圖並產生 `pet.json`。已支援
  `petscodex.com`、`codex-pets.net`、`codexpets.org`、`codexpets.net`、`codex-pets.org`、`codexpets.app`、`codingpets.com`、`petdex.dev`；新增網站只要寫一個
  外掛，設定頁與錯誤提示會自動帶上新網域。
- **.zip 匯入 / 匯出**：把任何一隻寵物打包成 `.zip` 送給別人；解壓有路徑穿越防護、
  大小與檔案數上限，並且相容「外面多包一層資料夾」的壓縮檔。
- **匯入去重**：用精靈圖內容指紋（sha256）判斷「是不是同一隻寵物」——內容一樣直接沿用
  現有那隻，同 id 有新內容則原地升級，重複匯入永遠只會有一份。
- **桌寵視窗**：無邊框透明、置頂（寵物右鍵選單或系統匣選單裡可直接切換）、滑鼠穿透、自由拖曳、閒置散步（斜向散步 + 移動時傾斜身體）、單擊 / 雙擊反應、滾輪縮放。
- **系統匣選單**：顯示 / 隱藏、切換寵物、切換置頂、開啟目前寵物所在目錄、設定、重設位置、介面語言、離開；
  每項都有彩色圖示，切換清單裡的每隻寵物用自己的 idle 首幀當預覽（目前那隻帶勾）；
  懸停提示與選單最底部都顯示目前版本號。
- **更新檢查**：啟動時在背景執行緒向 GitHub Releases 查詢新版本（設定頁「基本 → 啟動時自動檢查更新」可關），發現新版本時系統匣彈一則通知；點通知或 **資訊 → 檢查更新…** 會下載目前平台的安裝包、替換程式並重新啟動（原始碼執行時只提供下載頁）。手動檢查會立刻彈出「正在檢查更新…」視窗並在結果回來時原地更新，介面從不等網路。可在**設定頁 → 基本 → 更新代理**裡設定存取 GitHub Release 的 HTTP / HTTPS / SOCKS 代理（支援 http / https / socks4 / socks5）。GitHub API 未登入限流時會自動改用 `releases.atom` 訂閱查詢。
- **六個分頁的設定頁**：所有改動即時生效並寫入設定，底部不再有「確定 / 取消」按鈕；「寵物」（每列最右側有置頂圖釘，單擊只預覽、雙擊才切換桌面寵物；即時預覽 + 可直接編輯名稱 / 介紹並寫回 `pet.json` + 彩色狀態標籤 + 匯入 / 匯出 + 開啟所選寵物目錄）、
  「排行榜」（每隻寵物的累計展示時長，即時刷新，按由高到低排列）、
  「市集」（八個寵物網站卡片）、「基本」（大小、永遠顯示在最上層、散步 / 穿透、開機自動啟動、更新代理、介面語言）、
  「互動」（本機介面、訊息佇列、對話氣泡與提示音、動作執行）、「資訊」（版本、專案網址、日誌路徑）。
- **本機介面 + 對話氣泡**：本機程式 POST 一句話（可臨時指定底色 / 不透明度），寵物頭頂
  彈出卡通氣泡（頭頂放不下時依序改到右側、左側，尾巴也會跟著指向寵物）；也能 POST 一個動作（揮手 / 跳躍 / 跑步 / 失敗 / 思考…）讓它動起來。
  只監聽 `127.0.0.1`，可選 access token 驗證。開啟 **設定頁 → 互動 → 啟用訊息佇列** 後，
  收到的訊息先排隊逐條顯示，不會互相覆蓋；氣泡彈出時會播放提示音（設定頁「互動」可選音色或「不播放」）。
- **五種介面語言**：簡體中文 / 繁體中文 / English / 日本語 / Español，預設跟隨系統，
  設定頁或系統匣選單都能切換，不必重新啟動；正開著的設定頁也會立刻原地換語言。
- **穩健**：單一實例保護、設定自動儲存且在背景執行緒非同步載入（不阻塞啟動）、沒有資源時用程式化繪製的內建寵物墊底；
  所有被吞掉的例外（設定、寵物載入、匯入、zip、執行緒）都帶堆疊寫入
  `logs/<yyyy-mm-dd>.log`。

## 截圖

> 截圖裡是簡體中文介面；程式本身支援五種介面語言。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-pets.png" width="430" alt="設定頁：寵物">
      <br><sub><b>寵物</b> — 清單（每列最右側圖釘置頂、單擊預覽 / 雙擊切換桌面寵物）、即時預覽與彩色狀態標籤、匯入 / 匯出 / 開啟所在目錄</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-leaderboard.png" width="430" alt="設定頁：排行榜">
      <br><sub><b>排行榜</b> — 每隻寵物的累計展示時長，由高到低排列</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-market.png" width="430" alt="設定頁：市集">
      <br><sub><b>市集</b> — 八個寵物網站卡片，點一下用瀏覽器開啟</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-basic.png" width="430" alt="設定頁：基本">
      <br><sub><b>基本</b> — 大小（±1 px 微調）、永遠顯示在最上層、散步 / 穿透、開機自動啟動、更新代理</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-interaction.png" width="430" alt="設定頁：互動">
      <br><sub><b>互動</b> — 介面埠與 token、訊息佇列、提示音、氣泡停留時間 / 底色 / 不透明度、指令下拉選一則現成 curl、選動作立刻執行並產生 curl</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-info.png" width="430" alt="設定頁：資訊">
      <br><sub><b>資訊</b> — 版本、專案網址、回報問題、日誌路徑</sub>
    </td>
  </tr>
</table>

`docs/images/` 裡的圖全部由 `scripts/screenshots.py` 離屏渲染（`just shots`），**請勿手動替換**。
官網會依目前語言自動換成對應語言的截圖（`settings-<tab>-<lang>.png`），README 裡用的是簡體中文版。

## 下載

免安裝單一檔案，不需要 Python 環境：[Releases](https://github.com/freewu/desktop-pet/releases/latest)。

| 平台 | 產物 | 首次執行 |
| --- | --- | --- |
| Windows x86_64 | `DesktopPet-<版本>-windows-x86_64.zip` | 解壓後雙擊 `DesktopPet.exe` |
| macOS arm64 | `DesktopPet-<版本>-macos-arm64.zip` | 未簽章：右鍵 → 打開，或 `xattr -dr com.apple.quarantine DesktopPet.app` |
| Linux x86_64 | `DesktopPet-<版本>-linux-x86_64.zip` | `chmod +x DesktopPet && ./DesktopPet`（需要 `DISPLAY` 或 `WAYLAND_DISPLAY`） |

需要系統匣；沒有系統匣環境時，關閉寵物視窗即結束程式。

## 從原始碼執行

需要 **Python 3.10+**，以及 [uv](https://github.com/astral-sh/uv) 與 [just](https://github.com/casey/just)。

```bash
just doctor   # 自我檢查：just / uv / git、Python 版本、相依套件、Qt 離屏載入、設定目錄可寫
just env      # 建立 .venv 並安裝執行 + 開發相依套件
just dev      # 前景開發執行，保留主控台輸出
just test     # pytest（離屏，不彈視窗）
```

不用 `just` 也可以：

```bash
uv venv && uv pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

Windows 上也能直接雙擊 `run.bat` 或執行 `run.ps1`（走 `pythonw`，不彈主控台）。

## 互動

| 操作 | 效果 |
| --- | --- |
| 左鍵拖曳 | 移動寵物（拖曳時播 `waiting`，放開回到 `idle`） |
| 左鍵單擊 | 揮手（`waving`） |
| 左鍵雙擊 | 跳一下（`jumping`） |
| 滾輪 | 縮放寵物（80–420 px 高） |
| 右鍵 | 選單：切換寵物 / 設定 / 切換置頂 / 開啟目錄 / 隱藏 / 離開 |
| 右鍵 / 系統匣 → 置頂 | 立刻切換是否永遠顯示在最上層並寫入設定 |
| 右鍵 / 系統匣 / 設定頁 → 寵物 → 開啟所在目錄 | 用檔案管理員開啟目前寵物所在目錄（內建寵物停用） |
| 系統匣單擊 | 顯示或隱藏寵物 |
| 設定頁 → 寵物 → 寵物清單 | 單擊預覽並填入右側編輯區，雙擊才切換桌面上的寵物；點寵物列最右側的圖釘可以把該寵物置頂到清單最前面 |
| 設定頁 → 寵物 → 名稱 / 介紹 | 編輯時自動寫回寵物資料夾裡的 `pet.json`（輸入停頓後儲存，內建寵物唯讀） |
| 設定頁 → 寵物 → 彩色標籤 | 預覽任何動畫狀態，不影響桌面上的寵物 |
| 設定頁 → 基本 → 大小滑桿 | 桌面寵物即時縮放並立刻儲存 |
| 設定頁 → 基本 → `−` / `+` | 每次微調 1 px，按住可連續調整 |
| 設定頁 → 互動 → 預覽氣泡 | 立刻在寵物頭頂顯示一則範例氣泡（不改設定、不佔埠） |
| 設定頁 → 互動 → 訊息佇列 | 開啟後介面訊息先排隊，等上一則氣泡消失再顯示下一則；關閉則直接顯示 |
| 設定頁 → 互動 → 提示音 | 下拉選擇氣泡彈出時播放的聲音（清脆 / 警示 / 完成 / 系統蜂鳴 / 風鈴聲 / 鈴鐺聲 / 電話鈴聲 / 氣泡音 / 木琴音）或「不播放」；預覽氣泡也會響一聲 |
| 設定頁 → 互動 → 動作 | 選一個動作（可勾「循環」）點一下立刻生效，旁邊的 curl 範例跟著動作 / 埠 / token 自動產生 |
| 設定頁 → 互動 → 指令 | 下拉選一則現成指令（說話 / 連結 / 查健康狀態），下面的 curl 只顯示這一則 |
| 系統匣 → 介面語言 | 立刻切換介面語言並寫入設定，不必開啟設定頁 |
| 設定頁 → 基本 → 更新代理 | 可選 HTTP / HTTPS / SOCKS 代理位址，只用於存取 GitHub Releases（留空 = 直連或跟隨系統環境變數；socks4 / socks5 由 PySocks 支援） |
| 系統匣 / 資訊 → 檢查更新… | 查詢 GitHub Releases；有新版本時對話框顯示發行說明，可一鍵下載並安裝 |

## 寵物與圖集

一隻寵物 = 一個資料夾，包含精靈圖（必需）與清單（可選）：

```
mypet/
  spritesheet.webp    # 或 spritesheet.png / .gif / sheet.png / 任意 *.webp
  pet.json            # 可選：{"id","displayName","name","description","author","spriteVersionNumber"}
```

- 8 欄 × 192×208 儲存格 → 圖寬 1536 px。9 列 = v1，11 列 = v2（多兩列注視動畫）。
- 沒有 `pet.json` 時，資料夾名稱同時作為 id 與顯示名稱。
- 搜尋優先順序：已匯入目錄 → `$CODEX_HOME/pets`（`~/.codex/pets`）→ `~/.petdex/pets` →
  隨程式附帶的 `pets/` → 自訂目錄。
- 匯入入口：**設定頁 → 寵物 → 匯入…**，三個選項：從資料夾 / 從 `.zip` 檔案 / 從連結匯入。
- 身分按精靈圖內容判斷：換個名字的同一張圖不會被當成第二隻寵物，重新匯入有新內容則原地升級。

### 從連結匯入

| 網站 | 連結範例 | 資料來源 |
| --- | --- | --- |
| Pets Codex | `https://petscodex.com/pets/cozy-roco-abu` | 詳情頁 HTML + `/pet-image.php` 圖集介面 |
| Codex Pets | `https://codex-pets.net/#/pets/shockwave-tfp-04-worn-metal` | `/api/pets/<slug>` JSON（取 `spritesheetUrl`） |
| CodexPets | `https://codexpets.org/pets/otterumells` | `/pets/<slug>/pet.json` + `/pets/<slug>/spritesheet.webp` |
| CodexPets.net | `https://codexpets.net/gallery/bankr` | 圖庫 / 寵物頁 JSON-LD（`#pet` 節點）+ 頁面裡的 `spritesheet.webp` / `.png` 網址（R2） |
| Codex Pets.org | `https://codex-pets.org/pets/aemeath` | 頁面 HTML + 內嵌 JSON-LD / RSC flight 資料（圖集走頁面 `source.pageUrls` 裡的來源網站備援） |
| CodexPets.app | `https://www.codexpets.app/pets/github-com-stephenqiu30-deepseek` | `/pets/<slug>` RSC flight 裡的 `pet` 物件 + Firebase Storage 的 `spritesheetUrl` |
| Coding Pets | `https://codingpets.com/pets/biscuit-wes` | `/pets/<slug>` 頁面 JSON-LD（`SoftwareApplication`）+ Convex 儲存上的圖集網址 |
| Petdex | `https://petdex.dev/pets/deepseek` | 寵物頁 JSON-LD（`#pet` 節點）+ `assets.petdex.dev` 上的 `sprite.webp` |

流程：依網域挑選外掛 → 解析 slug（純函式，不連網）→ 抓取網站資料（名稱 / 說明 / 作者 /
圖集網址）→ 下載圖集並驗證格式與尺寸，按實際列數推斷 v1/v2 → 寫入
`<設定目錄>/pets/<slug>/` 並產生 `pet.json`（網站自報的額外欄位，例如 `author` / `kind`，
原樣保留）。

下載在背景執行緒進行（單檔上限 32 MB、逾時 20 秒）；失敗時保留原有寵物並說明原因。
同一個連結匯入兩次不會產生第二份副本。

**新增網站**：在 `pet/importers/` 裡寫一個 `PetSource` 子類，宣告 `hosts` / `slug_re` /
`example`，實作 `parse()` 與 `fetch_remote()`，再加進 `pet/importers/__init__.py` 的
`SOURCES`。下載、驗證、版本推斷與寫入都在 `base.write_pet_folder()` 裡共用，
設定頁的網站提示會自動帶上新網域。

### 分享與備份（.zip）

- **匯出**：設定頁 → 寵物 → **匯出 .zip…**，壓縮檔內含 `pet.json` + 精靈圖
  （忽略 `.DS_Store` / `Thumbs.db` / `__MACOSX` 等系統垃圾）。
- **匯入**：設定頁 → 寵物 → 匯入… → **從 .zip 檔案…**，解壓到 `<設定目錄>/pets/<id>`。
  內容與庫裡某隻寵物完全相同時提示「已經在寵物庫裡了」而不重複安裝；同 id 內容不同則
  覆蓋升級（提示「已更新」）。
- **安全**：拒絕絕對路徑與 `..`，單包 ≤ 64 MB、解壓後 ≤ 128 MB、最多 64 個檔案。

## 本機 HTTP 介面

在 **設定頁 → 互動 → 啟用本機介面** 開啟後，寵物在 `127.0.0.1:<埠>` 上監聽
（預設 8765，可選 1024–65535，預設開啟），本機任何程式都能讓它**說話**或**做動作**——
建置完成、下載結束、番茄鐘到點、CI 變紅……

| 介面 | 用途 |
| --- | --- |
| `POST /say`（別名 `/`、`/bubble`） | 彈一則氣泡。欄位：`text`（也接受 `message` / `msg` / `say`），可選 `seconds`、`color` / `background` / `bg`、`opacity` / `alpha`，以及生成可點連結列的 `type` / `url` / `link_text` / `link_color` |
| `POST /action` · `GET /action?action=…&loop=1` | 做一個動作。欄位：`action`（也接受 `cmd` / `command` / `do` / `state`），可選 `loop` |
| `GET /health` | 版本、可用介面與動作名稱，不需要 token |

```bash
# 說一句話，樣式全用設定裡的
curl -X POST http://127.0.0.1:8765/say \
     -H "Content-Type: application/json" \
     -d '{"text": "建置完成 ✅"}'

# 這則訊息單獨指定停留時間、底色與不透明度（不改設定）
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"text": "下載完成，共 128 個檔案", "seconds": 8, "color": "#1E90FF", "opacity": 60}'

# 連結訊息：正文下面多一行可點的連結，點一下用瀏覽器打開
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"type": "link", "text": "建置 #42 失敗了", "url": "https://ci.example.com/42", "link_text": "查看日誌", "link_color": "#0B5FFF"}'

# 一直循環，直到下一次動作或點一下寵物
curl -X POST http://127.0.0.1:8765/action \
     -H "Content-Type: application/json" \
     -d '{"action": "running", "loop": true}'
```

- 只監聽 `127.0.0.1`，外部機器連不上。
- 開啟 **設定頁 → 互動 → 訊息佇列** 後，`/say` 收到的訊息按到達順序排隊逐條顯示（每則用自己的
  `seconds` 或設定的停留時間，兩則之間留一小段淡出間隔）；關閉時每則訊息立刻取代目前氣泡。
  關掉訊息佇列或隱藏寵物會丟棄待顯示的訊息。
- 可選 token：請求標頭帶 `X-Access-Token: <token>` 或 `Authorization: Bearer <token>`。
- 請求內容 ≤ 8 KB，文字 ≤ 500 字（超出截斷並附加 `…`）；`opacity` 支援百分比（`60`）
  與小數（`0.6`）；`color` / `opacity` 只對這一則氣泡生效。
- 連結訊息（`{"type": "link", "url": …}`，`link_text` / `link_color` 可選；連結顏色不傳就按氣泡
  底色自動選深藍 / 淺藍）在正文下面多一行可點的連結，
  只認 `http` / `https` / `mailto`（其餘回 `400 invalid link`）。為了讓那一行點得動，
  這則氣泡會暫時接管滑鼠——點別的位置什麼也不做；純文字訊息仍然完全滑鼠穿透。
- 動作名稱支援別名、大小寫與 `_`→`-` 正規化，也認中文（`look_a`、`wave`、`揮手`）。
  目前圖集沒有的動作（v1 寵物沒有 `look-a`）仍回 `200`，只寫一行日誌。
- 狀態碼：`200` 成功 · `400` 文字為空 / 顏色不合法 / 連結不合法 / 連結顏色不合法 / 動作不認識 / JSON 不合法 ·
  `401` token 不對或沒帶 · `404` 路徑不對 · `413` 請求內容過大。

完整參考（動作別名表、全部欄位、回應內容、Bash / PowerShell / Python / Node 現成腳本）
見官網：<https://freewu.github.io/desktop-pet/#api>

## 介面語言

介面支援 **簡體中文 / 繁體中文 / English / 日本語 / Español**，預設「跟隨系統」
（先問 Qt `QLocale`，再退回 `LANG` / `LC_ALL`），也可以在 **設定頁 → 基本 → 介面語言**
或 **系統匣 → 介面語言** 裡手動指定。系統匣或設定頁選完都立刻生效：正開著的設定頁會原地
重譯，目前分頁、輸入內容與選取項目都保持不變。

- 原始碼文案一律寫簡體中文原文並包一層 `tr()`：中文原文就是 msgid，缺譯文時退回原文，
  不會露出鍵名。
- 譯文是普通 Python 模組（`pet/locales/<代碼>.py` 裡的 `MESSAGES` 字典），不引 `.ts` / `.qm`，
  封裝不必帶額外資料檔；加一種語言 = 一個字典 + 在 `LANGUAGES` 裡登記一行。
- `tr()` 支援 `str.format` 具名佔位符；`just i18n` 會列出缺鍵、多餘鍵與佔位符寫錯。

## 設定、日誌與環境變數

設定目錄裡有 `config.json`（視窗位置、大小、目前寵物、各寵物累計展示時長、各項開關、自動檢查更新、
更新代理、介面埠 / token、氣泡樣式、介面語言）與匯入的寵物 `pets/`。寫入採「暫存檔 + 取代」。
設定在背景執行緒載入：介面先用預設值啟動，讀完再套用，不會阻塞啟動。空檔案靜默按預設值處理；
壞檔案回復預設值並非同步彈出非模態系統視窗提示錯誤（不阻塞寵物），隨後寫回預設設定自癒。

日誌寫在 `logs/<yyyy-mm-dd>.log`（原始碼執行時是儲存庫根目錄，封裝後是 exe 同目錄）：
啟動版本、未攔截的例外（含執行緒）、Qt 警告，以及所有被吞掉的例外都帶堆疊寫入。

| 變數 | 作用 |
| --- | --- |
| `DESKTOP_PET_HOME` | 覆寫設定目錄（預設系統設定目錄下的 `DesktopPet`） |
| `CODEX_HOME` | 覆寫 Codex 目錄（預設 `~/.codex`），寵物從 `$CODEX_HOME/pets` 讀取 |
| `DESKTOP_PET_LOG_DIR` | 覆寫日誌目錄（預設 `logs/`） |
| `DESKTOP_PET_OFFLINE` | 設為 `1` 時市集分頁與更新檢查都不連網 |
| `QT_QPA_PLATFORM` | 設為 `offscreen` 可無視窗執行（測試 / CI） |

## 目錄結構

```
main.py                 啟動入口（QApplication + 單一實例 + 控制器）
logo.png / logo.ico     應用 / 系統匣 / 工作列圖示（.ico 用於嵌入 exe）
pet/
  animations.py         圖集規範：欄數、儲存格尺寸、每列動畫定義
  package.py            pet.json / spritesheet 解析、影格快取、內建寵物
  builtin.py            內建寵物「小團子」的程式化繪製（無資源墊底）
  library.py            寵物庫：掃描、去重、匯入、zip、下載
  config.py             設定讀寫與開機自動啟動
  resources.py          靜態資源定位（相容 PyInstaller）與 app_icon()
  petwindow.py          寵物視窗：透明、置頂、拖曳、散步、動畫
  bubble.py             寵物頭頂的卡通對話氣泡（圓角 + 尾巴、自動淡出、滑鼠穿透）
  sound.py              氣泡提示音（系統提示音 / Qt beep 備援）
  bridge.py             本機 HTTP 介面（127.0.0.1 + access token）→ 訊號
  settingsdialog.py     六個分頁的設定頁（含展示時長排行榜）
  tray.py               系統匣圖示與選單
  app.py                控制器：視窗 / 系統匣 / 設定頁 / 設定的黏合層
  singleinstance.py     QLocalServer 單一實例保護
  petzip.py             寵物包 .zip 封裝 / 解壓（含路徑穿越防護）
  favicons.py           網站 favicon 抓取與快取（市集分頁）
  updater.py            GitHub Release 查詢、下載、解壓暫存、替換指令碼
  updatedialog.py       更新對話框（進度、發行說明、一鍵安裝）
  logs.py               按日誌檔、例外鉤子與 Qt 訊息處理
  console.py            Windows 控制台輔助：兜底隱藏私有主控台視窗
  i18n.py               tr() / 語言偵測與切換
  theme.py              深色選單樣式、自繪彩色圖示、寵物 idle 首幀選單圖示
  locales/              zh_TW / en / ja / es 譯文（簡體中文即原文）
  importers/            連結匯入外掛，一個網站一個模組
scripts/
  tasks.py              just doctor / clean / report / version / release-notes
  build.py              跨平台 PyInstaller + zip 封裝（本機與 CI 共用）
  screenshots.py        離屏渲染 docs/images/ 截圖
  i18n_check.py         翻譯覆蓋率檢查（just i18n）
docs/                   官網（GitHub Pages，純靜態、無建置步驟）
tests/                  pytest（offscreen）
```

## 開發指令

| 指令 | 說明 |
| --- | --- |
| `just` | 列出所有指令 |
| `just doctor` | 檢查環境：just / uv / git、Python 版本、相依套件、Qt 離屏、設定目錄 |
| `just env` | 用 uv 建立 `.venv` 並安裝 `requirements.txt` + `requirements-dev.txt` |
| `just dev` | 前景執行 `main.py`，保留主控台輸出 |
| `just test [參數]` | 執行 pytest，參數原樣轉傳（例如 `just test -k library`） |
| `just shots` | 重新渲染文件截圖到 `docs/images/` |
| `just i18n` | 翻譯覆蓋率：缺鍵、多餘鍵、佔位符寫錯 |
| `just release` | 封裝目前平台的單一檔案執行檔並 zip 到 `dist/` |
| `just release-notes` | 預覽 GitHub Release 內容（上個 tag 以來的提交彙總） |
| `just clean` | 清理 `build/`、`dist/`、`*.spec` 與各類快取 |

justfile 在 Windows 上用 PowerShell、macOS / Linux 上用 bash，指令只呼叫跨平台工具，
因此三個平台行為一致。

## 封裝與發佈

`just release` 呼叫 `scripts/build.py`（與 CI 同一份腳本）：

```bash
python -m PyInstaller --onefile --windowed --name DesktopPet \
    --icon logo.ico --add-data "logo.png;." main.py
```

（`--icon` 只在 Windows 傳。產物：Windows 為 `dist/DesktopPet.exe`，macOS、Linux 為
`dist/DesktopPet`（macOS 另有 `DesktopPet.app`），並產生
`dist/DesktopPet-<版本>-<平台>-<架構>.zip`；Windows zip 約 39 MB（v0.8.0 實測）。）

把 `pet/__init__.py` 的 `__version__` 改掉並 push 到 `main`，會觸發
`.github/workflows/release.yml`：三平台跑測試 + 封裝，並把 `v<版本>` 發佈到
[Releases](https://github.com/freewu/desktop-pet/releases)。已發佈過的版本號整條跳過，
要重發需先刪掉對應 Release 與 tag。PyInstaller 不能交叉編譯，所以是三個 runner 的矩陣；
macOS 產物未簽章。

Release 內容是產生的、不手寫：`python scripts/tasks.py release-notes` 會把上一個 tag 到
HEAD 的提交標題逐條列出，再加上各平台的下載安裝說明，CI 用同一份內容發佈。

## 常見問題

- **看不到寵物**：先確認 `~/.codex/pets/<名稱>/` 裡有精靈圖，或在設定頁點「匯入…」。
- **匯入 / 切換失敗想知道原因**：看 `logs/<yyyy-mm-dd>.log`，裡面有完整堆疊。
- **開機自動啟動沒生效**：只有 Windows 實作（寫 `HKCU\...\Run`），其他平台回傳 `False`、
  核取方塊變灰；原始碼執行時開機自啟用 GUI 子系統的 `pythonw` 加產生的 `autostart.py` 啟動指令碼（封裝版直接使用 GUI 執行檔），登入時不會彈出終端機視窗；舊版登錄檔啟動項會在啟動後自動遷移。
- **Linux 上不顯示**：需要圖形環境（`DISPLAY` / `WAYLAND_DISPLAY`），`just doctor` 會提示缺什麼。
- **開了滑鼠穿透點不到寵物**：從系統匣選單或設定頁取消勾選。
- **介面埠被佔用**：在設定頁換一個埠（改完立刻重啟介面）；錯誤也會寫日誌，
  其餘功能照常。

## 授權

[MIT](LICENSE) © bluefrog · <https://github.com/freewu/desktop-pet>
