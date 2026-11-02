# ADR 0049 — Las capacidades que nunca existieron

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cierra**: 14 tickets (`P64-08`, `P64-10`, `P64-12`, `P65-02`, `P65-04`, `P65-06`, `P67-07`…`P67-11`,
  `P68-22`…`P68-24`)

## Contexto

Los prompts 64 a 68 propusieron catorce variantes de cascada y de enrutado con nombre propio:
`CascadaLazy`, `CascadaPerezosa`, `CascadaCache`, `CascadaDiff`, `CascadaProbabilistica`,
`VerificationCache`, verificación por muestreo, batching de verificaciones, *early exit* por confianza,
*early exit* genérico, `Conformal Alignment`, `R2-Pareto-Cascade`, `ParetoPolicy` y una política Pareto
sin nombre.

**Ninguna tiene una línea de código.** Comprobado con el identificador exacto en `crates/`, `python/` y
`scripts/`: 0 coincidencias en las catorce. Las únicas apariciones son documentos que las proponen.

Y ninguna de ellas responde a la pregunta que las justificaría: **¿con qué señal?** Todas son reglas
mejores para la misma señal, y `metrica_29` demostró que la selección por cuantil de confianza ya es
óptima para una señal monótona. Catorce reglas mejores para una señal que no discrimina dan catorce
veces el mismo número.

## Decisión

Se eliminan las catorce. No se implementan, no se dejan «en estudio» y no se reabren por el nombre.

El motivo está medido y es el mismo para todas:

| la regla que se propone | qué le falta | qué la falsa |
| --- | --- | --- |
| cachear o *batchear* verificaciones | que verificar sea opcional | `coste_de_la_cascada` suma todos los intentos: cachear ahorra llamadas, no tokens |
| *early exit* por confianza | que la confianza separe | la calibración isotónica existe y el AUC de la señal es 0,4991–0,6351 |
| `CascadaLazy` / `CascadaPerezosa` | que la verificación tardía ahorre | verificar **una** de 140 tareas ya cuesta +0,0143 tokens |
| `CascadaDiff` | que el diff tenga señal | no hay diff de respuestas con señal medida |
| Pareto / R2-Pareto | que haya dos objetivos en tensión | híbrido #1 (`hybrid-1-v39.md`): la banda contiene 5 de 6 células y `qwen2.5-3b` gana en μ **y** en tokens — no hay tensión que resolver |
| `Conformal Alignment` | un modelo de referencia edge-cloud | no hay cloud ni edge: dos nodos, mismo modelo |

## Consecuencias

- **Lo que se gana**: el proyecto deja de arrastrar catorce nombres que suenan a plan. Un backlog sin
  ruido es la única forma de que quince tickets se lean.
- **Lo que se pierde**: la sensación de tener trabajo pendiente. Es exactamente lo que hay que perder:
  no era trabajo, era inventario.
- **Riesgo asumido**: alguna de las catorce podría funcionar con una señal que aún no existe. Se acepta
  porque la reapertura está escrita abajo y depende de la señal, no del nombre.

## Condición de reapertura

Cualquiera de las catorce vuelve **solo** si se cumple, a la vez:

1. existe una señal previa a la respuesta con **AUC > 0,80 e IC95 entero por encima** (la condición del
   ADR 0047); y
2. la regla propuesta se puede describir en una frase con su umbral numérico y su falsación.

Sin (1) son catorce formas de reordenar la misma ignorancia.
