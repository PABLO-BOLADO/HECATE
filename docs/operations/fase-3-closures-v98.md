# Fase 3 · La activación condicional en el binario (T29–T38) · ronda 98

> **Cierre de fase.** Nueve de los diez tickets se cierran con lo que esta fase puede sostener; el
> que habría movido la cifra se cierra `propuesta_con_ADR` y **su razón es una medición, no una
> opinión** (R8, R51).

## El resumen, en una frase

**La palanca funciona, pero solo con una base que el binario no puede elegir.** Medir la
configuración que el producto ejecuta (R142) convierte los `71,4153` de la fase 2 en **`70,0492`**,
que no cruza los **70,92** de R38.

## La tabla, y es todo lo que hay que leer

Mismas 22 tareas, mismo juez, mismo volcado, coste con su alcance (R176) a 1,7456 tokens por palabra.
**0 generaciones** (R138). Artefacto: `examples/base-que-el-binario-puede-elegir-v98.json`.

| regla | base | g/22 | destruidos | Δ eje | tok | Δ tok | **neto** | **capacidad** | ¿cableable? |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `una_celula[First]` | ninguna | 11 | 11 | +0,0000 | 45,275 | −0,1471 | −0,1471 | 69,1229 | sí |
| **`confianza+marcador`** | mayor `confianza` declarada | **20** | 0 | +2,4545 | 54,103 | −0,3092 | **+2,1453** | **71,4153** | **NO** |
| `reclutamiento+marcador` | la primera que llegó | 14 | 8 | +0,8182 | 54,265 | −0,3117 | +0,5065 | 69,7765 | sí |
| **`corroborada+marcador`** | conclusión más repetida | **15** | 7 | +1,0909 | 54,265 | −0,3117 | **+0,7792** | **70,0492** | **sí** |
| `mas_larga+marcador` | el texto más largo | 14 | 8 | +0,8182 | 54,265 | −0,3117 | +0,5065 | 69,7765 | sí |

Se probaron además `mayoria_declarada`, `todas_las_conclusiones` y `base_y_mayoria`: **ninguna pasa
de 15 de 22**. El umbral con el coste condicional es **19 de 22**.

## Los diez tickets

| # | ticket | estado | artefacto | título | evidencia |
| ---: | --- | --- | --- | --- | --- |
| **T29** | cerrado | `docs/operations/fase-3-closures-v98.md` | el punto exacto de inserción | las líneas de `ingress.rs` y `main.rs:206`, por anclaje además de por número |
| **T30** | propuesta_con_ADR | `docs/adr/0232-the-base-the-binary-cannot-choose.md` | implementar la activación condicional | ninguna base cableable llega a 19 de 22; la tabla de las cinco medidas |
| **T31** | falsado | `docs/operations/fase-3-closures-v98.md` | los tres tests de extremo a extremo | sin cambio en el binario no hay adopción que probar (R151) |
| **T32** | falsado | `docs/operations/fase-3-closures-v98.md` | medir en el binario, 60 generaciones | sin cambio no hay tanda que medir: 0 de 60 ejecutadas |
| **T33** | falsado | `docs/operations/fase-3-closures-v98.md` | la concurrencia con su Δ mínima | sin tanda no hay corridas que separar (ADR 0097) |
| **T34** | falsado | `docs/operations/fase-3-closures-v98.md` | publicar la interferencia | `no medible` con su causa, no «no interfiere» |
| **T35** | falsado | `examples/base-que-el-binario-puede-elegir-v98.json` | el neto del banco entero | el neto está medido y es de composición, no de binario |
| **T36** | cerrado | `docs/operations/fase-3-closures-v98.md` | contrastar P5 | **P5 = `no medible`** (R166), no cumplida |
| **T37** | cerrado | `docs/operations/fase-3-closures-v98.md` | revertir si P5 falla | no hay nada que revertir: no entró |
| **T38** | cerrado | `docs/adr/0232-the-base-the-binary-cannot-choose.md` | ADR 0232 | con su fila en `docs/adr/README.md` |

**Cuatro cerrados, cinco falsados con su causa y uno `propuesta_con_ADR`.** No hay ningún ticket
cerrado «porque sí».

## T29 · Los puntos de inserción

`crates/core/hecate-node/src/ingress.rs`, medidos sobre **`7f78365`**. Se citan **por anclaje**
además de por número, porque las líneas se desplazan y un número suelto envejece mal.

| qué | línea | ancla |
| --- | ---: | --- |
| `pub enum SkillAggregation` | 421 | declaración del enum |
| `as_str` | 504 | nombre para logs y bandera |
| `collects_all` | 520 | si espera a todos antes de decidir |
| `parse` | 529 | interpreta `--skill-aggregate` |
| `normalizar_voto` (re-export) | 562 | la normalización que ya existe |
| `complete_locally` | 3744 | el único constructor de `CompletionRequest` |
| `annotate` | 3953 | `(u16, Value, String, Instant, Option<usize>)` |
| rama `collects_all` del camino `First` | 4062 | cancelación de perdedores |
| **despacho de los agregadores** | **4091** | **aquí entraría el modo nuevo** |
| `agregar_por_longitud` | 4148 | **ya calcula `unanime`** |
| `agregar_por_voto` | 4234 | siguiente agregador |
| `agregar_por_calidad` | 4399 | siguiente agregador |
| `error_body` | 4920 | cuerpo de error, sin `Self::` |
| `mod tests` | 5797 | donde van los tests |

**Y un segundo fichero que el prompt no nombra:** `crates/core/hecate-node/src/main.rs:206`, la línea
del `--help` que enumera los modos. El despacho de la bandera (`main.rs:1069`) **delega en
`parse()`**, así que no hay lista duplicada que actualizar: añadir una variante al enum no rompe el
CLI por sí sola.

**El hallazgo de T29 que ahorra medio ticket:** `agregar_por_longitud` **ya calcula `unanime`** con
`windows(2).all(|par| par[0] == par[1])` y publica `skill_moe_agreement`. La señal que R175 necesita
se computa en el binario desde antes de esta ronda; lo que faltaba era **actuar** sobre ella.

## T30 · Por qué no entra, en tres frases

1. La base que hace ganar la regla es la de **mayor `confianza` declarada**, y esa confianza **no
   está** en `CompletionResponse` ni en `PromptResponse`.
2. Las bases disponibles dan **14 y 15 de 22**; el umbral es **19**.
3. Las dos alternativas que quedan son ilegítimas: el historial del par es el router que R7 prohíbe,
   y la nota del juez es lo que se mide.

El parche está escrito, revisado y **fuera**: `%TEMP%/p98-t30-final.rs` (que no entra en el commit
porque un parche que no se aplica no es un artefacto del producto).

## El mecanismo, nombrado (R169)

**La ganancia nunca fue el marcador: era la base.** En las 11 tareas que solo acierta el tejido, la
base por confianza es **siempre `qwen2.5-3b`** y la de reclutamiento **siempre `llama-3.2-3b`**;
coinciden en **0 de 22**.

El marcador dispara **0 veces** fuera del orden por confianza porque en **7 de 22** la base elegida no
tiene conclusión legible. No es un defecto del marcador: **sin la base correcta no hay nada que
preservar**.

`llama-3.2-3b` tiene la mejor nota **global** del pool y es la base **equivocada** justo donde el
tejido es lo único que acierta.

## Lo que la fase se ahorra, y se declara

**60 generaciones** del presupuesto de la fase 3. **Ejecutadas: 0.** P5 se publica **`no medible`**,
no cumplida (R166). Lo que la ronda sí gana es **H1**, que queda en la fase 1 y sigue siendo cierto.

## El precio de hacerlo de verdad (R150)

`confianza: Option<f32>` en `CompletionResponse`, propagada por `PromptResponse`. Toca **R149** («el
contrato de generación es uno solo») y obliga a medir los cinco backends. **Es una ronda, no un
ticket.** Comando: `.venv/Scripts/python.exe scripts/compute-capacity.py --json`.
