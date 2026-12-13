import argparse
import os
import shutil
import socket
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from sync import constants
from sync.discovery import Discovery
from sync.files import conflict_path, safe_target, scan_folder, sha256_file
from sync.peer import FileReceiver, PeerConnection, serve_file
from sync.reconcile import decide, winner
from sync.report import Reporter
from sync.state import NodeState, bump_entry, recreate_entry


@dataclass
class SyncConfig:
    node_id: str
    network_id: int
    folder: Path
    port: int = constants.DEFAULT_TCP_PORT
    peers: list[tuple[str, int]] = field(default_factory=list)
    secret: str = ""
    state_dir: Path | None = None
    scan_interval: float = constants.SCAN_INTERVAL
    discovery_enabled: bool = True
    discovery_port: int = constants.DISCOVERY_PORT
    discovery_target: tuple[str, int] = ("255.255.255.255", constants.DISCOVERY_PORT)
    discovery_interval: float = constants.DISCOVERY_INTERVAL
    discovery_timeout: float = constants.DISCOVERY_TIMEOUT
    server_url: str = ""
    node_key: str = ""
    report_interval: float = 10.0


def parse_args(argv: list[str] | None = None) -> SyncConfig:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    parser = argparse.ArgumentParser(prog="sync.node", description="LocalWiFi-Sync sync node")
    parser.add_argument("--node-id", default=os.environ.get("SYNC_NODE_ID") or socket.gethostname())
    parser.add_argument("--network-id", type=int, default=os.environ.get("SYNC_NETWORK_ID"))
    parser.add_argument("--folder", default=os.environ.get("SYNC_FOLDER"))
    parser.add_argument("--port", type=int, default=constants.DEFAULT_TCP_PORT)
    parser.add_argument("--peer", action="append", default=[], metavar="HOST:PORT")
    parser.add_argument("--discovery-port", type=int, default=constants.DISCOVERY_PORT)
    parser.add_argument("--discovery-target", default=f"255.255.255.255:{constants.DISCOVERY_PORT}", metavar="HOST:PORT")
    parser.add_argument("--no-discovery", action="store_true")
    parser.add_argument("--secret", default=os.environ.get("SYNC_SECRET"))
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--scan-interval", type=float, default=constants.SCAN_INTERVAL)
    parser.add_argument("--server", default=os.environ.get("SYNC_SERVER_URL", ""), metavar="URL")
    parser.add_argument("--node-key", default=os.environ.get("NODE_KEY"))
    parser.add_argument("--report-interval", type=float, default=10.0)
    args = parser.parse_args(argv)

    if args.network_id is None:
        parser.error("--network-id (or SYNC_NETWORK_ID) is required")
    if not args.folder:
        parser.error("--folder (or SYNC_FOLDER) is required")
    if not args.secret:
        parser.error("--secret (or SYNC_SECRET) is required")
    if args.server and not args.node_key:
        parser.error("--node-key (or NODE_KEY) is required with --server")

    peers: list[tuple[str, int]] = []
    for item in args.peer:
        host, _, port = item.rpartition(":")
        if not host or not port.isdigit():
            parser.error(f"invalid --peer value: {item}")
        peers.append((host, int(port)))

    target_host, _, target_port = args.discovery_target.rpartition(":")
    if not target_host or not target_port.isdigit():
        parser.error(f"invalid --discovery-target value: {args.discovery_target}")

    state_dir = Path(args.state_dir) if args.state_dir else Path.home() / ".localwifi-sync" / f"node-{args.node_id}"
    return SyncConfig(
        node_id=args.node_id,
        network_id=args.network_id,
        folder=Path(args.folder).expanduser(),
        port=args.port,
        peers=peers,
        secret=args.secret,
        state_dir=state_dir,
        scan_interval=args.scan_interval,
        discovery_enabled=not args.no_discovery,
        discovery_port=args.discovery_port,
        discovery_target=(target_host, int(target_port)),
        server_url=args.server,
        node_key=args.node_key or "",
        report_interval=args.report_interval,
    )


class SyncNode:
    def __init__(self, config: SyncConfig):
        self.config = config
        self.config.folder.mkdir(parents=True, exist_ok=True)
        self.state = NodeState.load(config.node_id, config.state_dir)
        self.state_lock = threading.RLock()
        self.path_locks: dict[str, threading.Lock] = {}
        self.path_locks_guard = threading.Lock()
        self.peers: dict[str, PeerConnection] = {}
        self.receivers: dict[str, FileReceiver] = {}
        self.addr_nodes: dict[tuple[str, int], str] = {}
        self.peers_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.port = config.port
        self._listener: socket.socket | None = None
        self._threads: list[threading.Thread] = []
        self._desired_peers = list(config.peers)
        self._sent_changes: dict[str, dict] = {}
        self._pending: dict[str, dict] = {}
        self._peer_threads: list[threading.Thread] = []
        self._peer_threads_lock = threading.Lock()
        self.discovery = (
            Discovery(
                node_id=config.node_id,
                network_id=config.network_id,
                tcp_port=config.port,
                port=config.discovery_port,
                target=config.discovery_target,
                interval=config.discovery_interval,
                timeout=config.discovery_timeout,
            )
            if config.discovery_enabled
            else None
        )

    # ---- lifecycle -------------------------------------------------
    @property
    def node_id(self) -> str:
        return self.config.node_id

    @property
    def network_id(self) -> int:
        return self.config.network_id

    @property
    def secret(self) -> str:
        return self.config.secret

    def start(self) -> None:
        self._listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._listener.bind(("0.0.0.0", self.config.port))
        self._listener.listen()
        self._listener.settimeout(0.2)
        self.port = self._listener.getsockname()[1]
        if self.discovery is not None:
            self.discovery.tcp_port = self.port
            self.discovery.start()
        for target in (self._accept_loop, self._scan_loop, self._dial_loop):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            self._threads.append(thread)
        if self.config.server_url:
            thread = threading.Thread(target=self._report_loop, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self.stop_event.set()
        if self.discovery is not None:
            self.discovery.stop()
        if self._listener is not None:
            try:
                self._listener.close()
            except OSError:
                pass
            self._listener = None
        with self.peers_lock:
            peers = list(self.peers.values())
            self.peers.clear()
        for peer in peers:
            peer.close()
        with self._peer_threads_lock:
            peer_threads = list(self._peer_threads)
            self._peer_threads.clear()
        for thread in peer_threads:
            thread.join(timeout=3)
        for thread in self._threads:
            thread.join(timeout=3)
        self._threads = []

    def listener_port(self) -> int:
        return self.port

    def add_peer(self, host: str, port: int) -> None:
        self._desired_peers.append((host, port))

    def _accept_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                conn, addr = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            peer = PeerConnection(conn, self, addr, outbound=False)
            self._spawn_peer(peer)

    def _spawn_peer(self, peer: PeerConnection) -> None:
        thread = threading.Thread(target=self._run_peer, args=(peer,), daemon=True)
        with self._peer_threads_lock:
            self._peer_threads.append(thread)
        thread.start()

    def _dial_loop(self) -> None:
        next_attempt: dict[tuple[str, int], float] = {}
        while not self.stop_event.is_set():
            now = time.monotonic()
            desired = list(self._desired_peers)
            if self.discovery is not None:
                desired += [addr for addr in self.discovery.targets() if addr not in desired]
            for addr in desired:
                if now < next_attempt.get(addr, 0.0):
                    continue
                known = self.addr_nodes.get(addr)
                with self.peers_lock:
                    connected = known is not None and known in self.peers
                if connected:
                    continue
                next_attempt[addr] = now + constants.RECONNECT_DELAY
                try:
                    sock = socket.create_connection(addr, timeout=1)
                except OSError:
                    continue
                peer = PeerConnection(sock, self, addr, outbound=True)
                self._spawn_peer(peer)
            self.stop_event.wait(0.05)

    def _run_peer(self, peer: PeerConnection) -> None:
        try:
            peer.start()
        except (OSError, ValueError):
            peer.close()
        except Exception:  # noqa: BLE001 - a broken peer must not kill the process
            peer.close()

    def _scan_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.scan_once()
            except OSError:
                pass
            self.stop_event.wait(self.config.scan_interval)

    def _report_loop(self) -> None:
        reporter = Reporter(self)
        while not self.stop_event.is_set():
            try:
                reporter.heartbeat()
                reporter.push_pending()
                reporter.poll()
            except Exception:  # noqa: BLE001 - reporting must never stop sync
                pass
            self.stop_event.wait(self.config.report_interval)

    # ---- peer registry ---------------------------------------------
    def on_peer_ready(self, peer: PeerConnection) -> bool:
        peer_id = peer.peer_node_id

        def dialer(p: PeerConnection) -> str:
            return self.config.node_id if p.outbound else p.peer_node_id

        with self.peers_lock:
            existing = self.peers.get(peer_id)
            if existing is not None and dialer(existing) == dialer(peer):
                existing.close()
                existing = None
            if existing is not None and dialer(peer) > dialer(existing):
                self.peers[peer_id] = peer
                keep = True
                loser = existing
            elif existing is not None:
                keep = False
                loser = peer
            else:
                self.peers[peer_id] = peer
                keep = True
                loser = None
            self.receivers[peer_id] = FileReceiver(self.config.folder)
            if peer.outbound:
                self.addr_nodes[peer.addr] = peer_id
        if loser is not None:
            loser.close()
        if not keep:
            return False
        with self.state_lock:
            entries = self.state.manifest()
        try:
            peer.send({"type": "MANIFEST", "node_id": self.config.node_id, "entries": entries})
        except OSError:
            self.on_peer_closed(peer)
            peer.close()
            return False
        return True

    def on_peer_closed(self, peer: PeerConnection) -> None:
        with self.peers_lock:
            if self.peers.get(peer.peer_node_id) is peer:
                del self.peers[peer.peer_node_id]
                receiver = self.receivers.pop(peer.peer_node_id, None)
                if receiver is not None:
                    receiver.discard_all()

    def dispatch(self, peer: PeerConnection, msg: dict) -> None:
        handlers = {
            "MANIFEST": self.on_manifest,
            "CHANGE": self.on_change,
            "ACK": self.on_ack,
            "REQUEST": self.on_request,
            "FILE": self.on_file,
        }
        handler = handlers.get(msg.get("type"))
        if handler is None:
            raise ValueError(f"unknown message type: {msg.get('type')}")
        handler(peer, msg)

    def broadcast(self, msg: dict) -> None:
        with self.peers_lock:
            peers = list(self.peers.values())
        for peer in peers:
            try:
                peer.send(msg)
            except OSError:
                peer.close()

    # ---- local scanning --------------------------------------------
    @contextmanager
    def _path_state(self, path: str):
        with self.path_locks_guard:
            lock = self.path_locks.setdefault(path, threading.Lock())
        lock.acquire()
        self.state_lock.acquire()
        try:
            yield
        finally:
            self.state_lock.release()
            lock.release()

    def _change_msg(self, path: str, entry: dict, change_id: str | None = None) -> dict:
        return {
            "type": "CHANGE",
            "change_id": change_id or str(uuid4()),
            "network_id": self.config.network_id,
            "path": path,
            "base_version": entry["base_version"],
            "new_version": entry["version"],
            "node_id": entry["updated_by_node"],
            "hash": entry["hash"],
            "deleted": bool(entry.get("deleted")),
        }

    def scan_once(self) -> list[dict]:
        found = scan_folder(self.config.folder, ignore={self.config.state_dir.name})
        changes: list[dict] = []
        for path, (size, mtime) in found.items():
            full = self.config.folder / path
            with self._path_state(path):
                entry = self.state.get(path)
                if entry and not entry.get("deleted") and entry.get("mtime") == mtime and entry.get("size") == size:
                    continue
                try:
                    file_hash = sha256_file(full)
                except FileNotFoundError:
                    continue
                if entry and entry.get("hash") == file_hash and not entry.get("deleted"):
                    entry["mtime"], entry["size"] = mtime, size
                    continue
                if entry and entry.get("deleted"):
                    new = recreate_entry(entry, file_hash, self.config.node_id)
                else:
                    new = bump_entry(entry, file_hash, self.config.node_id)
                new["mtime"], new["size"] = mtime, size
                self.state.set_entry(path, new)
                changes.append(self._change_msg(path, new))
        for path, entry in list(self.state.files.items()):
            if entry.get("deleted") or path in found:
                continue
            with self._path_state(path):
                current = self.state.get(path)
                if current is None or current.get("deleted"):
                    continue
                new = bump_entry(current, "", self.config.node_id, deleted=True)
                self.state.set_entry(path, new)
                changes.append(self._change_msg(path, new))
        with self.state_lock:
            for change in changes:
                self.state.mark_handled(change["change_id"])
                self._queue_report({"type": "change", **{k: v for k, v in change.items() if k != "type"}})
            self.state.save()
        for change in changes:
            self._sent_changes[change["change_id"]] = {"path": change["path"]}
            self.broadcast(change)
        return changes

    # ---- incoming messages -----------------------------------------
    def _ack(self, change_id: str, status: str = "applied", entry: dict | None = None) -> dict:
        msg = {"type": "ACK", "change_id": change_id, "status": status}
        if entry is not None:
            msg.update({"version": entry["version"], "hash": entry["hash"],
                        "node_id": entry["updated_by_node"], "base_version": entry["base_version"]})
        return msg

    def _request(self, peer: PeerConnection, path: str, remote: dict, change_id: str | None) -> None:
        self._pending[(peer.peer_node_id, path)] = {
            "base_version": remote["base_version"],
            "node_id": remote["updated_by_node"],
            "version": remote["version"],
            "hash": remote["hash"],
            "change_id": change_id,
        }
        peer.send({"type": "REQUEST", "path": path, "version": remote["version"]})

    def _apply_tombstone(self, peer: PeerConnection, path: str, remote: dict, change_id: str | None) -> None:
        with self._path_state(path):
            target = safe_target(self.config.folder, path)
            if target.exists():
                target.unlink()
            entry = {
                "version": remote["version"],
                "hash": "",
                "base_version": remote["base_version"],
                "updated_by_node": remote["updated_by_node"],
                "deleted": True,
                "mtime": 0,
                "size": 0,
            }
            self.state.set_entry(path, entry)
            self.state.save()
        if change_id:
            self.broadcast(self._change_msg(path, entry, change_id))
            peer.send(self._ack(change_id))

    def _preserve_conflict(self, path: str, entry: dict) -> None:
        if not entry or entry.get("deleted"):
            return
        source = safe_target(self.config.folder, path)
        if not source.exists():
            return
        with self.state_lock:
            same_hash = any(
                other != path and not e.get("deleted") and e.get("hash") == entry["hash"]
                for other, e in self.state.files.items()
            )
        if same_hash:
            return
        target = safe_target(self.config.folder, conflict_path(path, self.config.node_id, entry["hash"]))
        if target.exists():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    def _queue_report(self, item: dict) -> None:
        while len(self.state.pending_reports) >= 500:
            self.state.pending_reports.pop(0)
        self.state.pending_reports.append(item)

    def _queue_conflict(self, path: str, local: dict, remote: dict) -> None:
        main, other = (local, remote) if winner(local, remote) == "local" else (remote, local)
        if not main.get("hash") or not other.get("hash"):
            return
        item = {
            "type": "conflict",
            "path": path,
            "base_version": local.get("base_version", 0),
            "main_node_id": main.get("updated_by_node") or "unknown",
            "main_hash": main["hash"],
            "other_node_id": other.get("updated_by_node") or "unknown",
            "other_hash": other["hash"],
        }
        with self.state_lock:
            if item not in self.state.pending_reports:
                self._queue_report(item)
                self.state.save()

    def _handle_incoming(self, peer: PeerConnection, path: str, remote: dict, change_id: str | None) -> None:
        with self.state_lock:
            local = self.state.get(path)
        decision = "apply" if local is None else decide(local, remote)
        if decision in ("conflict_incoming", "conflict_local") and local is not None:
            self._queue_conflict(path, local, remote)
        if decision == "ignore":
            if change_id:
                peer.send(self._ack(change_id))
        elif decision == "conflict_local":
            if change_id:
                peer.send(self._ack(change_id, "conflict", local))
        else:
            if decision == "conflict_incoming":
                self._preserve_conflict(path, local)
            if remote.get("deleted"):
                self._apply_tombstone(peer, path, remote, change_id)
            else:
                self._request(peer, path, remote, change_id)

    def on_change(self, peer: PeerConnection, msg: dict) -> None:
        change_id = msg["change_id"]
        remote = {
            "version": msg["new_version"],
            "hash": msg["hash"],
            "base_version": msg["base_version"],
            "updated_by_node": msg["node_id"],
            "deleted": bool(msg.get("deleted")),
        }
        path = msg["path"]
        with self.state_lock:
            if self.state.has_handled(change_id):
                peer.send(self._ack(change_id))
                return
            self.state.mark_handled(change_id)
            self.state.save()
        try:
            self._handle_incoming(peer, path, remote, change_id)
        except Exception:
            with self.state_lock:
                if change_id in self.state.handled:
                    self.state.handled.remove(change_id)
                    self.state.save()
            raise

    def on_manifest(self, peer: PeerConnection, msg: dict) -> None:
        for remote in msg.get("entries", []):
            self._handle_incoming(peer, remote["path"], remote, None)

    def on_ack(self, peer: PeerConnection, msg: dict) -> None:
        sent = self._sent_changes.pop(msg.get("change_id"), None)
        if msg.get("status") != "conflict" or sent is None:
            return
        path = sent["path"]
        with self.state_lock:
            local = self.state.get(path)
        if local is None or local.get("deleted"):
            return
        self._preserve_conflict(path, local)
        self._pending[(peer.peer_node_id, path)] = {
            "base_version": msg.get("base_version", local["base_version"]),
            "node_id": msg.get("node_id"),
            "version": msg.get("version"),
            "hash": msg.get("hash"),
            "change_id": None,
        }
        peer.send({"type": "REQUEST", "path": path, "version": msg.get("version")})

    def on_request(self, peer: PeerConnection, msg: dict) -> None:
        path = msg["path"]
        with self.state_lock:
            entry = self.state.get(path)
            if entry is None or entry.get("deleted"):
                return
            version, file_hash = entry["version"], entry["hash"]
        try:
            serve_file(peer, self.config.folder, path, version, file_hash)
        except (OSError, ValueError):
            pass

    def apply_server_change(self, change: dict) -> bool:
        change_id = change["change_id"]
        path = change["path"]
        deleted = change["hash"] == ""
        with self.state_lock:
            if self.state.has_handled(change_id):
                return False
            local = self.state.get(path)
        incoming = {
            "version": change["new_version"],
            "hash": change["hash"],
            "base_version": change["base_version"],
            "updated_by_node": change["node_id"],
            "deleted": deleted,
        }
        decision = "apply" if local is None else decide(local, incoming)
        if decision in ("ignore", "conflict_local"):
            with self.state_lock:
                self.state.mark_handled(change_id)
                self.state.save()
            return False
        if decision == "conflict_incoming":
            self._preserve_conflict(path, local)
        if deleted:
            with self._path_state(path):
                target = safe_target(self.config.folder, path)
                if target.exists():
                    target.unlink()
                entry = {
                    "version": change["new_version"],
                    "hash": "",
                    "base_version": change["base_version"],
                    "updated_by_node": change["node_id"],
                    "deleted": True,
                    "mtime": 0,
                    "size": 0,
                }
                self.state.set_entry(path, entry)
                self.state.mark_handled(change_id)
                self.state.save()
            self.broadcast(self._change_msg(path, entry, change_id))
            return True
        with self.state_lock:
            source = None
            if local is not None and local.get("hash") == change["hash"]:
                candidate = safe_target(self.config.folder, path)
                if candidate.exists():
                    source = candidate
            else:
                for other, entry in self.state.files.items():
                    if not entry.get("deleted") and entry.get("hash") == change["hash"]:
                        candidate = safe_target(self.config.folder, other)
                        if candidate.exists():
                            source = candidate
                            break
        if source is None:
            self._queue_server_change(change)
            return False
        try:
            with self._path_state(path):
                target = safe_target(self.config.folder, path)
                if source != target:
                    shutil.copy2(source, target)
                stat = target.stat()
                entry = {
                    "version": change["new_version"],
                    "hash": change["hash"],
                    "base_version": change["base_version"],
                    "updated_by_node": change["node_id"],
                    "deleted": False,
                    "mtime": stat.st_mtime_ns,
                    "size": stat.st_size,
                }
                self.state.set_entry(path, entry)
                self.state.mark_handled(change_id)
                self.state.server_pending = [c for c in self.state.server_pending if c["change_id"] != change_id]
                self.state.save()
        except OSError:
            self._queue_server_change(change)
            return False
        self.broadcast(self._change_msg(path, entry, change_id))
        return True

    def _queue_server_change(self, change: dict) -> None:
        with self.state_lock:
            known = {c["change_id"] for c in self.state.server_pending}
            if change["change_id"] not in known:
                while len(self.state.server_pending) >= 200:
                    self.state.server_pending.pop(0)
                self.state.server_pending.append(change)
                self.state.save()

    def on_file(self, peer: PeerConnection, msg: dict) -> None:
        receiver = self.receivers.get(peer.peer_node_id)
        if receiver is None:
            return
        path = msg["path"]
        key = (peer.peer_node_id, path)
        with self.state_lock:
            pending = self._pending.get(key)
        if pending is None:
            receiver.discard(path)
            return
        temp = receiver.feed(msg)
        if temp is None:
            return
        target = safe_target(self.config.folder, path)
        with self._path_state(path):
            pending = self._pending.pop(key, None)
            entry = self.state.get(path)
            if pending is None or (entry is not None and entry["version"] > msg["version"]):
                temp.unlink(missing_ok=True)
                return
            if target.exists():
                on_disk = sha256_file(target)
                if entry is None or on_disk != entry.get("hash"):
                    self._preserve_conflict(path, {"hash": on_disk, "deleted": False})
            temp.replace(target)
            stat = target.stat()
            new_entry = {
                "version": msg["version"],
                "hash": msg["hash"],
                "base_version": pending["base_version"],
                "updated_by_node": peer.peer_node_id,
                "deleted": False,
                "mtime": stat.st_mtime_ns,
                "size": stat.st_size,
            }
            self.state.set_entry(path, new_entry)
            self.state.save()
        change_id = pending.get("change_id")
        if change_id:
            self.broadcast(self._change_msg(path, new_entry, change_id))
            peer.send(self._ack(change_id))


def main(argv: list[str] | None = None) -> None:
    config = parse_args(argv)
    node = SyncNode(config)
    node.start()
    print(f"sync node {config.node_id} listening on port {node.listener_port()}")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()


if __name__ == "__main__":
    main()
