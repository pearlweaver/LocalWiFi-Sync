import socket

import pytest

from sync import protocol
from sync.constants import MAX_MESSAGE


def pair():
    a, b = socket.socketpair()
    return a, b


def test_round_trip():
    a, b = pair()
    protocol.send_message(a, {"type": "PING", "n": 1})
    assert protocol.recv_message(b) == {"type": "PING", "n": 1}
    a.close()
    b.close()


def test_split_writes_are_reassembled():
    a, b = pair()
    payload = protocol.encode_message({"type": "MANIFEST", "entries": [{"path": "x" * 100}]})
    for i in range(0, len(payload), 7):
        a.sendall(payload[i:i + 7])
    assert protocol.recv_message(b)["entries"][0]["path"] == "x" * 100
    a.close()
    b.close()


def test_oversized_message_is_rejected():
    a, b = pair()
    a.sendall((MAX_MESSAGE + 1).to_bytes(4, "big"))
    with pytest.raises(protocol.ProtocolError):
        protocol.recv_message(b)
    a.close()
    b.close()


def test_invalid_json_is_rejected():
    a, b = pair()
    a.sendall((3).to_bytes(4, "big") + b"{o}")
    with pytest.raises(protocol.ProtocolError):
        protocol.recv_message(b)
    a.close()
    b.close()


def test_eof_returns_none():
    a, b = pair()
    a.close()
    assert protocol.recv_message(b) is None
    b.close()
