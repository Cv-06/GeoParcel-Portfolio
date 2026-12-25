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
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA IF NOT EXISTS public;


--
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- Name: geoparcel_registrar_cambio(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.geoparcel_registrar_cambio() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    cambio_geom boolean;
BEGIN
    cambio_geom := CASE
        WHEN OLD.geom IS NULL AND NEW.geom IS NULL THEN false
        WHEN OLD.geom IS NULL OR NEW.geom IS NULL THEN true
        ELSE NOT ST_Equals(OLD.geom, NEW.geom)
    END;

    IF OLD.land_use IS DISTINCT FROM NEW.land_use
       OR OLD.zone_dist1 IS DISTINCT FROM NEW.zone_dist1
       OR cambio_geom THEN

        INSERT INTO geoparcel_eventos (
            origen, bbl, antes, despues,
            geom_antes, geom_despues, cambio_geometria
        )
        VALUES (
            'mappluto',
            NEW.bbl,
            jsonb_build_object(
                'uso', OLD.land_use,
                'zona', OLD.zone_dist1
            ),
            jsonb_build_object(
                'uso', NEW.land_use,
                'zona', NEW.zone_dist1
            ),
            OLD.geom,
            NEW.geom,
            cambio_geom
        );
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: registrar_evento_permiso(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.registrar_evento_permiso() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    evento TEXT;
    valor_anterior JSONB;
BEGIN

    IF TG_OP = 'INSERT' THEN

        IF EXISTS (
            SELECT 1
            FROM permisos_construccion
            WHERE work_permit = NEW.work_permit
              AND id_origen <> NEW.id_origen
        ) THEN
            evento := 'nuevo_registro';
        ELSE
            evento := 'nuevo_numero_observado';
        END IF;

        valor_anterior := NULL;

    ELSIF OLD.permit_status IS DISTINCT FROM NEW.permit_status THEN

        evento := 'cambio_estado';
        valor_anterior := to_jsonb(OLD);

    ELSIF (
        OLD.bbl,
        OLD.work_permit,
        OLD.work_type,
        OLD.issued_date
    ) IS DISTINCT FROM (
        NEW.bbl,
        NEW.work_permit,
        NEW.work_type,
        NEW.issued_date
    ) THEN

        evento := 'cambio_datos';
        valor_anterior := to_jsonb(OLD);

    ELSE
        RETURN NEW;
    END IF;

    INSERT INTO permisos_eventos (
        id_origen,
        bbl,
        tipo,
        antes,
        despues
    )
    VALUES (
        NEW.id_origen,
        NEW.bbl,
        evento,
        valor_anterior,
        to_jsonb(NEW)
    );

    RETURN NEW;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: ejecuciones_fuente; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ejecuciones_fuente (
    id bigint NOT NULL,
    fuente_id text,
    run_id text NOT NULL,
    tarea text NOT NULL,
    intento integer NOT NULL,
    inicio timestamp with time zone DEFAULT now(),
    fin timestamp with time zone,
    estado text NOT NULL,
    registros integer,
    archivo text,
    detalle text
);


--
-- Name: ejecuciones_fuente_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ejecuciones_fuente_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ejecuciones_fuente_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ejecuciones_fuente_id_seq OWNED BY public.ejecuciones_fuente.id;


--
-- Name: fuentes_datos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fuentes_datos (
    id text NOT NULL,
    nombre text NOT NULL,
    url text NOT NULL,
    metodo text NOT NULL,
    cobertura text,
    frecuencia_publicacion text,
    frecuencia_consulta text,
    activa boolean DEFAULT true
);


--
-- Name: geoparcel_eventos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geoparcel_eventos (
    id bigint NOT NULL,
    origen text NOT NULL,
    bbl text NOT NULL,
    detectado_en timestamp with time zone DEFAULT now(),
    antes jsonb NOT NULL,
    despues jsonb NOT NULL,
    geom_antes public.geometry(MultiPolygon,4326),
    geom_despues public.geometry(MultiPolygon,4326),
    cambio_geometria boolean NOT NULL
);


--
-- Name: permisos_eventos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.permisos_eventos (
    id bigint NOT NULL,
    id_origen text NOT NULL,
    bbl text NOT NULL,
    tipo text NOT NULL,
    antes jsonb,
    despues jsonb NOT NULL,
    detectado_en timestamp with time zone DEFAULT now()
);


--
-- Name: geoparcel_alertas; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.geoparcel_alertas AS
 SELECT 'MapPLUTO'::text AS fuente,
    'cambio_parcela'::text AS tipo,
    geoparcel_eventos.bbl,
    geoparcel_eventos.detectado_en,
    geoparcel_eventos.antes,
    geoparcel_eventos.despues
   FROM public.geoparcel_eventos
  WHERE (geoparcel_eventos.origen = 'mappluto'::text)
UNION ALL
 SELECT 'NYC DOB'::text AS fuente,
    permisos_eventos.tipo,
    permisos_eventos.bbl,
    permisos_eventos.detectado_en,
    (permisos_eventos.antes - 'actualizado_en'::text) AS antes,
    (permisos_eventos.despues - 'actualizado_en'::text) AS despues
   FROM public.permisos_eventos;


--
-- Name: parcelas_historicas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parcelas_historicas (
    bbl text NOT NULL,
    version text NOT NULL,
    land_use text,
    zone_dist1 text
);


--
-- Name: parcelas_mappluto; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parcelas_mappluto (
    bbl text NOT NULL,
    land_use text,
    zone_dist1 text,
    geom public.geometry(MultiPolygon,4326)
);


--
-- Name: geoparcel_diferencias_historicas; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.geoparcel_diferencias_historicas AS
 SELECT h.bbl,
    h.version,
    jsonb_build_object('uso', h.land_use, 'zona', h.zone_dist1) AS antes,
    jsonb_build_object('uso', a.land_use, 'zona', a.zone_dist1) AS despues,
    a.geom AS geom_actual
   FROM (public.parcelas_historicas h
     JOIN public.parcelas_mappluto a ON ((h.bbl = a.bbl)))
  WHERE ((h.land_use IS DISTINCT FROM a.land_use) OR (h.zone_dist1 IS DISTINCT FROM a.zone_dist1));


--
-- Name: publicaciones_fuente; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.publicaciones_fuente (
    fuente_id text NOT NULL,
    version text NOT NULL,
    titulo text,
    url text,
    primera_observacion timestamp with time zone NOT NULL,
    ultima_observacion timestamp with time zone NOT NULL
);


--
-- Name: geoparcel_estado_fuentes; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.geoparcel_estado_fuentes AS
 SELECT f.id,
    f.nombre,
    f.metodo,
    f.activa,
    f.frecuencia_consulta,
    e.tarea,
    e.estado,
    COALESCE(e.fin, e.inicio) AS ultima_actividad,
    e.registros,
    e.detalle,
    p.version
   FROM ((public.fuentes_datos f
     LEFT JOIN LATERAL ( SELECT ejecuciones_fuente.tarea,
            ejecuciones_fuente.estado,
            ejecuciones_fuente.inicio,
            ejecuciones_fuente.fin,
            ejecuciones_fuente.registros,
            ejecuciones_fuente.detalle
           FROM public.ejecuciones_fuente
          WHERE (ejecuciones_fuente.fuente_id = f.id)
          ORDER BY ejecuciones_fuente.id DESC
         LIMIT 1) e ON (true))
     LEFT JOIN LATERAL ( SELECT publicaciones_fuente.version
           FROM public.publicaciones_fuente
          WHERE (publicaciones_fuente.fuente_id = f.id)
          ORDER BY publicaciones_fuente.ultima_observacion DESC
         LIMIT 1) p ON (true));


--
-- Name: geoparcel_eventos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.geoparcel_eventos_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: geoparcel_eventos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.geoparcel_eventos_id_seq OWNED BY public.geoparcel_eventos.id;


--
-- Name: parcelas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parcelas (
    id text NOT NULL,
    uso text NOT NULL,
    geom public.geometry(Point,4326) NOT NULL
);


--
-- Name: parcelas_anteriores; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parcelas_anteriores (
    id text,
    uso text,
    geom public.geometry(Point,4326)
);


--
-- Name: permisos_construccion; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.permisos_construccion (
    id_origen text NOT NULL,
    bbl text NOT NULL,
    work_permit text NOT NULL,
    work_type text,
    issued_date date NOT NULL,
    permit_status text,
    actualizado_en timestamp with time zone DEFAULT now()
);


--
-- Name: permisos_eventos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.permisos_eventos_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: permisos_eventos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.permisos_eventos_id_seq OWNED BY public.permisos_eventos.id;


--
-- Name: ejecuciones_fuente id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ejecuciones_fuente ALTER COLUMN id SET DEFAULT nextval('public.ejecuciones_fuente_id_seq'::regclass);


--
-- Name: geoparcel_eventos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geoparcel_eventos ALTER COLUMN id SET DEFAULT nextval('public.geoparcel_eventos_id_seq'::regclass);


--
-- Name: permisos_eventos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permisos_eventos ALTER COLUMN id SET DEFAULT nextval('public.permisos_eventos_id_seq'::regclass);


--
-- Name: ejecuciones_fuente ejecuciones_fuente_fuente_id_run_id_tarea_intento_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ejecuciones_fuente
    ADD CONSTRAINT ejecuciones_fuente_fuente_id_run_id_tarea_intento_key UNIQUE (fuente_id, run_id, tarea, intento);


--
-- Name: ejecuciones_fuente ejecuciones_fuente_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ejecuciones_fuente
    ADD CONSTRAINT ejecuciones_fuente_pkey PRIMARY KEY (id);


--
-- Name: fuentes_datos fuentes_datos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fuentes_datos
    ADD CONSTRAINT fuentes_datos_pkey PRIMARY KEY (id);


--
-- Name: geoparcel_eventos geoparcel_eventos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geoparcel_eventos
    ADD CONSTRAINT geoparcel_eventos_pkey PRIMARY KEY (id);


--
-- Name: parcelas_historicas parcelas_historicas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parcelas_historicas
    ADD CONSTRAINT parcelas_historicas_pkey PRIMARY KEY (bbl, version);


--
-- Name: parcelas_mappluto parcelas_mappluto_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parcelas_mappluto
    ADD CONSTRAINT parcelas_mappluto_pkey PRIMARY KEY (bbl);


--
-- Name: parcelas parcelas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parcelas
    ADD CONSTRAINT parcelas_pkey PRIMARY KEY (id);


--
-- Name: permisos_construccion permisos_construccion_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permisos_construccion
    ADD CONSTRAINT permisos_construccion_pkey PRIMARY KEY (id_origen);


--
-- Name: permisos_eventos permisos_eventos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permisos_eventos
    ADD CONSTRAINT permisos_eventos_pkey PRIMARY KEY (id);


--
-- Name: publicaciones_fuente publicaciones_fuente_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.publicaciones_fuente
    ADD CONSTRAINT publicaciones_fuente_pkey PRIMARY KEY (fuente_id, version);


--
-- Name: idx_permisos_bbl; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_permisos_bbl ON public.permisos_construccion USING btree (bbl);


--
-- Name: idx_permisos_work_permit; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_permisos_work_permit ON public.permisos_construccion USING btree (work_permit);


--
-- Name: parcelas_mappluto geoparcel_cambio; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER geoparcel_cambio AFTER UPDATE ON public.parcelas_mappluto FOR EACH ROW EXECUTE FUNCTION public.geoparcel_registrar_cambio();


--
-- Name: permisos_construccion trigger_permisos_eventos; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trigger_permisos_eventos AFTER INSERT OR UPDATE ON public.permisos_construccion FOR EACH ROW EXECUTE FUNCTION public.registrar_evento_permiso();


--
-- Name: ejecuciones_fuente ejecuciones_fuente_fuente_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ejecuciones_fuente
    ADD CONSTRAINT ejecuciones_fuente_fuente_id_fkey FOREIGN KEY (fuente_id) REFERENCES public.fuentes_datos(id);


--
-- Name: permisos_construccion permisos_construccion_bbl_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permisos_construccion
    ADD CONSTRAINT permisos_construccion_bbl_fkey FOREIGN KEY (bbl) REFERENCES public.parcelas_mappluto(bbl);


--
-- Name: publicaciones_fuente publicaciones_fuente_fuente_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.publicaciones_fuente
    ADD CONSTRAINT publicaciones_fuente_fuente_id_fkey FOREIGN KEY (fuente_id) REFERENCES public.fuentes_datos(id);


--
-- PostgreSQL database dump complete
--

