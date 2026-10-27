# ADR 0010 · Free-threading: se espera a que exista una razón medida

- **Estado:** aceptado
- **Fecha:** 2026-10-27
- **Fase:** 8 del roadmap (`v1.3.0`)

## Contexto

`hecate.runtime.threading` comprueba en ejecución si el intérprete es *free-threaded* y, cuando no
lo es, devuelve `measured=False` con el motivo en lugar de un `1.0×` que parecería una medición.
El intérprete de este equipo es CPython **3.14.6 estándar con GIL**:

```
InterpreterInfo(version='3.14.6', free_threaded_build=False, gil_enabled=True, detail='build con GIL')
```

La pregunta que esta fase debía cerrar es si merece la pena instalar una build `3.14t` para medir
el paralelismo real de Python.

Los datos que se tienen:

| Dato | Valor | Procedencia |
| --- | --- | --- |
| Coste secuencial de referencia | **47,72 ms** (4 bloques) | `docs/benchmarks/free-threading.md` |
| Ganancia paralela | **no medida** | falta el intérprete |
| Dónde se usa Python en HECATE | tokenizador, carga de modelos, telomerasa, crecimiento, KV | `python/hecate/` |
| Dónde está el camino caliente | **en Rust** | `crates/`, medido en `hot-paths.md` |

El último renglón es el que importa. El servicio de un nodo —aceptar, enrutar, reenviar— no pasa
por Python: pasa por `mesh-worker-net`. Python aparece en tareas **de preparación y de
entrenamiento**, que ocurren antes de servir o en una fase distinta del ciclo de vida.

## Opciones consideradas

| Opción | Coste | Por qué se descarta o se elige |
| --- | --- | --- |
| **A · Compilar CPython 3.14t y medir** | cadena de compilación de CPython, `torch` recompilado contra 3.14t | se descarta: `torch` no publica ruedas para 3.14t, y sin `torch` no hay telomerasa ni crecimiento que medir |
| **B · Medir sólo el tokenizador con 3.14t** | intérprete aparte, medición parcial | se descarta: mediría la única pieza que no está en el camino caliente, y el resultado no cambiaría ninguna decisión |
| **C · Dejar el módulo que detecta y el banco que se niega a inventar** | ninguno nuevo | **se elige** |

## Decisión

**No se instala un intérprete free-threaded en `v1.3.0`.** El módulo `hecate.runtime.threading`
se queda como está: detecta el GIL en ejecución, publica el coste secuencial y **se niega** a
publicar una ganancia que no puede medir.

La condición para reabrir la decisión:

> Se medirá el paralelismo de Python cuando exista `torch` para una build `3.14t` **y** una tarea
> del plano de datos cuyo tiempo esté dominado por bytecode de Python, medida como tal.

La segunda mitad es la que suele olvidarse. Sin una tarea así, el resultado sería un número sobre
un banco sintético que no cambia ninguna decisión de arquitectura.

## Consecuencias

- **Mejora:** el proyecto no publica una cifra que dependería del intérprete de quien la lee.
- **Empeora:** si el cuello de botella futuro resulta estar en el tokenizador, esta decisión lo
  retrasa hasta que haya una medición que lo señale.
- **Queda abierto:** todo. No se ha medido nada del paralelismo, y el documento lo dice.
