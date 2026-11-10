# ADR 0187 · El óptimo se elige en la curva, y el techo se recalcula al moverse (R146, R147)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R146 y R147 (nuevas), R123, R126
- **Relacionado:** [0181](0181-techo-estructural.md) (el techo que este ADR puede superar),
  [0184](0184-verbosity-lever.md)

## Contexto

Dos decisiones del mismo tipo, tomadas en la ronda 90, se apoyan en **un solo punto de una curva**.

### La primera: el trade calidad/tokens

| política | tokens | nota | neto |
| --- | ---: | ---: | ---: |
| hoy | 20,21 | 0,5265 | — |
| pool de 2, la ganadora | 37,62 | 0,6454 | **−0,555** |

**Dos puntos.** El neto negativo se leyó como «comprar calidad con tokens no renta», y esa conclusión
puede ser cierta —pero **con dos puntos no se sabe dónde está el óptimo**, y el óptimo puede estar entre
ellos o fuera del rango medido. Un documento que elige entre dos candidatos y llama al ganador «el
óptimo» está eligiendo, no midiendo.

### La segunda: el techo estructural

El ADR 0181 declaró el techo **con los márgenes de la ronda 90**. Si la ronda 91 mueve `latencia_p50` de
0,147 a 0,80, **el techo cambia** — y nadie lo diría, porque el ADR 0181 no tiene forma de enterarse.

## La decisión

### R146 · El trade se decide con la curva completa

1. **Se publica la curva `tokens | nota | puntos_netos`** con al menos **cuatro** políticas de entrega.
   Dos puntos son una comparación; cuatro son una curva.
2. **El óptimo se elige en la curva**, no entre dos candidatos.
3. **Si el óptimo está fuera del rango medido, se dice**: *«la curva no lo contiene»*. Un óptimo en el
   borde de la muestra casi siempre significa que la muestra no cubre la región interesante, y callarlo
   lo convierte en una recomendación.

### R147 · El techo se recalcula cada ronda que mueve un margen

1. **Toda ronda que aplique una mejora ≥ 0,50 puntos recalcula el techo** con `compute-capacity.py` y
   publica la tabla de márgenes nueva.
2. **El ADR de techo anterior se marca `superado_por`** (R123) si el techo cambió, y **se publica en qué
   dirección**. Un techo que baja también se publica: es la misma información con el signo contrario.
3. **La base de R38 no se mueve** salvo minor. El techo **sí** puede moverse, y esa asimetría es el
   punto: la base es un compromiso con el pasado, el techo es una medida del presente.

### Por qué 0,50 y no cualquier mejora

Porque por debajo de medio punto el techo se mueve menos que el redondeo con el que se publica la
capacidad (dos decimales). Recalcular un techo que no puede cambiar en su segunda cifra es trabajo que
produce un documento idéntico, y un documento idéntico que se versiona enseña a no leerlo.

## Lo que estos ADR **no** hacen

- **No garantizan que el óptimo exista.** Si la curva es monótona, no hay óptimo interior y se dice.
- **No mueven el techo de la ronda 90.** El 0181 sigue siendo el techo **de aquella ronda**; lo que se
  prohíbe es seguir citándolo cuando los márgenes ya no son los suyos.
- **No convierten la curva en una recomendación.** Cuatro políticas medidas acotan; el punto dulce real
  puede estar entre dos medidas, y se declara.

## Consecuencias

- **`examples/curva-calidad-tokens-v91.json`** con ≥4 puntos y el óptimo marcado (o la declaración de
  que está fuera del rango).
- **`docs/operations/techo-v91.md`** con los márgenes recalculados y el Δ del techo.
- **`check-rules.py --solo-curva-calidad-tokens`** (paso 125) y **`--solo-techo-recalculado`** (paso 126),
  cada uno probado a la inversa.
- **El ADR 0181 llevará `superado_por`** si el techo se mueve. No se reescribe: se enmienda.

## Verificación

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/curva-calidad-tokens-v91.json'));print(len(d['puntos']), d.get('optimo'), d.get('optimo_fuera_del_rango'))"
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/capacity-json-v91.json'));print(d['capacidad'], d['margen_alcanzable'])"
.venv/Scripts/python.exe scripts/check-rules.py --solo-curva-calidad-tokens
.venv/Scripts/python.exe scripts/check-rules.py --solo-techo-recalculado
```
