from airflow.sdk import dag, task, get_current_context, Param
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager

CANTIDAD_ESPERADA = 5000
FUENTE = "mappluto_api"


@contextmanager
def registrar_tarea(tarea):

    import psycopg

    contexto = get_current_context()
    ti = contexto["ti"]

    with psycopg.connect() as conn:

        fila = conn.execute("""
            INSERT INTO ejecuciones_fuente (
                fuente_id, run_id, tarea,
                intento, estado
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
        )).fetchone()

        registro_id = fila[0]

    resultado = {
        "registros": None,
        "archivo": None,
        "detalle": None
    }

    def terminar(estado):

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
                resultado["registros"],
                resultado["archivo"],
                resultado["detalle"],
                registro_id
            ))

    try:

        yield resultado

    except Exception as error:

        resultado["detalle"] = str(error)[:2000]

        try:
            terminar("fallido")
        except Exception as error_registro:
            print(f"Error de monitoreo: {error_registro}")

        raise

    else:

        terminar("exitoso")


@dag(
    dag_id="geo_parcel_monitor",
    schedule="0 8 * * *",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    params={
        "simular_fallo": Param(False, type="boolean"),
    },
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=3),
    },
)
def geo_parcel_monitor():

    @task
    def descargar():

        import json
        import subprocess
        import sys

        from pathlib import Path
        from uuid import uuid4

        with registrar_tarea("descargar") as info:

            contexto = get_current_context()

            if (
                contexto["params"]["simular_fallo"]
                and contexto["ti"].try_number == 1
            ):
                raise RuntimeError("PRUEBA CONTROLADA: fallo inicial")

            carpeta = (
                Path("/opt/airflow/ejecuciones")
                / uuid4().hex
            )

            carpeta.mkdir(parents=True)

            subprocess.run(
                [
                    sys.executable,
                    "/opt/airflow/project/recolector.py"
                ],
                cwd=carpeta,
                check=True
            )

            archivos = list(
                (carpeta / "data").glob("*.geojson")
            )

            if len(archivos) != 1:
                raise ValueError(
                    "Se esperaba exactamente un GeoJSON"
                )

            archivo = archivos[0]

            datos = json.loads(
                archivo.read_text(encoding="utf-8-sig")
            )

            parcelas = datos.get("features", [])
            bbls = []

            info["registros"] = len(parcelas)
            info["archivo"] = str(archivo)

            for parcela in parcelas:

                propiedades = parcela.get("properties") or {}
                bbl = propiedades.get("BBL")

                if bbl is None:
                    raise ValueError("Parcela sin BBL")

                if int(propiedades.get("BoroCode", -1)) != 1:
                    raise ValueError("Parcela fuera de Manhattan")

                geometria = parcela.get("geometry") or {}

                if geometria.get("type") not in (
                    "Polygon",
                    "MultiPolygon"
                ):
                    raise ValueError("Geometria inesperada")

                bbls.append(str(int(bbl)))

            if (
                len(parcelas) != CANTIDAD_ESPERADA
                or len(set(bbls)) != CANTIDAD_ESPERADA
            ):
                raise ValueError(
                    "Cantidad de parcelas incorrecta"
                )

            info["detalle"] = "Validacion correcta"

            return str(archivo)

    @task
    def archivar(ruta):

        import os
        import boto3

        from pathlib import Path
        from botocore.config import Config
        from botocore.exceptions import ClientError

        with registrar_tarea("archivar") as info:

            s3 = boto3.client(
                "s3",
                endpoint_url=os.environ["S3_ENDPOINT_URL"],
                region_name="us-east-1",
                config=Config(
                    s3={"addressing_style": "path"}
                )
            )

            bucket = "geoparcel-raw"

            try:
                s3.head_bucket(Bucket=bucket)

            except ClientError as error:

                codigo = error.response[
                    "ResponseMetadata"
                ]["HTTPStatusCode"]

                if codigo != 404:
                    raise

                s3.create_bucket(Bucket=bucket)

            archivo = Path(ruta)
            clave = f"mappluto/{archivo.name}"

            s3.upload_file(
                str(archivo),
                bucket,
                clave
            )

            info["registros"] = CANTIDAD_ESPERADA
            info["archivo"] = f"s3://{bucket}/{clave}"
            info["detalle"] = "Archivo almacenado en Silo"

            return ruta

    @task
    def cargar(ruta):

        import subprocess
        import sys

        from pathlib import Path

        with registrar_tarea("cargar") as info:

            carpeta = Path(ruta).parent.parent

            subprocess.run(
                [
                    sys.executable,
                    "/opt/airflow/project/cargar.py"
                ],
                cwd=carpeta,
                check=True
            )

            info["registros"] = CANTIDAD_ESPERADA
            info["archivo"] = ruta
            info["detalle"] = "Carga completada en PostGIS"

    ruta_descarga = descargar()
    ruta_archivada = archivar(ruta_descarga)

    cargar(ruta_archivada)


geo_parcel_monitor()
