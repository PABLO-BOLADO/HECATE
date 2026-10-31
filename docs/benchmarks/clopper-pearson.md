# Clopper–Pearson con garantía heredada en la cascada

> **Este es el único cambio de código de v3.6.2 que no depende de una apuesta.** El resto de la Fase
> B se cerró como no aplicable porque los números no lo permitían; éste se implementa porque la
> garantía que ofrece no depende de que el router sea bueno.
>
> Base: `arXiv:2608.17994` (*Judge, Retrieve, or Abstain: Uncertainty-Guarded LLM Judging with
> Provable Risk Guarantees*, CLM 2026). Medido con
> `cargo test -p hecate_node --test four_metrics metrica_9 -- --nocapture`.

---

## Qué se añadió

`CascadaClopperPearson` y `cota_superior_clopper_pearson` en
`crates/core/mesh-router/src/conformal_cascade.rs`, más `MINIMO_PARA_RECALIBRAR` y la variante de
error `ErrorCalibracion::GarantiaInalcanzable`.

Es un **tercer decisor**, no una bandera de los otros dos. El fichero ya documentaba por qué
`CascadaConformal` y `CascadaCalibrada` no comparten tipo: meter dos garantías distintas bajo una
frase obliga a mentir en una. Ésta añade una tercera promesa, distinta de las dos:

| Decisor | Qué promete |
| --- | --- |
| `CascadaConformal` | Cobertura por cuantiles, distribución-libre, de muestra finita |
| `CascadaCalibrada` | `alpha` es la probabilidad de error **bajo el ECE medido fuera de muestra** |
| **`CascadaClopperPearson`** | **Con probabilidad ≥ 1−α, la tasa de error de lo ACEPTADO no supera α** |

La cota se calcula resolviendo `P(X ≤ errores | n, p) = alpha` por bisección sobre la función de
distribución binomial, en escala logarítmica con corrección de máximo. Se comprueba contra su forma
cerrada (`k = 0` → `p = 1 − α^(1/n)`) en un test, y se verifica que crece con los errores y encoge
con las muestras.

---

## La comparación que pedía el ticket, sobre datos reales

Partición **par/impar** del identificador de tarea: se calibra con las pares (420 muestras) y se
evalúa con las impares (420). `CascadaCalibrada` usa el calibrador isotónico desplegado.

| Decisor | Umbral | Aceptadas | Escaladas | Precisión sobre lo aceptado |
| --- | --- | --- | --- | --- |
| **Clopper–Pearson** | **0,9746** | **17** | **403** | **76,5 %** |
| Calibrada (isotónica) | — | 9 | 411 | 66,7 % |

Cota de la tasa de error aceptada: **0,2421 ≤ 0,25** → garantía sostenida.

| Criterio del ticket | Resultado |
| --- | --- |
| No empeora la precisión | **CUMPLE** (76,5 % vs 66,7 %) |
| Reduce o mantiene las escaladas | **CUMPLE** (403 vs 411) |

## El dato incómodo, dicho sin adornos

**Acepta 17 de 420 muestras. El 96 % se escala.**

Eso no es un defecto de la implementación: es lo que cuesta *demostrar* una tasa de error en lugar de
estimarla. Con 420 muestras y `alpha = 0,25`, la cota de Clopper–Pearson solo se sostiene sobre un
conjunto pequeño de respuestas muy confiadas. Un umbral más bajo aceptaría más y **no podría
demostrar nada**.

La consecuencia práctica es exacta:

- **Ninguno de los dos decisores cubre nada útil sobre este banco.** 17 y 9 aceptadas de 420 son,
  ambas, coberturas del 4 % y del 2 %. Ninguna es una política de enrutado; son certificados.
- **Para publicar una cifra con garantía**, sólo `CascadaClopperPearson` sirve, y esa cifra cubre el
  4 % del banco.
- **Para decidir en producción**, ninguna de las dos sustituye a `CascadaConformal`, que da cobertura
  por cuantiles sin exigir demostración previa.

Se adopta como **decisor disponible**, no como decisor por defecto. La tabla lo deja escrito para que
nadie lo presente como mejora de cobertura: sobre este banco, no lo es — es la herramienta que dice
cuánto se puede *demostrar*, y la respuesta es «poco».

## Cuando no hay garantía, se dice

`ErrorCalibracion::GarantiaInalcanzable` existe porque el caso es real y está en los tests: si las
muestras más confiadas son justamente las que fallan, **ningún umbral sostiene la cota**. Devolver un
umbral en ese caso sería publicar una garantía que no se tiene. El test
`si_las_mas_confiadas_son_las_que_fallan_no_hay_garantia_que_dar` lo fija.

## Garantía heredada

`heredar_de(anterior, muestras_nuevas, alpha)` devuelve el **mismo umbral y la misma cota** cuando
las muestras nuevas no llegan a `MINIMO_PARA_RECALIBRAR = 10`, y recalibra desde cero cuando sí
llegan. Es lo que el paper llama herencia sin supuestos adicionales: la garantía del primer umbral
sigue valiendo porque no se ha tocado, y no se finge una mejora con dos muestras.

## Tests

10 tests nuevos, todos en `conformal_cascade/tests.rs`. Dos de ellos fallaron en la primera versión y
**el código tenía razón**: en uno las muestras más confiadas eran las erróneas, así que
`GarantiaInalcanzable` era la respuesta correcta y lo que estaba mal era el dato de prueba. Se
arreglaron los datos, no las aserciones.
