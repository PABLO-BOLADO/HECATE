# ADR 0080 · La tesis falsada no se re-mide (R58)

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** R58 del prompt 76, que aplica R14 (la falsación no se re-mide) al caso concreto de la
  tesis del prompt 75.
- **Qué prohíbe, en una línea:** ejecutar `metrica_27_tesis` sobre el banco de 140 en esta ronda.

## 1 · La cita literal de lo que ya está medido

De [`thesis-v75.md`](../benchmarks/thesis-v75.md), con el instrumento corregido —mismo juez, una sola
fuente de latencia, cinco pliegues—:

| | valor |
| --- | ---: |
| margen del organismo sobre su mejor célula | **−0,1605** |
| IC95 (bootstrap, 5 pliegues) | **[−0,1993, −0,1251]** |
| tareas donde gana / pierde | 36 / **103** de 140 |
| delta mediano por tarea | −0,0917 |
| control negativo (200 barajados) | **+0,0002** frente a +0,0054 real |

**El intervalo entero está por debajo de cero.** No es «no significativo»: es **negativo y estrecho**.
La conclusión del prompt 73 —«la causa no era el instrumento»— se sostiene con el instrumento bueno.

## 2 · Por qué está prohibido repetirlo

R14 existe por una razón concreta y no es estética: **seis rondas seguidas re-midieron la misma
hipótesis con instrumentos ligeramente distintos hasta que una dio el número que se quería.** Cada
re-medición costó horas de cómputo y ninguna cambió el veredicto. El prompt 75 gastó **4,5 h** en
comprobar lo mismo con mejor instrumento, y salió el mismo signo.

**Repetirlo una tercera vez con el mismo banco no puede dar otra cosa.** Si diera otra cosa, el defecto
estaría en el instrumento y habría que arreglarlo, no publicarlo.

## 3 · La diferencia entre re-medir y medir otra cosa

Esto es lo que la regla distingue, y es la parte que importa:

| | re-medir (prohibido) | medir otra formulación (lo de esta ronda) |
| --- | --- | --- |
| banco | las **mismas** 140 tareas | **20–35 tareas nuevas** del banco compuesto |
| pregunta | ¿el organismo supera a la mejor célula? | ¿el tejido resuelve **tareas que exigen componer**? |
| instrumento | `metrica_27_tesis` | `measure-collective-intelligence.py` |
| veredicto previo | **falsado** (−0,1605) | **no medido nunca** |
| qué podría refutar | nada: ya está refutado | la hipótesis de emergencia, que es nueva |

**La diferencia no es de vocabulario.** La tesis del prompt 75 pregunta si el organismo, **eligiendo
una célula por tarea**, le gana a la mejor célula. La del prompt 76 pregunta si **componiendo varias
células en una misma tarea** resuelve lo que ninguna resuelve sola. Son preguntas distintas sobre
objetos distintos, y la segunda nunca se ha medido porque no había banco.

**Decir que son la misma sería la trampa que este ADR cierra:** si el banco compuesto se construye con
tareas de una sola capacidad, o si el tejido se mide con la misma política de «elige una célula», el
resultado está predicho por construcción y no hace falta medirlo. Por eso el
[ADR 0079](0079-composite-bank.md) exige `len(requires) ≥ 2` y `pasos` dependientes.

## 4 · Verificación

```bash
python scripts/check-rules.py --solo-remedicion
```

Falla si en esta ronda:

- `crates/core/hecate-node/tests/four_metrics.rs` ejecuta `metrica_27_tesis` con `quality-bench`;
- `examples/tesis-v76.json` existe;
- algún documento de la ronda publica un margen nuevo del banco de 140 sin citar el −0,1605.

## 5 · La condición de reapertura

La tesis se reabre —con un ADR nuevo que cite a este— si ocurre una de estas tres, que son las mismas
que el prompt 75 dejó escritas:

1. **Modelo nuevo en el pool** que cambie la ganadora de alguna categoría.
2. **Banco de más de 160 tareas** con categorías nuevas.
3. **Cambio de la vara de medida** (juez o umbral de resolución).
