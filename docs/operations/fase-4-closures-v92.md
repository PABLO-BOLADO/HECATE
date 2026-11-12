# Fase 4 · cierre · latencia y tokens con el binario

> **Ronda 92** · tickets **T35–T43** · 9 tickets · **0 generaciones nuevas**
> Reusa las 40 de la fase 3 (`examples/binario-v92.json`)

## 1 · Qué se construyó

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T35** | cerrado | `docs/operations/protocolo-latencia-v92.md` | el protocolo y la fórmula de la Δ mínima, declarados |
| **T36** | cerrado | `examples/latencia-v92.json` | la latencia con instrucción, con su resolución |
| **T37** | cerrado | `examples/latencia-v92.json` | la latencia sin instrucción, con la suya |
| **T38** | cerrado | `examples/latencia-v92.json` | los tokens con instrucción (p50 y rango) |
| **T39** | cerrado | `examples/latencia-v92.json` | los tokens sin instrucción |
| **T40** | cerrado | `docs/operations/fase-4-closures-v92.md` | P3: no contrastable en sus unidades |
| **T41** | cerrado | `examples/latencia-v92.json` | la ley de latencia, reajustada: R² = 0,9988 |
| **T42** | cerrado | `examples/latencia-v92.json` | el artefacto completo |
| **T43** | cerrado | `docs/operations/fase-4-closures-v92.md` | esta acta |

## 2 · Los números

| configuración | latencia p50 | rango relativo | Δ mínima | tokens p50 |
| --- | ---: | ---: | ---: | ---: |
| con instrucción | **771 ms** | 701,7 % | **5 411 ms** | 11,5 |
| sin instrucción | **5 479 ms** | 19,0 % | 1 042 ms | 96,0 |

Cociente sobre medianas: **7,11×**. Sobre medias: **3,03×**. Las dos cifras se publican porque
dependen del estadístico y elegir una sola sería elegir después de ver el número. P3 habla de `p50`,
así que la cifra de P3 es la de medianas.

## 3 · La ley de latencia, y el hallazgo

| configuración | ley ajustada | R² |
| --- | --- | ---: |
| con instrucción | `latencia ≈ 55,71 ms/token + 66,4 ms` | **0,9988** |
| sin instrucción | `latencia ≈ 74,91 ms/token − 1 666 ms` | 0,2399 |

**El 0,9988 es lo que esta fase aporta.** Con veinte tareas que van de 2 a 96 tokens, el 99,88 % de
la varianza de la latencia la explica el recuento de tokens. La latencia no tiene historia propia:
es el número de tokens multiplicado por una constante de 55,71 ms, más 66,4 ms de coste fijo.

El 0,24 del otro brazo **no lo contradice**: allí 19 de 20 muestras están entre 88 y 96 tokens, así
que no hay variación en la abscisa contra la que ajustar. Un ajuste sin rango en `x` da un R² bajo
como firma de la ausencia de variación, no de una ley distinta. Publicarlo al lado del 0,9988 es lo
que permite distinguir las dos cosas.

## 4 · Lo que **no** se afirma: la diferencia de latencia

La Δ mínima del brazo con instrucción es **5 411 ms** y la diferencia que se quiere afirmar es
**4 708 ms**. **La diferencia es menor que la resolución del instrumento**, así que no se afirma.

No es que la diferencia no exista —existe y es grande—; es que la dispersión de las veinte muestras
es mayor. Y la causa no es ruido: es que **las veinte tareas son distintas**. En el brazo con
instrucción conviven 2 tokens (168 ms) y 96 tokens (5 579 ms). El rango mide la variación entre
tareas, no la repetibilidad.

**Para separar las dos hace falta repetir la misma tarea.** Eso es R139 y esta fase **no lo ha
hecho**. Se publica la Δ mínima precisamente porque es el número que dice qué falta.

## 5 · P3 · no contrastable

> *Predicción:* `latencia_p50` sube de 0,1342 a ≥ 0,59. *Falsación:* < 0,30.

P3 está escrita en las **unidades normalizadas de la fórmula**, que salen de dividir por el suelo del
motor. Esta fase no mide ese suelo, así que no puede producir el número sin fabricarlo.

**Veredicto: `no_contrastable_en_unidades_de_la_formula`.** No es `cumplida` ni `falsada`: es que la
predicción está en una unidad que esta fase no produce. Declararla cumplida con el cociente de 7,11
sería cambiar la unidad después de ver el número, que es el mismo defecto que mover un umbral.

La conversión es la **fase 7**, donde se re-miden los seis ítems juntos sobre el mismo contrato.

## 6 · Lo que la fase deja pendiente, con su precio

**Cinco repeticiones de la misma tarea** (R139). Precio: 4 tareas × 5 repeticiones × 2
configuraciones = **40 generaciones**. El presupuesto pasaría de 120 a **160**, dentro del límite de
500 de R124.

No se hace ahora porque **el presupuesto se declaró en 120** en la fase 3, y ampliarlo a mitad de
ronda para salvar una afirmación es el movimiento que R124 prohíbe. Deuda con nombre, precio y
comando para la ronda 93.

## 7 · Por qué la fase 4 no gasta generaciones

Las 40 muestras de la fase 3 se midieron con el mismo binario, el mismo motor y la misma sesión, y
cada una trae su `tokens` y su `latencia_ms`. Volver a medir lo mismo en otra hora introduciría la
deriva térmica como variable a cambio de nada. **Reusar no es ahorrar: es no añadir una variable.**

## 8 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-latencia-v92.py
.venv/Scripts/python.exe scripts/analiza-latencia-v92.py --json
```

Cifras al cerrar la fase: 132 pasos · **803** documentos · 187 ADR · 1 420 tests de Rust · 927 de
Python · **40** generaciones gastadas de las 120 declaradas.
