import csv
import io
import json
from pathlib import Path
from decimal import Decimal
from zipfile import ZipFile

base = Path(__file__).resolve().parent

archivos = list(
    (base / "ejecuciones").rglob(
        "mappluto_5000_manhattan_*.geojson"
    )
)

actual = max(archivos, key=lambda p: p.name)

datos = json.loads(
    actual.read_text(encoding="utf-8-sig")
)

objetivos = {
    str(int(f["properties"]["BBL"]))
    for f in datos["features"]
}

archivo_zip = base / "historico/pluto_25v1.zip"
salida = base / "historico/parcelas_25v1.csv"

encontradas = {}
total = 0

with ZipFile(archivo_zip) as zip_file:
    with zip_file.open("pluto_25v1.csv") as raw:
        lector = csv.DictReader(
            io.TextIOWrapper(
                raw,
                encoding="utf-8-sig",
                errors="replace"
            )
        )

        for fila in lector:
            total += 1

            if fila["borocode"].split(".")[0] != "1":
                continue

            if not fila["bbl"]:
                continue

            bbl = str(int(Decimal(fila["bbl"])))

            if bbl not in objetivos:
                continue

            if bbl in encontradas:
                raise RuntimeError(f"BBL duplicado: {bbl}")

            if fila["version"] != "25v1":
                raise RuntimeError("Version incorrecta")

            uso = fila["landuse"].strip()

            if uso.isdigit():
                uso = uso.zfill(2)

            encontradas[bbl] = [
                bbl,
                fila["version"],
                uso,
                fila["zonedist1"].strip().upper()
            ]

with salida.open("w", newline="", encoding="utf-8") as f:
    escritor = csv.writer(f)

    escritor.writerow([
        "bbl",
        "version",
        "land_use",
        "zone_dist1"
    ])

    escritor.writerows(encontradas.values())

print(f"Registros analizados: {total}")
print(f"Parcelas encontradas: {len(encontradas)}")
print(f"Sin coincidencia: {len(objetivos) - len(encontradas)}")
print(f"Archivo generado: {salida}")