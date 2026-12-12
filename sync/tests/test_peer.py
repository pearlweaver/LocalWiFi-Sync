import base64
import hashlib
import socket
import threading
from pathlib import Path

import pytest

from sync.files import sha256_file
from sync.peer import FileReceiver, PeerConnection, auth_mac, make_nonce, serve_file
from sync.protocol import ProtocolError


class StubNode:
    def __init__(self, node_id, network_id=1, secret="shared-secret"):
        self.node_id, self.network_id, self.secret = node_id, network_id, secret

    def peer_hello(self):
        return {}

    def on_peer_ready(self, peer):
        pass


def make_pair(secret_b="shared-secret", network_b=1):
    a_sock, b_sock = socket.socketpair()
    a = PeerConnection(a_sock, StubNode("alice-pc"), ("127.0.0.1", 1), True)
    b = PeerConnection(b_sock, StubNode("bob-laptop", network_b, secret_b), ("127.0.0.1", 2), False)
    return a, b


def run_both(a, b):
    results = {}

    def go(name, peer):
        try:
            results[name] = peer.handshake()
        except Exception as exc:  # noqa: BLE001
            results[name] = exc

    ta = threading.Thread(target=go, args=("a", a))
    tb = threading.Thread(target=go, args=("b", b))
    ta.start()
    tb.start()
    ta.join(timeout=5)
    tb.join(timeout=5)
    return results


def test_handshake_succeeds_with_the_same_secret():
    a, b = make_pair()
    results = run_both(a, b)
    assert results == {"a": "bob-laptop", "b": "alice-pc"}
    a.close()
    b.close()


def test_handshake_rejects_a_wrong_secret():
    a, b = make_pair(secret_b="wrong")
    results = run_both(a, b)
    assert all(isinstance(v, (ProtocolError, OSError)) for v in results.values())
    a.close()
    b.close()


def test_handshake_rejects_a_network_mismatch():
    a, b = make_pair(network_b=2)
    results = run_both(a, b)
    assert all(isinstance(v, (ProtocolError, OSError)) for v in results.values())
    a.close()
    b.close()


def test_mac_binds_the_nonce():
    assert auth_mac("s", "n1", 1, "a") != auth_mac("s", "n2", 1, "a")
    assert auth_mac("s", "n1", 1, "a") != auth_mac("s", "n1", 1, "b")
    assert make_nonce() != make_nonce()


def test_file_receiver_writes_only_after_a_hash_match(tmp_path):
    target = tmp_path / "notes.txt"
    data = b"hello world"
    h = hashlib.sha256(data).hexdigest()
    recv = FileReceiver(tmp_path)
    chunk = {"path": "notes.txt", "version": 1, "hash": h, "seq": 0, "last": True, "data": base64.b64encode(data).decode()}
    temp = recv.feed(chunk)
    assert temp is not None and temp.parent == tmp_path and temp.name.startswith(".lwsync-tmp-")
    assert not target.exists()
    temp.replace(target)
    assert target.read_bytes() == data
    assert not list(tmp_path.glob(".lwsync-tmp-*"))


def test_file_receiver_rejects_a_bad_hash(tmp_path):
    recv = FileReceiver(tmp_path)
    bad = {"path": "notes.txt", "version": 1, "hash": "0" * 64, "seq": 0, "last": True, "data": base64.b64encode(b"x").decode()}
    with pytest.raises(ProtocolError):
        recv.feed(bad)
    assert not (tmp_path / "notes.txt").exists()
    assert not list(tmp_path.glob(".lwsync-tmp-*"))


def test_serve_file_sends_chunks(tmp_path):
    source = tmp_path / "big.bin"
    source.write_bytes(b"x" * (1024 * 1024 + 10))
    sent = []

    class Sink:
        def send(self, msg):
            sent.append(msg)

    serve_file(Sink(), tmp_path, "big.bin", 3, sha256_file(source))
    assert len(sent) == 2
    assert sent[0]["last"] is False and sent[1]["last"] is True
    assert all(m["version"] == 3 for m in sent)
    joined = b"".join(base64.b64decode(m["data"]) for m in sent)
    assert joined == source.read_bytes()
