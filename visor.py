from datetime import date, timedelta

import streamlit as st
import psycopg
import folium

from psycopg.rows import dict_row
from streamlit_folium import st_folium

st.set_page_config(
    page_title="GeoParcel",
    layout="wide"
)

st.title("GeoParcel | Monitor de parcelas")

modo = st.radio(
    "Tipo de datos",
    ["historico", "mappluto", "demo", "permisos", "alertas", "fuentes"],
    format_func=lambda x: {
        "historico": "Comparacion historica",
        "mappluto": "Cambios detectados",
        "demo": "Demostracion simulada",
        "permisos": "Permisos de construccion",
        "alertas": "Centro de alertas",
        "fuentes": "Monitoreo de fuentes"
    }[x],
    horizontal=True
)

busqueda = st.text_input("Buscar por BBL")

if modo == "fuentes":

    st.subheader("Monitoreo de fuentes de datos")

    with psycopg.connect(row_factory=dict_row) as conn:

        fuentes = conn.execute("""
            SELECT *
            FROM geoparcel_estado_fuentes
            ORDER BY nombre
        """).fetchall()

    c1, c2 = st.columns(2)

    c1.metric("Fuentes registradas", len(fuentes))

    c2.metric(
        "Fuentes activas",
        sum(f["activa"] for f in fuentes)
    )

    st.dataframe(fuentes, hide_index=True)

    st.stop()

if modo == "alertas":

    import json

    st.subheader("Centro de alertas")

    desde = st.date_input(
        "Alertas desde",
        value=date.today() - timedelta(days=30)
    )

    fuente = st.selectbox(
        "Fuente",
        ["Todas", "MapPLUTO", "NYC DOB"]
    )

    with psycopg.connect(row_factory=dict_row) as conn:

        alertas = conn.execute("""
            SELECT
                fuente,
                tipo,
                bbl,
                detectado_en::text AS fecha,
                antes,
                despues
            FROM geoparcel_alertas
            WHERE detectado_en >= %s::date
              AND bbl ILIKE %s
              AND (%s = 'Todas' OR fuente = %s)
            ORDER BY detectado_en DESC
            LIMIT 500
        """, (
            desde,
            f"%{busqueda.strip()}%",
            fuente,
            fuente
        )).fetchall()

    c1, c2, c3 = st.columns(3)

    c1.metric("Alertas mostradas", len(alertas))

    c2.metric(
        "Parcelas",
        sum(a["fuente"] == "MapPLUTO" for a in alertas)
    )

    c3.metric(
        "Permisos",
        sum(a["fuente"] == "NYC DOB" for a in alertas)
    )

    if not alertas:
        st.info("No existen alertas reales para estos filtros.")
    else:

        for alerta in alertas:
            alerta["antes"] = json.dumps(
                alerta["antes"], ensure_ascii=False
            )
            alerta["despues"] = json.dumps(
                alerta["despues"], ensure_ascii=False
            )

        st.dataframe(alertas, hide_index=True)

    st.stop()

if modo == "permisos":

    col1, col2 = st.columns(2)

    desde = col1.date_input(
        "Desde",
        value=date.today() - timedelta(days=30)
    )

    hasta = col2.date_input(
        "Hasta",
        value=date.today()
    )

    if desde > hasta:
        st.error("La fecha inicial supera la fecha final.")
        st.stop()

    with psycopg.connect(row_factory=dict_row) as conn:

        tipos = conn.execute("""
            SELECT DISTINCT work_type
            FROM permisos_construccion
            WHERE work_type IS NOT NULL
            ORDER BY work_type
        """).fetchall()

        tipo = st.selectbox(
            "Tipo de obra",
            ["Todos"] + [r["work_type"] for r in tipos]
        )

        condiciones = """
            WHERE issued_date BETWEEN %s AND %s
              AND bbl ILIKE %s
              AND (%s = 'Todos' OR work_type = %s)
        """

        parametros = (
            desde,
            hasta,
            f"%{busqueda.strip()}%",
            tipo,
            tipo
        )

        resumen = conn.execute("""
            SELECT
                COUNT(*) AS registros,
                COUNT(DISTINCT work_permit) AS permisos,
                COUNT(DISTINCT bbl) AS parcelas
            FROM permisos_construccion
        """ + condiciones, parametros).fetchone()

        filas = conn.execute("""
            WITH resumen_parcelas AS (
                SELECT
                    bbl,
                    COUNT(*) AS registros,
                    COUNT(DISTINCT work_permit) AS permisos,
                    MAX(issued_date) AS ultimo_permiso
                FROM permisos_construccion
        """ + condiciones + """
                GROUP BY bbl
            )
            SELECT
                r.*,
                p.zone_dist1 AS zona,
                ST_AsGeoJSON(p.geom)::jsonb AS geometria
            FROM resumen_parcelas r
            JOIN parcelas_mappluto p
                ON r.bbl = p.bbl
            ORDER BY r.ultimo_permiso DESC, r.bbl
            LIMIT 1000
        """, parametros).fetchall()

    c1, c2, c3 = st.columns(3)

    c1.metric("Registros", resumen["registros"])
    c2.metric("Permisos distintos", resumen["permisos"])
    c3.metric("Parcelas relacionadas", resumen["parcelas"])

    if not filas:
        st.info("No existen permisos para estos filtros.")
        st.stop()

    features = []
    registros = []

    for fila in filas:

        registro = {
            "bbl": fila["bbl"],
            "permisos": fila["permisos"],
            "registros": fila["registros"],
            "zona": fila["zona"] or "Sin dato",
            "ultimo_permiso": str(fila["ultimo_permiso"])
        }

        registros.append(registro)

        if fila["geometria"]:
            features.append({
                "type": "Feature",
                "geometry": fila["geometria"],
                "properties": registro
            })

    mapa = folium.Map(
        location=[40.73, -73.99],
        zoom_start=12
    )

    if features:

        capa = folium.GeoJson(
            {
                "type": "FeatureCollection",
                "features": features
            },
            style_function=lambda feature: {
                "color": "#7c3aed",
                "fillColor": "#7c3aed",
                "weight": 2,
                "fillOpacity": 0.6
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["bbl", "permisos"]
            ),
            popup=folium.GeoJsonPopup(
                fields=[
                    "bbl",
                    "permisos",
                    "zona",
                    "ultimo_permiso"
                ]
            )
        ).add_to(mapa)

        mapa.fit_bounds(capa.get_bounds(), max_zoom=18)

    st.subheader("Mapa de permisos de construccion")

    st.caption(
        f"Parcelas mostradas: {len(registros)} "
        f"de {resumen['parcelas']}"
    )

    st_folium(mapa, height=500, returned_objects=[])

    st.dataframe(registros, hide_index=True)

    bbl = st.selectbox(
        "Consultar permisos de una parcela",
        [r["bbl"] for r in registros]
    )

    with psycopg.connect(row_factory=dict_row) as conn:

        detalle = conn.execute("""
            SELECT
                work_permit,
                work_type,
                issued_date,
                permit_status
            FROM permisos_construccion
        """ + condiciones + """
            AND bbl = %s
            ORDER BY issued_date DESC
        """, (*parametros, bbl)).fetchall()

    st.subheader("Detalle de permisos")
    st.dataframe(detalle, hide_index=True)

    st.stop()

filtro = st.selectbox(
    "Tipo de diferencia",
    ["Todos", "Uso del suelo", "Zonificacion", "Geometria"]
)

with psycopg.connect(row_factory=dict_row) as conn:

    if modo == "historico":

        st.caption(
            "PLUTO 25v1 (2025) frente a la ultima carga."
            " Se utiliza la geometria actual de cada parcela."
        )

        filas = conn.execute("""
            SELECT
                bbl,
                version AS referencia,
                antes,
                despues,
                NULL::boolean AS cambio_geometria,
                ST_AsGeoJSON(geom_actual)::jsonb AS geometria
            FROM geoparcel_diferencias_historicas
            WHERE version = '25v1'
              AND bbl ILIKE %s
            ORDER BY bbl
        """, (f"%{busqueda.strip()}%",)).fetchall()

    else:

        desde = st.date_input(
            "Cambios desde",
            value=date.today() - timedelta(days=30)
        )

        filas = conn.execute("""
            SELECT
                bbl,
                detectado_en::text AS referencia,
                antes,
                despues,
                cambio_geometria,
                ST_AsGeoJSON(
                    COALESCE(geom_despues, geom_antes)
                )::jsonb AS geometria
            FROM geoparcel_eventos
            WHERE origen = %s
              AND detectado_en >= %s::date
              AND bbl ILIKE %s
            ORDER BY detectado_en DESC, id DESC
            LIMIT 500
        """, (
            modo,
            desde,
            f"%{busqueda.strip()}%"
        )).fetchall()

registros = []
features = []
vistas = set()

for fila in filas:

    antes = fila["antes"]
    despues = fila["despues"]

    tipos = []

    if antes.get("uso") != despues.get("uso"):
        tipos.append("Uso del suelo")

    if antes.get("zona") != despues.get("zona"):
        tipos.append("Zonificacion")

    if fila["cambio_geometria"]:
        tipos.append("Geometria")

    if filtro != "Todos" and filtro not in tipos:
        continue

    registro = {
        "bbl": fila["bbl"],
        "referencia": fila["referencia"],
        "tipo": ", ".join(tipos),
        "uso_antes": antes.get("uso") or "Sin dato",
        "uso_despues": despues.get("uso") or "Sin dato",
        "zona_antes": antes.get("zona") or "Sin dato",
        "zona_despues": despues.get("zona") or "Sin dato"
    }

    registros.append(registro)

    if fila["geometria"] and fila["bbl"] not in vistas:
        features.append({
            "type": "Feature",
            "geometry": fila["geometria"],
            "properties": registro
        })
        vistas.add(fila["bbl"])

c1, c2, c3 = st.columns(3)

c1.metric("Registros encontrados", len(registros))

c2.metric(
    "Diferencias de uso",
    sum("Uso del suelo" in r["tipo"] for r in registros)
)

c3.metric(
    "Diferencias de zonificacion",
    sum("Zonificacion" in r["tipo"] for r in registros)
)

if not registros:
    st.info("No existen diferencias para estos filtros.")
    st.stop()

mapa = folium.Map(
    location=[40.73, -73.99],
    zoom_start=12
)

def estilo(feature):

    tipo = feature["properties"]["tipo"]

    if "Zonificacion" in tipo:
        color = "#dc2626"
    elif "Uso del suelo" in tipo:
        color = "#f97316"
    else:
        color = "#2563eb"

    return {
        "color": color,
        "fillColor": color,
        "weight": 3,
        "fillOpacity": 0.6
    }

if features:

    capa = folium.GeoJson(
        {
            "type": "FeatureCollection",
            "features": features
        },
        style_function=estilo,
        tooltip=folium.GeoJsonTooltip(
            fields=["bbl", "tipo"]
        ),
        popup=folium.GeoJsonPopup(
            fields=[
                "bbl",
                "referencia",
                "tipo",
                "uso_antes",
                "uso_despues",
                "zona_antes",
                "zona_despues"
            ]
        )
    ).add_to(mapa)

    mapa.fit_bounds(capa.get_bounds(), max_zoom=18)

st.subheader("Mapa de diferencias")

st_folium(mapa, height=500, returned_objects=[])

st.subheader("Detalle de parcelas")

st.dataframe(registros, hide_index=True)