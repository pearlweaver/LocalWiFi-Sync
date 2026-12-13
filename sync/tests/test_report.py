import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sync.node import SyncConfig, SyncNode
from sync.report import Reporter


class StubBackend:
    def __init__(self):
        self.requests = []
        self.responses = {}
        self.fail = False
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"null") if length else None
                stub.requests.append(
                    {"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body}
                )
                if stub.fail:
                    self.send_response(500)
                    self.end_headers()
                    return
                payload = stub.responses.get(self.path.split("?")[0], [])
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = _handle

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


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
