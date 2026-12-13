import pytest

from sync import files


def test_sha256_file(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"hello")
    assert files.sha256_file(p) == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"


def test_scan_folder_skips_temp_and_ignored(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "deep.txt").write_text("y")
    (tmp_path / (files.TMP_PREFIX + "123")).write_text("tmp")
    (tmp_path / ".hidden-state").mkdir()
    (tmp_path / ".hidden-state" / "state.json").write_text("{}")
    found = files.scan_folder(tmp_path, ignore={".hidden-state"})
    assert sorted(found) == ["keep.txt", "sub/deep.txt"]


def test_conflict_path_is_deterministic():
    name = files.conflict_path("notes.txt", "alice-pc", "a" * 64)
    assert name == "notes.txt.conflict-alice-pc-aaaaaaaaaaaa"


def test_safe_target_rejects_escapes(tmp_path):
    assert files.safe_target(tmp_path, "sub/ok.txt") == tmp_path / "sub" / "ok.txt"
    for bad in ("../x", "/etc/passwd", "a/../../b"):
        with pytest.raises(ValueError):
            files.safe_target(tmp_path, bad)


def test_temp_path_is_beside_target(tmp_path):
    target = tmp_path / "sub" / "a.txt"
    temp = files.temp_path(target)
    assert temp.parent == target.parent and temp.name.startswith(files.TMP_PREFIX)
