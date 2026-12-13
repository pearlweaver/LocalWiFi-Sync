import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sync.node import SyncConfig, SyncNode
from sync.report import Reporter
from sync.tests.helpers import StubBackend


def make_node(tmp_path, backend, node_id="alice-pc"):
    folder = tmp_path / "share"
    folder.mkdir(exist_ok=True)
    return SyncNode(
        SyncConfig(
            node_id=node_id,
            network_id=1,
            folder=folder,
            port=0,
            peers=[],
            secret="s",
            state_dir=tmp_path / "state",
            scan_interval=60,
            server_url=backend.url,
            node_key="test-key",
        )
    )


def pending_change(change_id="c1"):
    return {
        "type": "change",
        "change_id": change_id,
        "path": "a.txt",
        "base_version": 0,
        "new_version": 1,
        "node_id": "alice-pc",
        "hash": "a" * 64,
        "deleted": False,
    }


def test_scan_queues_a_lowercase_change_report(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    (node.config.folder / "a.txt").write_text("x")
    node.scan_once()
    assert node.state.pending_reports[0]["type"] == "change"
    Reporter(node).push_pending()
    assert any(r["path"] == "/api/v1/networks/1/changes" for r in backend.requests)
    backend.close()


def test_pending_change_is_pushed_and_cleared(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    node.state.pending_reports = [pending_change()]
    node.state.save()
    reporter = Reporter(node)
    assert reporter.push_pending() == 1
    assert node.state.pending_reports == []
    sent = [r for r in backend.requests if r["path"] == "/api/v1/networks/1/changes"]
    assert len(sent) == 1 and sent[0]["body"]["change_id"] == "c1"
    assert sent[0]["headers"]["X-Node-Key"] == "test-key"
    backend.close()


def test_failed_push_keeps_the_report(tmp_path):
    backend = StubBackend()
    backend.fail = True
    node = make_node(tmp_path, backend)
    node.state.pending_reports = [pending_change()]
    reporter = Reporter(node)
    assert reporter.push_pending() == 0
    assert [r["change_id"] for r in node.state.pending_reports] == ["c1"]
    backend.fail = False
    assert reporter.push_pending() == 1
    assert node.state.pending_reports == []
    backend.close()


def test_heartbeat_posts_node_presence(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    Reporter(node).heartbeat()
    path = "/api/v1/networks/1/nodes/alice-pc"
    sent = [r for r in backend.requests if r["path"] == path]
    assert len(sent) == 1 and sent[0]["method"] == "PUT" and sent[0]["body"]["hostname"]
    backend.close()


def test_poll_applies_a_resolution_from_local_content(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    conflict_name = "notes.txt.conflict-alice-pc-aaaa"
    (node.config.folder / conflict_name).write_text("alice version")
    chosen = hashlib.sha256(b"alice version").hexdigest()
    node.state.set_entry(conflict_name, {"version": 1, "hash": chosen, "base_version": 0,
                                         "updated_by_node": "alice-pc", "deleted": False})
    node.state.set_entry("notes.txt", {"version": 5, "hash": "b" * 64, "base_version": 4,
                                      "updated_by_node": "bob-laptop", "deleted": False})
    node.state.poll_cursor = "2026-11-01T00:00:00Z"
    node.state.save()
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "resolution-1", "path": "notes.txt", "base_version": 5, "new_version": 6,
         "node_id": "server", "hash": chosen, "created_at": "2026-12-13T10:00:00Z"},
    ]
    reporter = Reporter(node)
    assert reporter.poll() == 1
    assert (node.config.folder / "notes.txt").read_text() == "alice version"
    entry = node.state.get("notes.txt")
    assert entry["version"] == 6 and entry["hash"] == chosen and entry["updated_by_node"] == "server"
    assert node.state.poll_cursor == "2026-12-13T10:00:00Z"
    backend.close()


def test_poll_retries_a_change_whose_content_is_missing(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    node.state.poll_cursor = "2026-11-01T00:00:00Z"
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "resolution-2", "path": "notes.txt", "base_version": 0, "new_version": 1,
         "node_id": "server", "hash": "c" * 64, "created_at": "2026-12-13T10:00:00Z"},
    ]
    reporter = Reporter(node)
    assert reporter.poll() == 0
    assert [c["change_id"] for c in node.state.server_pending] == ["resolution-2"]
    assert not node.state.has_handled("resolution-2")
    backend.responses["/api/v1/networks/1/changes"] = []
    reporter.poll()
    assert [c["change_id"] for c in node.state.server_pending] == ["resolution-2"]
    backend.close()


def test_the_first_poll_boundary_is_not_replayed(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "old", "path": "a.txt", "base_version": 0, "new_version": 1,
         "node_id": "server", "hash": "d" * 64, "created_at": "2026-12-01T10:00:00Z"},
    ]
    reporter = Reporter(node)
    assert reporter.poll() == 0
    assert reporter.poll() == 0
    assert not (node.config.folder / "a.txt").exists()
    assert node.state.server_pending == []
    backend.close()


def test_poll_queues_when_the_main_file_is_missing(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    chosen = hashlib.sha256(b"gone").hexdigest()
    node.state.set_entry("notes.txt", {"version": 5, "hash": chosen, "base_version": 4,
                                      "updated_by_node": "alice-pc", "deleted": False})
    node.state.poll_cursor = "2026-11-01T00:00:00Z"
    node.state.save()
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "resolution-3", "path": "notes.txt", "base_version": 5, "new_version": 6,
         "node_id": "server", "hash": chosen, "created_at": "2026-12-13T10:00:00Z"},
    ]
    reporter = Reporter(node)
    assert reporter.poll() == 0
    assert [c["change_id"] for c in node.state.server_pending] == ["resolution-3"]
    backend.close()


def test_a_permanent_report_error_does_not_block_the_queue(tmp_path):
    backend = StubBackend()
    backend.reject_count = 1
    node = make_node(tmp_path, backend)
    node.state.pending_reports = [pending_change("c1"), pending_change("c2")]
    reporter = Reporter(node)
    reporter.push_pending()
    assert node.state.pending_reports == []
    backend.close()


def test_first_poll_starts_from_the_newest_change(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "old", "path": "a.txt", "base_version": 0, "new_version": 1,
         "node_id": "server", "hash": "d" * 64, "created_at": "2026-12-01T10:00:00Z"},
    ]
    reporter = Reporter(node)
    assert reporter.poll() == 0
    assert node.state.poll_cursor == "2026-12-01T10:00:00Z"
    assert not (node.config.folder / "a.txt").exists()
    backend.close()


def test_poll_reads_every_page_and_resumes_from_the_last_id(tmp_path, monkeypatch):
    backend = StubBackend()
    try:
        node = make_node(tmp_path, backend)
        stamp = "2026-12-13T10:00:00.123456Z"
        changes = [{"change_id": f"event-{index:04}", "created_at": stamp} for index in range(501)]
        first_path = "/networks/1/changes"
        second_path = f"{first_path}?since=2026-12-13T10%3A00%3A00.123456Z&after_id=event-0499"
        last_path = f"{first_path}?since=2026-12-13T10%3A00%3A00.123456Z&after_id=event-0500"
        reporter = Reporter(node)
        pages = {first_path: changes[:500], second_path: changes[500:], last_path: []}
        monkeypatch.setattr(reporter, "_request", lambda method, path: pages[path])
        assert reporter.poll() == 0
        assert node.state.poll_cursor == stamp
        assert node.state.poll_after_id == "event-0500"
        assert node.state.has_handled("event-0500")
        assert reporter.poll() == 0
    finally:
        backend.close()


def test_a_server_change_never_regresses_a_higher_local_version(tmp_path):
    backend = StubBackend()
    node = make_node(tmp_path, backend)
    (node.config.folder / "notes.txt").write_text("local")
    node.state.set_entry("notes.txt", {"version": 9, "hash": hashlib.sha256(b"local").hexdigest(),
                                      "base_version": 8, "updated_by_node": "alice-pc", "deleted": False})
    node.state.poll_cursor = "2026-11-01T00:00:00Z"
    node.state.save()
    backend.responses["/api/v1/networks/1/changes"] = [
        {"change_id": "stale", "path": "notes.txt", "base_version": 1, "new_version": 2,
         "node_id": "server", "hash": "e" * 64, "created_at": "2026-12-13T10:00:00Z"},
    ]
    Reporter(node).poll()
    assert (node.config.folder / "notes.txt").read_text() == "local"
    assert node.state.get("notes.txt")["version"] == 9
    backend.close()
