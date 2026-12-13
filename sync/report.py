import json
import socket
import urllib.error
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
            except (urllib.error.URLError, OSError, ValueError):
                break
            with self.node.state_lock:
                if item in self.node.state.pending_reports:
                    self.node.state.pending_reports.remove(item)
                    self.node.state.save()
            pushed += 1
        return pushed
