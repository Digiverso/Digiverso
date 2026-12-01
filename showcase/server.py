#!/usr/bin/env python3
"""Servidor local del showcase de Digiverso.

- Sirve la carpeta `showcase` en http://localhost:4173
- Hace de proxy hacia la API local en http://127.0.0.1:8000 para evitar CORS
- Solo usa la biblioteca estándar de Python (sin dependencias)

Uso:
    python server.py            # puerto 4173, proxy a 8000
    python server.py --port 5000 --api http://127.0.0.1:9000
"""

from __future__ import annotations

import argparse
import http.client
import mimetypes
import os
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROXY_PREFIXES = ("/api/", "/openapi.json", "/docs", "/redoc", "/media/")
HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}


def build_handler(api_base: str):
    parsed = urllib.parse.urlparse(api_base)
    api_host = parsed.hostname or "127.0.0.1"
    api_port = parsed.port or (443 if parsed.scheme == "https" else 80)
    api_secure = parsed.scheme == "https"

    class ShowcaseHandler(SimpleHTTPRequestHandler):
        server_version = "DigiversoShowcase/1.0"

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)

        # ---------- utilidades ----------
        def wants_proxy(self) -> bool:
            return any(self.path.startswith(prefix) for prefix in PROXY_PREFIXES)

        def log_message(self, fmt: str, *args) -> None:  # noqa: A003
            sys.stderr.write("[showcase] %s\n" % (fmt % args))

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            super().end_headers()

        # ---------- proxy ----------
        def proxy(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None

            conn_cls = http.client.HTTPSConnection if api_secure else http.client.HTTPConnection
            conn = conn_cls(api_host, api_port, timeout=20)

            headers = {
                key: value
                for key, value in self.headers.items()
                if key.lower() not in HOP_BY_HOP and key.lower() != "host"
            }
            headers["Host"] = f"{api_host}:{api_port}"

            try:
                conn.request(self.command, self.path, body=body, headers=headers)
                response = conn.getresponse()
                payload = response.read()

                self.send_response(response.status, response.reason)
                for key, value in response.getheaders():
                    if key.lower() in HOP_BY_HOP or key.lower() == "content-length":
                        continue
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()

                if self.command != "HEAD":
                    self.wfile.write(payload)
            except (ConnectionRefusedError, OSError, http.client.HTTPException) as error:
                message = (
                    "No se pudo conectar con la API local en %s.\n"
                    "Arranca el backend con: uvicorn app.main:app --port 8000\n"
                    "Detalle: %s\n"
                ) % (api_base, error)
                data = message.encode("utf-8")
                self.send_response(HTTPStatus.BAD_GATEWAY)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)
            finally:
                conn.close()

        # ---------- rutas ----------
        def do_GET(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                super().do_GET()

        def do_HEAD(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                super().do_HEAD()

        def do_POST(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def do_PUT(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def do_PATCH(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def do_DELETE(self) -> None:  # noqa: N802
            if self.wants_proxy():
                self.proxy()
            else:
                self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Idempotency-Key")
            self.end_headers()

        def list_directory(self, path):  # noqa: A003
            # Sin listados de directorio: siempre la portada.
            self.path = "/index.html"
            return super().do_GET()

    return ShowcaseHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor local del showcase de Digiverso")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SHOWCASE_PORT", "4173")))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--api",
        default=os.environ.get("DIGIVERSO_API", "http://127.0.0.1:8000"),
        help="URL base de la API local",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Abrir el navegador cuando el servidor esté listo",
    )
    args = parser.parse_args()

    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    mimetypes.add_type("image/svg+xml", ".svg")

    handler = build_handler(args.api)
    httpd = ThreadingHTTPServer((args.host, args.port), handler)

    print()
    print("  Digiverso Showcase")
    print("  ------------------")
    print(f"  Vitrina:  http://localhost:{args.port}")
    print(f"  API base: {args.api}  (proxy en /api, /docs, /openapi.json)")
    print("  Ctrl+C para detener")
    print()

    if args.open:
        url = f"http://localhost:{args.port}"
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
