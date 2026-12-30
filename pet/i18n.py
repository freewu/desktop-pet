"""界面文案的国际化（i18n）。

**约定**：源码里的文案一律写**简体中文原文**，要显示到界面上时包一层 ``tr()``：
``tr("设置…")``。简体中文既是 msgid 也是兜底——某个键没翻译就直接显示中文原文，
永远不会把 ``tr(key)`` 这种字符串漏到界面上。

- 五种语言：``zh_CN``（简体）/ ``zh_TW``（繁體）/ ``en``（English）/
  ``ja``（日本語）/ ``es``（Español），翻译表在 ``pet/locales/``，一语言一个模块，
  里面就是一个 ``MESSAGES: dict[str, str]``。
- ``tr()`` 支持 ``str.format`` 风格的具名占位符：``tr("共 {count} 个文件", count=n)``。
  译文必须保留同名占位符，``tests/test_i18n.py`` 会逐条校验。
- 不该包 ``tr()`` 的东西：``objectName``、配置键名、日志、HTTP 接口的 ``error`` 字段
  （机器读的，保持中文原文）、curl 示例。日志保持中文方便排查。
- 语言名用各自的母语（简体中文 / 繁體中文 / English / 日本語 / Español），
  所以语言下拉本身不需要翻译。
- 改语言不用重启：``PetApplication._apply_language()`` 立刻重刷托盘菜单、宠物右键菜单
  与悬停提示；设置页不重建窗口（用户正站在里面点按钮，重建会跳），而是调用
  ``SettingsDialog.retranslate()`` 原地重译，当前 tab、输入内容与选中项都保持不变。
  已经弹出的气泡保持弹出时的语言。
- 加一门语言：``pet/locales/<代码>.py`` 里放一个 ``MESSAGES`` 字典，再把它加进
  ``LANGUAGES`` 与 ``_ensure_catalogs()``；``python scripts/i18n_check.py`` 会告诉你
  还缺哪些键、占位符对不对。
"""

from __future__ import annotations

from typing import Any

#: 可选语言：(代码, 母语名)。顺序即设置页下拉顺序，第一条是兜底语言。
LANGUAGES: tuple[tuple[str, str], ...] = (
    ("zh_CN", "简体中文"),
    ("zh_TW", "繁體中文"),
    ("en", "English"),
    ("ja", "日本語"),
    ("es", "Español"),
)

#: 「跟随系统」选项的代码（存进配置的也是它）
AUTO_CODE = "auto"

DEFAULT_LANGUAGE = "zh_CN"

#: 代码 → {简体中文原文: 译文}；简体中文是 msgid，不在表里
CATALOGS: dict[str, dict[str, str]] = {}

_catalogs_loaded = False
_current = DEFAULT_LANGUAGE


def _ensure_catalogs() -> None:
    """懒加载翻译表：py 模块，不需要打包额外的数据文件。"""
    global _catalogs_loaded
    if _catalogs_loaded:
        return
    from .locales import en, es, ja, zh_TW

    CATALOGS.update(
        {"zh_TW": zh_TW.MESSAGES, "en": en.MESSAGES, "ja": ja.MESSAGES, "es": es.MESSAGES}
    )
    _catalogs_loaded = True


def normalize(code: str | None) -> str:
    """把外部传来的语言代码归一成 ``LANGUAGES`` 里的一个。

    容错：``zh`` / ``zh-CN`` / ``zh_cn`` / ``zh-Hans`` → 简体，
    ``zh-TW`` / ``zh-HK`` / ``zh-Hant`` → 繁體，``en-US`` / ``ja-JP`` / ``es-ES`` → 去掉地区；
    ``auto`` 走系统语言，认不出来用默认值。
    """
    if not code:
        return DEFAULT_LANGUAGE
    folded = str(code).strip().replace("_", "-").lower()
    if folded == AUTO_CODE:
        return system_language()
    if folded in {"zh", "zh-cn", "zh-sg", "zh-hans"}:
        return "zh_CN"
    if folded in {"zh-tw", "zh-hk", "zh-mo", "zh-hant"}:
        return "zh_TW"
    for name in ("en", "ja", "es"):
        if folded == name or folded.startswith(name + "-"):
            return name
    return DEFAULT_LANGUAGE


def _qt_locale_name() -> str | None:
    """Qt 眼里的系统语言（``zh_CN`` / ``en_US``…）；没有 Qt 就返回 None。"""
    try:
        from PySide6.QtCore import QLocale

        return QLocale.system().name()
    except Exception:  # noqa: BLE001 - 没有 Qt 就跳过
        return None


def system_language() -> str:
    """按系统语言挑一种；认不出来就用简体中文。

    优先问 Qt（``QLocale.system().name()`` 在 Windows / macOS 上最准），
    没有 Qt 或者跑在纯 Python 环境里再退回环境变量 + ``locale`` 模块。
    """
    import locale
    import os

    candidates: list[str] = []
    qt_name = _qt_locale_name()
    if qt_name:
        candidates.append(qt_name)
    for env in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(env)
        if value:
            candidates.append(value.split(":")[0])
    try:
        candidates.append(locale.getlocale()[0] or "")
    except (TypeError, ValueError):  # 某些环境拿不到 locale
        pass
    for value in candidates:
        if not value:
            continue
        folded = value.replace("_", "-").lower()
        # 「C」「POSIX」这种等于没说，别拿它去猜
        if folded in {"c", "posix", "c-utf-8"}:
            continue
        code = normalize(folded)
        if code != DEFAULT_LANGUAGE or folded.startswith("zh"):
            return code
    return DEFAULT_LANGUAGE


def set_language(code: str | None) -> str:
    """切换当前语言，返回实际生效的代码。"""
    global _current
    _ensure_catalogs()
    _current = normalize(code)
    return _current


def current_language() -> str:
    return _current


def tr(text: str, /, **kwargs: Any) -> str:
    """把中文原文翻成当前语言；没翻译就原样返回。"""
    if _current != DEFAULT_LANGUAGE:
        _ensure_catalogs()
        text = CATALOGS.get(_current, {}).get(text, text)
    if not kwargs:
        return text
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        # 译文里的占位符写坏了也不能崩：退回原文，缺翻译由测试盯住
        return text


def language_name(code: str | None = None) -> str:
    """某个语言代码的母语名（给托盘提示 / 调试用）。"""
    target = normalize(code if code is not None else _current)
    for name, label in LANGUAGES:
        if name == target:
            return label
    return target
