import socket
import threading

from sync.peer import PeerConnection, auth_mac, make_nonce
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
