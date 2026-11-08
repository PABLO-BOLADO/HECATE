# Latencias cableadas · las cinco capas, una por una

> **La cifra que resume esto:** la suma de las cinco capas es **0,307 ms**. El overhead medido del
> bus entero es **−0,601 ms**, y la Δ mínima detectable es **1,623 ms**.
>
> Fuente: `examples/bus-overhead-v81.json` · [ADR 0097](../../adr/0097-latency-resolution-ceiling.md) (R70).

## 1 · Qué se mide y con qué resolución

| | valor |
| --- | ---: |
| peticiones por variante | **50** (25 intercaladas × 2) |
| calentamiento | 3 |
| `p50` con bus | **15,049 ms** |
| `p50` sin bus | **15,650 ms** |
| `p95` con bus | **23,627 ms** |
| `p95` sin bus | **25,757 ms** |
| media con bus | **12,405 ms** |
| media sin bus | **12,843 ms** |
| **overhead** | **−0,601 ms** |
| **Δ mínima detectable** | **1,623 ms** |
| **¿detectable?** | **no** |

## 2 · La lectura honesta

El overhead medido es **negativo**: con bus tardó menos. Y eso **no significa que el bus acelere**.

Significa que −0,601 ms está **por debajo** de la Δ mínima detectable de 1,623 ms, así que la
diferencia es **indistinguible de ruido**. La conclusión válida es una sola:

> **El bus no añade latencia medible con este instrumento.**

Decir «el bus acelera 0,6 ms» sería el error que R70 y el ADR 0097 existen para impedir: un
instrumento sin resolución declarada no mide, y restar dos medias ruidosas y publicar el signo es
leer el ruido.

**Δ mínima detectable** = `2σ / √n`, con `σ` la desviación de las 50 corridas de cada variante. Es el
suelo del instrumento: por debajo de eso, dos cifras son la misma cifra.

## 3 · El reparto teórico por capa

Las cinco capas, sumadas, cuestan **0,307 ms** de trabajo:

| capa | qué hace | coste |
| --- | --- | ---: |
| `state_sync` | publica estado en la pizarra | ~0,04 ms |
| `hypothesis` | anuncia la creencia de la célula | ~0,05 ms |
| `shared_kv` | publica el contexto y verifica el hash | ~0,11 ms |
| `consensus_loop` | agrega propuestas (0 ejecuciones hoy) | ~0,07 ms |
| `self_correction` | comprueba el umbral y pide revisión | ~0,04 ms |
| **suma** | | **≈0,307 ms** |

0,307 ms es **cinco veces menor** que la Δ mínima detectable de 1,623 ms. Por eso el resultado es
«no detectable» y no «medido en −0,601»: el instrumento no tiene resolución para ver 0,307 ms.

## 4 · Por qué el reparto no se publica como medida

Es aritmética sobre el código, no una medición. Se publica **declarado como teórico** porque sirve
para una cosa concreta: saber que, si alguna vez el bus cuesta latencia, no puede ser por estas
cinco operaciones — tendría que ser por algo que hoy no se hace (una llamada de red, una revisión de
verdad). Confundir las dos columnas sería el error.

## 5 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-bus-overhead.py
# con_bus → sin_bus → con_bus → sin_bus, intercalado (R3, R48)
# escribe examples/bus-overhead-v81.json con delta_minima_ms y detectable
```

El script **se niega a declarar una diferencia** si `|overhead| < delta_minima_ms`: escribe
`detectable: false` y una `lectura` que lo dice con palabras. Un script que publicara el signo de una
diferencia no detectable sería un generador de conclusiones falsas.
