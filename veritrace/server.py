"""REST API + web UI on the standard library only — no install step.

    python -m veritrace serve --port 8080     # or PORT env (Render/Railway)

Routes:
    GET  /                              web UI
    GET  /health
    POST /admin/load_specs              {"specs": [...]}
    POST /agents/specguard/check        {submittal}
    POST /ask                           {"question": "..."}
    POST /agents/schedule/assess        {"activities": [...]}
    POST /agents/supply/impact          {"graph": {...}, "disrupted": "..."}
    GET  /audit/verify

Security: API-key auth on writes when VERITRACE_API_KEY is set,
per-IP rate limiting, 256 KB body cap, security headers, strict JSON.
See docs/SECURITY.md.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .llm import LLMRephraser
from .orchestrator import VeriTrace
from .security import RateLimiter, api_key_ok, auth_required_for

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_BODY = 256 * 1024


def make_handler(app: VeriTrace, limiter: RateLimiter | None = None):
    limiter = limiter or RateLimiter()
    rephraser = LLMRephraser()

    class Handler(BaseHTTPRequestHandler):
        # ---------------------------------------------------------- helpers
        def _headers(self, status: int, content_type: str, length: int) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'")
            cors = os.environ.get("VERITRACE_CORS_ORIGIN", "")
            if cors:
                self.send_header("Access-Control-Allow-Origin", cors)
                self.send_header("Access-Control-Allow-Headers",
                                 "Content-Type, X-API-Key")
                self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.end_headers()

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, indent=2).encode()
            self._headers(status, "application/json", len(body))
            self.wfile.write(body)

        def _gate(self) -> bool:
            """Rate limit + auth. Returns False if the request was rejected."""
            if not limiter.allow(self.client_address[0]):
                self._send(429, {"error": "rate limit exceeded"})
                return False
            if auth_required_for(self.command, self.path) and not api_key_ok(
                    self.headers.get("X-API-Key")):
                self._send(401, {"error": "missing or invalid X-API-Key"})
                return False
            return True

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                raise ValueError("request body too large (256 KB cap)")
            raw = self.rfile.read(length) or b"{}"
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError("JSON body must be an object")
            return parsed

        # ------------------------------------------------------------ routes
        def do_GET(self):  # noqa: N802 (stdlib naming)
            if not self._gate():
                return
            if self.path in ("/", "/index.html"):
                page = (STATIC_DIR / "index.html").read_bytes()
                self._headers(200, "text/html; charset=utf-8", len(page))
                self.wfile.write(page)
            elif self.path == "/health":
                self._send(200, {"status": "ok", "documents": len(app.index),
                                 "specs": len(app.specguard.specs),
                                 "audit_entries": len(app.audit),
                                 "llm_configured": rephraser.configured})
            elif self.path == "/audit/verify":
                self._send(200, app.verify_audit())
            else:
                self._send(404, {"error": f"no such route: {self.path}"})

        def do_POST(self):  # noqa: N802
            if not self._gate():
                return
            try:
                body = self._body()
                if self.path == "/admin/load_specs":
                    self._send(200, {"loaded": app.specguard.load_specs(body["specs"])})
                elif self.path == "/agents/specguard/check":
                    self._send(200, app.specguard.check(body))
                elif self.path == "/ask":
                    result = app.brain.ask(body["question"], body.get("top_k", 3))
                    rephrased = rephraser.rephrase(body["question"],
                                                   result["citations"])
                    if rephrased:
                        result["answer"] = rephrased
                        result["rephrased_by_llm"] = True
                    self._send(200, result)
                elif self.path == "/agents/schedule/assess":
                    self._send(200, app.schedule_sentry.assess(body["activities"]))
                elif self.path == "/agents/supply/impact":
                    self._send(200, app.supply_chain_eye.impact(
                        body["graph"], body["disrupted"]))
                else:
                    self._send(404, {"error": f"no such route: {self.path}"})
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                self._send(422, {"error": str(exc)})

        def do_HEAD(self):  # noqa: N802
            self._headers(200, "text/plain", 0)

        def do_OPTIONS(self):  # noqa: N802
            self._headers(204, "text/plain", 0)

        def log_message(self, *args):  # keep stdout clean
            pass

    return Handler


def serve(port: int | None = None, audit_path: str | None = None) -> None:
    port = port or int(os.environ.get("PORT", "8080"))
    app = VeriTrace(audit_path=audit_path)
    print("seed:", app.load_seed_data(), flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(app))
    print(f"VeriTrace on http://0.0.0.0:{port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
