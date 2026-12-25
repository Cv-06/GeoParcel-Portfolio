CREATE TABLE IF NOT EXISTS geoparcel_eventos (
    id BIGSERIAL PRIMARY KEY,
    origen TEXT NOT NULL,
    bbl TEXT NOT NULL,
    detectado_en TIMESTAMPTZ DEFAULT now(),
    antes JSONB NOT NULL,
    despues JSONB NOT NULL,
    geom_antes geometry(MultiPolygon, 4326),
    geom_despues geometry(MultiPolygon, 4326),
    cambio_geometria BOOLEAN NOT NULL
);

CREATE OR REPLACE FUNCTION geoparcel_registrar_cambio()
RETURNS trigger AS $$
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
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS geoparcel_cambio
ON parcelas_mappluto;

CREATE TRIGGER geoparcel_cambio
AFTER UPDATE ON parcelas_mappluto
FOR EACH ROW
EXECUTE FUNCTION geoparcel_registrar_cambio();

INSERT INTO geoparcel_eventos (
    origen, bbl, antes, despues,
    geom_antes, geom_despues, cambio_geometria
)
SELECT
    'demo',
    bbl,
    jsonb_build_object('uso', land_use, 'zona', 'DEMO-A'),
    jsonb_build_object('uso', land_use, 'zona', 'DEMO-B'),
    geom,
    geom,
    false
FROM parcelas_mappluto
WHERE geom IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM geoparcel_eventos WHERE origen = 'demo'
  )
ORDER BY bbl
LIMIT 1;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'geovisor'
    ) THEN
        CREATE ROLE geovisor LOGIN;
    END IF;
END;
$$;

GRANT CONNECT ON DATABASE geolab TO geovisor;
GRANT USAGE ON SCHEMA public TO geovisor;
GRANT SELECT ON geoparcel_eventos TO geovisor;