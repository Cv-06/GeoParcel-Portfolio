DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'geovisor'
    ) THEN
        CREATE ROLE geovisor LOGIN;
    END IF;

    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO geovisor',
        current_database()
    );
END;
$$;

GRANT USAGE ON SCHEMA public TO geovisor;

GRANT SELECT ON
    public.geoparcel_eventos,
    public.geoparcel_diferencias_historicas,
    public.permisos_construccion,
    public.parcelas_mappluto,
    public.geoparcel_alertas,
    public.geoparcel_estado_fuentes
TO geovisor;