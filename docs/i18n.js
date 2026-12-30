/* Desktop Pet 官网的多语言切换（简体中文 / 繁體中文 / English / 日本語 / Español）
 *
 * 做法和程序内部一致：源码里写简体中文原文，这里只放「键 → 译文」的普通对象，
 * 缺译文自动回落简体中文（HTML 里本来就是中文，所以不加载 JS 也不会缺内容）。
 *
 * 用法：
 *   - 文本：  <h2 data-i18n="features.title">它能做什么</h2>
 *   - 富文本：<p data-i18n-html="f.action.body">带 <code>标记</code> 的句子</p>
 *   - 属性：  data-i18n-title / data-i18n-alt / data-i18n-aria
 *   - 截图：  <a data-shot="pets" ...>（按当前语言换 images/settings-<tab>[-<lang>].png）
 *   - 选完语言存 localStorage('lang')，下次自动用；没存过就看 navigator.language。
 *
 * 加一门语言：MESSAGES 里加一份键相同的对象，再补进 LANGS 与 META。
 */
window.SITE_I18N = (function () {
  'use strict';

  var LANGS = ['zh_CN', 'zh_TW', 'en', 'ja', 'es'];
  var DEFAULT = 'zh_CN';

  // 页面标题 / 描述（<title>、meta description、og:*），键是两个一起管
  var META = {
    zh_CN: {
      title: '桌面宠物 Desktop Pet · Codex Pet 桌宠',
      description:
        '桌面宠物：在桌面上养一只会走动的小宠物。支持 Codex Pet 图集、托盘切换、市场一键导入、本地 HTTP 接口说话与做动作。还可在 Desktop Pet Hub 浏览 12,000+ 桌宠图库。Windows / macOS / Linux 单文件，双击即用。',
      ogTitle: '桌面宠物 Desktop Pet',
      ogDescription:
        '在桌面上养一只 Codex Pet：拖拽、漫游、托盘切换、市场导入、本地接口说话与做动作；也可逛 Desktop Pet Hub 桌宠图库。',
    },
  };

  var MESSAGES = {
    zh_TW: {
      // 顶栏
      'nav.features': '特性',
      'nav.shots': '截圖',
      'nav.download': '下載',
      'nav.api': '本機介面',
      'nav.faq': '常見問題',
      'theme.toLight': '切換到淺色模式',
      'theme.toDark': '切換到深色模式',
      // 首屏
      'hero.title': '在桌面上養一隻<br><em>會走動的小寵物</em>',
      'hero.lead':
        '以 Python + PySide6 寫的桌面寵物。讀取 Codex Pet 精靈圖集播放待機、揮手、跳躍、\n' +
        '奔跑等動畫；無邊框透明視窗、置頂、滑鼠穿透、自己散步，托盤一鍵切換寵物。\n' +
        '還帶一個本機 HTTP 介面——別的程式可以讓它說話，也能讓它做個動作。',
      'hero.cta.download': '立即下載',
      'hero.cta.api': '看看介面怎麼用',
      'hero.cta.source': '原始碼 ↗',
      'hero.badge1': '單檔 · 免安裝',
      'hero.badge2': '免 Python 環境',
      'hero.badge3': 'MIT 授權',
      'hero.badge4': '可離線使用',
      'hub.kicker': '桌寵圖庫',
      'hub.body':
        '<strong>Desktop Pet Hub</strong> 收錄來自七個站點的 <strong>12,000+</strong> 隻 Codex 桌寵：搜尋、依來源 / 分類篩選，複製連結回來一鍵匯入。',
      'hub.cta': '逛圖庫 ↗',
      'hero.pet.alt': 'DeepSeek 寵物的 8 種狀態動畫（圖集直接播放）',
      'hero.pet.controls': '切換寵物動作',
      'hero.pet.cap': '右邊是 DeepSeek 寵物的圖集直出：點下方 8 個狀態立刻循環播放；不點指定動作時，每隔幾秒自動隨機表演一個。',
      'hero.pet.auto': '自動隨機',
      'hero.pet.auto.status': '自動隨機播放中',
      'hero.pet.playing': '正在播放：',
      'hero.pet.idle': '待機',
      'hero.pet.running-right': '向右跑',
      'hero.pet.running-left': '向左跑',
      'hero.pet.waving': '揮手',
      'hero.pet.jumping': '跳躍',
      'hero.pet.failed': '失敗',
      'hero.pet.waiting': '等待',
      'hero.pet.running': '忙碌',
      'hero.pet.review': '審閱',
      // 特性
      'features.title': '它能做什麼',
      'f.atlas.title': '🖼 Codex Pet 圖集',
      'f.atlas.body':
        '直接讀 Codex Pet 的 8 欄精靈圖（v1 / v2 都支援），按列播放待機、揮手、跳躍、奔跑、等待、\n' +
        '思考、失敗與注視動畫，幀快取後切換不卡頓。',
      'f.skill.title': '🧩 產生自己的寵物',
      'f.skill.body':
        '搭配 Desktop Pet Skill（支援 Pi Agent / Workbuddy 的 Codex Pet 產生 skill），把角色描述或參考圖經確定性流水線做成 8×9 精靈圖集與 pet.json，匯入後就能養在桌面上。',
      'f.skill.cta': 'Desktop Pet Skill ↗',
      'f.desktop.title': '🖱 貼著桌面待著',
      'f.desktop.body':
        '無邊框透明視窗、置頂（寵物右鍵 / 托盤選單裡可直接切換）、滑鼠穿透；左鍵拖動、單擊揮手、雙擊蹦一下、滾輪縮放，\n' +
        '還能自己斜著散步——走動時身體朝前傾斜、一搖一擺，拖曳時按橫向速度傾斜，位置隨時記住。',
      'f.tray.title': '🧺 托盤與設定頁',
      'f.tray.body':
        '托盤單擊顯示 / 隱藏，右鍵切換寵物、開關置頂、開啟目前寵物所在目錄、開啟設定、重設位置、結束。設定頁六個頁籤：\n' +
        '寵物、排行榜、市集、基本、互動、資訊，所有改動即時生效並寫入設定，底部不再有「確定 / 取消」按鈕；改完名稱 / 介紹會自動寫回 pet.json，「寵物」頁也能直接開啟所選寵物目錄；寵物清單單擊預覽、雙擊切換桌面寵物，每行最右側的圖釘圖示可以把寵物置頂到清單最前面（視窗置頂在「基本」頁）。',
      'f.market.title': '🛒 八個站點一鍵匯入',
      'f.market.body':
        '市集頁列出 Pets Codex、Codex Pets、CodexPets、CodexPets.net、Codex Pets.org、CodexPets.app、Coding Pets、PetDex 八家站點（帶真實 favicon），\n' +
        '點卡片開站點，貼上連結就能匯入；匯入後自動變成目前寵物。',
      'f.say.title': '💬 讓別的程式說話',
      'f.say.body':
        '內建本機 HTTP 介面（只監聽 127.0.0.1，可選 access token）：編譯完成、下載結束、\n' +
        '番茄鐘到點，都能讓寵物頭頂彈出一句話；開啟設定頁「互動 → 訊息佇列」後會排隊逐條顯示，不互相覆蓋。',
      'f.action.title': '🎬 也能讓它做動作',
      'f.action.body':
        '<code>/action</code> 支援揮手、跳躍、跑步、等待、思考、失敗、注視，還能 <code>loop</code>\n' +
        '循環播放；動作名認中文別名，瀏覽器網址列直接敲就能試。設定頁「互動 → 動作」也不用敲指令：\n' +
        '選一個動作點一下就讓它做，旁邊直接給出對應的 curl。',
      'f.zip.title': '📦 匯入 / 匯出 .zip',
      'f.zip.body':
        '資料夾、.zip、站點連結三種匯入方式；匯出的 zip 帶圖集和 pet.json，\n' +
        '在另一台機器上匯入即可複製同一隻寵物。重複匯入按圖集指紋去重。',
      'f.i18n.title': '🌐 五種語言介面',
      'f.i18n.body':
        '简体中文 / 繁體中文 / English / 日本語 / Español，預設跟隨系統，也能在設定頁\n' +
        '「基本 → 介面語言」或托盤選單「介面語言」裡直接切；切換之後托盤選單、右鍵選單、\n' +
        '懸停提示立刻換語言，不用重新啟動。',
      'f.robust.title': '🧰 壞天氣也能跑',
      'f.robust.body':
        '設定壞了回退預設值、寵物圖集壞了保留目前寵物、沒有寵物就用內建的「小團子」；\n' +
        '所有被吞掉的例外都帶堆疊寫進 <code>logs/</code>。',
      // 截圖
      'shots.title': '截圖',
      'shots.sub':
        '設定頁六個頁籤，所有改動即時生效並儲存——拖動大小、換色、改語言馬上套用，名稱 / 介紹也在「寵物」頁直接改；寵物清單單擊預覽、雙擊切換桌面寵物，每行最右側的圖釘可置頂到清單最前面，不再有「確定 / 取消」按鈕。',
      'shot.pets': '<strong>寵物</strong>：清單（每行最右側圖釘置頂、單擊預覽 / 雙擊切換）、可編輯的名稱 / 介紹、預覽與彩色狀態標籤、匯入 / 匯出 / 開啟所在目錄',
      'shot.leaderboard': '<strong>排行榜</strong>：每隻寵物的累計展示時長，由高到低排列',
      'shot.market': '<strong>市集</strong>：八個寵物站點卡片，點一下開站點',
      'shot.basic': '<strong>基本</strong>：大小（±1 px 微調）、永遠顯示在最上層、漫遊 / 穿透、開機自啟、更新代理',
      'shot.interaction':
        '<strong>互動</strong>：本機介面連接埠與 token、訊息佇列、氣泡時長 / 底色 / 不透明度、選動作立刻執行並產生 curl',
      'shot.info': '<strong>資訊</strong>：版本、專案網址、回報問題、日誌路徑',
      // 下載
      'dl.title': '下載',
      'dl.sub': '免安裝單檔，解壓雙擊就行（macOS / Linux 首次可能需要授權）。',
      'dl.win.body': '解壓得到 <code>DesktopPet.exe</code>，雙擊執行；可在設定裡勾選開機自啟。',
      'dl.win.btn': '下載 windows-x86_64 ↗',
      'dl.mac.body':
        '解壓得到 <code>DesktopPet</code> / <code>DesktopPet.app</code>。未簽章：首次開啟需\n' +
        '「右鍵 → 打開」，或執行 <code>xattr -dr com.apple.quarantine DesktopPet</code>。',
      'dl.mac.btn': '下載 macos-arm64 ↗',
      'dl.linux.body':
        '解壓後 <code>chmod +x DesktopPet</code> 再執行；需要系統裡有 xcb / OpenGL 相關函式庫。',
      'dl.linux.btn': '下載 linux-x86_64 ↗',
      'dl.foot':
        '全部版本見 <a href="https://github.com/freewu/desktop-pet/releases">GitHub Releases</a>；\n' +
        '各平台產物由對應系統的 PyInstaller 建置（不能交叉編譯）。',
      'dl.source.title': '從原始碼執行',
      // 本機介面
      'api.title': '本機介面',
      'api.sub':
        '設定頁「互動」開啟本機介面後，寵物在 <code>127.0.0.1:8765</code> 上監聽：\n' +
        '讓別的程式指揮它說話、做動作。只監聽本機，可選 access token；請求內容 ≤ 8 KB，\n' +
        '單則文字 ≤ 500 字（超過自動截斷並加省略號）。',
      'api.endpoints': '端點一覽',
      'th.endpoint': '端點',
      'th.purpose': '作用',
      'th.detail': '細節',
      'api.say.purpose': '頭頂彈一句話',
      'api.say.detail': '別名 <code>/</code>、<code>/bubble</code>；也接受純文字內容；可以帶一行可點擊的連結',
      'api.action.purpose': '做個動作',
      'api.action.detail': '內容裡放 <code>action</code> 與可選的 <code>loop</code>',
      'api.getaction.purpose': '做動作（方便網址列 / webhook）',
      'api.health.purpose': '探活，免 token',
      'api.health.detail': '別名 <code>/status</code>；回版本、端點與可用動作',
      'api.auth': '驗證：token 怎麼帶',
      'api.auth.body':
        'token 留空 = 不驗證（反正只監聽本機，日常夠用）；填了就必須帶。兩種寫法等價，\n' +
        '伺服器用 <code>hmac.compare_digest</code> 比較，不會因為長度不同提前返回。',
      'api.say.title': '<code>POST /say</code> · 讓它說一句話',
      'th.field': '欄位',
      'th.desc': '說明',
      'api.field.text': '要說的話（也可用 <code>message</code> / <code>msg</code> / <code>say</code> 作鍵名）',
      'api.field.seconds': '停留秒數 1–120（也接受 <code>duration</code>）；不傳用設定頁的「駐留時長」',
      'api.field.color': '氣泡底色（也接受 <code>background</code> / <code>bg</code>）；不傳用設定的背景色',
      'api.field.opacity': '不透明度：<code>60</code> 或 <code>0.6</code> 都是 60%，範圍 30–100；不傳用設定的',
      'api.field.type': '訊息類型：<code>text</code>（預設）或 <code>link</code>；寫了 <code>link</code> 就必須給下面那個連結',
      'api.field.link': '連結位址（也接受 <code>link</code> / <code>href</code>）：只認 <code>http</code> / <code>https</code> / <code>mailto</code>，寫錯回 400',
      'api.field.linkText': '連結列顯示的文字（也接受 <code>label</code>）；不傳就直接顯示連結',
      'api.field.linkColor': '連結列的顏色（也接受 <code>linkColor</code>）；不傳就按氣泡底色自動選深藍 / 淺藍，寫錯回 400',
      'api.say.note':
        '文字、顏色、不透明度都是「只對這一則生效」：下一則不傳就回到設定頁的預設樣式。\n' +
        '開啟設定頁「互動 → 訊息佇列」後，訊息先排隊逐條顯示；關閉時立即取代目前氣泡。\n' +
        '寵物被隱藏時訊息會被丟棄（只寫日誌），不會被佇列攢著等你回來一起彈。',
      'api.say.linknote':
        '連結訊息會在正文下面多一行帶底線的連結，點一下用系統瀏覽器開啟（只允許 http / https /\n' +
        'mailto，其餘一律 400 <code>invalid link</code>）。為了讓那一行點得動，這則氣泡會暫時接管\n' +
        '滑鼠——點別的位置什麼也不做；純文字訊息仍然完全滑鼠穿透。',
      'api.action.title': '<code>POST /action</code> · 讓它做個動作',
      'api.action.names':
        '動作：<code>idle</code>、<code>waving</code>、<code>jumping</code>、<code>running</code>、\n' +
        '<code>running-left</code>、<code>running-right</code>、<code>waiting</code>、\n' +
        '<code>review</code>、<code>failed</code>、<code>look-a</code>、<code>look-b</code>\n' +
        '（最後兩個要 v2 圖集）。別名如 <code>wave</code> / <code>jump</code> / <code>fail</code> /\n' +
        '<code>think</code>，中文如 揮手 / 跳躍 / 失敗 / 思考 都能用；大小寫、<code>_</code> 與\n' +
        '<code>-</code> 都做了正規化。',
      'api.action.missing':
        '圖集裡沒有那一列（例如 v1 寵物沒有 <code>look-a</code> / <code>look-b</code>）時介面\n' +
        '<strong>仍然回 200</strong>，只是不播——不把「寵物版本」洩漏成介面錯誤。\n' +
        '<code>loop</code> 也接受 <code>repeat</code> / <code>forever</code>，值寫\n' +
        '<code>true</code> / <code>1</code> / <code>on</code> 都認。',
      'api.errors.title': '回應與錯誤碼',
      'th.status': '狀態',
      'th.when': '什麼時候',
      'api.err.200': '收到並已派發到主執行緒',
      'api.err.200.body': '<code>{"ok": true}</code>；動作會帶回 <code>action</code> / <code>loop</code>',
      'api.err.400':
        '<code>empty text</code> / <code>invalid json</code> /\n' +
        '          <code>invalid color</code> / <code>unknown action</code>',
      'api.err.400.body': '動作不認識時會附上全部可用動作清單',
      'api.err.401': 'token 不對或沒帶',
      'api.err.404': '路徑不存在',
      'api.err.413': '請求內容 &gt; 8 KB',
      'api.err.413.body': '會先把內容讀完再回，用戶端不會看到連線被重設',
      'api.snippets': '直接抄的幾段',
      'api.no-cli':
        '不想敲指令也行：設定頁「互動 → 動作」裡選一個動作、勾不勾「循環」，點「讓它做這個動作」\n' +
        '立刻生效，旁邊那條 curl 與按鈕完全等價（連接埠 / token 也跟著設定頁的值走）。',
      'api.cors':
        '介面沒有 CORS 標頭，所以<b>網頁裡的 fetch 叫不通</b>（這是故意的：避免任意網頁騷擾你的寵物）。\n' +
        '伺服器腳本、CI、命令列工具都不受影響；瀏覽器裡最多能直接敲 <code>GET /action</code>。',
      'api.health.title': '<code>GET /health</code> · 看介面活沒活',
      // 寵物來源
      'src.title': '寵物從哪來',
      'src.sub': '外掛式匯入：每個站點一個 <code>PetSource</code> 子類，貼上連結就能把寵物搬回家。',
      'src.foot':
        '也可以直接把已經有圖集的資料夾丟進匯入目錄，或雙擊 <code>.zip</code> 匯入包；\n' +
        '寵物搜尋順序：已匯入 → <code>$CODEX_HOME/pets</code> → <code>~/.petdex/pets</code> →\n' +
        '儲存庫 <code>pets/</code> → 自訂目錄。',
      // 常見問題
      'faq.title': '常見問題',
      'faq.q1': '寵物擋住滑鼠，點不動別的東西？',
      'faq.a1':
        '設定頁「基本」勾選「滑鼠穿透」，寵物就不再接收點擊；要收回控制權就把它取消勾選，\n' +
        '或者從托盤右鍵選單 / 設定頁操作。',
      'faq.q2': '寵物被我拖到看不見的地方了？',
      'faq.a2':
        '托盤右鍵 →「重設位置」，或者開啟設定頁改一下任意設定（立刻生效），寵物會被拉回螢幕內。\n' +
        '拔掉副螢幕、改過解析度之後也走這條路：每次顯示 / 換寵物都會做一次螢幕內校正。',
      'faq.q3': '換了一隻寵物，桌面上突然什麼都沒有了？',
      'faq.a3':
        '已經防住了：新寵物載入失敗、或圖集整篇透明（裁切位置不對、空列）時，會保留目前\n' +
        '寵物並提示，不會把桌面換成一片空氣。真遇到就翻 <code>logs/</code> 裡的最新日誌，\n' +
        '那裡有帶堆疊的原因。',
      'faq.q4': '同一隻寵物匯入兩次會變成兩份嗎？',
      'faq.a4':
        '不會。判斷「是不是同一隻」看精靈圖內容指紋（sha256），不看目錄名：內容一樣就直接\n' +
        '沿用既有項目（提示「已經在庫裡了」），id 相同但內容變了才覆蓋升級。',
      'faq.q5': '介面開了，但別的機器 / 網頁連不上？',
      'faq.a5':
        '故意的：只綁定 <code>127.0.0.1</code>，也不發 CORS 標頭，所以網頁裡的\n' +
        '<code>fetch</code> 會被瀏覽器擋掉。需要區網存取請自己用反向代理；\n' +
        '網頁只能直接敲 <code>GET /action</code>。',
      'faq.q6': '介面啟動失敗 / 連接埠被佔用？',
      'faq.a6':
        '設定頁「互動」裡換個連接埠（1024–65535，預設 8765）。佔用錯誤只在設定頁提示，\n' +
        '不影響寵物本身執行；連接埠改成 0 就是不開啟介面。',
      'faq.q7': '能開機自啟嗎？',
      'faq.a7':
        'Windows 可以，設定頁勾上後會寫 <code>HKCU\\...\\Run</code>。macOS / Linux 目前不寫\n' +
        '登入項目，需要自己加到「登入項目」或 systemd user unit 裡。',
      'faq.q8': 'macOS 提示「無法開啟，因為無法驗證開發者」？',
      'faq.a8': '右鍵 →「打開」一次即可；或者 <code>xattr -dr com.apple.quarantine DesktopPet</code>。',
      'faq.q9': 'Linux 上啟動報 xcb 相關錯誤？',
      'faq.a9':
        '缺圖形函式庫，裝一下：\n' +
        '    <code>sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1</code>。',
      'faq.q10': '托盤圖示不顯示？',
      'faq.a10':
        '某些桌面環境沒有系統托盤（或沒裝擴充）。這時關閉寵物視窗等於結束程式，\n' +
        '避免行程留在背景；也可以直接右鍵寵物開啟設定頁。',
      'faq.q11': '設定、寵物和日誌在哪？',
      'faq.a11':
        '設定在系統設定目錄下的 <code>DesktopPet</code>\n' +
        '    （Windows 是 <code>%APPDATA%\\DesktopPet\\DesktopPet</code>），可用\n' +
        '    <code>DESKTOP_PET_HOME</code> 覆蓋；設定檔寫壞會自動回退預設值（不會當掉）。\n' +
        '    日誌寫在執行目錄的 <code>logs/&lt;日期&gt;.log</code>，可用 <code>DESKTOP_PET_LOG_DIR</code> 覆蓋，\n' +
        '    未攔截的例外（含執行緒裡的）都帶堆疊落檔。',
      'faq.q12': '能自己畫一隻寵物嗎？怎麼分享？',
      'faq.a12':
        '按 Codex Pet 格式準備 8 欄精靈圖（192×208 一格，9 列 = v1、11 列 = v2）加一個\n' +
        '    <code>pet.json</code>，用「匯入 → 從資料夾」加進來；「匯出 .zip」能打包給別人，\n' +
        '    對方匯入即可複製。去重按內容指紋，所以檔名亂取也不會重複入庫。',
      'faq.q13': '能不能一次匯入好幾隻？',
      'faq.a13':
        '目前一次一隻（資料夾 / 單一 .zip / 一條連結）。連結匯入支援八個站點，\n' +
        '    想加新站點是寫一個 <code>PetSource</code> 子類的事，不用改介面。',
      'faq.q14': '官網怎麼切換深色 / 淺色？',
      'faq.a14':
        '頂欄右邊的太陽 / 月亮按鈕在淺色與深色之間切換，選擇會記在本機；\n' +
        '    首次開啟按系統配色初始化。截圖都在淺色下拍的，所以用淺色看還原度最高。',
      // 頁尾
      'foot.source': '原始碼',
      'foot.releases': '發行版',
      'foot.issues': '回報問題',
      'foot.skill': '寵物產生 Skill',
      'foot.license': 'MIT 授權',
      'foot.fine':
        '寵物素材版權歸各站點原作者所有；本專案只負責播放與匯入。\n    右上角可切換淺色 / 深色配色。',
      'lightbox.close': '關閉',
      // 動態文字（截圖放大 / 複製按鈕）
      'ui.copy': '複製',
      'ui.copied': '已複製',
      'ui.copyfail': '複製失敗',
      'meta.title': '桌面寵物 Desktop Pet · Codex Pet 桌寵',
      'meta.description':
        '桌面寵物：在桌面上養一隻會走動的小寵物。支援 Codex Pet 圖集、托盤切換、市集一鍵匯入、本機 HTTP 介面說話與做動作，還可在 Desktop Pet Hub 瀏覽 12,000+ 桌寵圖庫。Windows / macOS / Linux 單檔，雙擊即用。',
      'meta.ogTitle': '桌面寵物 Desktop Pet',
      'meta.ogDescription': '在桌面上養一隻 Codex Pet：拖曳、漫遊、托盤切換、市集匯入、本機介面說話與做動作；也能逛 Desktop Pet Hub 桌寵圖庫。',
    },
    en: {
      'nav.features': 'Features',
      'nav.shots': 'Screenshots',
      'nav.download': 'Download',
      'nav.api': 'Local API',
      'nav.faq': 'FAQ',
      'theme.toLight': 'Switch to light mode',
      'theme.toDark': 'Switch to dark mode',
      'hero.title': 'Keep a tiny pet<br><em>that walks around your desktop</em>',
      'hero.lead':
        'A desktop pet built with Python + PySide6. It plays idle, waving, jumping and running\n' +
        'animations from a Codex Pet sprite sheet: frameless transparent window, always on top,\n' +
        'click-through, wanders on its own, and the tray switches pets in one click.\n' +
        'It also ships a local HTTP API — other programs can make it talk or strike a pose.',
      'hero.cta.download': 'Download now',
      'hero.cta.api': 'See how the API works',
      'hero.cta.source': 'Source ↗',
      'hero.badge1': 'Single file · no install',
      'hero.badge2': 'No Python needed',
      'hero.badge3': 'MIT licensed',
      'hero.badge4': 'Works offline',
      'hub.kicker': 'Pet gallery',
      'hub.body':
        '<strong>Desktop Pet Hub</strong> gathers <strong>12,000+</strong> Codex desktop pets from seven sites: search, filter by source or category, and copy a link to import it here.',
      'hub.cta': 'Browse Pet Hub ↗',
      'hero.pet.alt': 'The DeepSeek pet animation across its 8 states, played straight from the sprite sheet',
      'hero.pet.controls': 'Switch pet action',
      'hero.pet.cap': 'The DeepSeek pet is drawn straight from its sprite sheet: click one of the 8 states below to loop it; leave it alone and it picks a random state every few seconds.',
      'hero.pet.auto': 'Auto random',
      'hero.pet.auto.status': 'Auto-playing random states',
      'hero.pet.playing': 'Playing: ',
      'hero.pet.idle': 'Idle',
      'hero.pet.running-right': 'Run right',
      'hero.pet.running-left': 'Run left',
      'hero.pet.waving': 'Wave',
      'hero.pet.jumping': 'Jump',
      'hero.pet.failed': 'Fail',
      'hero.pet.waiting': 'Wait',
      'hero.pet.running': 'Busy',
      'hero.pet.review': 'Review',
      'features.title': 'What it does',
      'f.atlas.title': '🖼 Codex Pet atlases',
      'f.atlas.body':
        'Reads Codex Pet 8-column sprite sheets directly (v1 and v2). Each row is an animation:\n' +
        'idle, waving, jumping, running, waiting, review, failed and look-around. Frames are\n' +
        'cached, so switching never stutters.',
      'f.skill.title': '🧩 Generate your own pet',
      'f.skill.body':
        'Pair it with Desktop Pet Skill, a Codex Pet generation skill for Pi Agent / Workbuddy: turn a character description or reference images into an 8×9 sprite sheet and pet.json through a deterministic pipeline, then import it and keep it on your desktop.',
      'f.skill.cta': 'Desktop Pet Skill ↗',
      'f.desktop.title': '🖱 Lives on your desktop',
      'f.desktop.body':
        'Frameless transparent window, always on top (toggle it straight from the pet’s right-click or tray menu), click-through; drag to move, click to wave,\n' +
        'double-click to hop, scroll to resize. It also wanders on its own along angled paths,\n' +
        'leaning into the direction it walks and tilting with the mouse while dragged, and always\n' +
        'remembers where it was.',
      'f.tray.title': '🧺 Tray icon and settings',
      'f.tray.body':
        'Click the tray icon to show / hide; right-click to switch pets, toggle always on top, open\n' +
        'the current pet’s folder, open settings, reset the position or quit. The settings page has\n' +
        'six tabs — pets, leaderboard, market, general, interaction and about — and every change\n' +
        'applies and is saved immediately (no OK / Cancel buttons); editing a pet name / description\n' +
        'writes back to pet.json automatically, the Pets tab can open the selected pet’s folder, and the\n' +
        'pet list previews on a single click, switches the desktop pet on a double-click and has a pin\n' +
        'icon at the right of every row to keep favourites on top (always-on-top lives in the General tab).',
      'f.market.title': '🛒 One-click import from eight sites',
      'f.market.body':
        'The market tab lists Pets Codex, Codex Pets, CodexPets, CodexPets.net, Codex Pets.org, CodexPets.app, Coding Pets and PetDex (with\n' +
        'their real favicons). Click a card to open the site, paste a link to import; the new pet\n' +
        'becomes current right away.',
      'f.say.title': '💬 Let other programs talk',
      'f.say.body':
        'Built-in local HTTP API (bound to 127.0.0.1 only, optional access token): when a build\n' +
        'finishes, a download ends or your timer rings, the pet pops up a bubble; turn on Message queue in Settings → Interaction to show bursts one by one.',
      'f.action.title': '🎬 Make it move, too',
      'f.action.body':
        '<code>/action</code> covers waving, jumping, running, waiting, review, failed and\n' +
        'look-around, and supports <code>loop</code>; action names accept aliases, so you can try\n' +
        'them straight from the address bar. The settings page («Interaction → Action») needs no\n' +
        'command at all: pick an action, click, and the matching curl is right there.',
      'f.zip.title': '📦 Import / export .zip',
      'f.zip.body':
        'Import from a folder, a .zip or a site link. Exported zips carry the atlas and pet.json,\n' +
        'so importing on another machine reproduces the same pet. Re-imports are deduplicated by\n' +
        'sprite-sheet fingerprint.',
      'f.i18n.title': '🌐 Five UI languages',
      'f.i18n.body':
        'Simplified Chinese / Traditional Chinese / English / Japanese / Spanish, following the\n' +
        'system by default and selectable under «General → Language» or straight from the tray\n' +
        'menu’s «Language» submenu. The tray menu, the pet’s context menu and the tooltip switch\n' +
        'language immediately — no restart.',
      'f.robust.title': '🧰 Survives bad weather',
      'f.robust.body':
        'Broken config falls back to defaults, a broken atlas keeps the current pet, and with no\n' +
        'pets at all you get the built-in 「小团子」. Every swallowed exception is logged with a\n' +
        'stack trace under <code>logs/</code>.',
      'shots.title': 'Screenshots',
      'shots.sub':
        'Six settings tabs where every change applies and saves immediately — resize, recolour and switch language on the fly; names / descriptions are edited right in the Pets tab, single-click previews and double-click switches the pet list, and the pin icon at the right of each row keeps favourites on top — no OK / Cancel buttons.',
      'shot.pets': '<strong>Pets</strong>: list (pin icon at the far right to pin to top, click to preview / double-click to switch), editable name / description, preview with coloured state tags, import / export / open folder',
      'shot.leaderboard': '<strong>Leaderboard</strong>: cumulative display time for every pet, ranked from most to least',
      'shot.market': '<strong>Market</strong>: cards for the eight pet sites, click to open',
      'shot.basic': '<strong>General</strong>: size (±1 px), always on top, wander / click-through, launch at login, update proxy',
      'shot.interaction':
        '<strong>Interaction</strong>: API port and token, message queue, bubble duration / colour / opacity, pick an action to play it and get the curl',
      'shot.info': '<strong>About</strong>: version, project URL, issue tracker, log path',
      'dl.title': 'Download',
      'dl.sub': 'A single portable file — unzip and run (macOS / Linux may ask for permission the first time).',
      'dl.win.body': 'Unzip to get <code>DesktopPet.exe</code> and double-click it; tick launch-at-login in the settings if you like.',
      'dl.win.btn': 'Download windows-x86_64 ↗',
      'dl.mac.body':
        'Unzip to get <code>DesktopPet</code> / <code>DesktopPet.app</code>. Unsigned: the first\n' +
        'launch needs 「right-click → Open」, or run <code>xattr -dr com.apple.quarantine DesktopPet</code>.',
      'dl.mac.btn': 'Download macos-arm64 ↗',
      'dl.linux.body': 'Unzip, <code>chmod +x DesktopPet</code>, then run it; xcb / OpenGL libraries must be present.',
      'dl.linux.btn': 'Download linux-x86_64 ↗',
      'dl.foot':
        'All versions on <a href="https://github.com/freewu/desktop-pet/releases">GitHub Releases</a>;\n' +
        'each platform is built by PyInstaller on that platform (no cross-compiling).',
      'dl.source.title': 'Run from source',
      'api.title': 'Local API',
      'api.sub':
        'Turn the API on in «Interaction» and the pet listens on <code>127.0.0.1:8765</code>, so other\n' +
        'programs can make it talk or perform an action. Local only, optional access token, request\n' +
        'body ≤ 8 KB and ≤ 500 characters per message (longer text is truncated with an ellipsis).',
      'api.endpoints': 'Endpoints',
      'th.endpoint': 'Endpoint',
      'th.purpose': 'What it does',
      'th.detail': 'Details',
      'api.say.purpose': 'Pops a line above the pet',
      'api.say.detail': 'Aliases <code>/</code> and <code>/bubble</code>; plain-text bodies work too; can carry one clickable link',
      'api.action.purpose': 'Performs an action',
      'api.action.detail': 'Body carries <code>action</code> and optional <code>loop</code>',
      'api.getaction.purpose': 'Performs an action (handy for address bars / webhooks)',
      'api.health.purpose': 'Liveness check, no token needed',
      'api.health.detail': 'Alias <code>/status</code>; returns version, endpoints and available actions',
      'api.auth': 'Auth: how to send the token',
      'api.auth.body':
        'Empty token = no check (fine for local use); once set, every request must carry it. Both\n' +
        'forms are equivalent and compared with <code>hmac.compare_digest</code>, so length never\n' +
        'leaks through an early return.',
      'api.say.title': '<code>POST /say</code> · make it say something',
      'th.field': 'Field',
      'th.desc': 'Meaning',
      'api.field.text': 'What to say (keys <code>message</code> / <code>msg</code> / <code>say</code> also work)',
      'api.field.seconds': 'Seconds on screen, 1–120 (also <code>duration</code>); defaults to the settings value',
      'api.field.color': 'Bubble background (also <code>background</code> / <code>bg</code>); defaults to the settings value',
      'api.field.opacity': 'Opacity: <code>60</code> or <code>0.6</code> both mean 60%, range 30–100; defaults to the settings value',
      'api.field.type': 'Message type: <code>text</code> (default) or <code>link</code>; <code>link</code> requires the URL below',
      'api.field.link': 'Link target (also <code>link</code> / <code>href</code>): only <code>http</code> / <code>https</code> / <code>mailto</code>, anything else returns 400',
      'api.field.linkText': 'Text shown on the link line (also <code>label</code>); defaults to the URL itself',
      'api.field.linkColor': 'Colour of the link line (also <code>linkColor</code>); defaults to an automatic dark/light blue that matches the bubble background, 400 if malformed',
      'api.say.note':
        'Text, colour and opacity apply to that one bubble only: the next message without them goes\n' +
        'back to the settings defaults. With Message queue on in Settings → Interaction, messages wait\n' +
        'in a queue and show one by one; with it off each message replaces the bubble immediately.\n' +
        'While the pet is hidden messages are dropped (logged only) — they are not queued up for later.',
      'api.say.linknote':
        'A link message adds an underlined line below the text; clicking it opens the system browser (only\n' +
        'http / https / mailto, anything else is a 400 <code>invalid link</code>). So that the line is clickable\n' +
        'this bubble briefly takes the mouse — clicking elsewhere does nothing; plain text messages stay fully\n' +
        'click-through.',
      'api.action.title': '<code>POST /action</code> · make it strike a pose',
      'api.action.names':
        'Actions: <code>idle</code>, <code>waving</code>, <code>jumping</code>, <code>running</code>,\n' +
        '<code>running-left</code>, <code>running-right</code>, <code>waiting</code>,\n' +
        '<code>review</code>, <code>failed</code>, <code>look-a</code>, <code>look-b</code>\n' +
        '(the last two need a v2 atlas). Aliases such as <code>wave</code> / <code>jump</code> /\n' +
        '<code>fail</code> / <code>think</code> work too, as do the Chinese names 挥手 / 跳跃 / 失败 / 思考;\n' +
        'case, <code>_</code> and <code>-</code> are all normalised.',
      'api.action.missing':
        'If the atlas has no such row (v1 pets have no <code>look-a</code> / <code>look-b</code>) the\n' +
        'API <strong>still returns 200</strong>, it just does not play — the pet version never leaks\n' +
        'into an API error. <code>loop</code> also accepts <code>repeat</code> / <code>forever</code>,\n' +
        'and <code>true</code> / <code>1</code> / <code>on</code> are all truthy.',
      'api.errors.title': 'Responses and error codes',
      'th.status': 'Status',
      'th.when': 'When',
      'api.err.200': 'Received and dispatched to the main thread',
      'api.err.200.body': '<code>{"ok": true}</code>; actions echo <code>action</code> / <code>loop</code>',
      'api.err.400':
        '<code>empty text</code> / <code>invalid json</code> /\n' +
        '          <code>invalid color</code> / <code>unknown action</code>',
      'api.err.400.body': 'For an unknown action the body lists every available action',
      'api.err.401': 'Token missing or wrong',
      'api.err.404': 'Unknown path',
      'api.err.413': 'Body &gt; 8 KB',
      'api.err.413.body': 'The body is drained first, so clients never see a connection reset',
      'api.snippets': 'Copy-paste snippets',
      'api.no-cli':
        'No command needed either: in «Interaction → Action» pick an action, optionally tick «loop»\n' +
        'and press the button — it plays immediately, and the curl next to it is exactly equivalent\n' +
        '(port and token follow the settings page).',
      'api.cors':
        'The API sends no CORS headers, so <b>fetch from a web page will not work</b> (on purpose: no\n' +
        'random page should be able to harass your pet). Server scripts, CI and command-line tools are\n' +
        'unaffected; from a browser you can still hit <code>GET /action</code> directly.',
      'api.health.title': '<code>GET /health</code> · is the API alive?',
      'src.title': 'Where pets come from',
      'src.sub': 'Pluggable importing: one <code>PetSource</code> subclass per site — paste a link and the pet moves in.',
      'src.foot':
        'You can also drop a folder that already has an atlas into the import directory, or\n' +
        'double-click a <code>.zip</code> bundle. Pet search order: imported → <code>$CODEX_HOME/pets</code> →\n' +
        '<code>~/.petdex/pets</code> → the repository <code>pets/</code> → custom folders.',
      'faq.title': 'FAQ',
      'faq.q1': 'The pet blocks my mouse and I cannot click anything',
      'faq.a1':
        'Tick 「click-through」 under «General» and the pet stops taking clicks; untick it, or use the\n' +
        'tray menu / settings page, when you want control back.',
      'faq.q2': 'I dragged the pet somewhere I cannot see',
      'faq.a2':
        'Tray right-click → 「Reset position」, or change any setting on the settings page (it applies\n' +
        'immediately) to pull the pet back on screen. Same route after unplugging a monitor or changing\n' +
        'the resolution — showing the pet or switching pets always re-checks the screen bounds.',
      'faq.q3': 'I switched pets and the desktop went empty',
      'faq.a3':
        'That is guarded against: if the new pet fails to load, or its atlas is entirely transparent\n' +
        '(wrong crop, empty rows), the current pet is kept with a message instead of blanking the\n' +
        'desktop. If it does happen, check the newest log under <code>logs/</code> for the stack trace.',
      'faq.q4': 'Will importing the same pet twice create two copies?',
      'faq.a4':
        'No. 「Same pet」 is decided by a sha256 fingerprint of the sprite sheet, not the folder name:\n' +
        'identical content reuses the existing entry (「already in the library」), and only a changed\n' +
        'atlas with the same id upgrades in place.',
      'faq.q5': 'The API is on but other machines / web pages cannot reach it',
      'faq.a5':
        'By design: it binds <code>127.0.0.1</code> only and sends no CORS headers, so <code>fetch</code>\n' +
        'from a web page is blocked by the browser. Use your own reverse proxy for LAN access; from a\n' +
        'browser you can only hit <code>GET /action</code>.',
      'faq.q6': 'The API fails to start / the port is taken',
      'faq.a6':
        'Pick another port under «Interaction» (1024–65535, default 8765). Port conflicts are only\n' +
        'reported on the settings page and never break the pet itself; port 0 means the API is off.',
      'faq.q7': 'Can it start with the system?',
      'faq.a7':
        'On Windows, yes — ticking it writes <code>HKCU\\...\\Run</code>. macOS / Linux do not get a\n' +
        'login item yet; add it to your login items or a systemd user unit yourself.',
      'faq.q8': 'macOS says the developer cannot be verified',
      'faq.a8': 'Right-click → Open once, or run <code>xattr -dr com.apple.quarantine DesktopPet</code>.',
      'faq.q9': 'Starting on Linux fails with xcb errors',
      'faq.a9':
        'Graphics libraries are missing. Install them:\n' +
        '    <code>sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1</code>.',
      'faq.q10': 'The tray icon does not show up',
      'faq.a10':
        'Some desktop environments have no system tray (or the extension is missing). In that case\n' +
        'closing the pet window quits the app so no process is left behind; you can also right-click\n' +
        'the pet to open the settings page.',
      'faq.q11': 'Where are the config, pets and logs?',
      'faq.a11':
        'Config lives in the system config directory under <code>DesktopPet</code>\n' +
        '    (<code>%APPDATA%\\DesktopPet\\DesktopPet</code> on Windows) and can be overridden with\n' +
        '    <code>DESKTOP_PET_HOME</code>; a corrupt config falls back to defaults instead of crashing.\n' +
        '    Logs go to <code>logs/&lt;date&gt;.log</code> next to the program, overridable with\n' +
        '    <code>DESKTOP_PET_LOG_DIR</code>; uncaught exceptions (threads included) are written with their stack.',
      'faq.q12': 'Can I draw my own pet, and how do I share it?',
      'faq.a12':
        'Prepare an 8-column sprite sheet in the Codex Pet format (192×208 per cell, 9 rows = v1,\n' +
        '    11 rows = v2) plus a <code>pet.json</code>, then import it from a folder. 「Export .zip」\n' +
        '    packs it for someone else, who can import it to get the same pet. Deduplication uses the\n' +
        '    content fingerprint, so a sloppy file name will not create a duplicate.',
      'faq.q13': 'Can I import several pets at once?',
      'faq.a13':
        'One at a time for now (a folder / a single .zip / a single link). Link importing covers eight\n' +
        '    sites; adding another is a matter of writing a <code>PetSource</code> subclass, no UI changes.',
      'faq.q14': 'How do I switch the site between dark and light?',
      'faq.a14':
        'The sun / moon button in the top bar toggles between light and dark, and your choice is\n' +
        '    remembered locally; the first visit starts from your system colour scheme. The screenshots\n' +
        '    were taken in light mode, so light matches them best.',
      'foot.source': 'Source',
      'foot.releases': 'Releases',
      'foot.issues': 'Report an issue',
      'foot.skill': 'Pet generation Skill',
      'foot.license': 'MIT license',
      'foot.fine':
        'Pet artwork belongs to its original authors; this project only plays and imports it.\n    Switch between light and dark in the top-right corner.',
      'lightbox.close': 'Close',
      'ui.copy': 'Copy',
      'ui.copied': 'Copied',
      'ui.copyfail': 'Copy failed',
      'meta.title': 'Desktop Pet · Codex Pet desktop companion',
      'meta.description':
        'A desktop pet that walks around your desktop. Codex Pet atlases, tray switching, one-click market import, and a local HTTP API to make it talk or strike a pose. Browse 12,000+ pets in Desktop Pet Hub; single file for Windows / macOS / Linux.',
      'meta.ogTitle': 'Desktop Pet',
      'meta.ogDescription':
        'Keep a Codex Pet on your desktop: drag, wander, switch from the tray, import from the market, and drive it through the local API — or browse 12,000+ pets in Desktop Pet Hub.',
    },
    ja: {
      'nav.features': '機能',
      'nav.shots': 'スクリーンショット',
      'nav.download': 'ダウンロード',
      'nav.api': 'ローカル API',
      'nav.faq': 'よくある質問',
      'theme.toLight': 'ライトモードに切り替え',
      'theme.toDark': 'ダークモードに切り替え',
      'hero.title': 'デスクトップに<br><em>歩き回る小さなペットを</em>',
      'hero.lead':
        'Python + PySide6 製のデスクトップペット。Codex Pet のスプライトシートから待機・手を振る・\n' +
        'ジャンプ・走るなどのアニメーションを再生します。枠なし透明ウィンドウ、最前面、マウス透過、\n' +
        'ひとりで散歩、トレイからワンクリックで切り替え。ローカル HTTP API つきで、\n' +
        'ほかのプログラムから話しかけたり動かしたりできます。',
      'hero.cta.download': 'ダウンロード',
      'hero.cta.api': 'API の使い方',
      'hero.cta.source': 'ソース ↗',
      'hero.badge1': '単一ファイル · インストール不要',
      'hero.badge2': 'Python 不要',
      'hero.badge3': 'MIT ライセンス',
      'hero.badge4': 'オフラインで動作',
      'hub.kicker': 'ペット図鑑',
      'hub.body':
        '<strong>Desktop Pet Hub</strong> は 7 つのサイトから集めた <strong>12,000+</strong> 匹の Codex デスクトップペットを検索・ソースやカテゴリで絞り込み・リンクをコピーしてここから取り込めます。',
      'hub.cta': 'Pet Hub を見る ↗',
      'hero.pet.alt': 'DeepSeek ペットの 8 状態アニメーション（スプライトシートを直接再生）',
      'hero.pet.controls': 'ペットの動きを切り替え',
      'hero.pet.cap': '右側は DeepSeek ペットのスプライトシートをそのまま再生しています。下の 8 状態をクリックするとループ再生、クリックしない場合は数秒ごとにランダムで 1 つ演じます。',
      'hero.pet.auto': '自動ランダム',
      'hero.pet.auto.status': '自動ランダム再生中',
      'hero.pet.playing': '再生中：',
      'hero.pet.idle': '待機',
      'hero.pet.running-right': '右へ走る',
      'hero.pet.running-left': '左へ走る',
      'hero.pet.waving': '手を振る',
      'hero.pet.jumping': 'ジャンプ',
      'hero.pet.failed': '失敗',
      'hero.pet.waiting': '待つ',
      'hero.pet.running': '作業中',
      'hero.pet.review': 'レビュー',
      'features.title': 'できること',
      'f.atlas.title': '🖼 Codex Pet の図集',
      'f.atlas.body':
        'Codex Pet の 8 列スプライトシートをそのまま読みます（v1 / v2 対応）。行ごとに待機・\n' +
        '手を振る・ジャンプ・走る・待つ・レビュー・失敗・見つめるアニメーションを再生し、\n' +
        'フレームはキャッシュするので切り替えても引っかかりません。',
      'f.skill.title': '🧩 自分のペットを作る',
      'f.skill.body':
        'Desktop Pet Skill（Pi Agent / Workbuddy 対応の Codex Pet 生成 skill）と組み合わせれば、キャラクターの説明や参考画像から決定的なパイプラインで 8×9 スプライトシートと pet.json を作り、取り込んでデスクトップに置けます。',
      'f.skill.cta': 'Desktop Pet Skill ↗',
      'f.desktop.title': '🖱 デスクトップに居つく',
      'f.desktop.body':
        '枠なし透明ウィンドウ、最前面（ペットの右クリックメニュー / トレイメニューから直接切り替え可能）、マウス透過。ドラッグで移動、クリックで手を振る、\n' +
        'ダブルクリックで跳ねる、ホイールで拡大縮小。斜めにもひとりで散歩し、歩くときは\n' +
        '進行方向へ傾いて揺れ、ドラッグ中は横方向の速さに合わせて傾きます。場所はいつでも覚えています。',
      'f.tray.title': '🧺 トレイと設定画面',
      'f.tray.body':
        'トレイをクリックで表示 / 非表示、右クリックでペット切り替え・最前面の切り替え・現在のペットのフォルダーを開く・設定・位置リセット・終了。\n' +
        '設定画面は 6 つのタブ（ペット・ランキング・マーケット・基本・連携・情報）で、すべての設定は変更するとすぐ反映・保存されます（OK / キャンセルボタンはありません）。\n' +
        'ペット名 / 説明を編集すると自動で pet.json に書き戻され、「ペット」タブから選択中のペットのフォルダーを開けます。ペット一覧はクリックでプレビュー、ダブルクリックでデスクトップのペットを切り替え、各行の右端にあるピンアイコンで先頭に固定できます（最前面表示は「基本」タブ）。',
      'f.market.title': '🛒 8 サイトからワンクリック取り込み',
      'f.market.body':
        'マーケットタブに Pets Codex、Codex Pets、CodexPets、CodexPets.net、Codex Pets.org、CodexPets.app、Coding Pets、PetDex の 8 サイト（本物の favicon つき）を\n' +
        '並べています。カードを押すとサイトが開き、リンクを貼れば取り込めます。取り込んだペットは\n' +
        'すぐに現在のペットになります。',
      'f.say.title': '💬 ほかのプログラムに喋らせる',
      'f.say.body':
        'ローカル HTTP API 内蔵（127.0.0.1 のみ、access token は任意）。ビルド完了、ダウンロード終了、\n' +
        'ポモドーロの時間切れ——どれもペットの頭上に一言出せます。設定画面「連携 → メッセージキュー」を\n' +
        'オンにすると、1 件ずつ順番に表示して上書きしません。',
      'f.action.title': '🎬 動かすこともできる',
      'f.action.body':
        '<code>/action</code> は手を振る・ジャンプ・走る・待つ・レビュー・失敗・見つめるに対応し、\n' +
        '<code>loop</code> で繰り返しも可能。動作名は別名も受け付けるので、アドレスバーから直接試せます。\n' +
        '設定画面「連携 → アクション」ならコマンド不要：動作を選んで押すだけで実行され、\n' +
        '対応する curl もその場に表示されます。',
      'f.zip.title': '📦 .zip の取り込み / 書き出し',
      'f.zip.body':
        'フォルダー、.zip、サイトのリンクの 3 通りで取り込めます。書き出した zip には図集と pet.json が\n' +
        '入っているので、別のマシンで取り込めば同じペットを再現できます。重複は図集の指紋で判定します。',
      'f.i18n.title': '🌐 5 言語のインターフェース',
      'f.i18n.body':
        '简体中文 / 繁體中文 / English / 日本語 / Español。既定ではシステムに従い、設定画面\n' +
        '「基本 → 表示言語」またはトレイメニューの「表示言語」から直接切り替えられます。\n' +
        '切り替えるとトレイメニュー・右クリックメニュー・ツールチップがすぐ切り替わり、\n' +
        '再起動は不要です。',
      'f.robust.title': '🧰 荒天でも動く',
      'f.robust.body':
        '設定が壊れれば既定値に戻し、図集が壊れれば現在のペットを維持し、ペットが 1 匹もなければ\n' +
        '内蔵の「小团子」を使います。握りつぶした例外はすべてスタック付きで <code>logs/</code> に残ります。',
      'shots.title': 'スクリーンショット',
      'shots.sub': '設定画面の 6 つのタブ。変更はすべてすぐ反映・保存されます——サイズ変更・色変更・言語切り替えもその場で適用。名前 / 説明も「ペット」タブで直接編集でき、ペット一覧はクリックでプレビュー・ダブルクリックでデスクトップのペットを切り替え、各行の右端のピンで先頭固定もできます（OK / キャンセルボタンはありません）。',
      'shot.pets': '<strong>ペット</strong>：一覧（各行右端のピンで先頭固定、クリックでプレビュー / ダブルクリックで切り替え）、編集できる名前 / 説明、色付き状態タグ付きプレビュー、取り込み / 書き出し / 保存先を開く',
      'shot.leaderboard': '<strong>ランキング</strong>：ペットごとの累計表示時間を長い順に表示',
      'shot.market': '<strong>マーケット</strong>：8 つのペットサイトのカード、押すとサイトが開く',
      'shot.basic': '<strong>基本</strong>：サイズ（±1 px）、最前面表示、散歩 / マウス透過、ログイン時に自動起動、更新プロキシ',
      'shot.interaction':
        '<strong>連携</strong>：API のポートと token、メッセージキュー、吹き出しの表示時間 / 色 / 不透明度、動作を選んで即実行 + curl 生成',
      'shot.info': '<strong>情報</strong>：バージョン、プロジェクト URL、Issue、ログの場所',
      'dl.title': 'ダウンロード',
      'dl.sub': 'インストール不要の単一ファイル。解凍して実行するだけ（macOS / Linux は初回に許可が必要な場合があります）。',
      'dl.win.body': '解凍すると <code>DesktopPet.exe</code>。ダブルクリックで起動し、設定からログイン時の自動起動も選べます。',
      'dl.win.btn': 'windows-x86_64 をダウンロード ↗',
      'dl.mac.body':
        '解凍すると <code>DesktopPet</code> / <code>DesktopPet.app</code>。署名なしのため初回は\n' +
        '「右クリック → 開く」、または <code>xattr -dr com.apple.quarantine DesktopPet</code> を実行してください。',
      'dl.mac.btn': 'macos-arm64 をダウンロード ↗',
      'dl.linux.body': '解凍して <code>chmod +x DesktopPet</code> してから実行。xcb / OpenGL 系のライブラリが必要です。',
      'dl.linux.btn': 'linux-x86_64 をダウンロード ↗',
      'dl.foot':
        'すべてのバージョンは <a href="https://github.com/freewu/desktop-pet/releases">GitHub Releases</a> に。\n' +
        '各プラットフォームの成果物は、その OS 上の PyInstaller でビルドしています（クロスビルド不可）。',
      'dl.source.title': 'ソースから実行',
      'api.title': 'ローカル API',
      'api.sub':
        '設定画面「連携」でローカル API を有効にすると、ペットは <code>127.0.0.1:8765</code> で待ち受けます。\n' +
        'ほかのプログラムから喋らせたり動かしたりできます。待ち受けはローカルのみ、access token は任意。\n' +
        'リクエストは ≤ 8 KB、1 件のテキストは ≤ 500 文字（超えると切り詰めて省略記号を付けます）。',
      'api.endpoints': 'エンドポイント一覧',
      'th.endpoint': 'エンドポイント',
      'th.purpose': '役割',
      'th.detail': '詳細',
      'api.say.purpose': '頭上に一言出す',
      'api.say.detail': '別名 <code>/</code>、<code>/bubble</code>。プレーンテキストの body も可、クリックできるリンクを 1 行付けられます',
      'api.action.purpose': '動作をさせる',
      'api.action.detail': 'body に <code>action</code> と任意の <code>loop</code>',
      'api.getaction.purpose': '動作をさせる（アドレスバー / webhook 向け）',
      'api.health.purpose': '生死確認、token 不要',
      'api.health.detail': '別名 <code>/status</code>。バージョン、エンドポイント、利用可能な動作を返す',
      'api.auth': '認証：token の渡し方',
      'api.auth.body':
        'token が空なら検証なし（ローカル専用なので普段はこれで十分）。設定したら必ず付けます。\n' +
        '2 通りの書き方は等価で、サーバー側は <code>hmac.compare_digest</code> で比較するため、\n' +
        '長さの違いで早期リターンすることはありません。',
      'api.say.title': '<code>POST /say</code> · 一言喋らせる',
      'th.field': 'フィールド',
      'th.desc': '説明',
      'api.field.text': '喋る内容（<code>message</code> / <code>msg</code> / <code>say</code> も可）',
      'api.field.seconds': '表示秒数 1–120（<code>duration</code> も可）。省略時は設定画面の「表示時間」',
      'api.field.color': '吹き出しの背景色（<code>background</code> / <code>bg</code> も可）。省略時は設定値',
      'api.field.opacity': '不透明度：<code>60</code> も <code>0.6</code> も 60%、範囲 30–100。省略時は設定値',
      'api.field.type': 'メッセージ種別：<code>text</code>（既定）または <code>link</code>。 <code>link</code> なら下の URL が必須',
      'api.field.link': 'リンク先（<code>link</code> / <code>href</code> も可）：<code>http</code> / <code>https</code> / <code>mailto</code> のみ、それ以外は 400',
      'api.field.linkText': 'リンク行に出す文字（<code>label</code> も可）。省略すると URL をそのまま表示',
      'api.field.linkColor': 'リンク行の色（<code>linkColor</code> も可）。省略すると気泡の背景色に合わせて濃紺 / 薄青を自動選択、不正値は 400',
      'api.say.note':
        'テキスト・色・不透明度は「その 1 回だけ」有効です。次のメッセージで指定しなければ設定画面の\n' +
        '既定値に戻ります。設定画面「連携 → メッセージキュー」をオンにするとキューに入り 1 件ずつ表示、\n' +
        'オフなら即座に今の吹き出しを置き換えます。ペットが非表示のときのメッセージは破棄され（ログのみ）、\n' +
        'あとでまとめて出ることはありません。',
      'api.say.linknote':
        'リンク付きメッセージでは本文の下に下線付きのリンク行が増え、クリックで既定のブラウザが開きます\n' +
        '（<code>http</code> / <code>https</code> / <code>mailto</code> のみ、それ以外は 400 <code>invalid link</code>）。\n' +
        'その行を押せるようにするため、この吹き出しは一時的にマウスを掴みます（他の場所をクリックしても何も\n' +
        '起きません）。通常のテキストメッセージは今まで通り完全にマウス透過です。',
      'api.action.title': '<code>POST /action</code> · 動作をさせる',
      'api.action.names':
        '動作：<code>idle</code>、<code>waving</code>、<code>jumping</code>、<code>running</code>、\n' +
        '<code>running-left</code>、<code>running-right</code>、<code>waiting</code>、\n' +
        '<code>review</code>、<code>failed</code>、<code>look-a</code>、<code>look-b</code>\n' +
        '（最後の 2 つは v2 図集が必要）。<code>wave</code> / <code>jump</code> / <code>fail</code> /\n' +
        '<code>think</code> などの別名や、中国語の 挥手 / 跳跃 / 失败 / 思考 も使えます。大文字小文字、\n' +
        '<code>_</code> と <code>-</code> は正規化されます。',
      'api.action.missing':
        '図集にその行がない場合（v1 のペットには <code>look-a</code> / <code>look-b</code> がない）でも\n' +
        'API は<strong>200 を返します</strong>。再生しないだけです——「ペットのバージョン」を API の\n' +
        'エラーとして漏らさないためです。<code>loop</code> は <code>repeat</code> / <code>forever</code>\n' +
        'も受け付け、値は <code>true</code> / <code>1</code> / <code>on</code> を真として扱います。',
      'api.errors.title': 'レスポンスとエラーコード',
      'th.status': 'ステータス',
      'th.when': 'いつ',
      'api.err.200': '受け取り、メインスレッドに渡した',
      'api.err.200.body': '<code>{"ok": true}</code>。動作の場合は <code>action</code> / <code>loop</code> を返す',
      'api.err.400':
        '<code>empty text</code> / <code>invalid json</code> /\n' +
        '          <code>invalid color</code> / <code>unknown action</code>',
      'api.err.400.body': '動作名が不明なときは、利用可能な動作の一覧を付けます',
      'api.err.401': 'token が違う、または未指定',
      'api.err.404': 'パスが存在しない',
      'api.err.413': 'ボディが 8 KB 超',
      'api.err.413.body': '先に body を読み切ってから返すので、クライアントに接続リセットは見えません',
      'api.snippets': 'そのまま使えるスニペット',
      'api.no-cli':
        'コマンドを打たなくても大丈夫：設定画面「連携 → アクション」で動作を選び、「ループ」の有無を決めて\n' +
        'ボタンを押せばその場で実行され、隣の curl はボタンと完全に等価です（ポート / token も設定画面の値に従います）。',
      'api.cors':
        'この API は CORS ヘッダーを返さないため、<b>Web ページからの fetch は通りません</b>\n' +
        '（任意のページにペットをいじられないための意図的な仕様）。サーバースクリプト、CI、\n' +
        'コマンドラインツールは影響を受けません。ブラウザーからは <code>GET /action</code> を直接叩くまでです。',
      'api.health.title': '<code>GET /health</code> · API は生きているか',
      'src.title': 'ペットはどこから',
      'src.sub': 'プラグイン方式の取り込み：サイトごとに <code>PetSource</code> サブクラスが 1 つ。リンクを貼ればペットが家に来ます。',
      'src.foot':
        '図集が入ったフォルダーをそのまま取り込み先に置く、または <code>.zip</code> をダブルクリックして\n' +
        '取り込むこともできます。ペットの検索順：取り込み済み → <code>$CODEX_HOME/pets</code> →\n' +
        '<code>~/.petdex/pets</code> → リポジトリの <code>pets/</code> → カスタムフォルダー。',
      'faq.title': 'よくある質問',
      'faq.q1': 'ペットがマウスを塞いで、ほかのものが押せない',
      'faq.a1':
        '設定画面「基本」で「マウス透過」をオンにすると、ペットはクリックを受けなくなります。\n' +
        '操作を取り戻したいときはオフにするか、トレイの右クリックメニュー / 設定画面から操作してください。',
      'faq.q2': 'ペットを画面外にドラッグしてしまった',
      'faq.a2':
        'トレイ右クリック →「ペットの位置をリセット」、または設定画面でいずれかの設定を変更する（すぐ反映されます）と画面内に戻ります。\n' +
        'サブモニターを外した、解像度を変えたときも同じ方法で復帰します（表示時とペット切り替え時には\n' +
        '毎回、画面内に収まるよう補正しています）。',
      'faq.q3': 'ペットを変えたら、デスクトップから何も消えた',
      'faq.a3':
        '対策済みです：新しいペットの読み込みに失敗した場合や、図集全体が透明（切り出し位置の誤り、\n' +
        '空の行）の場合は、現在のペットを保持してメッセージを出します。デスクトップが空白になることは\n' +
        'ありません。万一起きたら <code>logs/</code> の最新ログに、スタック付きの原因が残っています。',
      'faq.q4': '同じペットを 2 回取り込むと 2 つになる？',
      'faq.a4':
        'なりません。「同じペットか」はディレクトリ名ではなくスプライトシートの内容指紋（sha256）で\n' +
        '判定します。内容が同じなら既存の項目を再利用し（「すでにライブラリにあります」）、\n' +
        'id が同じで内容が変わったときだけ上書き更新します。',
      'faq.q5': 'API は有効だが、ほかのマシン / Web ページから繋がらない',
      'faq.a5':
        '仕様です：<code>127.0.0.1</code> にのみバインドし、CORS ヘッダーも返さないため、\n' +
        'Web ページからの <code>fetch</code> はブラウザーに遮られます。LAN から使いたい場合は\n' +
        '自分でリバースプロキシを置いてください。ブラウザーからは <code>GET /action</code> だけ叩けます。',
      'faq.q6': 'API が起動しない / ポートが埋まっている',
      'faq.a6':
        '設定画面「連携」でポートを変えてください（1024–65535、既定 8765）。ポート競合は設定画面に\n' +
        '表示されるだけで、ペット本体の動作には影響しません。ポート 0 にすると API は無効です。',
      'faq.q7': 'ログイン時に自動起動できる？',
      'faq.a7':
        'Windows は可能で、チェックすると <code>HKCU\\...\\Run</code> に書き込みます。macOS / Linux は\n' +
        '現状ログイン項目を書き込まないので、「ログイン項目」や systemd の user unit に自分で追加してください。',
      'faq.q8': 'macOS で「開発元を確認できないため開けません」と出る',
      'faq.a8': '右クリック →「開く」を 1 回。または <code>xattr -dr com.apple.quarantine DesktopPet</code>。',
      'faq.q9': 'Linux で起動時に xcb 関連のエラーが出る',
      'faq.a9':
        'グラフィックライブラリが不足しています。次を入れてください：\n' +
        '    <code>sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1</code>。',
      'faq.q10': 'トレイアイコンが出ない',
      'faq.a10':
        'デスクトップ環境によってはシステムトレイがありません（拡張機能が未導入の場合も）。その場合、\n' +
        'ペットのウィンドウを閉じるとアプリが終了するので、プロセスが残りません。ペットを右クリックして\n' +
        '設定画面を開くこともできます。',
      'faq.q11': '設定・ペット・ログはどこ？',
      'faq.a11':
        '設定はシステムの設定ディレクトリ配下の <code>DesktopPet</code>\n' +
        '    （Windows は <code>%APPDATA%\\DesktopPet\\DesktopPet</code>）で、\n' +
        '    <code>DESKTOP_PET_HOME</code> で上書きできます。設定が壊れても既定値に戻るだけで落ちません。\n' +
        '    ログは実行ディレクトリの <code>logs/&lt;日付&gt;.log</code>（<code>DESKTOP_PET_LOG_DIR</code> で変更可）で、\n' +
        '    捕捉されなかった例外（スレッド内も含む）はスタック付きで残ります。',
      'faq.q12': '自分でペットを描ける？ 配布は？',
      'faq.a12':
        'Codex Pet 形式の 8 列スプライトシート（1 マス 192×208、9 行 = v1、11 行 = v2）と\n' +
        '    <code>pet.json</code> を用意し、「取り込む → フォルダーから」で追加してください。\n' +
        '    「.zip で書き出す」で人に渡せ、受け取った側が取り込めば同じペットを再現できます。\n' +
        '    重複判定は内容の指紋なので、ファイル名が雑でも二重に登録されません。',
      'faq.q13': '一度に何匹も取り込める？',
      'faq.a13':
        '現状は 1 回に 1 匹（フォルダー / 単一の .zip / 1 本のリンク）。リンク取り込みは 8 サイト対応で、\n' +
        '    サイトを増やすのは <code>PetSource</code> サブクラスを書くだけ、UI の変更は不要です。',
      'faq.q14': '公式サイトのダーク / ライトはどう切り替える？',
      'faq.a14':
        '上部バー右の太陽 / 月アイコンのボタンでライトとダークを切り替えられ、選択はこの端末に記憶されます。\n' +
        '    初回表示はシステムの配色に合わせて初期化されます。スクリーンショットはライトで撮っているので、ライトが一番近い見た目です。',
      'foot.source': 'ソース',
      'foot.releases': 'リリース',
      'foot.issues': '問題を報告',
      'foot.skill': 'ペット生成 Skill',
      'foot.license': 'MIT ライセンス',
      'foot.fine':
        'ペット素材の著作権は各サイトの原作者に帰属します。本プロジェクトは再生と取り込みのみを担います。\n    右上でライト / ダーク配色を切り替えられます。',
      'lightbox.close': '閉じる',
      'ui.copy': 'コピー',
      'ui.copied': 'コピーしました',
      'ui.copyfail': 'コピー失敗',
      'meta.title': 'デスクトップペット · Codex Pet のデスクトップ相棒',
      'meta.description':
        'デスクトップに歩き回るペットを。Codex Pet の図集、トレイからの切り替え、マーケットからのワンクリック取り込み、喋らせたり動かしたりできるローカル HTTP API。Desktop Pet Hub では 12,000 匹以上のペットを検索できます。Windows / macOS / Linux 対応の単一ファイル。',
      'meta.ogTitle': 'デスクトップペット',
      'meta.ogDescription':
        'デスクトップに Codex Pet を：ドラッグ、散歩、トレイからの切り替え、マーケットからの取り込み、ローカル API での操作。Desktop Pet Hub で 12,000 匹以上を検索。',
    },
    es: {
      'nav.features': 'Funciones',
      'nav.shots': 'Capturas',
      'nav.download': 'Descargar',
      'nav.api': 'API local',
      'nav.faq': 'Preguntas',
      'theme.toLight': 'Cambiar al modo claro',
      'theme.toDark': 'Cambiar al modo oscuro',
      'hero.title': 'Ten en el escritorio<br><em>una mascota que camina</em>',
      'hero.lead':
        'Una mascota de escritorio hecha con Python + PySide6. Reproduce las animaciones de espera,\n' +
        'saludo, salto y carrera de una hoja de sprites de Codex Pet: ventana sin bordes y\n' +
        'transparente, siempre encima, paso del ratón, pasea sola y la bandeja cambia de mascota\n' +
        'con un clic. Incluye una API HTTP local para que otros programas le hagan hablar o moverse.',
      'hero.cta.download': 'Descargar',
      'hero.cta.api': 'Cómo usar la API',
      'hero.cta.source': 'Código ↗',
      'hero.badge1': 'Un solo archivo · sin instalación',
      'hero.badge2': 'Sin Python',
      'hero.badge3': 'Licencia MIT',
      'hero.badge4': 'Funciona sin conexión',
      'hub.kicker': 'Galería de mascotas',
      'hub.body':
        '<strong>Desktop Pet Hub</strong> reúne <strong>más de 12.000</strong> mascotas de escritorio Codex de siete sitios: busca, filtra por fuente o categoría y copia un enlace para importarla aquí.',
      'hub.cta': 'Explorar Pet Hub ↗',
      'hero.pet.alt': 'Animación de la mascota DeepSeek en sus 8 estados, reproducida directamente de la hoja de sprites',
      'hero.pet.controls': 'Cambiar la acción de la mascota',
      'hero.pet.cap': 'La mascota DeepSeek se dibuja directamente de su hoja de sprites: pulsa uno de los 8 estados para repetirlo; si no pulsas nada, elige uno al azar cada pocos segundos.',
      'hero.pet.auto': 'Aleatorio automático',
      'hero.pet.auto.status': 'Reproduciendo estados al azar',
      'hero.pet.playing': 'Reproduciendo: ',
      'hero.pet.idle': 'En espera',
      'hero.pet.running-right': 'Correr a la derecha',
      'hero.pet.running-left': 'Correr a la izquierda',
      'hero.pet.waving': 'Saludar',
      'hero.pet.jumping': 'Saltar',
      'hero.pet.failed': 'Fallo',
      'hero.pet.waiting': 'Esperar',
      'hero.pet.running': 'Ocupada',
      'hero.pet.review': 'Revisar',
      'features.title': 'Qué hace',
      'f.atlas.title': '🖼 Hojas de Codex Pet',
      'f.atlas.body':
        'Lee directamente las hojas de 8 columnas de Codex Pet (v1 y v2). Cada fila es una animación:\n' +
        'espera, saludo, salto, carrera, espera activa, revisión, fallo y mirar alrededor. Los\n' +
        'fotogramas se cachean, así que cambiar de animación nunca se atasca.',
      'f.skill.title': '🧩 Genera tu propia mascota',
      'f.skill.body':
        'Combínalo con Desktop Pet Skill, un skill de generación de Codex Pet para Pi Agent / Workbuddy: convierte una descripción de personaje o imágenes de referencia en una hoja de sprites 8×9 y pet.json mediante una tubería determinista, e impórtala para tenerla en el escritorio.',
      'f.skill.cta': 'Desktop Pet Skill ↗',
      'f.desktop.title': '🖱 Vive en tu escritorio',
      'f.desktop.body':
        'Ventana sin bordes y transparente, siempre encima (se alterna desde el menú contextual de la mascota o la bandeja), paso del ratón; arrastra para moverla,\n' +
        'clic para que salude, doble clic para que salte, rueda para cambiar el tamaño. También pasea\n' +
        'sola en diagonal, inclinándose hacia donde camina y con el ratón al arrastrarla, y recuerda\n' +
        'dónde estaba.',
      'f.tray.title': '🧺 Bandeja y ajustes',
      'f.tray.body':
        'Clic en la bandeja para mostrar u ocultar; clic derecho para cambiar de mascota, alternar\n' +
        'siempre encima, abrir la carpeta de la mascota actual, abrir los ajustes, restablecer la\n' +
        'posición o salir. Los ajustes tienen seis pestañas — mascotas, clasificación, mercado,\n' +
        'general, interacción e información — y todo cambio se aplica y guarda al instante (sin\n' +
        'botones Aceptar / Cancelar); al editar el nombre / la descripción se escriben en pet.json\n' +
        'automáticamente, la pestaña Mascotas también abre la carpeta de la mascota seleccionada, y la\n' +
        'lista previsualiza con un clic, cambia la mascota del escritorio con doble clic y tiene un\n' +
        'alfiler a la derecha de cada fila para fijar favoritas arriba (siempre encima está en la pestaña General).',
      'f.market.title': '🛒 Importación en un clic desde ocho sitios',
      'f.market.body':
        'La pestaña de mercado lista Pets Codex, Codex Pets, CodexPets, CodexPets.net, Codex Pets.org, CodexPets.app, Coding Pets y PetDex (con su\n' +
        'favicon real). Haz clic en una tarjeta para abrir el sitio y pega un enlace para importar; la\n' +
        'nueva mascota pasa a ser la actual al momento.',
      'f.say.title': '💬 Deja que otros programas hablen',
      'f.say.body':
        'API HTTP local incluida (solo en 127.0.0.1, access token opcional): cuando termina una\n' +
        'compilación, una descarga o suena el temporizador, la mascota muestra una burbuja; activa la cola de mensajes en Ajustes → Interacción para mostrarlos uno a uno.',
      'f.action.title': '🎬 También la haces moverse',
      'f.action.body':
        '<code>/action</code> cubre saludo, salto, carrera, espera, revisión, fallo y mirar alrededor,\n' +
        'y admite <code>loop</code>; los nombres aceptan alias, así que puedes probarlos desde la barra\n' +
        'de direcciones. En los ajustes («Interacción → Acción») no hace falta ningún comando: eliges\n' +
        'una acción, pulsas y el curl equivalente aparece al lado.',
      'f.zip.title': '📦 Importar y exportar .zip',
      'f.zip.body':
        'Tres formas de importar: carpeta, .zip o enlace de un sitio. El zip exportado lleva la hoja y\n' +
        'pet.json, así que al importarlo en otra máquina se reproduce la misma mascota. Las\n' +
        'importaciones repetidas se deduplican por la huella de la hoja de sprites.',
      'f.i18n.title': '🌐 Cinco idiomas de interfaz',
      'f.i18n.body':
        '简体中文 / 繁體中文 / English / 日本語 / Español, siguiendo el sistema por defecto y\n' +
        'seleccionable en «General → Idioma» o directamente en el submenú «Idioma» de la\n' +
        'bandeja. El menú de la bandeja, el menú contextual y el tooltip cambian de idioma al\n' +
        'momento, sin reiniciar.',
      'f.robust.title': '🧰 Aguanta el mal tiempo',
      'f.robust.body':
        'Si la configuración está rota vuelve a los valores por defecto, si la hoja está rota mantiene\n' +
        'la mascota actual y si no hay ninguna usa la integrada 「小团子」. Toda excepción silenciada se\n' +
        'registra con su traza en <code>logs/</code>.',
      'shots.title': 'Capturas',
      'shots.sub': 'Seis pestañas de ajustes donde todo cambio se aplica y guarda al instante: tamaño, colores e idioma se aplican al momento; el nombre / la descripción se editan en la pestaña Mascotas, un clic previsualiza y el doble clic cambia la mascota de la lista, y el alfiler a la derecha de cada fila mantiene las favoritas arriba, sin botones Aceptar / Cancelar.',
      'shot.pets': '<strong>Mascotas</strong>: lista (alfiler al final de cada fila para fijar arriba, clic para previsualizar / doble clic para cambiar), nombre / descripción editables, previsualización con etiquetas de estado de colores, importar / exportar / abrir carpeta',
      'shot.leaderboard': '<strong>Clasificación</strong>: tiempo acumulado de visualización de cada mascota, de mayor a menor',
      'shot.market': '<strong>Mercado</strong>: tarjetas de los ocho sitios, un clic para abrirlos',
      'shot.basic': '<strong>General</strong>: tamaño (±1 px), siempre encima, pasear / paso del ratón, inicio automático, proxy de actualizaciones',
      'shot.interaction':
        '<strong>Interacción</strong>: puerto y token de la API, cola de mensajes, duración / color / opacidad de la burbuja, elige una acción para ejecutarla y obtener el curl',
      'shot.info': '<strong>Información</strong>: versión, URL del proyecto, incidencias, ruta de los registros',
      'dl.title': 'Descargar',
      'dl.sub': 'Un único archivo portable: descomprime y ejecuta (en macOS / Linux puede pedir permiso la primera vez).',
      'dl.win.body': 'Al descomprimir obtienes <code>DesktopPet.exe</code>, haz doble clic para ejecutarlo; puedes marcar el inicio automático en los ajustes.',
      'dl.win.btn': 'Descargar windows-x86_64 ↗',
      'dl.mac.body':
        'Al descomprimir obtienes <code>DesktopPet</code> / <code>DesktopPet.app</code>. Sin firmar: la\n' +
        'primera vez hay que hacer 「clic derecho → Abrir」, o ejecutar <code>xattr -dr com.apple.quarantine DesktopPet</code>.',
      'dl.mac.btn': 'Descargar macos-arm64 ↗',
      'dl.linux.body': 'Descomprime, ejecuta <code>chmod +x DesktopPet</code> y arráncalo; hacen falta las librerías de xcb / OpenGL.',
      'dl.linux.btn': 'Descargar linux-x86_64 ↗',
      'dl.foot':
        'Todas las versiones en <a href="https://github.com/freewu/desktop-pet/releases">GitHub Releases</a>;\n' +
        'cada plataforma se compila con PyInstaller en su propio sistema (no hay compilación cruzada).',
      'dl.source.title': 'Ejecutar desde el código',
      'api.title': 'API local',
      'api.sub':
        'Si activas la API en «Interacción», la mascota escucha en <code>127.0.0.1:8765</code> para que\n' +
        'otros programas la hagan hablar o actuar. Solo local, con access token opcional; el cuerpo de la\n' +
        'petición ≤ 8 KB y ≤ 500 caracteres por mensaje (lo que sobre se recorta con puntos suspensivos).',
      'api.endpoints': 'Endpoints',
      'th.endpoint': 'Endpoint',
      'th.purpose': 'Para qué sirve',
      'th.detail': 'Detalles',
      'api.say.purpose': 'Muestra una frase sobre la mascota',
      'api.say.detail': 'Alias <code>/</code> y <code>/bubble</code>; también acepta texto plano; puede llevar un enlace pulsable',
      'api.action.purpose': 'Ejecuta una acción',
      'api.action.detail': 'El cuerpo lleva <code>action</code> y, opcionalmente, <code>loop</code>',
      'api.getaction.purpose': 'Ejecuta una acción (cómodo para la barra de direcciones o webhooks)',
      'api.health.purpose': 'Comprobar que está viva, sin token',
      'api.health.detail': 'Alias <code>/status</code>; devuelve versión, endpoints y acciones disponibles',
      'api.auth': 'Autenticación: cómo enviar el token',
      'api.auth.body':
        'Token vacío = sin comprobación (suficiente para uso local); si lo pones, hay que enviarlo siempre.\n' +
        'Las dos formas son equivalentes y se comparan con <code>hmac.compare_digest</code>, así que la\n' +
        'longitud nunca se filtra en un retorno temprano.',
      'api.say.title': '<code>POST /say</code> · haz que diga algo',
      'th.field': 'Campo',
      'th.desc': 'Significado',
      'api.field.text': 'Qué decir (también valen <code>message</code> / <code>msg</code> / <code>say</code>)',
      'api.field.seconds': 'Segundos en pantalla, 1–120 (también <code>duration</code>); por defecto, lo de los ajustes',
      'api.field.color': 'Fondo de la burbuja (también <code>background</code> / <code>bg</code>); por defecto, lo de los ajustes',
      'api.field.opacity': 'Opacidad: <code>60</code> o <code>0.6</code> significan 60%, rango 30–100; por defecto, lo de los ajustes',
      'api.field.type': 'Tipo de mensaje: <code>text</code> (por defecto) o <code>link</code>; <code>link</code> exige la URL de abajo',
      'api.field.link': 'Destino del enlace (también <code>link</code> / <code>href</code>): solo <code>http</code> / <code>https</code> / <code>mailto</code>, el resto devuelve 400',
      'api.field.linkText': 'Texto de la línea del enlace (también <code>label</code>); por defecto, la propia URL',
      'api.field.linkColor': 'Color de la línea del enlace (también <code>linkColor</code>); por defecto se elige un azul oscuro o claro según el fondo del globo, 400 si es inválido',
      'api.say.note':
        'Texto, color y opacidad valen solo para esa burbuja: el siguiente mensaje sin ellos vuelve a los\n' +
        'valores de los ajustes. Con la cola de mensajes activada en Ajustes → Interacción, los mensajes\n' +
        'esperan en cola y se muestran uno a uno; desactivada, cada mensaje sustituye al instante la burbuja.\n' +
        'Si la mascota está oculta, los mensajes se descartan (solo se registran), no se acumulan para luego.',
      'api.say.linknote':
        'Un mensaje con enlace añade una línea subrayada bajo el texto; al pulsarla se abre el navegador del\n' +
        'sistema (solo http / https / mailto, el resto es un 400 <code>invalid link</code>). Para que esa línea se\n' +
        'pueda pulsar, esta burbuja toma el ratón un momento: pulsar en otro sitio no hace nada; los mensajes de\n' +
        'texto siguen siendo totalmente transparentes al ratón.',
      'api.action.title': '<code>POST /action</code> · haz que actúe',
      'api.action.names':
        'Acciones: <code>idle</code>, <code>waving</code>, <code>jumping</code>, <code>running</code>,\n' +
        '<code>running-left</code>, <code>running-right</code>, <code>waiting</code>,\n' +
        '<code>review</code>, <code>failed</code>, <code>look-a</code>, <code>look-b</code>\n' +
        '(las dos últimas necesitan una hoja v2). También funcionan alias como <code>wave</code> /\n' +
        '<code>jump</code> / <code>fail</code> / <code>think</code> y los nombres chinos 挥手 / 跳跃 /\n' +
        '失败 / 思考; mayúsculas, <code>_</code> y <code>-</code> se normalizan.',
      'api.action.missing':
        'Si la hoja no tiene esa fila (las mascotas v1 no tienen <code>look-a</code> / <code>look-b</code>)\n' +
        'la API <strong>sigue devolviendo 200</strong>, simplemente no reproduce: la versión de la mascota\n' +
        'nunca se filtra como error de la API. <code>loop</code> también acepta <code>repeat</code> /\n' +
        '<code>forever</code>, y <code>true</code> / <code>1</code> / <code>on</code> cuentan como verdadero.',
      'api.errors.title': 'Respuestas y códigos de error',
      'th.status': 'Estado',
      'th.when': 'Cuándo',
      'api.err.200': 'Recibido y enviado al hilo principal',
      'api.err.200.body': '<code>{"ok": true}</code>; las acciones devuelven <code>action</code> / <code>loop</code>',
      'api.err.400':
        '<code>empty text</code> / <code>invalid json</code> /\n' +
        '          <code>invalid color</code> / <code>unknown action</code>',
      'api.err.400.body': 'Si la acción no se reconoce, el cuerpo lista todas las disponibles',
      'api.err.401': 'Token incorrecto o ausente',
      'api.err.404': 'Ruta desconocida',
      'api.err.413': 'Cuerpo &gt; 8 KB',
      'api.err.413.body': 'Se vacía el cuerpo antes de responder, así el cliente nunca ve un cierre de conexión',
      'api.snippets': 'Fragmentos listos para copiar',
      'api.no-cli':
        'Sin comandos también vale: en «Interacción → Acción» eliges una acción, marcas o no «bucle» y\n' +
        'pulsas el botón — se ejecuta al momento, y el curl de al lado es exactamente equivalente\n' +
        '(puerto y token siguen los valores de los ajustes).',
      'api.cors':
        'La API no envía cabeceras CORS, así que <b>fetch desde una página web no funciona</b> (a propósito:\n' +
        'ninguna página debe poder molestar a tu mascota). Los scripts de servidor, CI y herramientas de\n' +
        'línea de órdenes no se ven afectados; desde el navegador solo puedes llamar a <code>GET /action</code>.',
      'api.health.title': '<code>GET /health</code> · ¿está viva la API?',
      'src.title': 'De dónde salen las mascotas',
      'src.sub': 'Importación por plugins: una subclase de <code>PetSource</code> por sitio; pega un enlace y la mascota se muda.',
      'src.foot':
        'También puedes dejar una carpeta que ya tenga la hoja en el directorio de importación, o\n' +
        'hacer doble clic en un paquete <code>.zip</code>. Orden de búsqueda: importadas →\n' +
        '<code>$CODEX_HOME/pets</code> → <code>~/.petdex/pets</code> → el <code>pets/</code> del repositorio →\n' +
        'carpetas personalizadas.',
      'faq.title': 'Preguntas frecuentes',
      'faq.q1': 'La mascota tapa el ratón y no puedo pulsar nada',
      'faq.a1':
        'Marca 「paso del ratón」 en «General» y la mascota deja de recibir clics; desmárcalo, o usa el menú\n' +
        'de la bandeja / los ajustes, cuando quieras recuperar el control.',
      'faq.q2': 'He arrastrado la mascota fuera de la vista',
      'faq.a2':
        'Clic derecho en la bandeja → 「Restablecer la posición», o cambia cualquier ajuste en la ventana\n' +
        '(se aplica al instante): la mascota vuelve a la pantalla. Lo mismo tras desconectar un monitor o\n' +
        'cambiar la resolución: al mostrarla o cambiar de mascota siempre se revisan los límites de la pantalla.',
      'faq.q3': 'Cambié de mascota y el escritorio se quedó vacío',
      'faq.a3':
        'Está protegido: si la nueva mascota no carga, o su hoja es totalmente transparente (recorte\n' +
        'incorrecto, filas vacías), se mantiene la mascota actual con un aviso en lugar de dejar el\n' +
        'escritorio en blanco. Si ocurre, mira el registro más reciente en <code>logs/</code> para ver la traza.',
      'faq.q4': '¿Importar dos veces la misma mascota crea dos copias?',
      'faq.a4':
        'No. Se decide por la huella sha256 de la hoja de sprites, no por el nombre de la carpeta: si el\n' +
        'contenido es idéntico se reutiliza la entrada existente (「ya está en la biblioteca」) y solo un\n' +
        'cambio de contenido con el mismo id la actualiza en su sitio.',
      'faq.q5': 'La API está activada pero otras máquinas o páginas no conectan',
      'faq.a5':
        'Es intencionado: solo escucha en <code>127.0.0.1</code> y no envía cabeceras CORS, así que el\n' +
        '<code>fetch</code> desde una página web lo bloquea el navegador. Para acceso en red local pon tu\n' +
        'propio proxy inverso; desde el navegador solo puedes llamar a <code>GET /action</code>.',
      'faq.q6': 'La API no arranca o el puerto está ocupado',
      'faq.a6':
        'Cambia el puerto en «Interacción» (1024–65535, por defecto 8765). Los conflictos de puerto solo se\n' +
        'avisan en los ajustes y nunca rompen la mascota; el puerto 0 desactiva la API.',
      'faq.q7': '¿Puede arrancar con el sistema?',
      'faq.a7':
        'En Windows sí: al marcarlo se escribe <code>HKCU\\...\\Run</code>. macOS / Linux todavía no crean un\n' +
        'elemento de inicio de sesión; añádelo tú a los elementos de inicio o a una unidad de usuario de systemd.',
      'faq.q8': 'macOS dice que no se puede verificar el desarrollador',
      'faq.a8': 'Clic derecho → Abrir una vez, o ejecuta <code>xattr -dr com.apple.quarantine DesktopPet</code>.',
      'faq.q9': 'Al arrancar en Linux aparecen errores de xcb',
      'faq.a9':
        'Faltan librerías gráficas. Instálalas:\n' +
        '    <code>sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1</code>.',
      'faq.q10': 'No aparece el icono de la bandeja',
      'faq.a10':
        'Algunos entornos de escritorio no tienen bandeja del sistema (o falta la extensión). En ese caso,\n' +
        'cerrar la ventana de la mascota cierra la aplicación para no dejar procesos colgados; también puedes\n' +
        'hacer clic derecho en la mascota para abrir los ajustes.',
      'faq.q11': '¿Dónde están la configuración, las mascotas y los registros?',
      'faq.a11':
        'La configuración está en el directorio de configuración del sistema, bajo <code>DesktopPet</code>\n' +
        '    (<code>%APPDATA%\\DesktopPet\\DesktopPet</code> en Windows) y se puede cambiar con\n' +
        '    <code>DESKTOP_PET_HOME</code>; si se corrompe, vuelve a los valores por defecto sin caerse.\n' +
        '    Los registros van a <code>logs/&lt;fecha&gt;.log</code> junto al programa (ajustable con\n' +
        '    <code>DESKTOP_PET_LOG_DIR</code>); las excepciones no capturadas (también en hilos) se guardan con su traza.',
      'faq.q12': '¿Puedo dibujar mi propia mascota y compartirla?',
      'faq.a12':
        'Prepara una hoja de 8 columnas en el formato de Codex Pet (192×208 por celda, 9 filas = v1,\n' +
        '    11 filas = v2) más un <code>pet.json</code> e impórtala desde una carpeta. 「Exportar .zip」\n' +
        '    la empaqueta para otra persona, que al importarla obtendrá la misma mascota. La deduplicación\n' +
        '    usa la huella del contenido, así que un nombre descuidado no crea duplicados.',
      'faq.q13': '¿Puedo importar varias a la vez?',
      'faq.a13':
        'De momento una cada vez (una carpeta / un .zip / un enlace). La importación por enlace cubre ocho\n' +
        '    sitios; añadir otro es escribir una subclase de <code>PetSource</code>, sin tocar la interfaz.',
      'faq.q14': '¿Cómo se cambia el sitio entre oscuro y claro?',
      'faq.a14':
        'El botón del sol / la luna en la barra superior alterna entre claro y oscuro, y la elección se\n' +
        '    guarda en este equipo; la primera visita parte del esquema del sistema. Las capturas están\n' +
        '    hechas en modo claro, así que en claro se parecen más.',
      'foot.source': 'Código',
      'foot.releases': 'Versiones',
      'foot.issues': 'Informar de un problema',
      'foot.skill': 'Skill de generación de mascotas',
      'foot.license': 'Licencia MIT',
      'foot.fine':
        'El arte de las mascotas pertenece a sus autores originales; este proyecto solo lo reproduce e importa.\n    Cambia entre claro y oscuro arriba a la derecha.',
      'lightbox.close': 'Cerrar',
      'ui.copy': 'Copiar',
      'ui.copied': 'Copiado',
      'ui.copyfail': 'Error al copiar',
      'meta.title': 'Mascota de escritorio · compañero Codex Pet',
      'meta.description':
        'Una mascota de escritorio que camina por tu escritorio. Hojas de Codex Pet, cambio desde la bandeja, importación en un clic desde el mercado y una API HTTP local para hacerla hablar o actuar. Explora más de 12.000 mascotas en Desktop Pet Hub; un solo archivo para Windows / macOS / Linux.',
      'meta.ogTitle': 'Mascota de escritorio',
      'meta.ogDescription':
        'Ten una Codex Pet en tu escritorio: arrastra, pasea, cambia desde la bandeja, importa del mercado y controla con la API local; o explora más de 12.000 mascotas en Desktop Pet Hub.',
    },
  };

  var STORAGE_KEY = 'lang';

  // 首次翻译时把简体中文原文（HTML 里写的）记下来：切回 zh_CN 时用它还原。
  // 少了这一步，从英文切回简体就会一直显示英文——英文译文已经把 textContent
  // 改掉了，而 zh_CN 没有译文表（原文即译文），`t()` 返回 null，节点就没人动。
  var ORIGINALS = new WeakMap();

  function originalsOf(node) {
    var store = ORIGINALS.get(node);
    if (!store) {
      store = {};
      ORIGINALS.set(node, store);
    }
    return store;
  }

  function applyText(code, node, key) {
    var store = originalsOf(node);
    if (store.text === undefined) store.text = node.textContent;
    var text = t(code, key);
    var next = text === null ? store.text : text;
    if (node.textContent !== next) node.textContent = next;
  }

  function applyHtml(code, node, key) {
    var store = originalsOf(node);
    if (store.html === undefined) store.html = node.innerHTML;
    var html = t(code, key);
    var next = html === null ? store.html : html;
    if (node.innerHTML !== next) node.innerHTML = next;
  }

  function applyAttr(code, node, key, attr) {
    var store = originalsOf(node);
    if (store[attr] === undefined) store[attr] = node.getAttribute(attr) || '';
    var value = t(code, key);
    node.setAttribute(attr, value === null ? store[attr] : value);
  }

  function normalize(code) {
    var raw = String(code || '').toLowerCase().replace('-', '_');
    if (!raw) return null;
    if (raw.indexOf('zh') === 0) {
      // zh_TW / zh_HK / zh_Hant 一律当繁体，其余简繁不明的一律简体
      if (/_(tw|hk|mo)|hant/.test(raw)) return 'zh_TW';
      return 'zh_CN';
    }
    if (raw.indexOf('en') === 0) return 'en';
    if (raw.indexOf('ja') === 0) return 'ja';
    if (raw.indexOf('es') === 0) return 'es';
    return null;
  }

  function detect() {
    var stored = null;
    try { stored = localStorage.getItem(STORAGE_KEY); } catch (e) { /* 隐私模式 */ }
    var picked = normalize(stored);
    if (picked) return picked;
    var nav = (navigator.languages && navigator.languages[0]) || navigator.language || '';
    // 官方页面的默认语言按「不认识就用英文」处理，比中文更通用
    return normalize(nav) || 'en';
  }

  function t(lang, key) {
    var table = MESSAGES[lang];
    if (table && Object.prototype.hasOwnProperty.call(table, key)) return table[key];
    return null;
  }

  function meta(lang) {
    if (META[lang]) return META[lang];
    var title = t(lang, 'meta.title');
    var description = t(lang, 'meta.description');
    if (!title && !description) return null;
    return {
      title: title,
      description: description,
      ogTitle: t(lang, 'meta.ogTitle') || title,
      ogDescription: t(lang, 'meta.ogDescription') || description,
    };
  }

  function setMetaContent(selector, value) {
    if (!value) return;
    var node = document.querySelector(selector);
    if (node) node.setAttribute('content', value);
  }

  // 设置页截图跟着官网语言走：zh_CN 用默认文件名，其余语言用带 -<lang> 的版本
  function shotPath(code, name) {
    var base = 'images/settings-' + name;
    return code === DEFAULT ? base + '.png' : base + '-' + code + '.png';
  }

  function applyScreenshots(code) {
    document.querySelectorAll('[data-shot]').forEach(function (link) {
      var src = shotPath(code, link.getAttribute('data-shot'));
      link.setAttribute('href', src);
      var img = link.querySelector('img');
      if (img) img.setAttribute('src', src);
    });
  }

  function apply(lang, remember) {
    var code = normalize(lang) || DEFAULT;
    var docs = document;

    // 文本 / 富文本 / 属性，各自一套；没译文的节点还原成 HTML 里的简体中文
    docs.querySelectorAll('[data-i18n]').forEach(function (node) {
      applyText(code, node, node.getAttribute('data-i18n'));
    });
    docs.querySelectorAll('[data-i18n-html]').forEach(function (node) {
      applyHtml(code, node, node.getAttribute('data-i18n-html'));
    });
    [['data-i18n-title', 'title'], ['data-i18n-alt', 'alt'], ['data-i18n-aria', 'aria-label']]
      .forEach(function (pair) {
        docs.querySelectorAll('[' + pair[0] + ']').forEach(function (node) {
          applyAttr(code, node, node.getAttribute(pair[0]), pair[1]);
        });
      });

    applyScreenshots(code);

    docs.documentElement.lang = code.replace('_', '-');
    var info = meta(code);
    if (info) {
      if (info.title) docs.title = info.title;
      setMetaContent('meta[name="description"]', info.description);
      setMetaContent('meta[property="og:title"]', info.ogTitle);
      setMetaContent('meta[property="og:description"]', info.ogDescription);
    }

    var select = docs.getElementById('lang-select');
    if (select && select.value !== code) select.value = code;

    // 只有用户在下拉里主动选择时才记住，否则下次打开还能继续跟随系统语言
    if (remember !== false) {
      try { localStorage.setItem(STORAGE_KEY, code); } catch (e) { /* 隐私模式，忽略 */ }
    }
    docs.dispatchEvent(new CustomEvent('langchange', { detail: { lang: code } }));
    return code;
  }

  function current() {
    return normalize(document.documentElement.lang) || detect();
  }

  return {
    LANGS: LANGS,
    DEFAULT: DEFAULT,
    MESSAGES: MESSAGES,
    normalize: normalize,
    detect: detect,
    t: t,
    apply: apply,
    current: current,
  };
})();
