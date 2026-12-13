import json
import socket
import threading
import time

from sync.constants import DISCOVERY_INTERVAL, DISCOVERY_TIMEOUT, PROTOCOL_VERSION


def hello_message(node_id: str, network_id: int, tcp_port: int, hostname: str) -> dict:
    return {
        "type": "HELLO",
        "node_id": node_id,
        "hostname": hostname,
        "network_id": network_id,
        "tcp_port": tcp_port,
        "protocol": PROTOCOL_VERSION,
    }


def parse_hello(data: bytes, sender: tuple[str, int], own_node_id: str, network_id: int) -> tuple[str, int] | None:
    try:
        msg = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(msg, dict) or msg.get("type") != "HELLO":
        return None
    if msg.get("protocol") != PROTOCOL_VERSION:
        return None
    if msg.get("network_id") != network_id:
        return None
    if not msg.get("node_id") or msg.get("node_id") == own_node_id:
        return None
    port = msg.get("tcp_port")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        return None
    return sender[0], port


class PeerRegistry:
    def __init__(self) -> None:
        self._seen: dict[tuple[str, int], float] = {}
        self._lock = threading.Lock()

    def seen(self, addr: tuple[str, int], now: float) -> None:
        with self._lock:
            self._seen[addr] = now

    def active(self, now: float, timeout: float) -> list[tuple[str, int]]:
        with self._lock:
            return sorted(addr for addr, last in self._seen.items() if now - last <= timeout)

    def prune(self, now: float, timeout: float) -> list[tuple[str, int]]:
        with self._lock:
            expired = [addr for addr, last in self._seen.items() if now - last > timeout]
            for addr in expired:
                del self._seen[addr]
            return sorted(expired)


class Discovery:
    def __init__(
        self,
        node_id: str,
        network_id: int,
        tcp_port: int,
        port: int,
        target: tuple[str, int],
        interval: float = DISCOVERY_INTERVAL,
        timeout: float = DISCOVERY_TIMEOUT,
    ):
        self.node_id = node_id
        self.network_id = network_id
        self.tcp_port = tcp_port
        self.port = port
        self.target = target
        self.interval = interval
        self.timeout = timeout
        self.registry = PeerRegistry()
        self.stop_event = threading.Event()
        self._sock: socket.socket | None = None
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("", self.port))
        sock.settimeout(0.2)
        self._sock = sock
        for target in (self._send_loop, self._listen_loop):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self.stop_event.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        for thread in self._threads:
            thread.join(timeout=3)
        self._threads = []

    def targets(self) -> list[tuple[str, int]]:
        now = time.monotonic()
        self.registry.prune(now, self.timeout)
        return self.registry.active(now, self.timeout)

    def _send_loop(self) -> None:
        payload = json.dumps(
            hello_message(self.node_id, self.network_id, self.tcp_port, socket.gethostname())
        ).encode("utf-8")
        destinations = [self.target]
        loopback = ("127.255.255.255", self.port)
        if loopback not in destinations:
            destinations.append(loopback)
        while not self.stop_event.is_set():
            for destination in destinations:
                try:
                    self._sock.sendto(payload, destination)
                except OSError:
                    pass
            self.stop_event.wait(self.interval)

    def _listen_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                data, sender = self._sock.recvfrom(4096)
            except (socket.timeout, ConnectionResetError):
                # Windows can report an earlier UDP send to an unopened port here.
                continue
            except OSError:
                break
            try:
                addr = parse_hello(data, sender, self.node_id, self.network_id)
                if addr is not None:
                    self.registry.seen(addr, time.monotonic())
            except Exception:  # noqa: BLE001 - one bad datagram must not kill discovery
                continue
