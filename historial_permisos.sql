BEGIN;

CREATE TABLE IF NOT EXISTS permisos_eventos (
    id BIGSERIAL PRIMARY KEY,
    id_origen TEXT NOT NULL,
    bbl TEXT NOT NULL,
    tipo TEXT NOT NULL,
    antes JSONB,
    despues JSONB NOT NULL,
    detectado_en TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_permisos_work_permit
ON permisos_construccion(work_permit);


CREATE OR REPLACE FUNCTION registrar_evento_permiso()
RETURNS trigger AS $$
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
$$ LANGUAGE plpgsql;


DROP TRIGGER IF EXISTS trigger_permisos_eventos
ON permisos_construccion;

CREATE TRIGGER trigger_permisos_eventos
AFTER INSERT OR UPDATE
ON permisos_construccion
FOR EACH ROW
EXECUTE FUNCTION registrar_evento_permiso();

COMMIT;