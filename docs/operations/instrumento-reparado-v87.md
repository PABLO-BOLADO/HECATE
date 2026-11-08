# El instrumento reparado · qué cambia en la ronda 87 y qué sigue roto

> Diagnóstico: [`diagnostico-instrumento-v87.md`](diagnostico-instrumento-v87.md).
> Cifra: [`capacity-v87.md`](capacity-v87.md) · Re-medición:
> [`capacity-remide-v87.md`](capacity-remide-v87.md).

## Los tres defectos, y su estado

| # | defecto | reparado | con qué |
| --- | --- | --- | --- |
| D1 | la fórmula no leía el control negativo del eje | **sí** | `compute-capacity.py` lee `entra_en_la_formula`; 4 tests nuevos; paso 99 |
| D2 | el documento derivaba 0,09 y el gate lo permitía | **sí** | tolerancia 1,0 → 0,05 + control negativo del propio paso |
| D3 | el ADR 0141 declaró una condición falsa | **sí** | el script existe; errata [ADR 0150](../adr/0150-errata-0141.md); paso 97 |

Y un cuarto que no estaba en el enunciado y apareció al verificar el sello:

| # | defecto | reparado | con qué |
| --- | --- | --- | --- |
| **D4** | el sello del banco de creatividad **no se podía recalcular** | **sí** | la construcción usa `separators=(",", ":")`; ahora se reproduce `f5801659…` |

## D4 · un sello que no se puede recalcular no sella nada

El `canonico` del banco de creatividad dice: *sha256 de `[[id, enunciado, referencia,
sorted(keywords)]]` en orden de id*. Con los separadores por defecto de `json.dumps` —los que meten
un espacio tras cada coma y cada dos puntos— el sha256 **no da** `f5801659…`.

Se encontró buscando la variante que lo reproduce sobre los 20 items. Es JSON compacto. Durante la
ronda 86 el valor publicado era correcto pero **no comprobable**: cualquiera podía haber escrito ese
hex a mano, y nada lo habría detectado. Ahora el paso 97 lo recalcula y para el gate si no cuadra.

Es el mismo defecto que D3 con otra ropa: **una afirmación sin el comando que la comprueba.**

## Lo que sigue roto, y se dice

| qué | por qué no se ha cerrado |
| --- | --- |
| la auditoría externa del juez (R120) | la etiqueta la pone una persona a ciegas; un agente no puede ocupar ese lugar sin anular la condición |
| la medición de composición (R117) | 240 generaciones que la ronda no corre |
| la medición de creatividad (R119) | 120 generaciones que la ronda no corre |
| la calibración del juez (20 % de R84) | sin instrumento externo todavía |
| la versatilidad | hardware bloqueado al 0 % |

Las cuatro primeras llevan `medido: false` con su motivo escrito y una `propuesta_con_ADR` con los
cinco campos de R51. La quinta es un bloqueo declarado en su ADR desde la ronda 82.

## La prueba de que el instrumento funciona

Antes de esta ronda, la cifra era **70,47** y ningún defecto propio la había bajado nunca.

Después: **68,92**. Las dos bajadas (−1,125 por R121, −0,417 por R118) son de **instrumento**, no de
sistema. Ningún ticket ha empeorado el binario.

**Una métrica que nunca ha bajado por un defecto propio no ha demostrado que pueda bajar por un
defecto propio.** Eso es lo que la ronda 87 compra, y no son dos puntos de capacidad.

## Lo que la ronda NO hace

- No añade capacidad. Lo dice el prompt y lo confirma la cifra.
- No mueve ningún umbral. R38 sigue en +2,00; el criterio de ganancia por categoría sigue en ≥3 con
  ≥+6; el umbral de correcta sigue en 0,70.
- No reescribe ningún documento fechado. Los `v82` y `v86` siguen en el árbol con el juez que los
  produjo declarado dentro.
- No rellena ningún hueco con un número. Los cuatro huecos llevan su `medido: false` y su motivo.
