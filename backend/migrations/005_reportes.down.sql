BEGIN;

DROP TABLE IF EXISTS reporte_historial;
DROP TABLE IF EXISTS reporte_comentarios;
DROP TABLE IF EXISTS evidencias;
DROP TABLE IF EXISTS reportes;
DROP SEQUENCE IF EXISTS seq_reportes_codigo;

COMMIT;
