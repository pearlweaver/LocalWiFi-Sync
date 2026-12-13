import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class StubBackend:
    def __init__(self):
        self.requests = []
        self.responses = {}
        self.fail = False
        self.reject_count = 0
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"null") if length else None
                stub.requests.append(
                    {"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body}
                )
                if stub.fail:
                    self.send_response(500)
                    self.end_headers()
                    return
                if stub.reject_count > 0:
                    stub.reject_count -= 1
                    self.send_response(400)
                    self.end_headers()
                    return
                payload = stub.responses.get(self.path.split("?")[0], [])
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = _handle

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
