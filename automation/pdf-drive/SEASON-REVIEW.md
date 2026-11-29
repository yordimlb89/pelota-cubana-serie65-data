# Serie 65: balances de la fase regular

Generación determinista, sin servicios de IA. Modelo/PDF compartidos por el sitio y `node scripts/season-review/export.mjs <salida> <feed.json>`.

## Preparación y cierre

Los 16 PDF y el anuario se pueden revisar con `draft=1`. Cada página indica BORRADOR. El endpoint sin `draft=1` rechaza PDF finales con HTTP 409 mientras falten fuentes o decisiones.

Al importar el último informe, actualizar `lib/data/serie65-season-close.json` con evidencia oficial: posiciones definitivas de los 16 equipos (`team`, `rank` por zona 1–8, `wins`, `losses`, `qualified`), `source`, `reviewedAt`, y cualquier resolución definitiva de partidos no efectuados en `notRequired` (`number`, `reason`, `source`). Nunca convertir una suspensión en cancelación por el paso del tiempo. Si la fase regular se prolonga, actualizar `scheduledEnd` con la fecha verificada.

La validación exige todos los números 1–352 resueltos, resultados y boxscores conciliados, informe de cierre incorporado, lanzamientos del cierre conciliados, acumulados sin equipos desactualizados/inconsistentes y posiciones coincidentes con los juegos. Confirmar los desempates mediante evidencia oficial; no ordenar empates arbitrariamente. La entrada revisada se respalda con el código.

El primer modelo final se congela en D1/R2 bajo `data/season-review/65/regular-final.json`. Los playoffs no actualizan este corte. La edición del modelo final tras una corrección requiere un reemplazo administrativo documentado y un respaldo de la versión anterior; no se recalcula silenciosamente.

## Drive

`Code.gs` conserva el temporizador y las notas existentes. `SeasonReview.gs` añade un trabajo dentro de la misma ejecución, desde las 17:00 Miami, con un máximo de dos PDF por ejecución y verificación de checksum, tamaño, tipo y carpeta. Guardar ambos archivos en el proyecto Apps Script existente; no crear otro trigger. Tras verificar 17/17, `PCU_BALANCE65_COMPLETE=1` detiene la tarea de balances. Para una corrección revisada del cierre, quitar solo esa marca; se preservan IDs al actualizar.

Destino: `SN65_Balance_temporada_regular_2026` dentro de `1TrPWqq_ISBpyI0i1lcpBTmjhRuaGy-D9`. Los borradores y el código de preparación se respaldan aparte; no se presentan como entrega final. Los trabajos incompletos conservan los PDF válidos y continúan en el siguiente ciclo.

## Alcance de esta entrega

Balance de cada equipo, anuario, matrices por zona, visitas por ronda, resultados, cortes, líderes y estadísticas disponibles. Las cifras se calculan de los boxscores regulares; solo se complementan con acumulados por jugador cuando coinciden sus componentes. No se infieren victorias, salvados, premios o récords históricos sin evidencia.

Las previas y notas de playoffs requieren calendario y fuentes de postemporada confirmados. No se inventan cruces ni se reutilizan números de la regular como nuevas identidades. El trabajo actual prepara el cierre de la regular; no activa un calendario de playoffs aún no publicado.

## Instalación verificada el 29 de noviembre

La versión nueva quedó guardada en el proyecto Apps Script existente, concatenando Code.gs y SeasonReview.gs en su archivo Code.gs. La lectura después de recargar coincidió con los 16.734 caracteres previstos. Continúa un solo disparador temporal `sincronizarPDF`; no se agregó un agente ni otro temporizador. La primera entrega final sigue bloqueada por las condiciones deportivas anteriores.

Pruebas: 32 pruebas específicas de balances/subseries/selecciones; 17 PDF borrador revisados por estructura, marcación en todas sus páginas y límites de texto. El chequeo TypeScript global conserva errores anteriores en invierno (`app/api/winter` y `lib/winter-postseason.ts`), ajenos a esta entrega; no reportó errores en los archivos nuevos.

La instalación utiliza un solo Code.gs concatenado. No añadir SeasonReview.gs dos veces. Si los 17 balances están verificados y no existen juegos para el día siguiente, también se cierra el turno de comprobación actual.
