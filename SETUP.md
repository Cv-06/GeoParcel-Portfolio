# Installation Guide

## Requirements

- Docker Desktop
- Git
- PowerShell

These instructions are intended for a fresh local deployment.

## 1. Configure credentials

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set your own credentials.

## 2. Start the storage services

```powershell
docker compose up -d db minio
```

## 3. Initialize the database

```powershell
docker compose cp .\sql\schema.sql db:/tmp/schema.sql
docker compose cp .\sql\fuentes.sql db:/tmp/fuentes.sql
docker compose cp .\sql\permisos.sql db:/tmp/permisos.sql
```

```powershell
docker compose exec -T db psql -U geolab -d geolab -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS postgis;" -f /tmp/schema.sql -f /tmp/fuentes.sql -f /tmp/permisos.sql
```

Configure the dashboard user's password interactively:

```powershell
docker compose exec db psql -U geolab -d geolab
```

```sql
\password geovisor
\q
```

Use the same password configured in `.env`.

## 4. Build the web scraper

```powershell
docker build -t geoparcel-playwright .\scraping
```

## 5. Start the platform

```powershell
docker compose -f compose.yaml -f compose.airflow.yaml -f compose.visor.yaml -f compose.scraper.yaml up -d
```

## 6. Initial data collection

Open Airflow and run `geo_parcel_monitor` first.

After it completes, establish the initial permit baseline.
Temporarily disable the permit event trigger before the first
permit load:

```powershell
docker compose exec -T db psql -U geolab -d geolab -c "ALTER TABLE permisos_construccion DISABLE TRIGGER trigger_permisos_eventos;"
```

Run `geo_permisos_monitor`.

Once the initial load succeeds, enable the trigger:

```powershell
docker compose exec -T db psql -U geolab -d geolab -c "ALTER TABLE permisos_construccion ENABLE TRIGGER trigger_permisos_eventos;"
```

Run `geo_publicaciones_monitor`.

Enable the DAG schedules after the initial setup.

## 7. Historical data comparison

```powershell
New-Item -ItemType Directory -Path .\historico -Force
```

```powershell
curl.exe --fail --location "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/pluto/nyc_pluto_25v1_arc_csv.zip" -o ".\historico\pluto_25v1.zip"
```

```powershell
docker run --rm --network none -v "${PWD}:/app" -w /app python:3.12-slim python preparar_historico.py
```

```powershell
docker compose cp .\historico\parcelas_25v1.csv db:/tmp/parcelas_25v1.csv
```

```powershell
docker compose exec -T db psql -U geolab -d geolab -c "\copy public.parcelas_historicas(bbl,version,land_use,zone_dist1) FROM '/tmp/parcelas_25v1.csv' WITH (FORMAT csv, HEADER true)"
```

## Local services

| Service | Address |
|---|---|
| Airflow | http://localhost:8080 |
| GeoParcel dashboard | http://localhost:8501 |
| Silo console | http://localhost:9001 |
| PostgreSQL | localhost:5433 |

## Important notes

- Keep credentials private.
- Respect source access restrictions and terms of use.
- Do not interpret historical attribute differences as definitive
  evidence of legal rezoning.
- Database schema restoration has been tested independently.
- A full cold-start deployment still requires end-to-end testing.