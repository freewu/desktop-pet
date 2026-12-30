<div align="center">

<img src="docs/images/logo.png" width="120" alt="Desktop Pet logo">

# Desktop Pet

**A tiny, transparent, always-on-top pet that lives on your desktop.**

It loads **Codex Pet** sprite sheets and breathes, waves, hops and wanders around —
and any local program can make it talk or act through a tiny HTTP API.

[![Desktop Pet Hub](https://img.shields.io/badge/Desktop%20Pet%20Hub-12%2C000%2B%20Codex%20Pets-FF6B35?style=for-the-badge)](https://pet-hub.bluefrog.vip/)
[![Desktop Pet Skill](https://img.shields.io/badge/Desktop%20Pet%20Skill-Generate%20Codex%20Pets-7C3AED?style=for-the-badge)](https://github.com/freewu/desktop-pet-skill)

<p>🐾 <strong>Browse 12,000+ pets first:</strong><a href="https://pet-hub.bluefrog.vip/"><strong>Desktop Pet Hub · Codex Pets Index</strong></a><br>
<sub>Search and filter pets from seven sites by source or category — copy a link and import it right back here.</sub></p>

<p>🧩 <strong>Make your own pet:</strong> <a href="https://github.com/freewu/desktop-pet-skill"><strong>Desktop Pet Skill</strong></a><br>
<sub>A Codex Pet generation skill for Pi Agent / Workbuddy — turns a character description (with optional reference images) into an importable 8×9 sprite sheet and pet.json.</sub></p>

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0A66C2)](#download)
[![Tests](https://img.shields.io/badge/tests-539%20passed-2E7D32?logo=pytest&logoColor=white)](tests/)
[![UI languages](https://img.shields.io/badge/UI-5%20languages-7B1FA2)](#interface-languages)
[![License](https://img.shields.io/badge/license-MIT-3DA639)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/freewu/desktop-pet?color=orange&label=release)](https://github.com/freewu/desktop-pet/releases/latest)

**English** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)

[Pet Hub](https://pet-hub.bluefrog.vip/) ·
[Pet Skill](https://github.com/freewu/desktop-pet-skill) ·
[Website](https://freewu.github.io/desktop-pet/) ·
[Download](https://github.com/freewu/desktop-pet/releases/latest) ·
[Local API](https://freewu.github.io/desktop-pet/#api) ·
[FAQ](https://freewu.github.io/desktop-pet/#faq)

<img src="docs/images/bubble.png" width="760" alt="The pet standing on the desktop with a speech bubble above its head">

</div>

## Contents

- [Highlights](#highlights)
- [Screenshots](#screenshots)
- [Download](#download)
- [Run from source](#run-from-source)
- [Interactions](#interactions)
- [Pets and sprite sheets](#pets-and-sprite-sheets)
- [Local HTTP API](#local-http-api)
- [Interface languages](#interface-languages)
- [Configuration, logs and environment](#configuration-logs-and-environment)
- [Project layout](#project-layout)
- [Development commands](#development-commands)
- [Packaging and release](#packaging-and-release)
- [FAQ](#faq)
- [License](#license)

## Highlights

- **Pet Hub gallery** — [Desktop Pet Hub](https://pet-hub.bluefrog.vip/) indexes 12,000+ Codex desktop pets from seven sites with search and source / category filters; find one there, copy its link and paste it into **Import from link…**.
- **Generate your own pet** — [Desktop Pet Skill](https://github.com/freewu/desktop-pet-skill) is a Codex Pet generation skill for Pi Agent / Workbuddy: describe a character (optionally with reference images) and a deterministic pipeline outputs an 8×9 sprite sheet plus `pet.json`, ready to import.
- **Codex Pet sprite sheets** — v1 (8×9, 1536×1872) and v2 (8×11, 1536×2288), 192×208 cells, one animation per row, frames cached per package.
- **Pet library** — scans the imported folder, `~/.codex/pets`, `~/.petdex/pets`, a bundled `pets/` folder and any custom directories, with folder import built in.
- **Import from a link (pluggable)** — paste a pet-page URL and the sprite sheet plus `pet.json` are downloaded for you. Supports `petscodex.com`, `codex-pets.net`, `codexpets.org`, `codexpets.net`, `codex-pets.org`, `codexpets.app`, `codingpets.com` and `petdex.dev`; adding a site is one small plugin, no UI changes.
- **Import / export `.zip`** — pack a pet into a single `.zip` to hand to a friend, and unpack one safely (path-traversal checks, size and file-count limits, tolerant of a wrapping folder).
- **De-duplicated imports** — pets are compared by a sha256 fingerprint of the sprite sheet, so importing the same pet twice never leaves a second copy: identical content reuses the existing entry, same id with new content upgrades it in place.
- **Desktop window** — frameless, transparent, always-on-top (toggleable straight from the pet’s right-click or the tray menu), click-through, free dragging, idle wandering (walks at an angle and tilts its body while moving), click / double-click reactions and scroll-wheel resizing.
- **Tray menu** — show / hide, switch pet, toggle always-on-top, open the current pet’s folder, settings, reset position, interface language and quit, with the version pinned in the tooltip and at the bottom of the menu. Every entry carries a coloured icon, and each pet in the switch list is previewed by its own idle frame (the current one has a tick badge).
- **Update detection** — checks GitHub Releases on startup in a background thread (can be turned off in **General → Check for updates on startup**) and posts a tray notification when a newer version exists; clicking the notification or **About → Check for Updates…** downloads the release package for your platform, replaces the app and restarts (running from source just offers the download page). A manual check opens a “Checking for updates…” window right away and swaps in the result in place, so the UI never waits on the network. An optional HTTP / HTTPS / SOCKS proxy (http / https / socks4 / socks5) for GitHub Releases can be set in **General → Update proxy**. When the anonymous GitHub API rate limit is hit it automatically falls back to the `releases.atom` feed.
- **Six-tab settings dialog** — every change applies and saves immediately (there are no OK / Cancel buttons); Pets (list with a pin icon at the right of every row, single-click previews and double-click switches the desktop pet, live preview, editable pet name / description written back to `pet.json` as you type, coloured animation-state tags, import / export, open containing folder), Leaderboard (cumulative display time per pet, refreshed live and ranked from most to least), Market (cards for the supported pet sites), General (size, always-on-top, wander / click-through, launch at login, update proxy, language), Interaction (local API, optional message queue, speech bubble with optional notification sound, action runner) and About.
- **Local HTTP API and speech bubbles** — any local program can post a line (with optional per-message colour and opacity) and the pet shows it in a cartoon bubble above its head (when there is no room above it moves to the right, then the left, with the tail pointing back at the pet), or post an action (waving, jumping, running, failed, thinking…) to make it move. Binds `127.0.0.1` only, optional access token. Turn on **Settings → Interaction → Enable message queue** and incoming messages wait in a queue instead of overwriting each other. A notification sound plays whenever a bubble pops up (choose the tone or Off in **Settings → Interaction**).
- **Five interface languages** — Simplified Chinese, Traditional Chinese, English, Japanese and Spanish. Follows the system by default and can be switched from the settings dialog or straight from the tray menu without restarting; the open settings window itself switches language immediately in place.
- **Built to survive** — single-instance guard, persisted configuration (including per-pet display time totals) loaded in a background thread so startup never blocks, a procedurally drawn built-in pet when no assets are available, and every swallowed exception (config, pet loading, imports, zip, threads) lands in `logs/<yyyy-mm-dd>.log` with a stack trace.

## Screenshots

> The UI below is shown in Simplified Chinese; the app itself ships in five languages.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-pets.png" width="430" alt="Settings dialog, Pets tab">
      <br><sub><b>Pets</b> — list with a pin icon at the far right and double-click switching, live preview with coloured state tags, import / export / open folder</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-leaderboard.png" width="430" alt="Settings dialog, Leaderboard tab">
      <br><sub><b>Leaderboard</b> — cumulative display time for every pet, ranked from most to least</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-market.png" width="430" alt="Settings dialog, Market tab">
      <br><sub><b>Market</b> — cards for the eight supported pet sites, click to open</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-basic.png" width="430" alt="Settings dialog, General tab">
      <br><sub><b>General</b> — size (±1 px nudge), always-on-top, wander / click-through, launch at login, update proxy</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/settings-interaction.png" width="430" alt="Settings dialog, Interaction tab">
      <br><sub><b>Interaction</b> — API port and token, message queue, notification sound, bubble duration / colour / opacity, a command picker, run an action and get the matching curl</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/settings-info.png" width="430" alt="Settings dialog, About tab">
      <br><sub><b>About</b> — version, project URL, issue tracker, log path</sub>
    </td>
  </tr>
</table>

Every image in `docs/images/` is rendered offscreen by `scripts/screenshots.py` (`just shots`) —
please don't replace them by hand. The website swaps to localized screenshot variants
(`settings-<tab>-<lang>.png`) matching the selected site language; README embeds the Simplified Chinese set.

## Download

Prebuilt single-file binaries, no Python required: [Releases](https://github.com/freewu/desktop-pet/releases/latest).

| Platform | Asset | First run |
| --- | --- | --- |
| Windows x86_64 | `DesktopPet-<version>-windows-x86_64.zip` | unzip and double-click `DesktopPet.exe` |
| macOS arm64 | `DesktopPet-<version>-macos-arm64.zip` | unsigned: right-click → **Open**, or `xattr -dr com.apple.quarantine DesktopPet.app` |
| Linux x86_64 | `DesktopPet-<version>-linux-x86_64.zip` | `chmod +x DesktopPet && ./DesktopPet` (needs `DISPLAY` or `WAYLAND_DISPLAY`) |

A system tray is expected; without one, closing the pet window quits the app.

## Run from source

Requires **Python 3.10+**, plus [uv](https://github.com/astral-sh/uv) and [just](https://github.com/casey/just).

```bash
just doctor   # check just / uv / git, Python, deps, Qt offscreen loading, writable config dir
just env      # create .venv and install runtime + dev dependencies
just dev      # run in the foreground, keep console output
just test     # pytest, offscreen (no windows pop up)
```

Without `just`:

```bash
uv venv && uv pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

On Windows you can also double-click `run.bat` / run `run.ps1` — both start through `pythonw`, so no console window.

## Interactions

| Action | Result |
| --- | --- |
| Drag with the left button | move the pet (plays `waiting` while dragging, back to `idle` on release) |
| Left click | wave (`waving`) |
| Double click | hop (`jumping`) |
| Scroll wheel | resize the pet (80–420 px tall) |
| Right click | menu: switch pet / settings / always on top / open containing folder / hide / quit |
| Right click / Tray → Always on top | toggle always-on-top instantly and persist it |
| Right click / Tray / Settings → Pets → Open folder | open the current pet’s folder in the file manager (disabled for the built-in pet) |
| Tray single click | show or hide the pet |
| Settings → Pets → pet list | single-click previews the pet and fills the editor; double-click switches the desktop pet; click the pin icon at the right of a row to keep that pet at the top |
| Settings → Pets → name / description | edit the pet's display name and description; changes are written back to `pet.json` automatically as you type (built-in pet is read-only) |
| Settings → Pets → coloured tags | preview any animation state; the desktop pet is untouched |
| Settings → General → size slider | live-resize the desktop pet and save immediately |
| Settings → General → `−` / `+` | nudge by 1 px, press and hold to keep nudging |
| Settings → Interaction → Preview bubble | show a sample bubble right now (no config change, no port needed) |
| Settings → Interaction → Message queue | when on, API messages are queued and shown one by one after each bubble fades out; when off they show immediately |
| Settings → Interaction → Notification sound | pick the sound played whenever a bubble pops up (Chime / Alert / Success / System beep / Wind chime / Bell / Phone ring / Pop / Marimba) or Off; the preview also plays it |
| Settings → Interaction → Action | pick an action (optionally loop), click once and the desktop pet performs it; the curl example below follows the action, port and token |
| Settings → Interaction → Command | pick a ready-made command (say / link / health check); only that curl is shown below |
| Tray → Interface language | switch the UI language instantly and persist it, without opening the settings dialog |
| Settings → General → Update proxy | optional HTTP / HTTPS / SOCKS proxy address used to reach GitHub Releases (empty = direct / system environment; socks4 / socks5 supported via PySocks) |
| Tray / About → Check for Updates… | query GitHub Releases; a newer version opens a dialog with the release notes and a one-click download & install |

## Pets and sprite sheets

A pet is a folder with a sprite sheet (required) and a manifest (optional):

```
mypet/
  spritesheet.webp    # or spritesheet.png / .gif / sheet.png / any *.webp
  pet.json            # optional: {"id","displayName","name","description","author","spriteVersionNumber"}
```

- 8 columns of 192×208 cells → 1536 px wide. 9 rows = v1, 11 rows = v2 (two extra gaze rows).
- Without `pet.json`, the folder name becomes both the id and the display name.
- Search order: imported folder → `$CODEX_HOME/pets` (`~/.codex/pets`) → `~/.petdex/pets` → bundled `pets/` → custom directories.
- Import from **Settings → Pets → Import…** with three entries: from a folder, from a `.zip` file, or from a link.
- Sprite-sheet content decides identity: the same image under a different name is not a second pet, and a re-import with new pixels upgrades the existing one.

### Import from a link

| Site | Example link | Data source |
| --- | --- | --- |
| Pets Codex | `https://petscodex.com/pets/cozy-roco-abu` | detail page HTML + the `/pet-image.php` sheet endpoint |
| Codex Pets | `https://codex-pets.net/#/pets/shockwave-tfp-04-worn-metal` | `/api/pets/<slug>` JSON (`spritesheetUrl`) |
| CodexPets | `https://codexpets.org/pets/otterumells` | `/pets/<slug>/pet.json` + `/pets/<slug>/spritesheet.webp` |
| CodexPets.net | `https://codexpets.net/gallery/bankr` | gallery / pet page JSON-LD (`#pet`) + `spritesheet.webp` / `.png` URL from the page (R2) |
| Codex Pets.org | `https://codex-pets.org/pets/aemeath` | page HTML + embedded JSON-LD / RSC flight data (`source.pageUrls` fallback to supported source sites for the sheet) |
| CodexPets.app | `https://www.codexpets.app/pets/github-com-stephenqiu30-deepseek` | `/pets/<slug>` RSC flight `pet` object + `spritesheetUrl` on Firebase Storage |
| Coding Pets | `https://codingpets.com/pets/biscuit-wes` | `/pets/<slug>` page JSON-LD (`SoftwareApplication`) + spritesheet URL on Convex storage |
| Petdex | `https://petdex.dev/pets/deepseek` | the pet page's JSON-LD (`#pet`) + `sprite.webp` on the `assets.petdex.dev` CDN |

Flow: pick a plugin by host → parse the slug (a pure function, no network) → fetch page / API data
(name, description, author, sheet URL) → download the sheet, validate format and size, infer v1/v2
from the measured row count → write `<config dir>/pets/<slug>/` with a generated `pet.json`
(extra fields reported by the site, such as `author` or `kind`, are kept verbatim).

Downloads run on a background thread (per-file cap 32 MB, 20 s timeout); a failed import keeps the
current pet and explains why. Downloading the same link twice does not create a second copy.

**Adding a site**: subclass `PetSource` in `pet/importers/`, declare `hosts` / `slug_re` / `example`
and implement `parse()` and `fetch_remote()`, then append it to `SOURCES` in
`pet/importers/__init__.py`. Downloading, validation, version inference and writing are shared in
`base.write_pet_folder()`; the settings dialog and error hints pick up the new domain automatically.

### Share and back up as `.zip`

- **Export**: **Settings → Pets → Export .zip…** packs `pet.json` + the sprite sheet (ignoring
  `.DS_Store`, `Thumbs.db`, `__MACOSX` and similar junk).
- **Import**: **Settings → Pets → Import… → From .zip file** unpacks into `<config dir>/pets/<id>`.
  A byte-identical pet already in the library is reported as "already in the library" instead of being
  installed twice; the same id with different content overwrites the old folder ("updated").
- **Safety**: absolute paths and `..` are rejected, ≤ 64 MB per archive, ≤ 128 MB unpacked, ≤ 64 files.

## Local HTTP API

Turn on **Settings → Interaction → Enable local API** and the pet listens on `127.0.0.1:<port>`
(default 8765, 1024–65535, enabled by default) so any local program can make it **speak** or
**act** — build finished, download done, pomodoro timer fired, CI turned red…

| Endpoint | Purpose |
| --- | --- |
| `POST /say` (aliases `/`, `/bubble`) | show a speech bubble. Body: `text` (also `message` / `msg` / `say`), optional `seconds`, `color` / `background` / `bg`, `opacity` / `alpha`, and `type` / `url` / `link_text` / `link_color` for a clickable link line |
| `POST /action` · `GET /action?action=…&loop=1` | perform an animation. Body: `action` (also `cmd` / `command` / `do` / `state`), optional `loop` |
| `GET /health` | version, endpoints and action names — no token required |

```bash
# say something, styling from the settings dialog
curl -X POST http://127.0.0.1:8765/say \
     -H "Content-Type: application/json" \
     -d '{"text": "Build finished ✅"}'

# one message with its own duration, colour and opacity (the config is untouched)
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"text": "128 files downloaded", "seconds": 8, "color": "#1E90FF", "opacity": 60}'

# a link message: one extra underlined line, click it to open the browser
curl -X POST http://127.0.0.1:8765/say \
     -H "X-Access-Token: <token>" -H "Content-Type: application/json" \
     -d '{"type": "link", "text": "Build #42 failed", "url": "https://ci.example.com/42", "link_text": "View log", "link_color": "#0B5FFF"}'

# keep running until the next action or a click
curl -X POST http://127.0.0.1:8765/action \
     -H "Content-Type: application/json" \
     -d '{"action": "running", "loop": true}'
```

- Binds `127.0.0.1` only — nothing outside this machine can reach it.
- With **Settings → Interaction → Message queue** enabled, `/say` messages are queued and shown
  one by one in arrival order (each for its own `seconds` or the configured duration, with a short
  gap for the fade-out); with it off each message replaces the current bubble right away.
  Turning the queue off or hiding the pet drops any pending messages.
- Optional token: send `X-Access-Token: <token>` or `Authorization: Bearer <token>`.
- Request body ≤ 8 KB, text ≤ 500 characters (truncated with `…`), `opacity` accepts percentages
  (`60`) or fractions (`0.6`), and `color` / `opacity` apply to that single bubble only.
- Link messages (`{"type": "link", "url": …}`, `link_text` and `link_color` optional — the
  link colour defaults to an automatic dark/light blue that matches the bubble background) draw one
  extra underlined line under the text. Only `http` / `https` / `mailto` are accepted (`400 invalid link` otherwise).
  To make that line clickable the bubble briefly stops being click-through — clicking anywhere else
  in it does nothing, and plain text messages are still fully mouse-transparent.
- Action names accept aliases, case and `_`→`-` normalisation, and Chinese names
  (`look_a`, `wave`, `挥手`). An action the current sheet does not have (v1 pets have no `look-a`)
  still returns `200` and only writes a log line.
- Status codes: `200` ok · `400` empty text / invalid colour / invalid link / invalid link colour / unknown action /
  invalid json · `401` bad or missing token · `404` unknown path · `413` body too large.

The full reference — action alias table, all fields, response bodies and ready-made Bash /
PowerShell / Python / Node snippets — lives on the website: <https://freewu.github.io/desktop-pet/#api>

## Interface languages

The UI ships in **简体中文 / 繁體中文 / English / 日本語 / Español**. It follows the system locale
by default (Qt `QLocale`, then `LANG` / `LC_ALL`) and can be pinned in
**Settings → General → Interface language** or directly from **Tray → Interface language**.
Switching from the tray or the settings dialog applies immediately: an open settings window is
retranslated in place, keeping the current tab, inputs and selection.

- Source strings are written in Simplified Chinese and used as message ids, so a missing translation
  falls back to the original text instead of showing a key.
- Translations are plain Python modules (`pet/locales/<code>.py`, one `MESSAGES` dict each) —
  no `.ts` / `.qm` files and no extra data files in the build. Adding a language = one dict plus a
  line in `LANGUAGES`.
- `tr()` supports `str.format` placeholders; `just i18n` reports missing keys, extra keys and
  placeholder mismatches across all languages.

## Configuration, logs and environment

The configuration directory holds `config.json` (window position, size, current pet, toggles,
auto update check, update proxy, API port / token, bubble style, language) and the imported pets under `pets/`. Writes are atomic
(temp file + replace). Configuration is loaded in a background thread: the UI starts with
defaults and applies the loaded settings when ready, so a slow read never blocks startup. An
empty file silently uses defaults; a corrupt file falls back to default settings and shows a
non-modal system popup with the error (without blocking the pet), then the defaults are written
back so it heals itself.

Logs go to `logs/<yyyy-mm-dd>.log` — next to the repo when running from source, next to the
executable when packaged. Startup, uncaught exceptions (including threads), Qt warnings and every
swallowed error are recorded with a stack trace.

| Variable | Purpose |
| --- | --- |
| `DESKTOP_PET_HOME` | override the configuration directory (default: system config dir + `DesktopPet`) |
| `CODEX_HOME` | override the Codex directory (default `~/.codex`); pets are read from `$CODEX_HOME/pets` |
| `DESKTOP_PET_LOG_DIR` | override the log directory (default `logs/`) |
| `DESKTOP_PET_OFFLINE` | set to `1` to keep the Market tab and update checks offline |
| `QT_QPA_PLATFORM` | set to `offscreen` for headless runs (tests / CI) |

## Project layout

```
main.py                 entry point (QApplication + single instance + controller)
logo.png / logo.ico     app / tray / taskbar icon (the .ico is embedded into the exe)
pet/
  animations.py         sprite-sheet spec: columns, cell size, one animation per row
  package.py            pet.json / spritesheet parsing, frame cache, built-in pet
  builtin.py            procedurally drawn fallback pet (no assets needed)
  library.py            pet library: scan, de-duplicate, import, zip, download
  config.py             settings read / write and launch-at-login
  resources.py          resource lookup (PyInstaller-safe) and app_icon()
  petwindow.py          the pet window: transparent, on top, drag, wander, animation
  bubble.py             cartoon speech bubble (rounded tail, fade out, click-through)
  sound.py              bubble notification sound (system sound / Qt beep fallback)
  bridge.py             local HTTP API (127.0.0.1 + access token) → signals
  settingsdialog.py     six-tab settings dialog (with display-time leaderboard)
  tray.py               tray icon and menu
  app.py                controller gluing window / tray / dialog / config together
  singleinstance.py     QLocalServer single-instance guard
  petzip.py             .zip pack / unpack with path-traversal protection
  favicons.py           site favicon fetch + cache for the Market tab
  updater.py            GitHub release lookup, download, zip staging, self-replace scripts
  updatedialog.py       update dialog (progress, notes, one-click install)
  logs.py               daily log files, exception hooks, Qt message handler
  console.py            Windows console helper: fallback hiding of any private console
  i18n.py               tr(), language detection and switching
  theme.py              dark menu style, hand-drawn coloured icons, pet idle-frame icons
  locales/              zh_TW / en / ja / es message tables (Simplified Chinese is the source)
  importers/            link-import plugins, one module per site
scripts/
  tasks.py              just doctor / clean / report / version / release-notes
  build.py              cross-platform PyInstaller + zip packaging (local and CI)
  screenshots.py        offscreen screenshots for docs/images/
  i18n_check.py         translation coverage check (just i18n)
docs/                   the website (GitHub Pages, static, no build step)
tests/                  pytest suite, offscreen
```

## Development commands

| Command | What it does |
| --- | --- |
| `just` | list available recipes |
| `just doctor` | check the environment: just / uv / git, Python version, deps, Qt offscreen, config dir |
| `just env` | create `.venv` with uv and install `requirements.txt` + `requirements-dev.txt` |
| `just dev` | run `main.py` in the foreground with console output |
| `just test [args]` | run pytest, arguments are passed through (e.g. `just test -k library`) |
| `just shots` | re-render the documentation screenshots into `docs/images/` |
| `just i18n` | translation coverage: missing keys, extra keys, placeholder mismatches |
| `just release` | build a single-file executable for this platform and zip it into `dist/` |
| `just release-notes` | preview the GitHub Release body (commit summary since the last tag) |
| `just clean` | remove `build/`, `dist/`, `*.spec` and caches |

The justfile uses PowerShell on Windows and bash on macOS / Linux; every recipe only calls
cross-platform tools, so behaviour is identical on all three platforms.

## Packaging and release

`just release` runs `scripts/build.py` — the same script CI uses:

```bash
python -m PyInstaller --onefile --windowed --name DesktopPet \
    --icon logo.ico --add-data "logo.png;." main.py
```

(`--icon` is only passed on Windows. The artefact is `dist/DesktopPet.exe`, or `dist/DesktopPet`
plus `DesktopPet.app` on macOS, and a matching `dist/DesktopPet-<version>-<platform>-<arch>.zip`;
the Windows zip is about 39 MB.)

Bumping `__version__` in `pet/__init__.py` and pushing to `main` triggers
`.github/workflows/release.yml`, which tests and builds on Windows / macOS / Linux and publishes
`v<version>` to [Releases](https://github.com/freewu/desktop-pet/releases). An already published
version is skipped, so re-releasing means deleting the release and tag first. PyInstaller does not
cross-compile, hence the three-runner matrix; the macOS build is unsigned.

The release body is generated, never handwritten: `python scripts/tasks.py release-notes` lists the
commits since the previous tag plus per-platform install notes, and CI attaches the same file.

## FAQ

- **No pet shows up** — make sure `~/.codex/pets/<name>/` contains a sprite sheet, or import one from
  the settings dialog.
- **An import or switch failed and I want the reason** — check `logs/<yyyy-mm-dd>.log`; the full
  stack trace is there.
- **Launch at login does nothing** — Windows only (writes `HKCU\...\Run`); other platforms return
  `False` and the checkbox is disabled. Source runs use a GUI-subsystem `pythonw` with a generated
  `autostart.py` launcher (and packaged builds use the GUI executable directly), so no console
  window appears at login; older registry entries are migrated automatically on launch.
- **Nothing appears on Linux** — a graphical session is required (`DISPLAY` / `WAYLAND_DISPLAY`);
  `just doctor` tells you what is missing.
- **I enabled click-through and cannot click the pet** — turn it off from the tray menu or the
  settings dialog.
- **The API port is taken** — change the port in the settings dialog (the API restarts immediately); the error is
  also logged, and the rest of the app keeps working.

## License

[MIT](LICENSE) © bluefrog · <https://github.com/freewu/desktop-pet>
