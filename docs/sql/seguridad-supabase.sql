-- Aplicar tras 001–013 en el proyecto dedicado SGIP, mediante su propietario.
-- Establecer las contraseñas mediante el gestor privado de secretos, fuera de este archivo.
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sgip_api') THEN
        CREATE ROLE sgip_api LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sgip_cron') THEN
        CREATE ROLE sgip_cron LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('sgip_api', 'sgip_cron')
               AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls)) THEN
        RAISE EXCEPTION 'Revisar los roles SGIP preexistentes antes de conceder permisos.';
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO sgip_api, sgip_cron', current_database());
END;
$$;

GRANT USAGE ON SCHEMA public TO sgip_api, sgip_cron;

DO $$
DECLARE
    tabla text;
BEGIN
    FOREACH tabla IN ARRAY ARRAY[
        'ciudadanos', 'auditoria_ciudadanos', 'sesiones_usuario', 'auditoria_cuentas',
        'categorias', 'prioridades', 'zonas', 'estados_sistema', 'acuerdos_atencion',
        'tipos_evidencia', 'areas_responsables', 'capacidades', 'cuadrillas',
        'cuadrilla_capacidades', 'cuadrilla_miembros', 'auditoria_parametrizacion',
        'reportes', 'evidencias', 'reporte_comentarios', 'reporte_historial',
        'reglas_duplicado', 'detecciones_duplicado', 'ejecuciones_ia', 'recomendaciones_ia',
        'ordenes_trabajo', 'orden_capacidades', 'actividades_orden', 'historial_orden',
        'pausas_actividad', 'notificaciones', 'notificacion_destinatarios',
        'solicitudes_reapertura', 'solicitudes_informacion', 'validaciones_ciudadanas',
        'desafios_atestacion_movil', 'dispositivos_moviles_atestados',
        'solicitudes_movil_no_repeticion'
    ] LOOP
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon, authenticated', tabla);
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tabla);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO sgip_api', tabla);
        EXECUTE format('DROP POLICY IF EXISTS sgip_backend ON public.%I', tabla);
        EXECUTE format('CREATE POLICY sgip_backend ON public.%I TO sgip_api USING (true) WITH CHECK (true)', tabla);
    END LOOP;
    IF to_regclass('public.esquema_migraciones') IS NOT NULL THEN
        REVOKE ALL ON public.esquema_migraciones FROM PUBLIC, anon, authenticated, sgip_api, sgip_cron;
        ALTER TABLE public.esquema_migraciones ENABLE ROW LEVEL SECURITY;
    END IF;
END;
$$;

-- El repositorio de atestación conserva dispositivos y consume nonces sin editarlos.
REVOKE DELETE ON public.dispositivos_moviles_atestados FROM sgip_api;
REVOKE UPDATE ON public.solicitudes_movil_no_repeticion FROM sgip_api;

REVOKE ALL ON SEQUENCE public.seq_reportes_codigo, public.seq_ordenes_codigo FROM PUBLIC, anon, authenticated;
GRANT USAGE, SELECT ON SEQUENCE public.seq_reportes_codigo, public.seq_ordenes_codigo TO sgip_api;
REVOKE ALL ON public.coincidencias_duplicados_rn01 FROM PUBLIC, anon, authenticated;
ALTER VIEW public.coincidencias_duplicados_rn01 SET (security_invoker = true);
GRANT SELECT ON public.coincidencias_duplicados_rn01 TO sgip_api;
REVOKE ALL ON FUNCTION public.crear_notificacion_interna(text, text, text, uuid, uuid, uuid[]),
    public.notificar_transicion_reporte() FROM PUBLIC, anon, authenticated;
ALTER FUNCTION public.crear_notificacion_interna(text, text, text, uuid, uuid, uuid[])
    SET search_path = pg_catalog, public, pg_temp;
ALTER FUNCTION public.notificar_transicion_reporte()
    SET search_path = pg_catalog, public, pg_temp;
GRANT EXECUTE ON FUNCTION public.crear_notificacion_interna(text, text, text, uuid, uuid, uuid[]),
    public.notificar_transicion_reporte() TO sgip_api;

-- Los objetos nuevos creados por este mismo propietario conservarán el cierre de la Data API.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC, anon, authenticated;

COMMIT;
