"""界面文案 i18n 的辅助工具（开发用，不在运行时用到）。

两件事：

1. ``collect_keys()``：扫 ``pet/`` 下所有源码，收集 ``tr("…")`` 的键
   （也就是简体中文原文），这些就是各语言翻译表必须覆盖的键。
2. ``report()``：逐语言报「缺哪些键」「有没有多余键」「占位符是否一致」。

用法：

    just i18n            # 打印覆盖率
    python scripts/i18n_check.py --list      # 列出所有键（补翻译用）
    python scripts/i18n_check.py --missing   # 只列缺失

``tests/test_i18n.py`` 直接调这里的函数做断言，所以「源码里加了 ``tr()`` 却忘了
翻译」会让 CI 红，不会悄悄留一堆中文在英文界面里。
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "pet"
if str(ROOT) not in sys.path:  # 直接从仓库根运行（`python scripts/i18n_check.py`）
    sys.path.insert(0, str(ROOT))

#: ``{name}`` 这类具名占位符
_PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

#: 「键表」常量名：它们的字符串内容也是翻译键（不靠字面 ``tr("…")`` 写出来）
TRANSLATED_TABLES = ("STATE_LABELS", "COMMAND_EXAMPLES", "SETTINGS_TEXTS", "blurb")


def collect_keys(package: Path = PACKAGE) -> dict[str, list[str]]:
    """键 → 出现在哪些文件（``pet/locales/`` 自己不参与，避免自指）。

    除了字面上的 ``tr("…")``，还会把「变量传进 ``tr()``」的键算进来：
    状态名走的是 ``state_label()`` → ``tr(STATE_LABELS[state])``，设置页的
    命令下拉走的是 ``tr(label)``（``COMMAND_EXAMPLES``），设置页原地重译的
    静态文案表走 ``SETTINGS_TEXTS`` 的三元组首列，导入器站点卡片走 ``blurb``
    类属性，所以这些表里的字符串也算必须翻译的键（见 ``TRANSLATED_TABLES``）。
    """
    found: dict[str, list[str]] = {}
    for path in sorted(package.rglob("*.py")):
        if path.parent.name == "locales":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:  # 源码自己坏了，交给 pytest 报
            raise SystemExit(f"{path} 语法错误：{exc}") from exc
        for node in ast.walk(tree):
            targets = (
                node.targets if isinstance(node, ast.Assign)
                else [node.target] if isinstance(node, ast.AnnAssign)
                else []
            )
            if any(getattr(t, "id", None) in TRANSLATED_TABLES for t in targets):
                for value in _table_keys(node.value):
                    found.setdefault(value, []).append(
                        path.relative_to(ROOT).as_posix()
                    )
                continue
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = getattr(func, "id", None) or getattr(func, "attr", None)
            if name != "tr" or not node.args:
                continue
            first = node.args[0]
            # 允许 tr("甲" "乙") 这种隐式拼接（ast 会合并成一个 Constant）
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                found.setdefault(first.value, []).append(
                    path.relative_to(ROOT).as_posix()
                )
            elif isinstance(first, ast.JoinedStr):
                continue
    return found


def _table_keys(node: ast.AST) -> list[str]:
    """从「键表」里取出要翻译的字符串（只认最外层，够用了）。

    - 字典（``STATE_LABELS``）：取**值**，键是图集状态名，不翻译；
    - 元组 / 列表（``COMMAND_EXAMPLES`` / ``SETTINGS_TEXTS``）：每项取第一个字符串，
      后面的都是内部标识 / 控件引用，不翻译；
    - 单个字符串常量（``PetSource.blurb`` 这类类属性）：直接把该字符串当作键。
    """
    if isinstance(node, ast.Dict):
        return [
            value.value
            for value in node.values
            if isinstance(value, ast.Constant) and isinstance(value.value, str)
        ]
    if isinstance(node, (ast.Tuple, ast.List)):
        keys: list[str] = []
        for element in node.elts:
            if not isinstance(element, (ast.Tuple, ast.List)) or not element.elts:
                continue
            first = element.elts[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                keys.append(first.value)
        return keys
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value] if node.value else []
    return []


def load_catalogs() -> dict[str, dict[str, str]]:
    """从 ``pet.locales`` 读出各语言的表（不依赖 Qt，也不改运行时的当前语言）。"""
    from pet import i18n

    i18n._ensure_catalogs()  # noqa: SLF001 - 开发工具，直接拿表
    return dict(i18n.CATALOGS)


def placeholders(text: str) -> set[str]:
    return set(_PLACEHOLDER.findall(text))


def missing(language: str, catalog: dict[str, str] | None = None) -> list[str]:
    """某门语言缺哪些键。"""
    keys = collect_keys()
    table = (catalog if catalog is not None else load_catalogs().get(language, {})) or {}
    return [key for key in keys if key not in table]


def extra(language: str, catalog: dict[str, str] | None = None) -> list[str]:
    """表里多出来的键（源码里已经没有、翻译还留着）。"""
    keys = set(collect_keys())
    table = (catalog if catalog is not None else load_catalogs().get(language, {})) or {}
    return sorted(key for key in table if key not in keys)


def bad_placeholders(language: str, catalog: dict[str, str] | None = None) -> list[tuple[str, str]]:
    """占位符被翻译弄丢 / 改名的键（会让 ``tr()`` 的 ``format`` 出错或漏值）。"""
    table = (catalog if catalog is not None else load_catalogs().get(language, {})) or {}
    problems: list[tuple[str, str]] = []
    for key, value in table.items():
        if placeholders(key) != placeholders(value):
            problems.append((key, value))
    return problems


def report() -> int:
    from pet.i18n import LANGUAGES

    catalogs = load_catalogs()
    keys = collect_keys()
    print(f"源码里的键：{len(keys)} 个")
    problems = 0
    for code, name in LANGUAGES:
        if code == "zh_CN":
            print(f"  {code:6s} {name:8s} —— msgid（简体中文原文，不需要翻译表）")
            continue
        table = catalogs.get(code, {})
        miss = missing(code, table)
        over = extra(code, table)
        bad = bad_placeholders(code, table)
        status = "OK" if not (miss or over or bad) else "需要补"
        print(
            f"  {code:6s} {name:8s} {len(table):4d}/{len(keys)} 条  {status}"
            f"  {'缺 %d' % len(miss) if miss else ''}"
            f"  {'多 %d' % len(over) if over else ''}"
            f"  {'占位符 %d' % len(bad) if bad else ''}"
        )
        problems += len(miss) + len(over) + len(bad)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查界面文案的翻译覆盖率")
    parser.add_argument("--list", action="store_true", help="列出全部键")
    parser.add_argument("--missing", metavar="LANG", help="只列某语言缺的键")
    parser.add_argument("--json", action="store_true", help="把键列表输出成 JSON")
    args = parser.parse_args(argv)

    if args.json:
        import json

        print(json.dumps(sorted(collect_keys()), ensure_ascii=False, indent=2))
        return 0
    if args.list:
        for key in sorted(collect_keys()):
            print(key)
        return 0
    if args.missing:
        keys = missing(args.missing)
        for key in keys:
            print(key)
        print(f"# {args.missing} 缺 {len(keys)} 条", file=sys.stderr)
        return 0 if not keys else 1
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
