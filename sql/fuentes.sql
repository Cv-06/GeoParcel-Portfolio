--
-- PostgreSQL database dump
--

-- Dumped from database version 16.9 (Debian 16.9-1.pgdg110+1)
-- Dumped by pg_dump version 16.9 (Debian 16.9-1.pgdg110+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: fuentes_datos; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.fuentes_datos (id, nombre, url, metodo, cobertura, frecuencia_publicacion, frecuencia_consulta, activa) VALUES ('mappluto_api', 'MapPLUTO ArcGIS', 'https://services5.arcgis.com/GfwWNkhOj9bNBqoJ/ArcGIS/rest/services/MAPPLUTO/FeatureServer/0/query', 'API REST', 'Nueva York', 'Mensual', 'Diaria', true);
INSERT INTO public.fuentes_datos (id, nombre, url, metodo, cobertura, frecuencia_publicacion, frecuencia_consulta, activa) VALUES ('pluto_25v1', 'PLUTO historico 2025', 'https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/pluto/nyc_pluto_25v1_arc_csv.zip', 'Descarga ZIP/CSV', 'Nueva York', 'Version archivada', 'Bajo demanda', true);
INSERT INTO public.fuentes_datos (id, nombre, url, metodo, cobertura, frecuencia_publicacion, frecuencia_consulta, activa) VALUES ('dob_permisos_api', 'NYC DOB Approved Permits', 'https://data.cityofnewyork.us/resource/rbx6-tga4.json', 'API REST', '5000 parcelas de Manhattan', 'Diaria', 'Diaria', true);
INSERT INTO public.fuentes_datos (id, nombre, url, metodo, cobertura, frecuencia_publicacion, frecuencia_consulta, activa) VALUES ('pluto_version_web', 'NYC Open Data - Version PLUTO', 'https://data.cityofnewyork.us/d/64uk-42ks', 'Web scraping - Playwright', 'Metadatos PLUTO NYC', 'Segun publicacion', 'Diaria', true);


--
-- PostgreSQL database dump complete
--

