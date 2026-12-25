import os
import sys
import json
import boto3
import psycopg

from pathlib import Path
from datetime import date
from botocore.config import Config


archivo = Path(sys.argv[1])

datos = json.loads(
    archivo.read_text(encoding="utf-8")
)

filas = [
    (
        p["id_origen"],
        str(p["bbl"]),
        p["work_permit"],
        p.get("work_type"),
        date.fromisoformat(p["issued_date"][:10]),
        p.get("permit_status")
    )
    for p in datos
]

if len({fila[0] for fila in filas}) != len(filas):
    raise ValueError("Identificadores duplicados")


# MODO DE EJECUCION

modo = sys.argv[2] if len(sys.argv) > 2 else "todo"

if modo not in ("todo", "archivar", "cargar"):
    raise ValueError("Modo incorrecto")


# ALMACENAMIENTO EN SILO

if modo in ("todo", "archivar"):

    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT_URL"],
        region_name="us-east-1",
        config=Config(
            s3={"addressing_style": "path"}
        )
    )

    bucket = "geoparcel-raw"
    clave = f"permisos/{archivo.name}"

    s3.upload_file(str(archivo), bucket, clave)

    print(f"Archivo almacenado en Silo: {clave}")

if modo == "archivar":
    sys.exit(0)



# CARGA EN POSTGRESQL

with psycopg.connect() as conexion:

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS permisos_construccion (
            id_origen TEXT PRIMARY KEY,
            bbl TEXT NOT NULL REFERENCES parcelas_mappluto(bbl),
            work_permit TEXT NOT NULL,
            work_type TEXT,
            issued_date DATE NOT NULL,
            permit_status TEXT,
            actualizado_en TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS idx_permisos_bbl
        ON permisos_construccion(bbl)
    """)

    with conexion.cursor() as cursor:

        cursor.executemany("""
            INSERT INTO permisos_construccion AS actual (
                id_origen,
                bbl,
                work_permit,
                work_type,
                issued_date,
                permit_status
            )
            VALUES (%s, %s, %s, %s, %s, %s)

            ON CONFLICT (id_origen) DO UPDATE SET
                bbl = EXCLUDED.bbl,
                work_permit = EXCLUDED.work_permit,
                work_type = EXCLUDED.work_type,
                issued_date = EXCLUDED.issued_date,
                permit_status = EXCLUDED.permit_status,
                actualizado_en = NOW()

            WHERE (
                actual.bbl,
                actual.work_permit,
                actual.work_type,
                actual.issued_date,
                actual.permit_status
            ) IS DISTINCT FROM (
                EXCLUDED.bbl,
                EXCLUDED.work_permit,
                EXCLUDED.work_type,
                EXCLUDED.issued_date,
                EXCLUDED.permit_status
            )
        """, filas)

        print(f"Registros insertados o actualizados: {cursor.rowcount}")

print("Integracion finalizada")