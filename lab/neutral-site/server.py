import argparse
import json
import re
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qsl

PORT = 8081
AUTHORIZED_HOST = f"127.0.0.1:{PORT}"
RISK_ROUTE = "/riesgo"
LEGITIMATE_ROUTE = "/legitimo"
NEARBY_ROUTE = "/riesgo-info"
CASE = re.compile(r"(?:r-[0-9a-f]{8}-[a-z0-9-]{3,32}|manual-[a-z0-9]{1,8})")
MAX_TRACKED_CASES = 256
PAGES = {
    RISK_ROUTE: ("Ruta neutra de riesgo", "Destino controlado para comprobar la regla de prevención."),
    LEGITIMATE_ROUTE: ("Ruta legítima de laboratorio", "Control de navegación permitida."),
    NEARBY_ROUTE: ("Control de ruta vecina", "Control de navegación permitida con un prefijo parecido."),
}
BUCKETS = {RISK_ROUTE: "riesgo", LEGITIMATE_ROUTE: "legitimo", NEARBY_ROUTE: "vecina"}


def case_name(query: str) -> str | None:
    if not query or len(query) > 120:
        return None
    try:
        pairs = parse_qsl(query, strict_parsing=True, max_num_fields=4)
    except ValueError:
        return None
    if len(pairs) == 1 and pairs[0][0] == "case" and CASE.fullmatch(pairs[0][1]):
        return pairs[0][1]
    return None


class Counters:
    def __init__(self) -> None:
        self.lock = Lock()
        self.total = dict.fromkeys(BUCKETS.values(), 0)
        self.cases: OrderedDict[tuple[str, str], int] = OrderedDict()

    def record(self, route: str, case: str | None) -> None:
        bucket = BUCKETS[route]
        with self.lock:
            self.total[bucket] += 1
            if case:
                key = (bucket, case)
                self.cases[key] = self.cases.get(key, 0) + 1
                self.cases.move_to_end(key)
                if len(self.cases) > MAX_TRACKED_CASES:
                    self.cases.popitem(last=False)

    def snapshot(self) -> dict:
        with self.lock:
            return {"totals": self.total.copy(), "cases": [
                {"route": bucket, "case": case, "requests": count}
                for (bucket, case), count in self.cases.items()
            ]}


def page(title: str, description: str) -> bytes:
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><link rel="stylesheet" href="/estilos.css"></head>
<body><main><p class="label">LABORATORIO · IdentityShield</p><h1>{title}</h1><p>{description}</p>
<nav aria-label="Rutas de prueba"><a href="/legitimo">Ruta legítima</a> <a href="/riesgo">Ruta de riesgo</a>
<a href="/evidence">Contadores JSON</a></nav></main></body></html>""".encode()


class NeutralHandler(BaseHTTPRequestHandler):
    counters: Counters
    stylesheet = Path(__file__).with_name("estilos.css").read_bytes()

    def log_message(self, format: str, *args: object) -> None:
        pass

    def send_document(self, status: int, content_type: str, content: bytes) -> None:
        self.send_response_only(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        if self.headers.get_all("Host") != [AUTHORIZED_HOST]:
            self.send_document(421, "text/plain; charset=utf-8", b"Origen de laboratorio requerido.")
            return
        route, _, query = self.path.partition("?")
        if route in PAGES:
            self.counters.record(route, case_name(query))
            self.send_document(200, "text/html; charset=utf-8", page(*PAGES[route]))
        elif route == "/evidence":
            self.send_document(200, "application/json", json.dumps(self.counters.snapshot()).encode())
        elif route == "/estilos.css":
            self.send_document(200, "text/css; charset=utf-8", self.stylesheet)
        else:
            self.send_document(404, "text/plain; charset=utf-8", b"Ruta inexistente.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sitio neutro local con contadores de prueba.")
    parser.add_argument("--container", action="store_true", help="Escucha en la red aislada de Compose.")
    args = parser.parse_args()
    if args.container and not Path("/.dockerenv").is_file():
        parser.error("El modo --container requiere el contenedor Docker del laboratorio.")
    NeutralHandler.counters = Counters()
    with ThreadingHTTPServer(("0.0.0.0" if args.container else "127.0.0.1", PORT), NeutralHandler) as server:
        print("Sitio neutro listo en 127.0.0.1:8081.", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
