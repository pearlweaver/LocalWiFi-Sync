import base64
import hmac
import os
import socket
import threading
from hashlib import sha256

from sync.constants import PROTOCOL_VERSION
from sync.protocol import ProtocolError, recv_message, send_message


def make_nonce() -> str:
    return base64.b64encode(os.urandom(32)).decode("ascii")


def auth_mac(secret: str, nonce: str, network_id: int, node_id: str) -> str:
    message = f"{nonce}|{network_id}|{node_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, sha256).hexdigest()


class PeerConnection:
    def __init__(self, sock: socket.socket, node, addr: tuple[str, int], outbound: bool):
        self.sock = sock
        self.node = node
        self.addr = addr
        self.outbound = outbound
        self.peer_node_id: str | None = None
        self._send_lock = threading.Lock()
        self._closed = False

    def send(self, msg: dict) -> None:
        with self._send_lock:
            send_message(self.sock, msg)

    def handshake(self) -> str:
        nonce = make_nonce()
        self.send(
            {
                "type": "HELLO_ACK",
                "protocol": PROTOCOL_VERSION,
                "network_id": self.node.network_id,
                "node_id": self.node.node_id,
                "nonce": nonce,
            }
        )
        hello = recv_message(self.sock)
        if hello is None or hello.get("type") != "HELLO_ACK":
            raise ProtocolError("expected HELLO_ACK")
        if hello.get("protocol") != PROTOCOL_VERSION:
            raise ProtocolError("protocol version mismatch")
        if hello.get("network_id") != self.node.network_id:
            raise ProtocolError("network id mismatch")
        peer_node = hello.get("node_id")
        peer_nonce = hello.get("nonce")
        if not peer_node or not peer_nonce:
            raise ProtocolError("incomplete HELLO_ACK")

        self.send(
            {
                "type": "AUTH",
                "nonce": peer_nonce,
                "mac": auth_mac(self.node.secret, peer_nonce, self.node.network_id, self.node.node_id),
            }
        )
        auth = recv_message(self.sock)
        if auth is None or auth.get("type") != "AUTH":
            raise ProtocolError("expected AUTH")
        expected = auth_mac(self.node.secret, nonce, self.node.network_id, peer_node)
        if not hmac.compare_digest(str(auth.get("mac", "")), expected):
            raise ProtocolError("membership proof failed")
        self.peer_node_id = peer_node
        return peer_node

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
