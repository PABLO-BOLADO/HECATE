# El A/B de las cuatro capacidades: una cambia la nota, tres no pueden

> Ticket 5 del prompt 61. Y la premisa del ticket —«A/B de las cuatro capacidades integradas»— es
> falsa para tres de las cuatro, por una razon que se demuestra con `git grep` en un minuto.

## La premisa que no se sostiene

El ticket pide una tabla asi:

```text
capacidad | score_base | score_con | Δ | tokens_Δ | latencia_Δ | coste_Δ
```

y el criterio «que ninguna empeore la nota en mas de un punto». El problema es que **la nota solo
puede cambiar si la capacidad esta en el camino de la peticion**. Y tres de las cuatro no lo estan.

| # | capacidad | ¿la alcanza el camino de la peticion? | evidencia |
| --- | --- | --- | --- |
| 1 | NCM federada (`mesh-worker-net`) | **no** | `git grep -l "FederatedEncoder\|FederatedDecoder" -- crates/` devuelve **dos** rutas: `src/ncm_federated.rs` y `tests/federated_integration.rs`. Ningun `PeerPool`, `worker` ni `frame` la invoca. |
| 2 | Tokenizador guiado (`ncm_tokenizer`) | **no** | `git grep -l TokenizadorGuiado -- python/` devuelve el reexport de `__init__.py`, `subword.py` y `predictor_ncm.py`. El unico que lo **usa** es `scripts/measure-ncm-code-tokenizer.py`, que es medicion. |
| 3 | Referencia en `ingress` | **si** | `medir_calidad` -> `registrar_calidad_con_prompt_y_nota`, ambas en el camino real de la peticion (`ingress.rs`, no bajo `cfg(test)`). |
| 4 | `EmbeddingJudgeClient` (`mesh-quality`) | **no** | `git grep -n EmbeddingJudgeClient -- crates/` fuera de su propio fichero devuelve **cero**. `ingress.rs:1639` sigue construyendo `MockEvaluator`. |

Publicar «Δ = 0,0000» para las tres primeras seria el **mismo defecto que el primer test del ticket
4**: medir el caso donde la diferencia es imposible y llamarlo una comparacion. El valor correcto no
es cero, es **no medible**, y el motivo es una linea de `git grep`.

Esto no invalida el trabajo de los tickets 1, 2 y 4. La **regla de envio** del prompt pide que el
ticket toque codigo de produccion, y los tres lo tocan (`crates/core/mesh-worker-net/src/`,
`python/hecate/ncm_tokenizer/`, `crates/core/mesh-quality/src/`). Lo que no hacen es **cambiar el
comportamiento de una peticion**, y eso es una afirmacion distinta que hay que decir aparte.

## La que si se puede medir

La capacidad 3 tiene la instrumentacion hecha: `metrica_21_ab_intercalado_de_politicas` mide las
politicas **intercaladas** (orden directo e inverso, discrepancia `0.00e0`) sobre las 140 tareas del
banco con seis celulas. Estas son las cifras reales, no estimadas:

| politica | score | tokens | desvios | p50 ms | p95 ms | coste |
| --- | --- | --- | --- | --- | --- | --- |
| constante (mejor por nota) | **0,5645** | 11,8 | 0 | 2859 | 12296 | 45,37 |
| `utility_matching` | 0,5282 | 15,5 | 60 | 2603 | 10459 | 55,79 |
| con referencia (umbral 0,60) | 0,5577 | 12,8 | 9 | 2828 | 11444 | 48,86 |
| con referencia (umbral 0,90) | 0,5645 | 11,8 | 0 | 2859 | 12296 | 45,37 |

Por pares contra la constante (gana / empata / pierde, diferencia media):

```text
utility_matching              20 /  81 /  39   media -0.0363
con referencia (umbral 0,60)   0 / 131 /   9   media -0.0068
con referencia (umbral 0,90)   0 / 140 /   0   media +0.0000
```

### Lo que dicen estos numeros

**La referencia cuesta 0,68 puntos de nota y pasa el criterio.** Δ = −0,0068, es decir −0,68 puntos
sobre una escala de 1. El ticket admitia hasta 1 punto. Pierde en 9 tareas de 140, empata en 131, no
gana ninguna. Es un coste real y pequeno, y esta declarado.

**El umbral 0,90 no mide nada, y se sabe por que.** Su fila es *identica* a la constante (0,5645,
11,8 tokens, 0 desvios, los mismos p50 y p95) porque con ese umbral la politica **nunca toma un
desvio**. No es un empate: es la constante disfrazada. La causa ya estaba documentada en el prompt 60
—el umbral exige 8 victorias sin derrota y `registrar_puntuaciones` cuenta **el empate como derrota**,
asi que un juez Jaccard que empata en 0,0 constantemente produce 0 desvios siempre—. Presentar esa
fila como «la referencia no empeora nada» seria presentar un cero por construccion.

**La fila que si informa es la de 0,60**, y ademas es la que tiene sentido operativo: 9 desvios, coste
48,86 frente a 45,37 de la constante.

## El veredicto del A/B

| pregunta del ticket | respuesta medida |
| --- | --- |
| ¿alguna capacidad empeora la nota mas de 1 punto? | **no** — la unica medible pierde 0,68 |
| ¿se cancela la release por 2+ degradaciones? | **no** — hay 1 capacidad medible y 0 degradaciones fuera de criterio |
| ¿estan las cuatro capacidades integradas? | **no** — 4 enviadas a codigo de produccion, **1 alcanzable** desde la peticion |

La tercera fila es la que importa y la que el ticket no pregunta. **El A/B no absuelve a las otras
tres: las declara fuera de alcance.** Decir «cuatro capacidades validadas y ninguna resta» seria
cierto en las palabras y falso en el hecho.

## Lo que esto obliga a decir en el veredicto de volumen

El ticket 6 no puede publicar «v3.8.1 integra cuatro capacidades» sin mentir. Lo que puede publicar,
y es lo que este documento sostiene:

- **Cuatro capacidades enviadas** a codigo de produccion (regla de envio del prompt, cumplida).
- **Una cambia el comportamiento** de una peticion y esta medida: la referencia en `ingress`, +0,68
  puntos de coste, 9 desvios de 140 tareas.
- **Tres son infraestructura disponible pero inerte**: el codec federado, el tokenizador guiado y el
  cliente del juez por embeddings. Cada una tiene su consumidor escrito —tests de integracion, el
  script de medicion, el trait `QualityEvaluator`— y ninguna esta cableada al camino real.

La frase honesta para el veredicto es **«4/4 enviadas, 1/4 activas»**, no «4/4 integradas». Y la
condicion de reapertura es concreta: cablear cualquiera de las tres y volver a correr `metrica_21`.
