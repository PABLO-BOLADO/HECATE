# Auditorías de HECATE

Informes de auditoría, ordenados de lo más reciente a lo más antiguo. Todos son **lectura y
medición**: ninguno cambia código de producción, y cuando un informe encuentra un defecto lo
documenta en vez de arreglarlo — el arreglo va en su propio commit, con su test.

## Auditoría arqueológica del objetivo (2026-10-29)

Tres documentos que reconstruyen la historia del proyecto desde sus 208 commits y la
comparan con lo que el autor declaró querer. Es la auditoría de fondo: no pregunta si el
código está bien escrito, pregunta si el código construye el producto que se pidió.

| Documento | Qué responde |
| --- | --- |
| [`lineage.md`](lineage.md) | Cronología de las 30 versiones con el objetivo declarado de cada una y si se cumplió, más 20 objetivos atómicos del autor contrastados con el código. Incluye las **tres bisagras** donde el rumbo se separó de la declaración inicial |
| [`divergences.md`](divergences.md) | 20 casos en los que el nombre promete más de lo que la mecánica hace, clasificados por severidad, con la promesa textual y la línea de código que la desmiente. Separa lo que miente de lo que solo despista |
| [`goal-audit.md`](goal-audit.md) | El veredicto: **parcialmente desvirtuado**. Qué es el proyecto hoy, qué no es, qué se abandonó sin registrar y la recomendación (consolidar, en tres pasos ordenados) |

**Conclusión en una línea:** el plano de control se construyó con una calidad por encima de la
media; el plano de datos quedó en un andamio documentado honestamente como andamio. El
resultado es un sistema real, pero es otro sistema.

## Auditorías técnicas

| Documento | Fecha | Qué cubre |
| --- | --- | --- |
| [`concurrency.md`](concurrency.md) | 2026-10-23 | Condiciones de carrera, cerrojos y garantías de concurrencia |
| [`network-security.md`](network-security.md) | 2026-10-23 | Superficie de red: token del gossip, firma ed25519, qué queda abierto |
| [`quantization-consistency.md`](quantization-consistency.md) | 2026-10-23 | Paridad de cuantización entre los dos planos y el fixture congelado |
| [`estado-2026-10-23.md`](estado-2026-10-23.md) | 2026-10-23 | Estado del repositorio en esa fecha, con cifras verificadas |
| [`residual-2026-10-23.md`](residual-2026-10-23.md) | 2026-10-23 | Inventario de la deuda residual: lo que quedaba sin hacer y por qué |
| [`push-2026-10-27.md`](push-2026-10-27.md) | 2026-10-27 | Registro del incidente de publicación de esa fecha |
| [`technical-audit-2026-11-22.md`](technical-audit-2026-11-22.md) | 2026-11-22 | Alignment with the sixteen points of the vision, where the time of a request goes, recent technology the program can take, and what was written in Goose and what it measured |

## Cómo leer un informe de este directorio

1. **La fecha manda.** Un informe describe el árbol de su fecha. `residual-2026-10-23.md`
   lista deudas que pueden estar cerradas hoy; `lineage.md` cita líneas del árbol de `v2.4.0`.
2. **Donde dice «no existe», se comprobó.** La regla de esta carpeta es que una ausencia se
   demuestra con una búsqueda (`git grep`) y se escribe el comando, no se afirma de memoria.
3. **Un informe no se corrige retroactivamente.** Si una conclusión caduca, el informe nuevo
   lo dice y cita el viejo; el viejo no se reescribe, porque entonces deja de ser un registro.
   [`divergences.md`](divergences.md) §1 filas 18 y 19 aplican esa regla a
   `docs/targets.md` y `docs/research/01-*.md`.
