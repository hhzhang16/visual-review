# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import importlib.util
from pathlib import Path

import pytest

INSTALLER_PATH = Path(__file__).parents[1] / "scripts" / "install_skills.py"
module_spec = importlib.util.spec_from_file_location("install_skills", INSTALLER_PATH)
installer = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(installer)


def test_install_copies_both_complete_skills(tmp_path):
    dest = tmp_path / "skills"
    installer.install_skills(dest)
    for name in installer.SKILL_NAMES:
        assert (dest / name / "SKILL.md").read_bytes() == (
            installer.SOURCE_ROOT / name / "SKILL.md"
        ).read_bytes()
    review = dest / "visual-review"
    assert (review / "scripts" / "render_review.py").is_file()
    assert (review / "assets" / "review-template.html").is_file()
    assert list((review / "assets" / "vendor").glob("*.js"))
    companion = (dest / "create-pr-visualizations" / "SKILL.md").read_text()
    assert "../visual-review/" in companion
    assert (
        dest / "create-pr-visualizations" / "../visual-review/scripts/render_review.py"
    ).is_file()


@pytest.mark.parametrize("existing", installer.SKILL_NAMES)
def test_existing_skill_prevents_partial_install(tmp_path, existing):
    dest = tmp_path / "skills"
    occupied = dest / existing
    occupied.mkdir(parents=True)
    sentinel = occupied / "keep.txt"
    sentinel.write_text("User content")
    with pytest.raises(FileExistsError, match="already exists"):
        installer.install_skills(dest)
    assert sentinel.read_text() == "User content"
    assert sorted(path.name for path in dest.iterdir()) == [existing]


def test_broken_symlink_is_not_overwritten(tmp_path):
    dest = tmp_path / "skills"
    dest.mkdir()
    occupied = dest / "create-pr-visualizations"
    occupied.symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        installer.install_skills(dest)
    assert occupied.is_symlink()
    assert not (dest / "visual-review").exists()


def test_copy_failure_removes_only_installer_owned_skills(tmp_path, monkeypatch):
    dest = tmp_path / "skills"
    dest.mkdir()
    unrelated = dest / "other-skill"
    unrelated.mkdir()
    (unrelated / "keep.txt").write_text("User content")
    copytree = installer.shutil.copytree

    def fail_second_copy(source, target, *args, **kwargs):
        if Path(source).name == "create-pr-visualizations":
            raise OSError("Simulated copy failure")
        return copytree(source, target, *args, **kwargs)

    monkeypatch.setattr(installer.shutil, "copytree", fail_second_copy)
    with pytest.raises(OSError, match="Simulated"):
        installer.install_skills(dest)
    assert sorted(path.name for path in dest.iterdir()) == ["other-skill"]
    assert (unrelated / "keep.txt").read_text() == "User content"


def test_missing_source_is_checked_before_writing(tmp_path):
    source = tmp_path / "source"
    (source / "visual-review").mkdir(parents=True)
    (source / "visual-review" / "SKILL.md").write_text("Skill")
    dest = tmp_path / "skills"
    with pytest.raises(FileNotFoundError, match="Missing source skill"):
        installer.install_skills(dest, source)
    assert not dest.exists()


def test_installer_skips_caches(tmp_path):
    source = tmp_path / "source"
    for name in installer.SKILL_NAMES:
        skill = source / name
        (skill / "__pycache__").mkdir(parents=True)
        (skill / "SKILL.md").write_text("Skill")
        (skill / "__pycache__" / "cached.pyc").write_bytes(b"cache")
        (skill / "stray.pyc").write_bytes(b"cache")
    dest = tmp_path / "skills"
    installer.install_skills(dest, source)
    assert not list(dest.rglob("*.pyc"))
    assert not list(dest.rglob("__pycache__"))


def test_target_resolution_and_explicit_override(tmp_path, monkeypatch):
    monkeypatch.setattr(installer.Path, "home", lambda: tmp_path / "home")
    monkeypatch.delenv("CODEX_HOME", raising=False)
    assert installer.destination_root("codex") == tmp_path / "home/.codex/skills"
    assert installer.destination_root("claude") == tmp_path / "home/.claude/skills"
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "custom-codex"))
    assert installer.destination_root("codex") == tmp_path / "custom-codex/skills"
    assert installer.destination_root("claude") == tmp_path / "home/.claude/skills"
    assert (
        installer.destination_root("claude", tmp_path / "explicit")
        == tmp_path / "explicit"
    )


def test_cli_installs_into_explicit_directory_and_reports_conflict(tmp_path, capsys):
    dest = tmp_path / "skills"
    assert installer.main(["--target", "claude", "--dest", str(dest)]) == 0
    assert "Installed" in capsys.readouterr().out
    assert installer.main(["--dest", str(dest)]) == 1
    assert "already exists" in capsys.readouterr().err


@pytest.mark.parametrize("name", installer.SKILL_NAMES)
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("via_symlink", [False, True])
def test_destination_inside_source_is_rejected_before_writing(
    tmp_path, name, nested, via_symlink
):
    source = tmp_path / "source"
    for skill_name in installer.SKILL_NAMES:
        skill = source / skill_name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("Skill")
    selected = source / name
    if via_symlink:
        alias = tmp_path / "alias"
        alias.symlink_to(selected, target_is_directory=True)
        selected = alias
    dest = selected / "nested" if nested else selected
    with pytest.raises(ValueError, match="outside the source skills"):
        installer.install_skills(dest, source)
    assert sorted(
        path.relative_to(source).as_posix() for path in source.rglob("*")
    ) == sorted(
        [
            "visual-review",
            "visual-review/SKILL.md",
            "create-pr-visualizations",
            "create-pr-visualizations/SKILL.md",
        ]
    )
