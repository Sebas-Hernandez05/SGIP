-- Ejecutar después de seguridad-supabase.sql. El evaluador usa SECURITY INVOKER.
-- Este rol conecta directamente con PostgreSQL; su contraseña solo va al secreto PROD_DATABASE_URL.
BEGIN;
GRANT SELECT (id, rol, estado) ON public.ciudadanos TO sgip_cron;
GRANT SELECT (id, codigo, estado_codigo) ON public.reportes TO sgip_cron;
GRANT SELECT (id, codigo, fecha_objetivo, reporte_id, estado_codigo) ON public.ordenes_trabajo TO sgip_cron;
GRANT SELECT (id, evento_clave),
    INSERT (evento_clave, tipo, canal, mensaje, reporte_id, orden_id, creada_en)
    ON public.notificaciones TO sgip_cron;
GRANT INSERT (notificacion_id, usuario_id, estado, intentos, ultimo_intento_en, enviada_en)
    ON public.notificacion_destinatarios TO sgip_cron;
GRANT EXECUTE ON FUNCTION public.crear_notificacion_interna(text, text, text, uuid, uuid, uuid[])
    TO sgip_cron;
DROP POLICY IF EXISTS sgip_cron_lectura ON public.ciudadanos;
CREATE POLICY sgip_cron_lectura ON public.ciudadanos FOR SELECT TO sgip_cron USING (true);
DROP POLICY IF EXISTS sgip_cron_lectura ON public.reportes;
CREATE POLICY sgip_cron_lectura ON public.reportes FOR SELECT TO sgip_cron USING (true);
DROP POLICY IF EXISTS sgip_cron_lectura ON public.ordenes_trabajo;
CREATE POLICY sgip_cron_lectura ON public.ordenes_trabajo FOR SELECT TO sgip_cron USING (true);
DROP POLICY IF EXISTS sgip_cron_lectura ON public.notificaciones;
CREATE POLICY sgip_cron_lectura ON public.notificaciones FOR SELECT TO sgip_cron USING (true);
DROP POLICY IF EXISTS sgip_cron_alta ON public.notificaciones;
CREATE POLICY sgip_cron_alta ON public.notificaciones FOR INSERT TO sgip_cron WITH CHECK (true);
DROP POLICY IF EXISTS sgip_cron_alta ON public.notificacion_destinatarios;
CREATE POLICY sgip_cron_alta ON public.notificacion_destinatarios FOR INSERT TO sgip_cron WITH CHECK (true);
COMMIT;
