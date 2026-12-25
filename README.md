# GeoParcel-Lab

A geospatial data engineering laboratory for real estate data
acquisition, land-use monitoring and construction permit intelligence.

## Overview

GeoParcel-Lab integrates public data sources from New York City
into an automated geospatial data platform using Python,
Apache Airflow, PostgreSQL, PostGIS and Docker.

## Validated laboratory results

| Metric | Result |
|---|---:|
| Monitored parcels | 5,000 |
| Construction permit records | 46,003 |
| Distinct permit numbers | 28,485 |
| Parcels linked to permit records | 3,252 |
| Historical PLUTO records analyzed | 858,629 |
| Matched historical parcels | 4,978 |
| Historical attribute differences | 40 |
| Automated DAGs | 3 |
| Registered data sources | 4 |

Results reflect the laboratory observations collected in December
2026. They may change as the public sources are updated.

## Architecture

```mermaid
flowchart TD
    A["ArcGIS REST"] --> D["Apache Airflow"]
    B["Socrata API"] --> D
    C["Playwright scraper"] --> D
    D --> E["Validation"]
    E --> F["Silo object storage"]
    E --> G["PostgreSQL / PostGIS"]
    G --> H["Change detection"]
    H --> I["Streamlit dashboard"]
    G --> I
```

## Technologies

- Python
- Apache Airflow
- PostgreSQL and PostGIS
- Docker and Docker Compose
- Playwright
- S3-compatible object storage (Silo)
- Streamlit and Folium
- SQL and GeoJSON

## Main features

- Scheduled data collection
- Batch processing and API pagination
- Geospatial data normalization
- Cross-source integration using BBL identifiers
- Historical land-use comparison
- Construction permit monitoring
- Change detection using PostgreSQL triggers
- Source catalog and execution auditing
- Automatic retry and controlled failure recovery
- Interactive geospatial visualization

## Data sources

- NYC MapPLUTO via ArcGIS REST
- NYC DOB Approved Permits via Socrata
- Historical PLUTO 25v1 ZIP/CSV
- NYC Open Data PLUTO publication metadata

## Installation

Docker Desktop and Git are required.

Copy the environment template and configure your own credentials:

```powershell
Copy-Item .env.example .env
```

The SQL directory contains:

- `schema.sql`: database structure
- `fuentes.sql`: data source catalog
- `permisos.sql`: read-only dashboard permissions

The application uses locally hosted Docker containers.
Downloaded datasets and private credentials are excluded
from this repository.

## Limitations

This is a laboratory-scale implementation, not a production-ready
commercial platform.

The monitored sample is limited to 5,000 Manhattan parcels.
Full-scale deployment, source deletion reconciliation,
long-term source identifier stability and production monitoring
require additional validation.

Historical attribute differences do not necessarily represent
legally approved zoning changes.

## Detailed setup

See [SETUP.md](SETUP.md) for the local deployment instructions.


## Author

Victor Castillo
Geospatial Data Engineering | Big Data | GIS

