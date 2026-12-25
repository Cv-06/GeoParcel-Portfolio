import json
import subprocess
import sys
import tempfile

from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer


class ServicioScraper(BaseHTTPRequestHandler):

    def responder(self, codigo, datos):

        contenido = json.dumps(datos).encode("utf-8")

        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()

        self.wfile.write(contenido)

    def do_GET(self):

        if self.path == "/health":
            self.responder(200, {"estado": "activo"})
        else:
            self.responder(404, {"error": "Ruta incorrecta"})

    def do_POST(self):

        if self.path != "/pluto":
            self.responder(404, {"error": "Ruta incorrecta"})
            return

        try:

            with tempfile.TemporaryDirectory() as carpeta:

                resultado = subprocess.run(
                    [
                        sys.executable,
                        "/app/scraper_pluto.py"
                    ],
                    cwd=carpeta,
                    capture_output=True,
                    text=True,
                    timeout=150
                )

                if resultado.returncode != 0:
                    raise RuntimeError(resultado.stderr[-2000:])

                archivo = Path(carpeta) / "publicaciones_pluto.json"

                datos = json.loads(
                    archivo.read_text(encoding="utf-8")
                )

            self.responder(200, datos)

        except Exception as error:

            self.responder(502, {
                "error": str(error)
            })


print("Servicio Playwright activo en puerto 8085")

HTTPServer(
    ("0.0.0.0", 8085),
    ServicioScraper
).serve_forever()