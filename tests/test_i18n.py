"""界面文案的 i18n（``pet/i18n.py`` + ``pet/locales/``）。

约定见 ``pet/i18n.py`` 的 docstring：源码写简体中文原文，显示处包 ``tr()``，
没翻译就回落中文。这里盯住四件事：

1. ``normalize()`` / ``system_language()`` 认得出各种写法，坏值有兜底；
2. ``tr()`` 没译文时原样返回，占位符写坏也不崩；
3. 每门语言的键集合 = 源码里全部 ``tr()`` 键（不多不少）；
4. 每门语言都保留同名占位符（否则 ``format`` 会漏值或报错）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from pet import i18n

ROOT = Path(__file__).resolve().parent.parent


def _checker():
    """``scripts/i18n_check.py``（扫描源码 + 校验翻译表的小工具）。"""
    spec = importlib.util.spec_from_file_location(
        "i18n_check_script", ROOT / "scripts" / "i18n_check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def _restore_language():
    """每条用例跑完把语言还原，免得影响别的测试。"""
    before = i18n.current_language()
    yield
    i18n.set_language(before)


# -- normalize / 语言表 ---------------------------------------------------
def test_languages_are_five_and_named_natively():
    codes = [code for code, _ in i18n.LANGUAGES]
    assert codes == ["zh_CN", "zh_TW", "en", "ja", "es"]
    # 语言名用母语，所以下拉本身不需要翻译
    assert i18n.language_name("zh_TW") == "繁體中文"
    assert i18n.language_name("ja") == "日本語"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("zh-CN", "zh_CN"),
        ("zh_cn", "zh_CN"),
        ("zh-Hans", "zh_CN"),
        ("zh", "zh_CN"),
        ("zh-TW", "zh_TW"),
        ("zh-Hant", "zh_TW"),
        ("zh-HK", "zh_TW"),
        ("en-US", "en"),
        ("EN", "en"),
        ("ja-JP", "ja"),
        ("es-ES", "es"),
        ("es-419", "es"),
    ],
)
def test_normalize_accepts_common_spellings(raw, expected):
    assert i18n.normalize(raw) == expected


@pytest.mark.parametrize("raw", ["", None, "klingon", "  ", "xx-YY"])
def test_normalize_falls_back_to_default(raw):
    assert i18n.normalize(raw) == i18n.DEFAULT_LANGUAGE


def test_system_language_prefers_qt(monkeypatch):
    monkeypatch.setattr(i18n, "_qt_locale_name", lambda: "ja_JP")
    monkeypatch.setenv("LANG", "es_MX.UTF-8")
    assert i18n.system_language() == "ja"


def test_normalize_auto_uses_system_language(monkeypatch):
    monkeypatch.setattr(i18n, "system_language", lambda: "ja")
    assert i18n.normalize(i18n.AUTO_CODE) == "ja"


def test_system_language_ignores_c_locale(monkeypatch):
    for env in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(env, raising=False)
    monkeypatch.setattr(i18n, "_qt_locale_name", lambda: None)
    monkeypatch.setenv("LANG", "C")
    monkeypatch.setattr("locale.getlocale", lambda: (None, None))
    # 「C」等于没说，不能拿它去猜，最后落到默认语言
    assert i18n.system_language() == i18n.DEFAULT_LANGUAGE


def test_system_language_reads_env(monkeypatch):
    monkeypatch.setattr(i18n, "_qt_locale_name", lambda: None)
    monkeypatch.setenv("LANG", "es_MX.UTF-8")
    for env in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(env, raising=False)
    assert i18n.system_language() == "es"


# -- tr ------------------------------------------------------------------
def test_tr_returns_chinese_source_by_default():
    i18n.set_language("zh_CN")
    assert i18n.tr("设置…") == "设置…"


def test_tr_translates_and_restores():
    assert i18n.set_language("en") == "en"
    assert i18n.tr("取消") != "取消"
    assert i18n.tr("取消") == i18n.CATALOGS["en"]["取消"]
    i18n.set_language("zh_CN")
    assert i18n.tr("取消") == "取消"


def test_tr_unknown_key_falls_back_to_chinese():
    i18n.set_language("en")
    assert i18n.tr("这句还没翻译") == "这句还没翻译"


def test_tr_keeps_placeholders():
    i18n.set_language("en")
    text = i18n.tr("运行中：127.0.0.1:{port}", port=8765)
    assert "8765" in text
    assert "{port}" not in text


def test_tr_survives_broken_placeholder(monkeypatch):
    """译文里占位符写坏了不能崩，退回原文（缺翻译由覆盖率测试盯住）。"""
    i18n.set_language("en")
    monkeypatch.setitem(i18n.CATALOGS["en"], "共 {count} 个", "total {wrong}")
    assert i18n.tr("共 {count} 个", count=3) == "total {wrong}"


def test_tr_without_kwargs_does_not_format():
    """没传参数时不做 format，避免把正文里的花括号吃掉。"""
    i18n.set_language("zh_CN")
    assert i18n.tr("保留 {这个} 花括号") == "保留 {这个} 花括号"


# -- 覆盖率 / 占位符 -----------------------------------------------------
def test_source_has_keys():
    keys = _checker().collect_keys()
    assert len(keys) > 100
    # 抽样：几个一定会出现的界面文案
    for key in ("确定", "取消", "设置…", "隐藏宠物"):
        assert key in keys


@pytest.mark.parametrize("code", ["zh_TW", "en", "ja", "es"])
def test_catalog_covers_every_source_key(code):
    checker = _checker()
    missing = checker.missing(code)
    assert not missing, f"{code} 少了 {len(missing)} 条翻译：{missing[:5]}"


@pytest.mark.parametrize("code", ["zh_TW", "en", "ja", "es"])
def test_catalog_has_no_stale_keys(code):
    stale = _checker().extra(code)
    assert not stale, f"{code} 有源码里已不存在的键：{stale[:5]}"


@pytest.mark.parametrize("code", ["zh_TW", "en", "ja", "es"])
def test_catalog_keeps_placeholders(code):
    bad = _checker().bad_placeholders(code)
    assert not bad, f"{code} 的占位符对不上：{bad[:3]}"


@pytest.mark.parametrize("code", ["zh_TW", "en", "ja", "es"])
def test_catalog_values_are_strings(code):
    for key, value in i18n.CATALOGS[code].items():
        assert isinstance(value, str) and value.strip(), f"{code}: {key!r} 译文为空"


def test_chinese_catalogs_keep_technical_terms():
    """繁体中文不翻译代码 / 文件名，免得照抄配置的人对不上。"""
    zh_tw = i18n.CATALOGS["zh_TW"]
    assert "spritesheet" in zh_tw["找不到 spritesheet.webp / spritesheet.png"]
    assert "pet.json" in zh_tw["「{folder}」缺少 pet.json，无法导出"]
