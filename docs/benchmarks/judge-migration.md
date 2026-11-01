# Migración del juez: el ganador existe, y el camino de la petición no puede usarlo

> Ticket 8 del prompt 57. El ticket pedía sustituir `ReferenceEvaluator` por el ganador. **La
> sustitución es imposible en el camino de la petición**, y el motivo no es el juez: es que no hay
> referencia.

## El ganador, por los criterios que sí discriminan

| Juez | `R²` longitud | Loro gana | Castiga el relleno | κ con el grupo | ¿Sirve? |
| --- | ---: | ---: | ---: | ---: | --- |
| `MockEvaluator` | 0,9076 | 140/140 | 0/140 | **−0,21** | no |
| `ReferenceEvaluator` | 0,0735 | 3/140 | — | 0,6805 (vs graduado) | sí, con referencia |
| **`EmbeddingJudge`** | **0,0372** | **0/140** | **140/140** | 0,8733 (vs referencia) | **sí** |
| `GradedJudge` | 0,0010 | 0/140 | **0/140** (ciego) | 0,6805 | no aporta |
| `MultiCriteriaJudge` | 0,0589 | 0/140 | 140/140 | 0,9571 (tautológico) | no aporta |

**Ganador: `EmbeddingJudge`.** Es el que tiene menos sesgo entre los que no son ciegos, mata el
loro, castiga el relleno y coincide con el único juez no sesgado del repositorio.

## Lo que bloquea la migración: los cuatro jueces necesitan una referencia

La firma de cada juez, sin adornos:

| Juez | Firma | ¿Necesita referencia? |
| --- | --- | --- |
| `MockEvaluator` | `score(prompt, respuesta)` | **no** |
| `ReferenceEvaluator` | `puntuar(prompt, respuesta) -> Option<f32>` | **sí** (del banco) |
| `EmbeddingJudge` | `score(prompt, respuesta, referencia)` | **sí** |
| `GradedJudge` | `score(prompt, respuesta, tarea)` | **sí** |

En producción, el prompt del usuario **no está en el banco**. `ReferenceEvaluator` lo dice
honestamente con `None`. `EmbeddingJudge` y `GradedJudge` no pueden ni llamarse: no hay tercer
argumento que pasar.

**Consecuencia que reencuadra los últimos cuatro releases:** `MockEvaluator` no es «el juez malo
que alguien eligió por descuido». Es **el único juez que puede ejecutarse**, porque es el único que
no necesita una referencia. El ADR 0031 midió `%_margen_capturado = 0,0 %` y lo atribuyó al juez;
la causa es anterior: **la política de reparto optimiza contra un juez que no tiene con qué
comparar**.

Ningún juez que se construya en esta fase cambia eso. Cambiar de juez no da referencias.

## Lo que sí se migra

El ganador se adopta como **juez de medición**: el que usan los bancos, los benchmarks y los tests.
Eso es lo que hace posible la Fase 2, porque medir el organismo con un juez que no premia la
longitud es la condición para que sus números signifiquen algo.

Lo que **no** se hace es sustituir el juez del camino de la petición, porque sería sustituir un
juez que funciona por uno que no puede llamarse.

## Coste del sidecar, medido

El ganador es Python; el camino de la petición es Rust. Las dos formas de llamarlo:

| Camino | Coste |
| --- | ---: |
| Proceso nuevo por llamada | **6,851 s** |
| Modelo ya cargado, llamada suelta | **6,7 – 8,4 ms** (dos corridas) |
| Modelo ya cargado, lote de 32 | 21,3 – 25,9 ms (**0,67 – 0,81 ms por elemento**) |
| Carga inicial en el proceso | 5,24 s |
| Cociente proceso nuevo / persistente | **817× – 1134×** |

Se dan rangos y no un número porque la medición varía entre corridas: es un portátil con OneDrive
sincronizando, y la misma llamada cuesta 6,7 ms en una pasada y 8,4 ms en la siguiente. Dar una
sola cifra sería dar precisión que no hay.

Un sidecar persistente cuesta **8,39 ms por respuesta juzgada**. Con respuestas de ~1 s eso es el
0,8 %; aceptable. Lo que **no** es aceptable es el `subprocess.run` ingenuo: 6,85 s por respuesta
lo haría inútil, 816 veces más caro.

## La re-ejecución del test de caracterización

El ticket exige que la caracterización del ADR 0033 falle con el juez nuevo:

```text
Rust  (juez viejo): gana_loro == 140   → el test pasa, fijando el defecto
Python (juez nuevo): gana_loro == 0     → test_la_caracterizacion_del_juez_viejo_ya_no_se_cumple
```

**La cifra cambia de 140 a 0 en las mismas 140 tareas.** El test de Rust se deja como está a
propósito: sigue siendo el guardia de regresión del juez viejo, que **sigue siendo el que corre en
el camino de la petición**. Borrarlo dejaría sin protección el único juez que se ejecuta de verdad.

## Tabla de migración

| Métrica | Juez viejo | Juez nuevo | Delta |
| --- | ---: | ---: | --- |
| `R²` de longitud | 0,9076 | 0,0372 | **−0,8704** |
| Tareas donde gana el loro | 140/140 | 0/140 | **−140** |
| Tareas donde la paja sube la nota | 140/140 | 0/140 | **−140** |
| Tareas donde la paja **baja** la nota | 0/140 | 140/140 | **+140** |
| Acuerdo con `ReferenceEvaluator` | κ = −0,2147 | ρ = 0,8733 | — (medidas distintas, ver nota) |
| Necesita referencia | **no** | **sí** | — |
| Latencia añadida (sidecar) | 0 | 6,7 – 8,4 ms | — |

La fila del acuerdo **no es un delta**: κ (sobre terciles, categórico) y ρ (sobre las notas
continuas) no están en la misma escala y restarlos sería inventar un número. Se comparan
cualitativamente: el juez viejo está por debajo del azar con `ReferenceEvaluator` y el nuevo
coincide con él en el 87 % de la varianza ordenada.

## Lo que sigue sin resolverse

Que un prompt de usuario no tenga referencia. Tres caminos, ninguno hecho:

1. **Referencia generada**: el modelo grande produce una respuesta y el juez nuevo la usa como
   referencia para comparar candidatos. Es lo más directo y exige un modelo de confianza.
2. **Consenso entre candidatos**: se puntúa cada respuesta por su similitud con el consenso de las
   demás. No necesita referencia externa y es implementable con el `EmbeddingJudge` que ya existe.
3. **Aceptar que no se puede juzgar** y no puntuar en el camino de la petición, usando el orden por
   latencia y coste. Es honesto, y mejor que un número que mide longitud.

El ADR 0034 registra la decisión y deja estos tres como condición de reapertura.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-latency.py
.venv/Scripts/python.exe -m pytest tests/python/test_embedding_judge.py -q
```
