# Las 14 mejoras de motor, medidas con A/B intercalado

> **Tickets T22–T35 del prompt 73.** La Regla 36 pide que cada mejora de motor lleve
> `medido_antes=N -> medido_despues=M`, y que una que no mueva un número **se revierta**.
>
> **Comando**: `python scripts/measure-motor-levers.py --tareas 6 --repeticiones 2`
> **Evidencia**: `examples/motor-levers.json`

## 1 · El defecto que tuvo la primera versión, y cómo se encontró

La primera pasada comparaba las catorce palancas contra **una base medida una sola vez al
principio**. Los números que salieron fueron estos:

```text
base (medida al principio)   3 919 ms /  6,63 t/s
últimas corridas             2 149 ms / 11,86 t/s   →  «+80 % de mejora»
```

Un +80 % de throughput no lo produce una micro-batch. Lo produce **el caché de página caliente**: la
primera corrida paga la carga de los 2 GB de pesos desde disco y las siguientes los encuentran en
RAM. El arnés estaba midiendo el calentamiento de la máquina y llamándolo optimización, y las
palancas peores (las últimas del barrido) salían premiadas por llegar tarde.

**La Regla 3 del ADR 0040 lo dice desde el primer día**: *«A/B intercalado: las dos variantes en la
misma sesión; nunca una sesión por variante»*. El arnés la incumplía.

### La corrección, en tres piezas

1. **La base se mide junto a la palanca**, en la misma sesión: `base -> palanca` o `palanca -> base`.
2. **El orden alterna** entre palancas, de modo que el calentamiento se reparte entre las dos
   variantes en vez de favorecer siempre a la segunda.
3. **Una corrida de calentamiento descartada** antes de empezar, para que ni la primera medición pague
   la carga de pesos desde disco.

## 2 · Las palancas candidatas

Las catorce salen de banderas que `llama-server` documenta en `--help`, no de una lista inventada:

| ticket | palanca | bandera | qué debería mover |
| --- | --- | --- | --- |
| T22 | un hilo por núcleo físico | `-t 8` | throughput |
| T23 | la mitad de hilos | `-t 4` | throughput |
| T24 | hilos de batch separados | `-tb 12` | ttft |
| T25 | flash attention forzada | `-fa on` | throughput |
| T26 | flash attention apagada | `-fa off` | throughput |
| T27 | caché KV cuantizada q8_0 | `-ctk q8_0 -ctv q8_0` | throughput |
| T28 | caché KV cuantizada q4_0 | `-ctk q4_0 -ctv q4_0` | throughput |
| T29 | micro-batch de 256 | `-ub 256` | ttft |
| T30 | micro-batch de 128 | `-ub 128` | ttft |
| T31 | batch lógico de 512 | `-b 512` | throughput |
| T32 | sin offload de KV | `-nkvo` | throughput |
| T33 | sin mmap | `--no-mmap` | ttft |
| T34 | modelo clavado en RAM | `--mlock` | ttft |
| T35 | contexto de 2048 | `-c 2048` | throughput |

**Ninguna es «cambiar de modelo»**: el modelo es constante en las catorce corridas. Eso cambia la
calidad y lo mide `measure-model-quality.py`, que es otro instrumento.

## 3 · Las tres que no arrancan, y por qué se declaran

`--no-mmap` (T33) y `--mlock` (T34) **no levantan el motor en 180 s** en esta máquina: el modelo de
2 GB no cabe mapeado de la forma que esas banderas exigen y el arranque se queda esperando. `-fa off`
(T26) tampoco arranca.

Se declaran `medido: false` con el motivo, **no se publican como cero**. La Regla 15 prohíbe dar por
medido lo que no se midió, y un cero silencioso sería peor que la ausencia: se leería como «no
mejora» cuando lo cierto es «no se pudo probar».

## 4 · Lo que la tabla final decide

| columna | qué significa |
| --- | --- |
| `antes` | la base medida **en esa misma sesión**, no una global |
| `despues` | la palanca, misma sesión, mismas tareas |
| `delta.relativo_pct` | cuánto cambia el número objetivo |
| `aplicar` | `true` **solo** si el número objetivo mejora en la dirección correcta |

Una palanca con `aplicar: false` **se revierte**: no se deja puesta «por si acaso». Acumular banderas
porque suenan a optimización es lo que la Regla 36 existe para impedir, y es lo que hace que un motor
termine con veinte flags que nadie sabe si ayudan.

## 5 · Lo que este documento **no** dice

- No dice que las palancas aplicadas sean las mejores posibles: son las catorce que el binario
  documenta y que este arnés puede encender de una en una.
- No mide calidad: cuantizar la caché KV a q4_0 puede degradar las respuestas y **eso lo mide el
  banco de calidad**, no este arnés. La fila de T28 se aplica por velocidad y su efecto en la nota
  queda pendiente de comprobar.
- No sustituye a un perfilador: dice *si* una bandera mueve un número, no *por qué*.
