import json
import socket
from typing import Optional

from sync.constants import MAX_MESSAGE


class ProtocolError(Exception):
    """A peer sent something that does not follow the sync protocol."""


def encode_message(msg: dict) -> bytes:
    payload = json.dumps(msg, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_MESSAGE:
        raise ProtocolError(f"message too large: {len(payload)} bytes")
    return len(payload).to_bytes(4, "big") + payload


def send_message(sock: socket.socket, msg: dict) -> None:
    sock.sendall(encode_message(msg))


def recv_exact(sock: socket.socket, size: int) -> Optional[bytes]:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            return None
        data += chunk
    return data


def recv_message(sock: socket.socket) -> Optional[dict]:
    header = recv_exact(sock, 4)
    if header is None:
        return None
    length = int.from_bytes(header, "big")
    if length > MAX_MESSAGE:
        raise ProtocolError(f"message too large: {length} bytes")
    body = recv_exact(sock, length)
    if body is None:
        return None
    try:
        msg = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("invalid message body") from exc
    if not isinstance(msg, dict):
        raise ProtocolError("message must be a JSON object")
    return msg
