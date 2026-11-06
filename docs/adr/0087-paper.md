# ADR 0087 · El paper empieza en esta ronda

- **Estado:** aceptado, **vinculante**.
- **Fecha:** 2026-11-06
- **Cumple:** R65 del prompt 77.
- **Verificación:** `python scripts/check-rules.py --solo-paper`.

## 1 · Por qué un paper y no un documento más

Por primera vez el proyecto tiene **un resultado publicable**: células autónomas heterogéneas con
roles especializados y multipotenciales que **componen** en un tejido que resuelve lo que ninguna
célula resuelve por separado, con `p = 0,0156`.

Un resultado interno solo lo conoce quien lo escribió. **El paper no es divulgación: es la prueba de
que el resultado se puede comunicar sin la ayuda de quien lo obtuvo.** Si no se puede escribir de
forma que lo entienda alguien que no es del proyecto, probablemente no es un resultado.

## 2 · Las ocho secciones obligatorias

| # | sección | qué tiene que contener |
| --- | --- | --- |
| 1 | **Abstract** | problema (los routers no componen), solución (roles heterogéneos + coordinación dinámica), resultado (6/40 vs 0/40, `p = 0,0156` en banda 0,60; 0/40 en banda 0,70, honesto) |
| 2 | **Introducción** | qué es HECATE, qué **no** es, por qué los sistemas actuales no resuelven esto |
| 3 | **Trabajo relacionado** | RouteLLM, FrugalGPT, MoE, ensemble, multi-agente, federated learning, **con la tabla de por qué ninguno mide la emergencia** |
| 4 | **Diseño** | células autónomas, `RolDeCelula` (`Specialist`/`Multipotential`/`Reserve`), composición dinámica, doble naturaleza (intersticio + suma) |
| 5 | **Metodología** | banco compuesto con `requires`/`requires_roles`/`celula_sola_puede`, test binomial, control negativo, qué significa cada banda |
| 6 | **Resultados** | banda 0,60 (confirmada), banda 0,70 (falsada), matriz especializado vs multipotencial, control negativo |
| 7 | **Discusión** | qué significa cada banda, qué se puede y qué no afirmar, qué queda por medir |
| 8 | **Trabajo futuro** | banda 0,70, pool más grande, hardware real, auto-organización |

## 3 · El criterio de «borrador completo»

No es «está el fichero». Es todo esto:

1. **Las ocho secciones presentes.**
2. **Las cifras de esta ronda**, no las de una ronda anterior.
3. **≥ 10 referencias** con identificador verificable (arXiv).
4. **Al menos 1 tabla de resultados** y **1 figura de diseño**.
5. **El resultado negativo publicado**, no escondido.

## 4 · Dónde vive

`paper/hecate-v4.2.0-draft.md`. Si `paper/` no existe, `docs/paper/hecate-v4.2.0-draft.md`.

**No va en `docs/benchmarks/`**: un benchmark es un registro de medición del proyecto para el
proyecto; un paper es un texto para alguien de fuera. Mezclarlos hace que el paper herede el tono
interno y que el benchmark pierda su función de registro.

## 5 · Qué se hace con el resultado de la banda 0,70 (falsado)

**Se publica.** Un paper que solo publica lo que sale bien es un folleto. Concretamente:

- el abstract **menciona** que en la banda 0,70 la ventaja desaparece;
- los resultados le **dedican una subsección** a la banda 0,70 y al análisis de causa;
- la discusión **explica** qué significa que la composición funcione a 0,60 y no a 0,70.

Es, además, lo que hace creíble el resultado de la 0,60: quien publica un cero en la banda dura es
más difícil de acusar de haber elegido el umbral.

## 6 · Lo que este ADR prohíbe

| prohibido | por qué |
| --- | --- |
| un paper con las cifras «redondeadas a favor» | la cifra es la única prueba; redondearla la destruye |
| un paper sin el resultado negativo | es un folleto, no un paper |
| llamar «paper» a un resumen del README | no tiene metodología ni trabajo relacionado |
| citar papers que no se han leído | una referencia inventada invalida el paper entero |

## 7 · Verificación

`python scripts/check-rules.py --solo-paper` falla si el fichero no existe, si le falta alguna de
las ocho secciones, o si tiene menos de 10 referencias con identificador.
