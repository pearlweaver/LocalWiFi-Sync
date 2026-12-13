import json
import socket
import urllib.error
import urllib.parse
import urllib.request


class Reporter:
    def __init__(self, node):
        self.node = node
        self.base = node.config.server_url.rstrip("/")

    def _request(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            f"{self.base}/api/v1{path}",
            data=data,
            method=method,
            headers={"X-Node-Key": self.node.config.node_key, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw) if raw else None

    def heartbeat(self) -> None:
        try:
            self._request(
                "PUT",
                f"/networks/{self.node.network_id}/nodes/{self.node.node_id}",
                {"hostname": socket.gethostname()},
            )
        except (urllib.error.URLError, OSError):
            pass

    def push_pending(self) -> int:
        pushed = 0
        for item in list(self.node.state.pending_reports):
            payload = {key: value for key, value in item.items() if key != "type"}
            try:
                if item["type"] == "change":
                    self._request("POST", f"/networks/{self.node.network_id}/changes", payload)
                else:
                    self._request("POST", f"/networks/{self.node.network_id}/conflicts", payload)
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403) or exc.code >= 500:
                    break
                # The backend rejected this item permanently; drop it so the
                # queue is not blocked forever.
                with self.node.state_lock:
                    if item in self.node.state.pending_reports:
                        self.node.state.pending_reports.remove(item)
                        self.node.state.save()
                continue
            except (urllib.error.URLError, OSError, ValueError):
                break
            with self.node.state_lock:
                if item in self.node.state.pending_reports:
                    self.node.state.pending_reports.remove(item)
                    self.node.state.save()
            pushed += 1
        return pushed

    def poll(self) -> int:
        node = self.node
        with node.state_lock:
            cursor = node.state.poll_cursor
            after_id = node.state.poll_after_id
            pending = list(node.state.server_pending)
        starting_out = cursor is None
        applied = 0
        for change in pending:
            if node.apply_server_change(change):
                applied += 1
        path = f"/networks/{node.network_id}/changes"
        while True:
            params = {"since": cursor} if cursor is not None else {}
            if after_id is not None:
                params["after_id"] = after_id
            suffix = "?" + urllib.parse.urlencode(params) if params else ""
            changes = self._request("GET", path + suffix) or []
            if not changes:
                break
            next_cursor = (changes[-1]["created_at"], changes[-1]["change_id"])
            if next_cursor == (cursor, after_id):
                break
            if starting_out:
                # Keep the initialization behavior: establish a baseline without replaying history.
                with node.state_lock:
                    for change in changes:
                        node.state.mark_handled(change["change_id"])
            else:
                for change in changes:
                    if node.apply_server_change(change):
                        applied += 1
            cursor, after_id = next_cursor
            if len(changes) < 500:
                break
        with node.state_lock:
            node.state.poll_cursor = cursor
            node.state.poll_after_id = after_id
            node.state.save()
        return applied
