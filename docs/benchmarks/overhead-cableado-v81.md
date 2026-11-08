# El overhead del bus · −0,601 ms bajo una Δ mínima de 1,623 ms

> **Cifra:** **−0,601 ms**. **Δ mínima detectable: 1,623 ms**. Veredicto: **indistinguible de ruido**.
>
> Fuente: `examples/bus-overhead-v81.json` · [ADR 0097](../../adr/0097-latency-resolution-ceiling.md).

## 1 · El diseño, que tiene que ser intercalado

```
con_bus  →  sin_bus  →  con_bus  →  sin_bus
```

Nunca «una sesión con bus» y «otra sin bus». R3 y R48 exigen el intercalado en la **misma** sesión
porque la máquina cambia entre sesiones (térmica, caché, procesos de fondo) más que lo que el efecto
puede mover. Intercalar hace que ese cambio afecte a las dos variantes por igual y se cancele.

- **n = 25 por bloque**, **50 por variante**.
- **Calentamiento**: 3 peticiones descartadas (JIT, conexiones, cachés frías).
- **Interruptor**: `HECATE_BUS=0` apaga las cinco capas y deja el resto idéntico. Sin interruptor no
  hay A/B: habría dos binarios distintos y no dos configuraciones del mismo.

## 2 · El resultado

| | con bus | sin bus | diferencia |
| --- | ---: | ---: | ---: |
| `p50` | 15,049 ms | 15,650 ms | −0,601 ms |
| `p95` | 23,627 ms | 25,757 ms | −2,130 ms |
| media | 12,405 ms | 12,843 ms | −0,438 ms |
| `n` | 50 | 50 | |

**Las tres diferencias son negativas.** Las tres son menores o del orden de la Δ mínima detectable.

## 3 · Por qué «negativo» no se publica como mejora

Porque −0,601 ms **no se distingue de 0** con este instrumento. El script lo dice en el artefacto:

```json
"detectable": false,
"lectura": "el overhead esta POR DEBAJO de la delta minima: no se distingue de ruido"
```

La tentación aquí es evidente: restar dos medias, obtener un negativo y escribir «el bus acelera».
Es el error que el ADR 0097 documenta y que ya costó una ronda entera: el `ttft` de diez corridas
idénticas tenía un rango del **13,45 %**, y una Δ de 30,4 ms se publicó como mejora cuando era ruido.

**Lo que sí se puede afirmar:** el bus no añade latencia por encima de lo que el instrumento
distingue, y su coste teórico —0,307 ms sumando las cinco capas— está cinco veces por debajo de ese
suelo. Es una afirmación más débil y es la que los datos sostienen.

## 4 · Lo que haría falta para medir esto de verdad

| para detectar | hace falta `n` por variante |
| --- | ---: |
| 0,601 ms | ~1 700 |
| 0,307 ms | ~6 500 |

Con 50 peticiones el suelo es 1,623 ms. Bajar el suelo exige más corridas o un instrumento con menos
varianza — y este proyecto no tiene CI en la nube precisamente porque un runner de dos núcleos no
puede medir esto (R2).

**Declarar el límite es la respuesta.** Prometer una mejora que el cronómetro no distingue de cero
es exactamente lo que R70 prohíbe.

## 5 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-bus-overhead.py
jq '.overhead_ms, .delta_minima_ms, .detectable' examples/bus-overhead-v81.json
```
