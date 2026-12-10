"""`scripts/tasks.py release-notes`：Release 正文就是本版本的提交汇总。

约定（见 AGENTS.md「6. 打包发布」）：改版本号 = 发版，Release 正文由
`python scripts/tasks.py release-notes` 生成，CI 与本地同一份逻辑。
纯标准库脚本，不依赖 Qt，所以这里直接 import。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def tasks():
    spec = importlib.util.spec_from_file_location("tasks_script", ROOT / "scripts" / "tasks.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_version_key_orders_like_versions(tasks):
    keys = sorted(["v0.10.0", "v0.9.9", "v1.0.0"], key=tasks._version_key)
    assert keys == ["v0.9.9", "v0.10.0", "v1.0.0"]


def test_previous_tag_is_lower_than_current(tasks):
    version = tasks.app_version()
    previous = tasks.previous_tag(version)
    if not previous:  # 浅克隆 / 首次发版时本地可能没有 tag
        pytest.skip("当前仓库没有更早的版本 tag")
    assert previous.startswith("v")
    assert tasks._version_key(previous) < tasks._version_key(version)


def test_release_notes_list_every_commit(tasks, tmp_path):
    commits = [("abc1234", "feat: 一句话", "me"), ("def5678", "fix: 另一个", "me")]
    notes = tasks.release_notes("9.9.9", "v0.0.1", commits)
    assert notes.startswith("Desktop Pet v9.9.9")
    assert "相对 v0.0.1，共 2 个提交" in notes
    for sha, subject, _author in commits:
        assert f"- {subject} (`{sha}`)" in notes
    # 安装说明也要带上，Release 正文才是完整可用的
    assert "## 下载与安装" in notes
    assert "DesktopPet.exe" in notes


def test_release_notes_without_previous_tag(tasks):
    notes = tasks.release_notes("9.9.9", "", [("abc1234", "feat: 首个版本", "me")])
    assert "v9.9.9，共 1 个提交" in notes
    assert "feat: 首个版本" in notes


def test_release_notes_handles_only_version_bump(tasks):
    notes = tasks.release_notes("9.9.9", "v0.0.1", [])
    assert "没有其它提交" in notes


def test_cmd_release_notes_writes_utf8(tasks, tmp_path, monkeypatch, capsys):
    out = tmp_path / "notes.md"
    args = type("Args", (), {"output": str(out), "previous": "v0.4.0"})()
    assert tasks.cmd_release_notes(args) == 0
    text = out.read_text(encoding="utf-8")
    assert "本版本改动" in text
    assert "## 下载与安装" in text
    assert "Release 正文已生成" in capsys.readouterr().out


def test_commits_since_returns_real_history(tasks):
    if not tasks.git("tag", "--list", "v0.4.0"):
        pytest.skip("当前仓库没有 v0.4.0 这个 tag")
    commits = tasks.commits_since("v0.4.0")
    assert commits, "仓库历史里至少有几个提交"
    for sha, subject, _author in commits:
        assert len(sha) >= 7
        assert subject
