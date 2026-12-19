"""Local stand-in for Lambda: POST /invoke/<function> with a JSON body.

    python dev_server.py            # listens on http://127.0.0.1:8787

The Next.js app talks to this when SOLVER_URL is set, so the whole product runs with no
AWS. Errors come back as {"errorType", "errorMessage"} with status 400, like Lambda.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from handlers import edit, layouts, parse_rules, persist, sample, simulate, solve, suggest_fixes, verify

FUNCTIONS = {
    "solve": solve.handler, "verify": verify.handler, "simulate": simulate.handler,
    "aggregate": simulate.aggregate, "suggest_fixes": suggest_fixes.handler,
    "parse_rules": parse_rules.handler, "edit": edit.handler, "layouts": layouts.handler,
    "sample": sample.handler,
}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        name = self.path.rstrip("/").split("/")[-1]
        fn = FUNCTIONS.get(name)
        if fn is None or not self.path.startswith("/invoke/"):
            return self._send(404, {"errorType": "NotFound", "errorMessage": f"No function {name}"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, fn(body))
        except Exception as exc:  # noqa: BLE001 - mirror Lambda: any error is a 400 with a name
            self._send(400, {"errorType": type(exc).__name__, "errorMessage": str(exc)})

    def _send(self, status: int, obj: dict):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep guest data out of logs
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    print(f"Solver dev server on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
