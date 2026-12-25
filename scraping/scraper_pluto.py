import json
import re

from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://data.cityofnewyork.us/d/64uk-42ks"

with sync_playwright() as p:

    navegador = p.chromium.launch(headless=True)
    pagina = navegador.new_page()

    print("Consultando NYC Open Data...")

    respuesta = pagina.goto(
        URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    if respuesta and respuesta.status >= 400:
        raise RuntimeError(f"HTTP {respuesta.status}")

    pagina.wait_for_function(
        r"""
        () => /Current version:\s*\d{2}v\d+/i.test(
            document.body.innerText
        )
        """,
        timeout=60000
    )

    texto = pagina.locator("body").inner_text()

    version = re.search(
        r"Current version:\s*(\d{2}v\d+(?:\.\d+)?)",
        texto,
        re.IGNORECASE
    )

    datos = {
        "fuente": URL,
        "titulo": pagina.title(),
        "version": version.group(1),
        "consultado_en": datetime.now(timezone.utc).isoformat()
    }

    navegador.close()

Path("publicaciones_pluto.json").write_text(
    json.dumps(datos, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print(f"Version encontrada: {datos['version']}")
print("Extraccion finalizada")