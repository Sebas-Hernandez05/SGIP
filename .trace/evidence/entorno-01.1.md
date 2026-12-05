# Evidencia de la preparación del entorno local

Fecha 29/11/2026. Windows x64 compilación 26300, PowerShell 7.6.9, Git 2.53.0.windows.2, Node 24.21.0, npm 11.19.0, Python 3.13.17 y PostgreSQL 16.16.

## Verificación del entorno original

| Comando o prueba | Resultado |
| --- | --- |
| `pip check` y `python -m compileall -q app` | Código 0. |
| `pytest -q -s` con `TEST_DATABASE_URL` en una base desechable | 22 aprobadas y 0 omitidas. La migración y la reversión se ejecutaron en PostgreSQL real. |
| `npm ci` para web y móvil | Código 0 en ambos proyectos y lockfiles conservados. |
| Lint web y móvil, build web y `tsc --noEmit` en móvil | Código 0. |
| `node --test mobile/tests/registration.test.mjs` | 4 aprobadas. |
| `test_entrega.py` y `test_qa_rf001_respuestas.py` | 6 y 5 pruebas aprobadas, respectivamente. |
| `expo export` para Android y web | Código 0 en las dos plataformas. |
| Manifiesto y bundle de Metro para Android | SDK 57 y HTTP 200 para el bundle. |
| Edge con web y Expo web | HTTP 201, CORS y confirmación visible en cada cliente. Duplicado HTTP 409, entrada inválida HTTP 422, una cuenta activa y una auditoría por cliente en PostgreSQL. |
| Salida HTTPS sin credenciales | HTTP 401 de Supabase Management y 403 de Gemini. La prueba autenticada queda en las etapas de cada integración. |

La evaluación de versiones y auditorías se detalla en [compatibilidad y seguridad de las dependencias](../../docs/compatibilidad-entorno-local.md).

## Reproducción independiente

Calidad partió de una copia de trabajo nueva, separada en el SHA `7ef296c`, sin `.venv`, `node_modules` ni archivos locales de clientes. Los SHA-256 de los cuatro scripts coincidieron con los de la rama de entrega. Se reutilizaron los archivos oficiales de Python y PostgreSQL como caché, con verificación SHA-256, y se instalaron las dependencias del proyecto en la copia limpia.

En la primera ejecución, libpq recibió `PGSERVICE` como cadena vacía al intentar retirar la variable de entorno. La preparación abortó y detuvo esa instancia. El helper se corrigió para eliminar las variables ausentes del entorno nativo y restaurar las existentes. Se volvió a ejecutar desde otra copia limpia y un runtime nuevo.

| Comando o prueba | Resultado de la reproducción final |
| --- | --- |
| `Preparar-Entorno.ps1 -RuntimeRoot <runtime> -PgPort 55433 -ArchiveCache <archivos>` | Código 0. CPython y PostgreSQL verificados por SHA-256. `pip check` limpio. npm instaló 27 paquetes en web y 839 en móvil. PostgreSQL creó `sgip_dev` y aplicó `001` con dos tablas y `COMMIT`. |
| `Ejecutar-Entorno.ps1 -Componente qa -PgPort 55433 -RuntimeRoot <runtime>` | Código 0. 22 aprobadas, 0 omitidas y un aviso Starlette/AnyIO en 4,17 s. Se verificó la eliminación de la base temporal y la conservación de ambas tablas en `sgip_dev`. |
| Aislamiento de variables de libpq | Preparación y QA usaron el clúster de loopback y restauraron al terminar los valores ficticios de `PGHOSTADDR`, `PGSERVICE` y `PGPASSWORD` que había heredado el proceso. |
| Regresiones de web y herramientas | `npm run lint` y build Vite con URL ficticia válida, código 0. Pasaron 6 pruebas del script de entrega y 5 de respuestas HTTP locales. |
| Móvil en la copia limpia | Lint y `tsc --noEmit`, código 0. Pasaron las 4 pruebas del servicio. Las exportaciones Android y web se repitieron en el worktree de entrega con los mismos lockfiles y ambas terminaron con código 0. |
| Arranque y registro reproducibles | `Ejecutar-Entorno.ps1` inició FastAPI en 18000, Vite en 15173 y Expo en 18081. `verificar-registro.mjs` en Edge confirmó HTTP 201, CORS y confirmación en pantalla para ambos clientes, HTTP 409 al duplicar y HTTP 422 para entrada inválida. En PostgreSQL se verificó por correo ficticio una cuenta activa con hash scrypt y una auditoría de registro por cliente. |
| Archivos de configuración | Los cinco manifiestos y lockfiles conservaron sus SHA-256. El lanzador no creó archivos `.env.local`. El entorno virtual, las dependencias, las exportaciones, los binarios y los datos locales quedaron fuera del índice Git. |

En la reproducción participaron calidad y coordinación en el mismo equipo Windows, con una copia y un proceso independientes. La prueba de Android físico se registra como pendiente de RF-002.
