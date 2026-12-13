import socket
import time

import pytest

from sync.node import SyncConfig, SyncNode
from sync.peer import FileReceiver
from sync.tests.helpers import StubBackend


def wait_for(predicate, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def free_udp_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def make_config(tmp_path, node_id, port=0, secret="test-secret", network_id=1, **extra):
    folder = tmp_path / node_id / "share"
    folder.mkdir(parents=True, exist_ok=True)
    return SyncConfig(
        node_id=node_id,
        network_id=network_id,
        folder=folder,
        port=port,
        peers=[],
        secret=secret,
        state_dir=tmp_path / node_id / "state",
        scan_interval=0.05,
        **extra,
    )


def test_new_file_syncs_to_the_peer(tmp_path):
    a = SyncNode(make_config(tmp_path, "alice-pc"))
    b = SyncNode(make_config(tmp_path, "bob-laptop"))
    b.start()
    a.add_peer("127.0.0.1", b.listener_port())
    a.start()
    try:
        (a.config.folder / "notes.txt").write_text("hello")
        assert wait_for(lambda: (b.config.folder / "notes.txt").exists())
        assert (b.config.folder / "notes.txt").read_text() == "hello"
    finally:
        a.stop()
        b.stop()


def test_edits_and_deletes_propagate(tmp_path):
    a = SyncNode(make_config(tmp_path, "alice-pc"))
    b = SyncNode(make_config(tmp_path, "bob-laptop"))
    b.start()
    a.add_peer("127.0.0.1", b.listener_port())
    a.start()
    try:
        target = a.config.folder / "notes.txt"
        target.write_text("v1")
        peer_file = b.config.folder / "notes.txt"
        assert wait_for(lambda: peer_file.exists() and peer_file.read_text() == "v1")
        target.write_text("v2 changed")
        assert wait_for(lambda: peer_file.exists() and peer_file.read_text() == "v2 changed")
        target.unlink()
        assert wait_for(lambda: not peer_file.exists())
    finally:
        a.stop()
        b.stop()


def test_same_version_conflict_is_symmetric(tmp_path):
    port_a, port_b = free_port(), free_port()
    a = SyncNode(make_config(tmp_path, "alice-pc", port=port_a))
    b = SyncNode(make_config(tmp_path, "bob-laptop", port=port_b))
    b.start()
    a.add_peer("127.0.0.1", port_b)
    a.start()
    try:
        notes_a = a.config.folder / "notes.txt"
        notes_b = b.config.folder / "notes.txt"
        notes_a.write_text("base")
        assert wait_for(lambda: notes_b.exists() and "notes.txt" in b.state.files)
    finally:
        a.stop()
        b.stop()

    notes_a.write_text("from alice")
    notes_b.write_text("from bob")

    a2 = SyncNode(make_config(tmp_path, "alice-pc", port=port_a))
    b2 = SyncNode(make_config(tmp_path, "bob-laptop", port=port_b))
    b2.start()
    a2.add_peer("127.0.0.1", port_b)
    a2.start()
    try:
        notes_a = a2.config.folder / "notes.txt"
        notes_b = b2.config.folder / "notes.txt"
        assert wait_for(lambda: notes_a.read_text() == notes_b.read_text() == "from bob")
        assert wait_for(
            lambda: list(a2.config.folder.glob("notes.txt.conflict-*"))
            and list(b2.config.folder.glob("notes.txt.conflict-*"))
        )
        conflict_a = list(a2.config.folder.glob("notes.txt.conflict-*"))
        conflict_b = list(b2.config.folder.glob("notes.txt.conflict-*"))
        assert len(conflict_a) == 1 and len(conflict_b) == 1
        assert conflict_a[0].name == conflict_b[0].name
        assert conflict_a[0].read_text() == conflict_b[0].read_text() == "from alice"
    finally:
        a2.stop()
        b2.stop()


def test_tombstone_is_not_resurrected(tmp_path):
    port_a, port_b = free_port(), free_port()
    a = SyncNode(make_config(tmp_path, "alice-pc", port=port_a))
    b = SyncNode(make_config(tmp_path, "bob-laptop", port=port_b))
    b.start()
    a.add_peer("127.0.0.1", port_b)
    a.start()
    try:
        (a.config.folder / "notes.txt").write_text("keep me")
        assert wait_for(lambda: (b.config.folder / "notes.txt").exists())
        a.stop()
        (a.config.folder / "notes.txt").unlink()
        a = SyncNode(make_config(tmp_path, "alice-pc", port=port_a))
        a.add_peer("127.0.0.1", port_b)
        a.start()
        assert wait_for(lambda: not (b.config.folder / "notes.txt").exists())
        time.sleep(0.5)
        assert not (a.config.folder / "notes.txt").exists()
        assert not (b.config.folder / "notes.txt").exists()
    finally:
        a.stop()
        b.stop()


def test_recreated_file_beats_the_tombstone(tmp_path):
    a = SyncNode(make_config(tmp_path, "alice-pc"))
    b = SyncNode(make_config(tmp_path, "bob-laptop"))
    b.start()
    a.add_peer("127.0.0.1", b.listener_port())
    a.start()
    try:
        target = a.config.folder / "notes.txt"
        target.write_text("one")
        peer_file = b.config.folder / "notes.txt"
        assert wait_for(lambda: peer_file.exists())
        target.unlink()
        assert wait_for(lambda: not peer_file.exists())
        target.write_text("two")
        assert wait_for(lambda: peer_file.exists() and peer_file.read_text() == "two")
    finally:
        a.stop()
        b.stop()


def test_wrong_secret_never_moves_files(tmp_path):
    a = SyncNode(make_config(tmp_path, "alice-pc", secret="one"))
    b = SyncNode(make_config(tmp_path, "bob-laptop", secret="two"))
    b.start()
    a.add_peer("127.0.0.1", b.listener_port())
    a.start()
    try:
        (a.config.folder / "notes.txt").write_text("secret")
        time.sleep(0.8)
        assert list(b.config.folder.iterdir()) == []
        assert list(a.config.folder.glob("*.txt")) == [a.config.folder / "notes.txt"]
    finally:
        a.stop()
        b.stop()


def test_discovery_finds_the_peer_without_manual_peers(tmp_path):
    port_a, port_b = free_udp_port(), free_udp_port()
    a = SyncNode(make_config(tmp_path, "alice-pc", discovery_port=port_a, discovery_target=("127.0.0.1", port_b)))
    b = SyncNode(make_config(tmp_path, "bob-laptop", discovery_port=port_b, discovery_target=("127.0.0.1", port_a)))
    b.start()
    a.start()
    try:
        (a.config.folder / "found.txt").write_text("hello")
        assert wait_for(lambda: (b.config.folder / "found.txt").exists())
        a.add_peer("127.0.0.1", 1)
        time.sleep(0.3)
        assert ("127.0.0.1", 1) in a._desired_peers
    finally:
        a.stop()
        b.stop()


def test_discovery_ignores_other_networks(tmp_path):
    port_a, port_b = free_udp_port(), free_udp_port()
    a = SyncNode(make_config(tmp_path, "alice-pc", discovery_port=port_a, discovery_target=("127.0.0.1", port_b)))
    b = SyncNode(make_config(tmp_path, "bob-laptop", network_id=2, discovery_port=port_b,
                             discovery_target=("127.0.0.1", port_a)))
    b.start()
    a.start()
    try:
        (a.config.folder / "no.txt").write_text("x")
        time.sleep(0.5)
        assert a.discovery.targets() == []
        assert list(b.peers) == [] and not (b.config.folder / "no.txt").exists()
    finally:
        a.stop()
        b.stop()


def test_reporter_thread_runs_and_stops(tmp_path):
    stub = StubBackend()
    node = SyncNode(make_config(tmp_path, "alice-pc", server_url=stub.url, node_key="k", report_interval=0.05))
    node.start()
    try:
        assert wait_for(lambda: any(r["path"].endswith("/nodes/alice-pc") for r in stub.requests))
    finally:
        node.stop()
    count = len(stub.requests)
    time.sleep(0.2)
    assert len(stub.requests) == count
    stub.close()


def test_path_traversal_is_refused(tmp_path):
    receiver = FileReceiver(tmp_path)
    with pytest.raises(ValueError):
        receiver.feed({"path": "../escape.txt", "version": 1, "hash": "0" * 64, "seq": 0, "last": True, "data": ""})
    with pytest.raises(ValueError):
        receiver.feed({"path": "/etc/passwd", "version": 1, "hash": "0" * 64, "seq": 0, "last": True, "data": ""})
    with pytest.raises(ValueError):
        receiver.feed({"path": ".", "version": 1, "hash": "0" * 64, "seq": 0, "last": True, "data": ""})
    assert not (tmp_path.parent / "escape.txt").exists()
    assert not list(tmp_path.parent.glob(".lwsync-tmp-*"))


class StubPeer:
    def __init__(self, node_id="bob-laptop", fail_send=False):
        self.peer_node_id = node_id
        self.addr = ("127.0.0.1", 1)
        self.outbound = True
        self.fail_send = fail_send
        self.sent = []
        self.closed = False

    def send(self, msg):
        if self.fail_send:
            raise OSError("peer gone")
        self.sent.append(msg)

    def close(self):
        self.closed = True


def test_apply_preserves_an_edit_made_during_transfer(tmp_path):
    import base64
    import hashlib
    from sync.node import SyncConfig, SyncNode

    folder = tmp_path / "share"
    folder.mkdir()
    (folder / "notes.txt").write_text("local A")
    local_hash = hashlib.sha256(b"local A").hexdigest()
    node = SyncNode(SyncConfig(node_id="alice-pc", network_id=1, folder=folder, port=0, peers=[],
                               secret="s", state_dir=tmp_path / "state", scan_interval=60))
    with node.state_lock:
        node.state.set_entry("notes.txt", {"version": 5, "hash": local_hash, "base_version": 4,
                                           "updated_by_node": "alice-pc", "deleted": False, "mtime": 0, "size": 6})
        node.state.save()
    peer = StubPeer()
    node.receivers["bob-laptop"] = FileReceiver(folder)
    node._pending[("bob-laptop", "notes.txt")] = {"base_version": 4, "node_id": "bob-laptop", "version": 6,
                                                  "hash": hashlib.sha256(b"remote B").hexdigest(), "change_id": None}
    remote = b"remote B"
    chunks = [remote[:4], remote[4:]]
    for seq, block in enumerate(chunks):
        node.on_file(peer, {"type": "FILE", "path": "notes.txt", "version": 6,
                            "hash": hashlib.sha256(remote).hexdigest(), "seq": seq,
                            "last": seq == len(chunks) - 1, "data": base64.b64encode(block).decode()})
        if seq == 0:
            (folder / "notes.txt").write_text("edited mid transfer")
    conflicts = list(folder.glob("notes.txt.conflict-*"))
    assert len(conflicts) == 1 and conflicts[0].read_text() == "edited mid transfer"
    assert (folder / "notes.txt").read_text() == "remote B"


def test_manifest_send_failure_unregisters_the_peer(tmp_path):
    from sync.node import SyncConfig, SyncNode

    node = SyncNode(SyncConfig(node_id="alice-pc", network_id=1, folder=tmp_path / "share", port=0,
                               peers=[], secret="s", state_dir=tmp_path / "state", scan_interval=60))
    peer = StubPeer(fail_send=True)
    assert node.on_peer_ready(peer) is False
    assert "bob-laptop" not in node.peers
    assert peer.closed


def test_a_failed_change_is_not_marked_handled(tmp_path):
    from sync.node import SyncConfig, SyncNode

    node = SyncNode(SyncConfig(node_id="alice-pc", network_id=1, folder=tmp_path / "share", port=0,
                               peers=[], secret="s", state_dir=tmp_path / "state", scan_interval=60))
    peer = StubPeer()
    bad = {"type": "CHANGE", "change_id": "change-1", "network_id": 1, "path": "notes.txt",
           "base_version": 0, "new_version": 1, "node_id": "bob-laptop", "hash": "a" * 64}
    node.on_change(peer, bad)  # requests the file, keeps the id
    assert node.state.has_handled("change-1")

    broken = {"type": "CHANGE", "change_id": "change-2", "network_id": 1}
    with pytest.raises(KeyError):
        node.on_change(peer, broken)
    assert not node.state.has_handled("change-2")
