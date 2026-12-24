# pelota-cubana-serie65-data
Datos públicos de la Serie 65 para Pelota Cubana Stats. Actualización determinista, sin IA.

## Integridad de las actualizaciones

`audit.py` valida cada boxscore con el marcador del calendario, exige los bateadores y el pitcheo de ambos equipos y compara VB, C, H, 2B, 3B, HR y CI con los acumulados individuales cuando están todos los juegos del equipo. No suma las diferencias ni modifica anotaciones oficiales. Los lanzadores sin actividad ofensiva no requieren una fila en el acumulado de bateo.

`updateStatus.partial` y `snapshot.dataStatus` identifican consultas fallidas, equipos con datos anteriores, juegos pendientes y discrepancias. Un proceso parcial conserva los datos válidos y termina con error visible; no se declara completo solo porque pudo guardar un archivo. `teamUpdatedAt` conserva la fecha de recuperación de cada equipo. `merge.py` reemplaza bloques completos de un equipo y protege los más recientes, sin sumar acumulados ni conservar filas obsoletas de una misma tabla.

## Revisión tras la final de la Serie 65

Los lunes, en hora de Miami, GitHub Actions revisa los acumulados individuales y colectivos a las 8:15 a. m., los PDF oficiales a las 9:15 a. m. y los desgloses estadísticos a las 11:15 a. m. Las consultas fallidas conservan los datos válidos hasta la próxima revisión. Se eliminaron los reintentos programados cada 15 minutos.

La revisión semanal usa `python update.py --stats-only` y coteja los acumulados con las planillas archivadas. Para consultar también el calendario, los resultados, las posiciones y los boxscores, abre **Actions → Actualizar Serie 65 → Run workflow** en `main` y marca `incluir_juegos`. La actualización de nóminas y equipos, las notas de juego y las selecciones de la jornada solo se ejecutan manualmente. El historial de movimientos cubanos sigue con su programación independiente.

La disponibilidad de la página oficial sigue siendo externa; los datos pendientes se muestran como tales y se reintentan. Pruebas antes de importar: `python -m unittest -v test_integrity.py`.

Revisión manual 2026-10-08: 32 juegos con resultado, 32 boxscores validados, cero diferencias en las siete estadísticas de bateo cotejadas. Recuperado el juego 27, Villa Clara 9–Mayabeque 6 (2026-10-07). Pérez Hemminges: 4 CI en Serie 65; el total previo de 97 se mantiene separado.

Las descargas de equipos y boxscores se realizan de dos en dos. El primer intento permite 20 segundos de espera de red y el segundo 35, con una pausa de 5 segundos; son tiempos de socket, no un límite absoluto de duración de la página. Los resultados se aplican en orden y se guarda un checkpoint por juego. Un fallo no descarta las otras descargas. Se conservan las verificaciones y los horarios existentes. Pruebas: `python -m unittest -v test_integrity.py test_download_pool.py`.
