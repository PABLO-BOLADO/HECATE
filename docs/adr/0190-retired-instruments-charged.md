# ADR 0190 · Los dos ítems re-medidos se cobran: V90-1 se cierra cobrando (R136)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 91 (fase 4)
- **Reglas:** R136, R11, R14, R121, R145
- **Relacionado:** [0174](0174-no-retired-instrument.md) (los siete ítems declarados),
  [0181](0181-techo-estructural.md) (de dónde salen los tres valores),
  [0186](0186-rules-must-govern.md) (una regla que no gobierna se ejecuta o se retira),
  [0182](0182-release-decision.md) (V90-1 escrita)

## Contexto

La ronda 90 creó **R136**: *ningún ítem de la fórmula se alimenta de un instrumento retirado*. El
mismo ADR que la estrena admite **siete ítems** que la incumplen —25 puntos de peso, una cuarta parte
de la fórmula— y la ronda re-medía tres de ellos, con el precio escrito en `V90-1`: **−3,02**.
**No se cobró.**

R145 obliga a decidir en la ronda que ejecuta la regla. *«Queda pendiente para la siguiente»* es la
forma cortés de decir que la regla no gobierna.

## Lo primero que hay que decir: R136 estaba verde, y eso era el problema

T49 ejecuta R136 contra el árbol real. Sale **verde**:

```
. fuente vigente: 7 items retirados, todos declarados en un ADR
```

El ADR 0186 anticipaba que seguiría roja hasta esta decisión. No lo estaba. La condición de fallo de
R136 es *«hay ítems retirados que ningún ADR nombra»*, y el ADR 0174 los nombra a los siete. Es decir:
**R136 comprueba que la excepción esté documentada, no que la prohibición se cumpla.** Verde aquí no
significa cumplir; significa que la regla acepta «declarado» como sustituto de «corregido». Es el
patrón del ADR 0149 con una regla en lugar de un campo, y se publica en lugar de arreglarse por la
puerta de atrás —cambiar R136 a mitad de ronda sería reescribir el termómetro—.

## La decisión

> **Se cobran los dos ítems que esta ronda ha vuelto a medir sobre el producto. Los otros cinco no se
> tocan.**

| ítem | valor viejo | estado viejo | valor medido (ronda 91) | estado nuevo | Δ |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tokens_por_tarea` | 20,20 tok (implícito) | 0,742574 | **62,12 tok** | 0,2415 | **−1,5033** |
| `latencia_p50` | 2 859 ms (implícito) | 0,500157 | **10 657,3 ms** | 0,1342 | **−2,1959** |
| | | | | | **−3,6992** |

Fuente: `examples/latencia-v91.json`, brazo A (el producto: petición cruda, sin mensaje de sistema,
tope de 64), con **Δ mínima declarada de 4 716,5 ms** y tres corridas de tokens idénticas.

### Por qué estos dos y no los siete

Porque **estos dos se han medido hoy con un instrumento nuevo y su resolución declarada**. Los otros
cinco (`calidad_del_banco`, `acierto_del_banco`, `calibracion`, `cobertura_de_categorias`,
`robustez_en_dificil`) siguen midiéndose con el juez de un componente sobre `intelligence-scaling.json`.
Cobrarlos usaría una cifra **estimada**, y una cifra estimada cobrada es peor que una declarada sin
cobrar: la primera no se distingue de una medida. Quedan como estaban, con su procedencia escrita y su
precio pendiente de una ronda que los re-mida.

### Por qué se cobra ahora y no otra vez no

1. **El instrumento nuevo existe y es mejor.** R14 dice que si cambia el instrumento es un sistema
   distinto y se declara: cobrar **es** esa declaración, y no hay forma de declararla sin mover la
   cifra.
2. **La ronda entera va de esto.** Retirar un eje por invertido (−2,69) y a la vez dejar 9 puntos de
   peso sobre un instrumento retirado sería incoherente: dos correcciones del mismo tipo, una aplicada
   y otra no.
3. **El precio está y se publica.** No es una decisión que se descubre después; es la cifra que la
   ronda 90 escribió en `V90-1` con nombre y apellidos.

## El precio, publicado (R11)

| | capacidad |
| --- | ---: |
| ronda 90 publicada | 69,85 |
| V90-3 (eje retirado, ADR 0189) | **−2,69** |
| V90-1 (estos dos ítems) | **−3,70** |
| **capacidad de la ronda 91** | **63,46** |

**La cifra baja 6,39 puntos y se publica la bajada.** No hay ninguna lectura en la que esto sea una
mejora: es lo que cuesta que el instrumento no mienta, y llega después de que la ronda 91 falsara tres
de sus propias predicciones y encontrara que el juez de la fase 2 puntuaba con el banco a medias.

## Lo que este ADR **no** cobra, y por qué

**La palanca del formato corto.** T43 decide adoptar la variante de 10,25 tokens, que valdría
**+6,15** puntos de eficiencia (tokens +2,05, latencia +4,10) y costaría **−2,03** de nota. **No se
cobra**, porque R8 es explícito: *un ticket cuenta si cambia la respuesta del binario*. Hoy
`crates/core/hecate-node/src/ingress.rs` sigue sin enviar la instrucción de brevedad, así que el
producto sigue escribiendo 62,12 tokens. Cobrar la adopción sería cobrar un cambio que no está en el
camino de la petición — exactamente la lección del prompt 62: *el bar está en el código, no en los
documentos*.

La cifra queda publicada como proyección en `examples/capacidad-correcciones-v91.json`, marcada como
tal, y se cobrará la ronda que la active y lo mida.

## Consecuencias

- `examples/capacidad-correcciones-v91.json` con los tres estados y el sumando de cada corrección.
- `compute-capacity.py` lee los dos ítems de `examples/latencia-v91.json` mediante
  `medida_v91_del_producto()`.
- **La ronda 91 no puede emitir un minor**: R38 pide +2,00 y la cifra baja 6,39. El ADR 0189 de
  release decidirá con este número.

## Verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py | tail -2
.venv/Scripts/python.exe scripts/build-capacidad-correcciones-v91.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-fuente-vigente
```
