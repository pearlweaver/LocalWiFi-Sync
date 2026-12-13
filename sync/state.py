import json
import os
from pathlib import Path

from sync.constants import HANDLED_LIMIT

MANIFEST_KEYS = ("version", "hash", "size", "base_version", "updated_by_node", "deleted")


def bump_entry(prev: dict | None, file_hash: str, node_id: str, deleted: bool = False) -> dict:
    base = prev["version"] if prev else 0
    return {
        "version": base + 1,
        "hash": "" if deleted else file_hash,
        "base_version": base,
        "updated_by_node": node_id,
        "deleted": deleted,
        "mtime": 0,
        "size": 0,
    }


def recreate_entry(tombstone: dict, file_hash: str, node_id: str) -> dict:
    return {
        "version": tombstone["version"] + 1,
        "hash": file_hash,
        "base_version": tombstone["version"],
        "updated_by_node": node_id,
        "deleted": False,
        "mtime": 0,
        "size": 0,
    }


class NodeState:
    def __init__(self, node_id: str, state_dir: Path):
        self.node_id = node_id
        self.state_dir = state_dir
        self.files: dict[str, dict] = {}
        self.handled: list[str] = []
        self.pending_reports: list[dict] = []
        self.poll_cursor: str | None = None
        self.poll_after_id: str | None = None
        self.server_pending: list[str] = []

    @property
    def path(self) -> Path:
        return self.state_dir / "state.json"

    @classmethod
    def load(cls, node_id: str, state_dir: Path) -> "NodeState":
        state = cls(node_id, state_dir)
        path = state.path
        if not path.exists():
            return state
        try:
            data = json.loads(path.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            os.replace(path, state.state_dir / "state.json.corrupt")
            return state
        if data.get("node_id") != node_id:
            return state
        state.files = data.get("files", {})
        state.handled = data.get("handled", [])
        state.pending_reports = data.get("pending_reports", [])
        state.poll_cursor = data.get("poll_cursor")
        state.poll_after_id = data.get("poll_after_id")
        state.server_pending = data.get("server_pending", [])
        return state

    def save(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        temp = self.state_dir / "state.json.tmp"
        temp.write_text(
            json.dumps(
                {
                    "node_id": self.node_id,
                    "files": self.files,
                    "handled": self.handled,
                    "pending_reports": self.pending_reports,
                    "poll_cursor": self.poll_cursor,
                    "poll_after_id": self.poll_after_id,
                    "server_pending": self.server_pending,
                }
            )
        )
        os.replace(temp, self.path)

    def manifest(self) -> list[dict]:
        return [
            {
                "path": path,
                "version": entry.get("version"),
                "hash": entry.get("hash", ""),
                "size": entry.get("size", 0),
                "base_version": entry.get("base_version"),
                "updated_by_node": entry.get("updated_by_node"),
                "deleted": entry.get("deleted", False),
            }
            for path, entry in sorted(self.files.items())
        ]

    def has_handled(self, change_id: str) -> bool:
        return change_id in self.handled

    def mark_handled(self, change_id: str) -> None:
        if change_id in self.handled:
            return
        self.handled.append(change_id)
        if len(self.handled) > HANDLED_LIMIT:
            self.handled = self.handled[-HANDLED_LIMIT:]

    def get(self, path: str) -> dict | None:
        return self.files.get(path)

    def set_entry(self, path: str, entry: dict) -> None:
        self.files[path] = entry

    def remove_entry(self, path: str) -> None:
        self.files.pop(path, None)
