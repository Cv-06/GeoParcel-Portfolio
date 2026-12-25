import os
import re
import json
import psycopg
import boto3

from pathlib import Path
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from contextlib import contextmanager
from botocore.config import Config

from airflow.sdk import dag, task, get_current_context


FUENTE = "pluto_version_web"


@contextmanager
def registrar_tarea(tarea):

    ti = get_current_context()["ti"]

    with psycopg.connect() as conn:

        registro = conn.execute("""
            INSERT INTO ejecuciones_fuente (
                fuente_id, run_id, tarea, intento, estado
            )
            VALUES (%s, %s, %s, %s, 'en_ejecucion')

            ON CONFLICT (
                fuente_id, run_id, tarea, intento
            )
            DO UPDATE SET
                inicio = NOW(),
                fin = NULL,
                estado = 'en_ejecucion',
                registros = NULL,
                archivo = NULL,
                detalle = NULL

            RETURNING id
        """, (
            FUENTE,
            ti.run_id,
            tarea,
            ti.try_number
        )).fetchone()[0]

    info = {
        "registros": None,
        "archivo": None,
        "detalle": None
    }

    def finalizar(estado):

        with psycopg.connect() as conn:

            conn.execute("""
                UPDATE ejecuciones_fuente
                SET
                    fin = NOW(),
                    estado = %s,
                    registros = %s,
                    archivo = %s,
                    detalle = %s
                WHERE id = %s
            """, (
                estado,
                info["registros"],
                info["archivo"],
                info["detalle"],
                registro
            ))

    try:

        yield info

    except Exception as error:

        info["detalle"] = str(error)[:2000]

        try:
            finalizar("fallido")
        except Exception as error_registro:
            print(f"Error de monitoreo: {error_registro}")

        raise

    else:

        finalizar("exitoso")


@dag(
    dag_id="geo_publicaciones_monitor",
    schedule="0 10 * * *",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=3)
    }
)
def geo_publicaciones_monitor():

    @task(retries=0)
    def descargar():

        with registrar_tarea("descargar") as info:

            solicitud = Request(
                "http://scraper:8085/pluto",
                method="POST"
            )

            with urlopen(solicitud, timeout=180) as respuesta:

                datos = json.loads(respuesta.read())

            if not re.fullmatch(
                r"\d{2}v\d+(?:\.\d+)?",
                datos["version"]
            ):
                raise ValueError("Version incorrecta")

            carpeta = Path(
                "/opt/airflow/ejecuciones/publicaciones"
            )

            carpeta.mkdir(parents=True, exist_ok=True)

            archivo = carpeta / (
                f"pluto_{datos['version']}_{uuid4().hex}.json"
            )

            archivo.write_text(
                json.dumps(datos, indent=2),
                encoding="utf-8"
            )

            info["registros"] = 1
            info["archivo"] = str(archivo)
            info["detalle"] = f"Version detectada: {datos['version']}"

            return str(archivo)

    @task
    def archivar(ruta):

        with registrar_tarea("archivar") as info:

            archivo = Path(ruta)

            cliente = boto3.client(
                "s3",
                endpoint_url=os.environ["S3_ENDPOINT_URL"],
                region_name="us-east-1",
                config=Config(
                    s3={"addressing_style": "path"}
                )
            )

            clave = f"publicaciones/{archivo.name}"

            cliente.upload_file(
                str(archivo),
                "geoparcel-raw",
                clave
            )

            info["registros"] = 1
            info["archivo"] = f"s3://geoparcel-raw/{clave}"
            info["detalle"] = "Publicacion archivada"

            return ruta

    @task
    def cargar(ruta):

        with registrar_tarea("cargar") as info:

            datos = json.loads(
                Path(ruta).read_text(encoding="utf-8")
            )

            fecha = datetime.fromisoformat(
                datos["consultado_en"]
            )

            with psycopg.connect() as conn:

                nuevo = conn.execute("""
                    INSERT INTO publicaciones_fuente (
                        fuente_id, version, titulo, url,
                        primera_observacion,
                        ultima_observacion
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)

                    ON CONFLICT (fuente_id, version)
                    DO NOTHING

                    RETURNING version
                """, (
                    FUENTE,
                    datos["version"],
                    datos["titulo"],
                    datos["fuente"],
                    fecha,
                    fecha
                )).fetchone()

                if nuevo:

                    detalle = (
                        f"Nueva version observada: "
                        f"{datos['version']}"
                    )

                else:

                    conn.execute("""
                        UPDATE publicaciones_fuente
                        SET ultima_observacion = GREATEST(
                            ultima_observacion, %s
                        )
                        WHERE fuente_id = %s
                          AND version = %s
                    """, (
                        fecha,
                        FUENTE,
                        datos["version"]
                    ))

                    detalle = (
                        f"Version sin cambios: "
                        f"{datos['version']}"
                    )

            info["registros"] = 1
            info["archivo"] = ruta
            info["detalle"] = detalle

            print(detalle)

    cargar(archivar(descargar()))


geo_publicaciones_monitor()