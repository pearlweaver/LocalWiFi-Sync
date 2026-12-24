from pathlib import Path

from sync.constants import HANDLED_LIMIT
from sync.state import NodeState, bump_entry, recreate_entry


def test_save_and_load_round_trip(tmp_path):
    st = NodeState.load("alice-pc", tmp_path)
    st.set_entry("notes.txt", {"version": 2, "hash": "a" * 64, "base_version": 1, "updated_by_node": "alice-pc", "deleted": False, "mtime": 1, "size": 3})
    st.mark_handled("change-1")
    st.save()
    again = NodeState.load("alice-pc", tmp_path)
    assert again.files["notes.txt"]["version"] == 2
    assert again.has_handled("change-1")
    assert (tmp_path / "state.json").exists()


def test_bump_new_file_and_edit():
    first = bump_entry(None, "a" * 64, "alice-pc")
    assert first["version"] == 1 and first["base_version"] == 0
    second = bump_entry(first, "b" * 64, "alice-pc")
    assert second["version"] == 2 and second["base_version"] == 1


def test_delete_is_a_tombstone():
    live = {"version": 3, "hash": "a" * 64, "base_version": 2, "updated_by_node": "alice-pc", "deleted": False}
    gone = bump_entry(live, "", "alice-pc", deleted=True)
    assert gone["deleted"] is True and gone["version"] == 4 and gone["base_version"] == 3 and gone["hash"] == ""


def test_recreated_file_inherits_the_tombstone_version():
    tomb = {"version": 4, "hash": "", "base_version": 3, "updated_by_node": "bob-laptop", "deleted": True}
    back = recreate_entry(tomb, "c" * 64, "alice-pc")
    assert back["version"] == 5 and back["base_version"] == 4 and back["deleted"] is False


def test_manifest_includes_tombstones():
    st = NodeState.load("alice-pc", Path("/nonexistent"))
    st.set_entry("gone.txt", {"version": 2, "hash": "", "base_version": 1, "updated_by_node": "alice-pc", "deleted": True})
    assert st.manifest() == [{"path": "gone.txt", "version": 2, "hash": "", "size": 0, "base_version": 1, "updated_by_node": "alice-pc", "deleted": True}]


def test_handled_list_is_bounded(tmp_path):
    st = NodeState.load("alice-pc", tmp_path)
    for i in range(HANDLED_LIMIT + 10):
        st.mark_handled(f"c{i}")
    assert len(st.handled) == HANDLED_LIMIT
    assert st.has_handled(f"c{HANDLED_LIMIT + 9}") and not st.has_handled("c0")


def test_corrupt_state_starts_fresh_and_keeps_the_old_file(tmp_path):
    (tmp_path / "state.json").write_text("{not json")
    st = NodeState.load("alice-pc", tmp_path)
    assert st.files == {}
    assert (tmp_path / "state.json.corrupt").exists()


def test_pending_reports_and_cursor_round_trip(tmp_path):
    st = NodeState.load("alice-pc", tmp_path)
    st.pending_reports = [{"type": "change", "change_id": "c1"}]
    st.poll_cursor = "2026-12-13T10:00:00Z"
    st.save()
    again = NodeState.load("alice-pc", tmp_path)
    assert again.pending_reports == [{"type": "change", "change_id": "c1"}]
    assert again.poll_cursor == "2026-12-13T10:00:00Z"
