import json
import subprocess
import sys

from pathlib import Path
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager

from airflow.sdk import dag, task, get_current_context


FUENTE = "dob_permisos_api"


@contextmanager
def registrar_tarea(tarea):

    import psycopg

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
    dag_id="geo_permisos_monitor",
    schedule="0 9 * * *",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=3)
    }
)
def geo_permisos_monitor():

    @task
    def descargar():

        with registrar_tarea("descargar") as info:

            fecha = datetime.now(timezone.utc).strftime(
                "%Y%m%dT%H%M%S"
            )

            archivo = Path(
                "/opt/airflow/ejecuciones/permisos"
            ) / f"permisos_{fecha}_{uuid4().hex}.json"

            info["archivo"] = str(archivo)

            subprocess.run(
                [
                    sys.executable,
                    "/opt/airflow/project/recolector_permisos.py",
                    str(archivo)
                ],
                check=True
            )

            datos = json.loads(
                archivo.read_text(encoding="utf-8")
            )

            if not isinstance(datos, list) or not datos:
                raise ValueError("Descarga vacia o incorrecta")

            info["registros"] = len(datos)
            info["detalle"] = "Descarga validada"

            return {
                "ruta": str(archivo),
                "registros": len(datos)
            }

    @task
    def archivar(resultado):

        with registrar_tarea("archivar") as info:

            archivo = Path(resultado["ruta"])

            info["registros"] = resultado["registros"]
            info["archivo"] = (
                f"s3://geoparcel-raw/permisos/{archivo.name}"
            )

            subprocess.run(
                [
                    sys.executable,
                    "/opt/airflow/project/integrar_permisos.py",
                    str(archivo),
                    "archivar"
                ],
                check=True
            )

            info["detalle"] = "Archivo almacenado en Silo"

            return resultado

    @task
    def cargar(resultado):

        with registrar_tarea("cargar") as info:

            info["registros"] = resultado["registros"]
            info["archivo"] = resultado["ruta"]

            subprocess.run(
                [
                    sys.executable,
                    "/opt/airflow/project/integrar_permisos.py",
                    resultado["ruta"],
                    "cargar"
                ],
                check=True
            )

            info["detalle"] = "Carga completada en PostgreSQL"

    cargar(archivar(descargar()))


geo_permisos_monitor()