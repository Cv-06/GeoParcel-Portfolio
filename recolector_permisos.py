import sys
import json
import time
import psycopg

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

URL = "https://data.cityofnewyork.us/resource/rbx6-tga4.json"

TAMANO_LOTE = 100
TAMANO_PAGINA = 1000


def consultar(parametros):
    consulta = urlencode(parametros)

    solicitud = Request(
        f"{URL}?{consulta}",
        headers={"User-Agent": "GeoParcel-Lab/1.0"}
    )

    for intento in range(3):
        try:
            time.sleep(1)

            with urlopen(solicitud, timeout=60) as respuesta:
                datos = json.loads(respuesta.read())

            if not isinstance(datos, list):
                raise ValueError("Respuesta inesperada de la API")

            return datos

        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise

            if intento == 2:
                raise

            espera = error.headers.get("Retry-After", "")

            segundos = (
                max(5, int(espera))
                if espera.isdigit()
                else 5 * (2 ** intento)
            )

            time.sleep(segundos)

        except (URLError, TimeoutError):
            if intento == 2:
                raise

            time.sleep(5 * (2 ** intento))


with psycopg.connect() as conexion:
    filas = conexion.execute("""
        SELECT bbl
        FROM parcelas_mappluto
        ORDER BY bbl
    """).fetchall()

bbls = [str(int(fila[0])) for fila in filas]

if len(bbls) != 5000 or len(set(bbls)) != 5000:
    raise ValueError("Se esperaban 5000 parcelas unicas")

print(f"Parcelas a consultar: {len(bbls)}")

permisos = []
identificadores = set()

for inicio in range(0, len(bbls), TAMANO_LOTE):
    lote = bbls[inicio:inicio + TAMANO_LOTE]
    lista = ",".join(lote)
    offset = 0

    while True:
        datos = consultar({
            "$select": (
                ":id AS id_origen,bbl,work_permit,"
                "work_type,issued_date,permit_status"
            ),
            "$where": (
                f"bbl IN ({lista}) "
                "AND work_permit IS NOT NULL "
                "AND work_permit <> 'Permit is not yet issued' "
                "AND issued_date IS NOT NULL"
            ),
            "$order": ":id ASC",
            "$limit": TAMANO_PAGINA,
            "$offset": offset
        })

        for registro in datos:
            identificador = registro["id_origen"]

            if identificador in identificadores:
                raise ValueError("Registro duplicado")

            identificadores.add(identificador)
            permisos.append(registro)

        if len(datos) < TAMANO_PAGINA:
            break

        offset += len(datos)

    print(
        f"Lote {inicio // TAMANO_LOTE + 1}/50"
        f" | Registros acumulados: {len(permisos)}"
    )

fecha = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")

archivo = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path("/opt/airflow/ejecuciones/permisos")
    / f"permisos_{fecha}.json"
)

archivo.parent.mkdir(parents=True, exist_ok=True)

archivo.write_text(
    json.dumps(permisos, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print(f"Registros descargados: {len(permisos)}")
print(f"Archivo generado: {archivo}")