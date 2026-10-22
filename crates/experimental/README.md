# Crates experimentales

Este directorio está **vacío a propósito**. Su existencia documenta dónde va un crate nuevo
mientras no cumpla los criterios de promoción a `crates/core/`.

Un crate aquí:

- puede cambiar de API entre commits menores sin previo aviso;
- no está cubierto por la promesa de compatibilidad de `v1.0`;
- **sí** pasa los mismos `just check` y `scripts/verify.sh` que el resto: la inestabilidad es
  de API, no de calidad.

## Promoción a `core`

Un crate de este directorio se mueve a `crates/core/` cuando cumple **los tres** criterios:

1. **Tests en verde** de sus caminos principales, incluidos los de concurrencia y apagado si
   lanza tareas o abre sockets.
2. **Auditoría de hardware real**: medido en al menos un nodo físico con
   `hecate-node profile`, con la procedencia de cada campo declarada. Un crate que solo se ha
   ejercitado contra mocks no se promociona.
3. **ADR aprobado** en `docs/adr/` que fije su API pública y justifique por qué merece la
   garantía de compatibilidad.

El trámite es un `git mv` más la actualización de `members` en el `Cargo.toml` del workspace.
No hay lista paralela que mantener: la ubicación **es** el estado.

Ver `docs/scm.md` para la política completa.
