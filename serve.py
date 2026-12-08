"""Lightweight local HTTP server for the MP Transparency Tracker web frontend."""

from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
from pathlib import Path

PUBLIC_DIR = Path(__file__).resolve().parent / "public"


class _QuietNoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Serve static files from public/ with proper UTF-8 MIME types and no-cache headers."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
    }

    def do_GET(self) -> None:
        clean_path = self.path.split("?", 1)[0]
        if clean_path.startswith("/mp/"):
            self.path = "/index.html"
        super().do_GET()

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the MP Transparency Tracker frontend.")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    args = parser.parse_args()

    handler = functools.partial(_QuietNoCacheHandler, directory=str(PUBLIC_DIR))
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer((args.host, args.port), handler) as httpd:
        print(f"MPCheckUK serving {PUBLIC_DIR} at http://{args.host}:{args.port}", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
