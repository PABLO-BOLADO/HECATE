# Exploración controlada del reparto: ε-greedy con decaimiento

> Ticket 4 del prompt 48. Implementación: `crates/core/mesh-router/src/expert_profile.rs`
> (`PoliticaDeExploracion`, `GeneradorLineal`, `Explorador`) y 12 tests en
> `src/expert_profile/tests_exploracion.rs`.
>
> El ticket 11 del prompt 47 midió que el reparto elige la **misma célula en 49 de 50 tareas**. Parte
> de la causa era el material —tres modelos casi idénticos—, pero había una segunda causa que el
> material no explica: **`shortfall_matching` es determinista por construcción**. Con los mismos
> perfiles y los mismos requisitos devuelve siempre lo mismo, así que un tejido hecho con él **no
> puede descubrir** que una célula a la que no le da tráfico resulta ser mejor para otra cosa.

## 1. Qué se implementa

```rust
Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, semilla).repartir(&requisitos, &celulas, margen)
```

1. Filtra las células que **cumplen** los requisitos, igual que `shortfall_matching`. La exploración
   **no relaja la carencia**: un experimento que reparta a una célula que no llega al mínimo no estaría
   explorando, estaría sirviendo peor a propósito.
2. Ordena por coste, con desempate por identificador para que «la más barata» sea exactamente la
   misma que elige el camino determinista.
3. Con probabilidad `ε` elige **uniformemente entre las candidatas que no son la más barata**.
4. Con `1 − ε` devuelve la más barata.

Devuelve un `RepartoExplorado` que dice `exploro`, el `epsilon` con el que se decidió y cuántas
candidatas había, porque un informe que diga «exploró» sin decir con qué probabilidad no se puede
reproducir.

## 2. La premisa del encargo que era circular, y la corrección

El ticket pedía:

```text
epsilon = max(0.01, inicial * 0.99^n)
```

donde `n` son **las peticiones atendidas por ese experto**. Eso **no se puede calcular**: para saber
el `n` del experto hay que saber qué experto es, y el experto se elige usando el `epsilon`. Es
circular.

Lo que se implementa es el contador de **decisiones tomadas**, que es lo que el explorador sabe
**antes** de elegir, y produce la misma propiedad observable: cuanto más se ha decidido, menos se
explora.

| decisiones | ε |
| --- | --- |
| 0 | 0,1000 |
| 10 | 0,0904 |
| 50 | 0,0605 |
| 100 | 0,0366 |
| 229 | 0,0100 (suelo) |
| 1 000 | 0,0100 (suelo) |
| `u64::MAX` | 0,0100 (suelo) |

**El suelo no es un adorno.** Sin él, tras mil decisiones el `ε` sería `0,1 × 0,99^1000 ≈ 4 × 10⁻⁶` y
la exploración desaparecería para siempre. Con suelo, el tejido conserva una probabilidad pequeña pero
no nula de probar algo distinto, que es lo que impide que un sesgo temprano se vuelva permanente.

## 3. Por qué el generador es propio y no `rand`

1. **No hay que añadir una dependencia** por doce líneas de aritmética de enteros.
2. **Reproducibilidad**: con una semilla declarada, dos ejecuciones del benchmark dan **los mismos**
   números y se pueden comprobar. Con `rand::thread_rng` no.

Es `xorshift64*`, que es adecuado para esto y **no pretende ser criptográfico**. No se usa para nada
de seguridad: la exploración sólo elige a quién preguntar. La semilla cero se sustituye por la
constante áurea porque un `xorshift` con estado cero se queda en cero para siempre y devolvería
siempre el mismo índice.

## 4. El invariante del ticket, medido

| Política | Decisiones | Células distintas | Exploraciones | Tasa |
| --- | --- | --- | --- | --- |
| `NINGUNA` (ε = 0) | 100 | **1** | 0 | 0,00 |
| `POR_OMISION` (ε₀ = 0,1) | 100 | **3** | — | — |
| `POR_OMISION` | 2 000 | — | — | entre 0 y 0,10 |
| ε = 1 forzado | 100 | — | **100** | 1,00 |

El ticket pedía «con `exploration_rate = 0.1` y 100 peticiones, el router debe elegir ≥ 3 modelos
distintos; con `exploration_rate = 0.0`, el mismo modelo siempre». Se cumple en los dos sentidos.

## 5. Las tres condiciones de borde que producirían números falsos

Son las que hacen que la cifra publicada signifique algo:

1. **Una sola candidata no cuenta como exploración.** Con una célula que cumple, «explorar» es elegir
   esa misma, y marcarlo como exploración inflaría la tasa. Es el mismo error que el ticket 11
   encontró en la cascada, donde la misma llamada se contaba dos veces.
2. **Explorar nunca devuelve la más barata.** Si pudiera, `exploro = true` no significaría nada. Se
   elige entre las alternativas excluyendo la barata.
3. **Una decisión imposible sigue contando como decisión.** Cuando ninguna célula cumple se devuelve
   `None`, pero el contador avanza: si no, una racha de tareas imposibles congelaría el `ε` y la
   exploración no decaería nunca.

## 6. Lo que estos números no dicen

1. **Explorar cuesta.** Cada exploración puede servir la respuesta de una célula peor, y en este
   experimento **no se mide** ese coste en calidad: el ticket 8 es quien lo mide, y si el organismo
   explota en vez de explorar demasiado pronto, el resultado se verá allí.
2. **Explorar no crea heterogeneidad.** Si las cinco células responden igual de bien a todo, explorar
   elige otra célula y da la misma nota. El ticket 1 es el que tiene que producir perfiles distintos;
   esto sólo quita la segunda causa.
3. **La tasa observada es de un muestreo, no converge exactamente al `ε`.** Con 2 000 decisiones y
   decaimiento rápido, la tasa queda muy por debajo del 10 % inicial, y eso es lo esperado, no un
   fallo de calibración.
4. **El decaimiento se mide por decisiones, no por experto**, y se ha documentado por qué: la versión
   por experto es circular. Si en el futuro el router guarda el contador dentro del estado del
   experto —donde sí está disponible antes de elegir—, esa variante sería preferible y este documento
   tendría que cambiar.
