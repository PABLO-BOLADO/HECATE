# El fix del empate, medido: inerte sin referencia, mixto con ella

> Ticket 4 del prompt 59. `metrica_17` **no cambia**. `metrica_19` cambia, y el cambio **no es
> uniformemente bueno**: ayuda con umbrales bajos y estorba con umbrales medios.

## `metrica_17` — sin referencia: nada se mueve

| Juez | Métrica | Antes del fix | Después del fix | Δ |
| --- | --- | ---: | ---: | ---: |
| `MockEvaluator` | constante | 0,5918 | 0,5918 | **0** |
| `MockEvaluator` | síntesis | 0,5843 | 0,5843 | **0** |
| `MockEvaluator` | `%_margen_capturado` | −6,0 % | **−6,0 %** | **0** |
| `EmbeddingJudge` | constante | 0,5645 | 0,5645 | **0** |
| `EmbeddingJudge` | síntesis | 0,5637 | 0,5637 | **0** |
| `EmbeddingJudge` | `%_margen_capturado` | −1,6 % | **−1,6 %** | **0** |

Exactamente cero, dígito a dígito. Tiene sentido: la síntesis busca el umbral por fold entre las
confianzas observadas, y todas las del banco son **distintas** — es una señal continua, no una nota.
Con cero empates en la confianza, el fix no puede tocar nada.

## `metrica_19` — con referencia: el fix desbloquea desvíos, y son un arma de doble filo

Barrido de umbral, 70 tareas, dejando una fuera. Entre paréntesis, el número de desvíos.

| Umbral | Sin ref. antes | Sin ref. después | Con ref. antes | Con ref. después |
| ---: | ---: | ---: | ---: | ---: |
| 0,50 | 0,1498 (0) | **0,1517 (7)** | 0,2357 (5) | **0,2442 (10)** |
| 0,55 | 0,1498 (0) | **0,1517 (7)** | 0,2357 (5) | **0,2442 (10)** |
| 0,60 | 0,1498 (0) | **0,1517 (7)** | 0,2357 (5) | **0,2442 (10)** |
| 0,65 | 0,1498 (0) | 0,1517 (7) | **0,2369** (0) | **0,2357 (5)** ↓ |
| 0,70 | 0,1498 (0) | 0,1517 (7) | **0,2369** (0) | 0,2357 (5) ↓ |
| 0,75 | 0,1498 (0) | 0,1491 (1) ↓ | **0,2369** (0) | 0,2357 (3) ↓ |
| 0,80 | 0,1498 (0) | 0,1491 (1) ↓ | **0,2369** (0) | 0,2357 (3) ↓ |
| 0,85 | 0,1498 (0) | 0,1498 (0) | 0,2369 (0) | 0,2369 (0) |
| **0,90** (por omisión) | 0,1498 (0) | 0,1498 (0) | 0,2369 (0) | 0,2369 (0) |

Base común: **0,1498** (mejor célula elegida sin referencia). Oráculo: **0,3244**. Margen disponible:
**0,1746**.

### Lo que mejora

- **Con referencia**: 0,2369 → **0,2442** en los umbrales 0,50–0,60, con 10 desvíos en vez de 5.
  `%_margen_capturado` pasa de **+49,9 % a +54,1 %**.
- **Sin referencia**: 0,1498 → **0,1517**, de **0,0 %** a **+1,1 %**. Es la primera vez que el
  fallback captura algo de margen sin referencia — pero 0,0019 sobre 0,1746 es ruido, y hay que
  decirlo así.

### Lo que empeora

- **Con umbral 0,65–0,80**: el fix hace que la política desvíe 3–5 veces y la nota **baja** de 0,2369
  a 0,2357 (con referencia) y de 0,1498 a 0,1491 (sin ella). Ahí el fix **estorba**.

### Lo que no cambia

- **Con el umbral por omisión (0,90)**: idéntico. 0 desvíos antes y después.

## El veredicto, y la trampa de leer sólo la primera fila

El ticket pedía comprobar que `metrica_19` no bajara más de 5 puntos. **Sube 4,2** si se toma el
mejor umbral. Pero ese «mejor umbral» se elige **mirando las 70 tareas**, así que es una **cota
superior**, no un número desplegable — está advertido en el propio test.

La lectura honesta es la de la tabla completa: **el fix hace que la política se atreva a desviar, y
las decisiones que desbloquea son unas veces buenas y otras malas.** Con 0,50 gana, con 0,65 pierde.
Eso es exactamente lo que cabe esperar de un mecanismo que añade desvíos cuando el espacio de
alternativas no contiene ganadores claros.

**No se revierte** el fix, por tres razones:

1. No empeora nada con el umbral por omisión, que es el que se despliega.
2. El empeoramiento máximo en cualquier umbral es de 0,0012 (0,2369 → 0,2357), muy por dentro del
   margen de 5 puntos que el ticket fija como criterio de reversión.
3. El estimador anterior estaba **mal por construcción**: un empate no es información en contra. Que
   hoy el error sea casi inocuo no lo convierte en correcto.

## Lo que este ticket **no** autoriza a decir

- **No dice que el fallback capture margen.** Con el umbral real (0,90) sigue capturando cero, con y
  sin el fix. El +54,1 % y el +1,1 % son cotas superiores sobre umbrales que se eligen viendo el
  resultado.
- **No dice que el empate fuera la causa del 0 %.** Lo mide el ticket 2 y la respuesta es que no:
  los pares que se acercan al umbral tienen **cero empates** (`docs/benchmarks/tie-frequency.md`).
- **No dice que el umbral elegido importe poco.** Al contrario: el umbral mueve la nota de 0,2357 a
  0,2442 con referencia, mucho más que el fix. El umbral es la palanca real; el empate es una
  corrección estadística que no cambia el diagnóstico.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_17 -- --nocapture
cargo test -p hecate_node --test four_metrics metrica_19 -- --nocapture
cargo test -p mesh_router fallback
```
