import json
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb

archivos = list(Path("data").glob("mappluto_*.geojson"))

if not archivos:
    raise SystemExit("No se encontraron archivos GeoJSON")

archivo = max(archivos, key=lambda p: p.stat().st_mtime)
datos = json.loads(archivo.read_text(encoding="utf-8-sig"))

print(f"Procesando {archivo}")

with psycopg.connect() as conexion:
    with conexion.cursor() as cursor:
        for parcela in datos["features"]:
            p = parcela["properties"]
            geom = parcela.get("geometry")

            if p.get("BBL") is None or not geom:
                print("Registro incompleto, omitido")
                continue

            bbl = str(int(p["BBL"]))

            cursor.execute("""
                INSERT INTO parcelas_mappluto AS actual
                    (bbl, land_use, zone_dist1, geom)
                VALUES (
                    %s, %s, %s,
                    ST_Multi(ST_GeomFromGeoJSON(%s::jsonb))
                )
                ON CONFLICT (bbl) DO UPDATE SET
                    land_use = EXCLUDED.land_use,
                    zone_dist1 = EXCLUDED.zone_dist1,
                    geom = EXCLUDED.geom
                WHERE actual.land_use IS DISTINCT FROM EXCLUDED.land_use
                   OR actual.zone_dist1 IS DISTINCT FROM EXCLUDED.zone_dist1
                   OR ST_Equals(actual.geom, EXCLUDED.geom) IS NOT TRUE
                RETURNING bbl;
            """, (bbl, p.get("LandUse"), p.get("ZoneDist1"), Jsonb(geom)))

            if cursor.fetchone():
                print(f"{bbl} - Nuevo o actualizado")
            else:
                print(f"{bbl} - Sin cambios")

print("Carga finalizada")