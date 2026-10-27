# Free-threading: no medido

## Qué se quería medir

Cuánto se gana repartiendo trabajo ligado a CPU entre hilos cuando el intérprete ejecuta bytecode
en paralelo. Es la pregunta que decide si el plano de datos debe usar hilos o procesos, y la
respuesta cambia el diseño: con GIL, cuatro hilos de Python no hacen más trabajo que uno.

## Por qué no se mide

**El intérprete de este equipo no es *free-threaded*.**

```
$ python -c "import hecate.runtime.threading as t; print(t.detect())"
InterpreterInfo(
    version='3.14.6',
    free_threaded_build=False,
    gil_enabled=True,
    detail='build con GIL',
)
```

`sysconfig` no declara `Py_GIL_DISABLED` y `sys._is_gil_enabled()` devuelve `True`. Es una build
estándar de CPython 3.14.6, no una `3.14t`. El módulo lo comprueba **en ejecución** y no por el
número de versión: existen 3.13 y 3.14 con y sin GIL, y una build sin GIL puede tenerlo reactivado
por una extensión C incompatible.

Cuando la comprobación falla, `benchmark_workers` devuelve:

```python
ThreadingReport(
    measured=False,
    workers=4,
    sequential_ms=47.72,
    threaded_ms=nan,
    speedup=nan,
    reason="no medido: intérprete no free-threaded",
)
```

El `nan` es deliberado. Devolver `1.0` habría sido el resultado esperado con GIL, y se habría
publicado como una medición cuando en realidad era un artefacto del intérprete. El coste secuencial
sí se publica —47,72 ms para el trabajo de referencia con 4 bloques— porque ese número es real
independientemente del GIL.

## Qué sí queda verificado

- **La detección funciona en las dos direcciones.** Los tests cubren el caso con GIL (el de este
  equipo) y el camino paralelo, que sólo se ejecuta si el intérprete lo permite. En esta máquina el
  primero está activo y el segundo no se recorre.
- **Amdahl está implementado** (`scaling_law`), de modo que el día que haya una build `3.14t` el
  resultado se interpreta contra la ley y no contra una intuición: un `1.0×` con
  `serial_fraction = 1.0` es exactamente lo que predice el modelo.

## Qué haría falta para medirlo

1. Una build `python3.14t` — con `uv` es `uv python install 3.14t --free-threaded`, y hoy no está
   instalada.
2. El mismo test en las dos builds, en el mismo equipo, para que la comparación no mezcle
   intérpretes con hardware.
3. Repetir con `workers` de 1 a `nproc`, porque la ganancia no es lineal y el punto donde deja de
   compensar es el dato útil.

Mientras eso no ocurra, esta fila se queda en **no medido**, y así aparece en
[`docs/benchmarks/final.md`](final.md).
