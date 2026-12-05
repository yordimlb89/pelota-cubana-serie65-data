# Recuperación de fuentes oficiales — 5 de diciembre de 2026

## Trabajo realizado

- Se consultaron de nuevo las 71 páginas oficiales de la Serie 65 cuyos relatos tenían alertas, con un máximo de tres consultas concurrentes. Las 71 respondieron y se conservaron como HTML comprimido con hash SHA-256.
- Ninguna narración cambió respecto del archivo inicial. Las alertas de la fuente continúan: 44 juegos con cierre de entrada ausente, 22 con discrepancia de carreras, 6 con entrada ausente, 1 con entrada inválida y 1 con fragmentos repetidos. Las categorías se superponen.
- Los 71 marcadores oficiales por entradas pasan la validación independiente de identidad, fecha, roles visitante/home club y resultado. Esto no valida automáticamente cada acción del relato.
- Se revisaron los 26.595 documentos archivados de las Series 31–64 por categoría. Se leyó el contenido de los 22.252 documentos catalogados como Juegos, sin errores de lectura. No aparecieron las firmas textuales buscadas de narración turno por turno. Es un inventario de documentos (incluye resúmenes y documentos repetidos), no un nuevo conteo de juegos únicos. El conteo anterior de 22.082 juegos únicos no cambia.
- Las búsquedas web de narraciones de 2024/2025 no arrojaron resultados. No demuestra que las narraciones históricas no existan; el acceso público de Series anteriores observado conduce al archivo PDF.

## Corrección de código

El actualizador remoto ahora elimina las variables derivadas del relato anterior antes de evaluar una fuente nueva; registra contextError si la nueva evaluación no pasa. Un marcador independiente verificado se conserva ante un fallo posterior de lectura solo si coinciden número, fecha, equipos y resultado. Se guarda el hash de la fuente y la comparación de carreras por media entrada, manteniendo desconocido el resumen que la fuente no publicó.

Siete pruebas nuevas cubren el descarte de cálculos desactualizados, la conservación del marcador independiente, el aislamiento de identidades, los resúmenes ausentes y las discrepancias. También pasaron las trece pruebas existentes del parser y del contexto. GitHub incorpora las siete pruebas en su workflow existente; no cambia el horario ni crea agentes.

La comparación de los 353 relatos archivados contra sus marcadores por entradas detecta discrepancias en alguna media entrada en 63 juegos, todos ya incluidos entre los 71 con alertas. Se añaden señales explícitas para diferencias por entrada, además del control del resultado final. No se altera el texto original.

Commits adicionales: c712945a7add149d58bd42ce5856f7880eb459e8 (regresión), a55fca32ad39f8381bdcb7b176ff70210074c174 (alertas por entrada).

Commits: f0ee18b0bb261b3110cbcb28bdd54ab022cf5ec1 (pruebas), 92ca7b5059bd3abf84d658ef1282cc997a9e870f (lector), 6ae4097d8c003ce7d27806e77da71b1eec395cbb (workflow).

## Pendiente y límites

La actualización completa de los 353 relatos con la auditoría nueva depende de que termine la ejecución de GitHub; no se certifica aquí su finalización. Las 71 alertas originales no se eliminan ni se corrigen inventando acciones. No se han añadido líderes de blown saves, corredores heredados o enfrentamientos individuales a partir de relatos incompletos. Falta comprobar una vía de acceso a narraciones de temporadas anteriores antes de prometer cobertura histórica. Strike Zone sigue pendiente de la entrega del propietario.

Los originales y este informe se respaldan en la carpeta privada de Google Drive, fuera de las carpetas públicas de PDF diarios.
