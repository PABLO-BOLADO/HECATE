# ADR 0151 · Decisión de release: `v4.3.5`, no `v4.4.0`

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R38, R28, R11, R87

## Contexto

R38 exige que la capacidad suba **≥+2,00** por release o el release **no se emite como minor**. La
base de esta ronda era **70,47** (`v4.3.4`) y la cifra final es **68,92**. Delta: **−1,55**.

No hay ninguna lectura de la regla que convierta −1,55 en +2,00.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · emitir `v4.4.0` porque «la ronda ha mejorado el instrumento» | R38 no mide intención: mide la cifra. Ablandarla aquí deja la regla sin efecto para siempre |
| **B** · no emitir release | el trabajo está hecho, publicado y medido; R28 pide emitir con el backlog gestionado, no quedarse parado |
| **C** · emitir `v4.3.5` (parche) con las dos bajadas publicadas | **elegida** |

La opción **A** es la trampa de siempre: encontrar la lectura que convierte un «no» en un «sí». Se
descarta sin matices.

## La decisión

**`v4.3.5`.** Un parche que publica:

1. **Las dos bajadas**: 70,47 → 69,345 (R121) → 68,92 (R118). Ninguna se retracta.
2. **Los tres defectos reparados** de D1 a D3, más D4 (el sello del banco, que no se podía recalcular).
3. **Los dos bancos componibles**, sellados y auditados: 0 no componibles de 20 en cada uno.
4. **Los cuatro huecos declarados** con su `medido: false`, su motivo y su `propuesta_con_ADR`.
5. **Seis reglas nuevas bloqueantes** en el gate, pasos 94 a 99.

## Por qué esto vale más que dos puntos

R38 existe para que un release con la cifra baja se emita como parche y **se vea**. La ronda 87 es el
caso puro: no ha movido capacidad, ha hecho que la cifra **pueda moverse en la dirección mala**, que
es la propiedad que faltaba.

Un instrumento que solo sube no es un instrumento. Antes de esta ronda, el campo
`entra_en_la_formula` llevaba cinco rondas publicado y sin gobernar; la cifra publicada pagaba 1,125
puntos por un eje que el propio sistema había declarado inválido.

## Consecuencias

- La base de R38 pasa a **68,92**. El umbral sigue en **+2,00** y la ronda 88 tendrá que subir a
  **70,92** para emitir un minor.
- El backlog queda gestionado: 4 abiertos con dueño de los 15 permitidos, 0 huérfanos.
- La serie histórica se conserva. Los documentos `v82`, `v86` y `v84` no se reescriben: son la prueba
  de lo que se midió cada día y con qué juez.

## Lo que no se hace

- **No se renegocia ningún umbral.** Ni R38, ni el 0,70 de correcta, ni el ≥3 con ≥+6 de la ganancia.
- **No se convierte un hueco en un cero.** Los cuatro `medido: false` podrían haberse rellenado con un
  número; habría sido un número del banco o del agente, no del tejido.
- **No se reescribe el ADR 0141.** Se corrige con errata ([ADR 0150](0150-errata-0141.md)).
