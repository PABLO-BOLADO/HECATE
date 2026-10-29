# Dos máquinas, simuladas en un host: la especialidad manda sobre la latencia

- **Fecha:** 2026-10-29
- **Versión:** 3.4.0
- **Test:** `crates/core/hecate-node/tests/two_machines_simulated.rs::dos_maquinas_simuladas_reenrutan_por_especialidad_declarada`
- **Máquina:** una, loopback, binario de depuración

## 1. Por qué este documento existe

[`operations/two-machines-test.md`](../operations/two-machines-test.md) describe cómo medir en dos
máquinas físicas. **No se ha ejecutado: no hay segunda máquina.** Lo que sí se puede hacer, y es lo
que hace este test, es montar la misma topología lógica en un host con lo que la `v3.4.0`
desbloqueó: declarar en `--ingress-seed` la **skill** y la **latencia** de cada par.

Ese formato es el que cierra la fila 28 de `docs/audit/divergences.md`. Antes se podía declarar un
par y su modelo, y nada más: dos pares con el mismo modelo compartían etiqueta y todos recibían
`UNKNOWN_PEER_LATENCY_MS`, así que una flota heterogénea no se podía montar desde la línea de
órdenes.

## 2. La topología

```text
  cabeza (ncm-chat, skill:chat, latencia 0 por ser local)
    ├── par-code  ncm-code  skill:code  latencia declarada 50 ms
    └── par-math  ncm-math  skill:math  latencia declarada 10 ms
```

**La latencia está puesta al revés a propósito.** `par-code` declara ser **cinco veces más lento**
que `par-math`. Si el enrutado eligiera por latencia —que es lo que hace entre pares cuando no hay
skill que los distinga— una consulta de código acabaría en `par-math`. Que acabe en `par-code` es la
prueba de que la especialidad manda.

## 3. Lo medido

Tres tandas de **100 consultas**, tres ejecuciones. Destino de las 100 en cada tanda, sin una sola
excepción en ninguna de las nueve:

| Tanda | Destino | Éxito | p50 | p95 |
| --- | --- | --- | --- | --- |
| `code` — «escribe una funcion en rust que ordene una lista» | **`par-code`** 100/100 | 100/100 | 3,59 – 3,93 ms | 6,25 – 9,07 ms |
| `math` — «calcula la derivada de x al cuadrado» | **`par-math`** 100/100 | 100/100 | 3,37 – 3,57 ms | 5,55 – 6,87 ms |
| general — «hola, que tal estas» | **`cabeza`** 100/100 | 100/100 | 0,98 – 1,06 ms | 1,87 – 2,32 ms |

**Cero mezclas.** No hay una sola consulta de código que acabe en `par-math` ni al revés, pese a que
`par-math` declara ser cinco veces más rápido. La especialidad decide primero; la latencia desempata
después.

## 4. La trampa, medida en la primera versión del test

El test se escribió primero sin declarar la skill del modelo **propio** de la cabeza. Resultado:
`cabeza` 100/100 en las **tres** tandas. Las dos aserciones de especialidad fallaron.

El motivo: un experto local sin skill declarada es de propósito general, casa con cualquier consulta
—también las de código— y gana por `LOCAL_PREFERENCE_MS = 0`. La latencia de un par, por baja que se
declare, nunca gana contra un cero local.

Es la misma regla que el módulo documenta desde la `v1.3.0`, y equivocarse al montar la topología es
tan fácil que el test lo deja escrito: **si la cabeza puede atender algo, lo atiende.** Para que un
par reciba, el operador tiene que restringir también el local.

## 5. Lo que este documento NO afirma

- **No es una medición de red.** Loopback: cero RTT, cero pérdida, un solo kernel. Las latencias de
  la tabla son del andamio HTTP, no del cable. Una LAN real añadiría el RTT y su varianza.
- **No mide hardware heterogéneo.** Los tres procesos son el mismo binario en la misma máquina. Dos
  máquinas de verdad tendrían núcleos, cachés y discos distintos.
- **No mide contención entre máquinas.** Los tres procesos compiten aquí por los mismos núcleos; en
  dos máquinas no compiten, pero aparece la red.
- **La latencia declarada no se comprueba.** El router la usa tal cual; nadie mide si `par-code`
  tarda de verdad 50 ms. Es exactamente lo que `LatencyEstimate::declared` marca con
  `measured: false`, y es la razón de que el campo se llame «declarada» en todas partes.
- **El motor es `--mock-backend`.** No hay cómputo real. Con especialistas de verdad, el reparto
  seguiría esta misma lógica pero los números serían otros.

## 6. Una desviación del ticket, y por qué

El ticket decía «puedes usar las tareas del banco `mesh-quality`». No se usan, y el motivo es de
fondo: **el banco sirve para puntuar respuestas contra una referencia, no para clasificar.** Lo que
decide el destino aquí es `classify_skill`, una heurística léxica sobre el prompt, y sólo **algunas**
preguntas del banco llevan una de sus palabras clave. «Cuanto es 2 + 2?» sí (`cuanto`);
«¿Cuál es el área de un círculo de radio 3?» no, y esa iría al local aunque su categoría sea
`Matematicas` — con lo que el test mediría el clasificador y no el enrutado.

Los prompts se eligen por la palabra clave a propósito, y se dice en la cabecera del test.

## 7. Reproducir

```bash
cargo test -p hecate_node --test two_machines_simulated -- --nocapture
```

```
dos maquinas · code    · exitos 100/100 · p50 3.59 ms · p95 6.25 ms · destinos {"par-code": 100}
dos maquinas · math    · exitos 100/100 · p50 3.37 ms · p95 5.55 ms · destinos {"par-math": 100}
dos maquinas · general · exitos 100/100 · p50 0.98 ms · p95 1.87 ms · destinos {"cabeza": 100}
```
