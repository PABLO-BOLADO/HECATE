# La célula débil: ¿aporta, o sólo consume?

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/benchmarks/weak-contribution.md`


> Métrica 3 del [ADR 0027](../adr/0027-category-error-and-restoration.md). Instrumento:
> `crates/core/hecate-node/tests/four_metrics.rs` (`metrica_3_celula_debil`). Datos:
> `examples/emergence-raw-v2.json`, 140 tareas × 6 células.

## El resultado

La célula más débil por perfil medio —criterio independiente del banco, para no elegirla con la misma
tabla con la que luego se la juzga— es **`smollm2-135m`**, con perfil medio **0,216**.

| configuración | nota |
| --- | --- |
| **A** — todas menos la débil | **0,5178** |
| **B** — todas, incluida la débil | **0,5178** |
| Δ (B − A) | **+0,0000** |

| | tareas |
| --- | --- |
| donde B gana y A pierde (la débil es **necesaria**) | **0** |
| donde A gana y B pierde (la débil **estorba**) | **0** |

| criterio del ticket | resultado |
| --- | --- |
| ≥1 tarea donde incluirla gana y excluirla pierde | **NO CUMPLE** |

## Cómo se lee esto

La inclusión de la célula débil **no cambia absolutamente nada**: ni una tarea, ni una milésima de
nota. El reparto no la elige **nunca**, en ninguna de las 140 tareas.

No es que sea inútil en términos absolutos: resuelve **7 tareas** por sí sola
(ver [`coverage.md`](coverage.md)). Lo que ocurre es que esas 7 también las resuelve alguna otra, así
que el tejido puede prescindir de ella sin coste.

**Conclusión honesta: `smollm2-135m` es un cliente, no una célula.** Consume peticiones que podría
resolver otro y no aporta ninguna tarea que el conjunto no tuviera ya. El ADR 0026 promete que
«cada célula aporta, por débil que sea»; para esta célula, medido, no es cierto.

Esto no refuta el ADR. Lo acota: la promesa del bootstrap heterogéneo **no se cumple con esta célula en
este banco**, y la diferencia importa. Un móvil que aporte tendrá que aportar algo que las demás no
tengan —idioma, contexto largo, una modalidad distinta—, no una versión más pequeña de lo mismo.

## Por qué el reparto no la elige, y qué habría que cambiar

Dos razones, ambas visibles en el código:

1. **Perfil bajo en las cuatro dimensiones.** `smollm2-135m` mide 0,00 en razonamiento, 0,62 en código,
   0,05 en depuración y 0,20 en herramientas. Con `UtilityConfig::POR_OMISION` (suelo 0,30) no supera
   el mínimo en casi ninguna tarea, y cuando lo hace hay otra célula mejor y más barata.
2. **El reparto no sabe qué célula es buena en qué tarea.** Ver
   [`specialization.md`](specialization.md): la elección depende de las dimensiones que
   `Requisitos::estimar` deduce del enunciado, no del rendimiento real. Una célula con perfil plano
   nunca gana esa comparación, aunque resuelva 7 tareas que las demás fallarían si el reparto se
   enterara.

La segunda razón es la que se puede arreglar. La primera no: una célula de 135 M no va a razonar.

## Lo que esto demuestra y lo que no

**Demuestra** que incluir la célula débil no cuesta nada —no degrada la media ni la cobertura— y que
tampoco aporta.

**No demuestra** que una célula débil **no pueda** aportar. Demuestra que **ésta** no aporta, en **este**
banco, con **esta** política de reparto. La condición de reapertura del ADR 0027 pide robustez en tres
configuraciones; ésta es la primera y sale negativa para esta propiedad.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_3 -- --nocapture
```
