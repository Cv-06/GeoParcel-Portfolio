import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = (
    "https://services5.arcgis.com/GfwWNkhOj9bNBqoJ/"
    "ArcGIS/rest/services/MAPPLUTO/FeatureServer/0/query"
)

CANTIDAD = 5000
TAMANO_LOTE = 500
FILTRO = "BoroCode = 1"


def consultar(parametros):
    consulta = urlencode(parametros).encode("utf-8")

    solicitud = Request(
        URL,
        data=consulta,
        headers={
            "User-Agent": "GeoParcel-Lab/1.0",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    with urlopen(solicitud, timeout=60) as respuesta:
        datos = json.loads(respuesta.read())

    if "error" in datos:
        raise RuntimeError(f"ArcGIS devolvió un error: {datos['error']}")

    return datos


print("Buscando parcelas de Manhattan...")

resultado_ids = consultar({
    "where": FILTRO,
    "returnIdsOnly": "true",
    "returnGeometry": "false",
    "f": "json"
})

ids = sorted(set(resultado_ids.get("objectIds", [])))

if len(ids) < CANTIDAD:
    raise RuntimeError(
        f"Se esperaban {CANTIDAD} parcelas. ArcGIS informó {len(ids)}."
    )

ids_objetivo = ids[:CANTIDAD]
parcelas = []
ids_recibidos = set()

for inicio in range(0, CANTIDAD, TAMANO_LOTE):
    lote = ids_objetivo[inicio:inicio + TAMANO_LOTE]

    print(
        f"Descargando lote "
        f"{inicio // TAMANO_LOTE + 1} de "
        f"{CANTIDAD // TAMANO_LOTE}..."
    )

    datos = consultar({
        "objectIds": ",".join(str(x) for x in lote),
        "outFields": "OBJECTID,BBL,BoroCode,LandUse,ZoneDist1",
        "returnGeometry": "true",
        "outSR": 4326,
        "f": "geojson"
    })

    features = datos.get("features", [])
    ids_del_lote = set()

    for feature in features:
        propiedades = feature.get("properties") or {}
        geometria = feature.get("geometry") or {}

        object_id = int(propiedades["OBJECTID"])
        tipo = geometria.get("type")

        if tipo not in ("Polygon", "MultiPolygon"):
            raise RuntimeError(
                f"Geometría inesperada para OBJECTID {object_id}."
            )

        if int(propiedades["BoroCode"]) != 1:
            raise RuntimeError(
                f"El OBJECTID {object_id} no pertenece a Manhattan."
            )

        if object_id in ids_del_lote:
            raise RuntimeError(f"OBJECTID duplicado: {object_id}")

        ids_del_lote.add(object_id)

    if ids_del_lote != set(lote):
        raise RuntimeError(
            f"El lote solicitó {len(lote)} registros y recibió "
            f"{len(ids_del_lote)}."
        )

    parcelas.extend(features)
    ids_recibidos.update(ids_del_lote)

    time.sleep(0.25)

bbls = [
    str(int(feature["properties"]["BBL"]))
    for feature in parcelas
]

if len(parcelas) != CANTIDAD or len(set(bbls)) != CANTIDAD:
    raise RuntimeError(
        f"Se esperaban {CANTIDAD} parcelas y BBL únicos. "
        f"Se recibieron {len(parcelas)} registros y "
        f"{len(set(bbls))} BBL únicos."
    )

archivo_geojson = {
    "type": "FeatureCollection",
    "features": parcelas
}

carpeta = Path("data")
carpeta.mkdir(exist_ok=True)

fecha = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
archivo = carpeta / f"mappluto_5000_manhattan_{fecha}.geojson"
archivo.write_text(
    json.dumps(archivo_geojson),
    encoding="utf-8"
)

print(f"Descarga correcta: {len(parcelas)} parcelas.")
print(f"BBL únicos: {len(set(bbls))}.")
print(f"Archivo guardado en {archivo}.")