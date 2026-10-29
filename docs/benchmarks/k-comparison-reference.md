# La misma medición con el juez de referencia: `vote` sigue perdiendo, y el juez no tiene nada que ver\

\

- **Fecha:** 2026-10-29 · **Versión:** 3.4.0\
- **Código:** `crates/core/mesh-quality/src/reference.rs` (el juez) y\
  `crates/core/mesh-quality/src/benchmark_quality.rs`, módulo de tests (`el resumen con el juez de\
  referencia`, `respuestas parciales`)\
- **Banco:** las 100 tareas de [`quality.md`](quality.md)\
- **Antecedente:** [`k-comparison.md`](k-comparison.md), que mide lo mismo con el `TaskSetEvaluator`\
\

## Qué pedía el ticket, y qué resultó ser\

\
El ticket 10 pedía repetir la medición de `k = 1` / `k = 3 quality` / `k = 3 vote` **cambiando el\
juez**: en lugar del `TaskSetEvaluator`, que compara contra la lista de `keywords` de cada tarea, un\
`ReferenceEvaluator` que compara contra el texto de la `referencia`. La hipótesis implícita era que\
un juez más fino podía cambiar el veredicto sobre `vote`.\
\
**La hipótesis era falsa, y la razón está en el propio banco.** El test\
`las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia` (`benchmark_quality.rs:1150`) garantiza\
que `keywords` **es** el conjunto de tokens de `referencia`. No son dos varas: son la misma vara\
escrita de dos formas. Y en creatividad las dos implementaciones llaman a la misma regla de longitud\
condicionada. Consecuencia: **los dos jueces dan la misma nota en las cien tareas**, y eso también\
está fijado como test\
(`los_dos_jueces_dan_la_misma_nota_en_las_cien_tareas_y_eso_se_declara`).\
\

## La medición, repetida\

\
Mismos tres especialistas y mismo relleno que `k-comparison.md`. Los números salen idénticos hasta\
el cuarto decimal:\
\
| Estrategia | Juez `keywords` | Juez de referencia |\
| --- | --- | --- |\
| `k = 1` | 0,2522 | 0,2522 |\
| `k = 3` `quality` (relleno distinto) | 0,6515 | 0,6515 |\
| `k = 3` `vote` (relleno distinto) | 0,2522 | 0,2522 |\
| `k = 3` `quality` (relleno compartido) | 0,6467 | 0,6467 |\
| `k = 3` `vote` (relleno compartido) | 0,0476 | 0,0476 |\
\

### El escenario que no está saturado\

\
La tabla de arriba tiene un problema de método: allí el especialista contesta **la referencia\
literal**, así que todo juez razonable le da 1,0 y al relleno 0,0. Un banco de pruebas saturado\
devuelve la misma cifra con cualquier instrumento, y publicar «no hay diferencia» a partir de él\
sería mentir con números.\
\
Por eso se añade un escenario donde el especialista contesta **la primera mitad** de la referencia.\
Rompe la saturación y deja al juez con algo que decidir:\
\
| Estrategia | Juez `keywords` | Juez de referencia |\
| --- | --- | --- |\
| `k = 1` | 0,2522 | 0,2522 |\
| `k = 3` `quality` | **0,5780** | **0,5780** |\
| `k = 3` `vote` | 0,2522 | 0,2522 |\
\
Siguen coincidiendo, por la misma razón aritmética. Pero ahora la tabla dice algo que la anterior no\
decía: **`quality` sigue ganando cuando las respuestas están a medias** (+0,3258 sobre `k = 1`), y\
`vote` sigue exactamente empatado con no agregar nada.\
\

## El veredicto sobre `vote`\

\
**`vote` pierde igual de mal con los dos jueces, y no porque los jueces se parezcan: porque `vote`\
no consulta a ningún juez.**\
\
`agregar_por_voto` sólo normaliza el texto, agrupa y cuenta. Cambiar el juez cambia lo que mide\
`quality`; no toca una sola línea del camino de `vote`. Que las dos columnas de la fila `vote` sean\
idénticas no es un hallazgo empírico: es la única salida posible, y el test lo fija como tal\
(`con_respuestas_parciales_calidad_sigue_ganando_y_el_voto_sigue_perdiendo` comprueba que la\
diferencia es exactamente cero, no «pequeña»).\
\
Lo que sí demuestra la medición es que el **81 % peor** que ya documentaba `k-comparison.md` no era\
un artefacto del juez del banco. Cambiar el instrumento no mueve el resultado, porque el defecto\
está en la regla de decisión y no en la vara con la que se mide.\
\

## Qué aporta entonces `ReferenceEvaluator`\

\
Nada al número, y hay que decirlo así. Lo que aporta es **contrato**:\
\

1. **`Option<f32>` en vez de `f32`.** `puntuar` devuelve `None` cuando el prompt no está en el banco.\
   El `TaskSetEvaluator` devuelve `0.0` ahí, y un `0.0` es indistinguible de un cero merecido: en\
   caliente, con prompts de usuario reales, **todo** cae fuera del banco y el agregador elegiría al\
   azar creyendo que está midiendo.\
2. **Juez de reserva declarado.** `QualityEvaluator::score` necesita un número siempre; el\
   `ReferenceEvaluator` lo obtiene de un `MockEvaluator` explícito en vez de inventarlo.\
3. **Contadores de cobertura.** `con_referencia()` y `sin_referencia()` permiten publicar qué parte\
   de una nota vino del banco y qué parte del juez de reserva, que es la diferencia entre una cifra\
   y una cifra con procedencia.\
\
Si en el futuro se hace que `keywords` sea una lista **curada** —unas pocas palabras elegidas a\
mano— en vez de los tokens de la referencia, `los_dos_jueces_dan_la_misma_nota_...` fallará. Es\
deliberado: obliga a rehacer esta nota en vez de dejar dos documentos contando cosas distintas.\
\

## Cómo se reproduce\

\

```bash\
cargo test -p mesh_quality -- --nocapture\
```\
\
Imprime, en este orden, la tabla del juez del banco, la del juez de referencia y la de respuestas\
parciales.\
