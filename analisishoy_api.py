"""API HTTP de solo lectura para exponer Analisishoy_<fecha> a otra app en la LAN.

Lee los archivos que genera appMonitoreo.py en CARPETA_PROCESADOS:
  - Analisishoy_<YYYYMMDD>.jsonl  (una coincidencia por línea, escrito al detectar cada una)
  - Analisishoy_<YYYYMMDD>.md     (informe Markdown para humanos)

Endpoints (GET):
  /                         info del servicio
  /health                   estado
  /analisishoy              fechas disponibles
  /analisishoy/hoy          coincidencias de hoy (JSON)
  /analisishoy/<YYYYMMDD>   coincidencias de un día (JSON)
  /analisishoy/hoy.md       Markdown crudo de hoy
  /analisishoy/<YYYYMMDD>.md  Markdown crudo de un día

Auth opcional: si se define token (o env ANALISISHOY_API_TOKEN), se exige
cabecera X-API-Key o ?token=... . Sin token, abierto en la LAN.
"""

import os
import re
import json
import hmac
import socket
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

_server = None
_lock = threading.Lock()


def _lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return "127.0.0.1"


def _leer_jsonl(base_dir, fecha):
    ruta = os.path.join(base_dir, f"Analisishoy_{fecha}.jsonl")
    items = []
    if os.path.isfile(ruta):
        with open(ruta, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    items.append(json.loads(line))
                except Exception:
                    continue
    return items


def _leer_md(base_dir, fecha):
    ruta = os.path.join(base_dir, f"Analisishoy_{fecha}.md")
    if os.path.isfile(ruta):
        with open(ruta, "r", encoding="utf-8") as f:
            return f.read()
    return None


def _fechas_disponibles(base_dir):
    fechas = set()
    try:
        for nombre in os.listdir(base_dir):
            m = re.match(r"^Analisishoy_(\d{8})\.(jsonl|md)$", nombre)
            if m:
                fechas.add(m.group(1))
    except Exception:
        pass
    return sorted(fechas, reverse=True)


def _make_handler(base_dir, token):
    class Handler(BaseHTTPRequestHandler):
        server_version = "AnalisishoyAPI/1.0"

        def log_message(self, *args):
            pass

        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "X-API-Key, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self._cors()
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False))

        def _auth_ok(self, qs):
            if not token:
                return True
            supplied = self.headers.get("X-API-Key") or (qs.get("token", [None])[0]) or ""
            return hmac.compare_digest(str(supplied), str(token))

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            if not self._auth_ok(qs):
                self._json(401, {"error": "no autorizado: falta X-API-Key o token"})
                return

            hoy = datetime.now().strftime("%Y%m%d")

            if path == "/":
                self._json(200, {
                    "service": "analisishoy-api",
                    "hoy": hoy,
                    "endpoints": [
                        "/health",
                        "/analisishoy",
                        "/analisishoy/hoy",
                        "/analisishoy/<YYYYMMDD>",
                        "/analisishoy/hoy.md",
                        "/analisishoy/<YYYYMMDD>.md",
                    ],
                    "token_required": bool(token),
                })
                return

            if path == "/health":
                self._json(200, {"status": "ok", "hoy": hoy})
                return

            p = path.rstrip("/")

            if p == "/analisishoy":
                self._json(200, {"fechas": _fechas_disponibles(base_dir)})
                return

            m = re.match(r"^/analisishoy/(hoy|\d{8})(\.md)?$", p)
            if m:
                fecha = hoy if m.group(1) == "hoy" else m.group(1)
                if m.group(2) == ".md":
                    md = _leer_md(base_dir, fecha)
                    if md is None:
                        self._json(404, {"error": "MD no encontrado", "fecha": fecha})
                    else:
                        self._send(200, md, "text/markdown; charset=utf-8")
                    return
                items = _leer_jsonl(base_dir, fecha)
                self._json(200, {"fecha": fecha, "total": len(items), "coincidencias": items})
                return

            self._json(404, {"error": "ruta no encontrada", "path": path})

    return Handler


def start_api_server(base_dir, port=8502, token=None):
    """Arranca el servidor una sola vez (idempotente). Devuelve dict con ok/url/ip/puerto."""
    global _server
    with _lock:
        if _server is not None:
            return _server
        token = token or os.getenv("ANALISISHOY_API_TOKEN") or None
        handler = _make_handler(base_dir, token)
        try:
            httpd = ThreadingHTTPServer(("0.0.0.0", port), handler)
        except OSError as e:
            _server = {"ok": False, "error": str(e), "port": port}
            return _server
        httpd.daemon_threads = True
        threading.Thread(target=httpd.serve_forever, daemon=True, name="analisishoy-api").start()
        ip = _lan_ip()
        _server = {
            "ok": True,
            "port": port,
            "ip": ip,
            "base_url": f"http://{ip}:{port}",
            "url": f"http://{ip}:{port}/analisishoy/hoy",
            "token_required": bool(token),
        }
        return _server