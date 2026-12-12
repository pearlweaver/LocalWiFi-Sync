import base64
import hashlib
import hmac
import os
import socket
import threading
from hashlib import sha256
from pathlib import Path

from sync.constants import CHUNK_SIZE, PROTOCOL_VERSION
from sync.files import safe_target, temp_path, write_temp_chunk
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

    def start(self) -> None:
        self.sock.settimeout(5)
        try:
            self.handshake()
        finally:
            self.sock.settimeout(None)
        if not self.node.on_peer_ready(self):
            self.close()
            return
        threading.Thread(target=self._read_loop, daemon=True).start()

    def _read_loop(self) -> None:
        try:
            while not self._closed:
                msg = recv_message(self.sock)
                if msg is None:
                    break
                self.node.dispatch(self, msg)
        except (ProtocolError, OSError, ValueError):
            pass
        finally:
            try:
                self.node.on_peer_closed(self)
            finally:
                self.close()


class FileReceiver:
    def __init__(self, root: Path):
        self.root = root
        self.pending: dict[str, dict] = {}

    def feed(self, msg: dict) -> Path | None:
        """Write one chunk. On the final chunk with a matching hash, returns
        the temporary path; the caller renames it into place."""
        path = msg["path"]
        target = safe_target(self.root, path)
        entry = self.pending.get(path)
        if entry is None:
            entry = {"temp": temp_path(target), "digest": hashlib.sha256(), "first": True}
            self.pending[path] = entry
        try:
            data = base64.b64decode(msg.get("data", ""))
            write_temp_chunk(entry["temp"], data, entry["first"])
        except Exception:
            self.discard(path)
            raise
        entry["first"] = False
        entry["digest"].update(data)
        if not msg.get("last"):
            return None
        del self.pending[path]
        if entry["digest"].hexdigest() != msg.get("hash"):
            entry["temp"].unlink(missing_ok=True)
            raise ProtocolError("file hash mismatch")
        return entry["temp"]

    def discard(self, path: str) -> None:
        entry = self.pending.pop(path, None)
        if entry is not None:
            entry["temp"].unlink(missing_ok=True)

    def discard_all(self) -> None:
        for path in list(self.pending):
            self.discard(path)


def serve_file(peer, root: Path, rel_path: str, version: int, file_hash: str) -> None:
    target = safe_target(root, rel_path)

    def send_chunk(block: bytes, seq: int, last: bool) -> None:
        peer.send(
            {
                "type": "FILE",
                "path": rel_path,
                "version": version,
                "hash": file_hash,
                "seq": seq,
                "last": last,
                "data": base64.b64encode(block).decode("ascii"),
            }
        )

    with open(target, "rb") as fh:
        current = fh.read(CHUNK_SIZE)
        if not current:
            send_chunk(b"", 0, True)
            return
        seq = 0
        while True:
            following = fh.read(CHUNK_SIZE)
            if not following:
                send_chunk(current, seq, True)
                return
            send_chunk(current, seq, False)
            current = following
            seq += 1
