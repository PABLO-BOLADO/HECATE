# Errata de la coherencia del `v4.3.1` · la cifra era un artefacto del instrumento

- **Ticket**: T35, T55 del prompt 83 reformulado
- **Reglas**: R75, R93, R98
- **ADR**: [`0125-coherence-vs-random.md`](../adr/0125-coherence-vs-random.md)
- **Afecta a**: [`manifestacion-v82.md`](manifestacion-v82.md) §coherencia · `examples/eje-coherencia-v82.json`
- **Estado**: **retractado el valor; no el eje**

## 1 · La afirmación que se retracta

`v4.3.1` publicó, y este repositorio citó en su CHANGELOG, en el ADR 0124 y en el paper:

> **«Coherencia = 0,3750 real. Coherencia con `requires` barajado = 0,5208. El tejido usa su cómputo
> PEOR QUE EL AZAR.»**

**Esa lectura se retracta.** No porque el tejido sea bueno, sino porque **el instrumento no medía lo
que el texto decía que medía**.

## 2 · La cita literal del código

`scripts/measure-ejes-v82.py`, dentro de `puntuar_banco`:

```python
consulta = disponibles[:CONSULTADAS]  # CONSULTADAS = 3
elegida = elegir_del_tejido(candidatas)
if barajado == "uso":
    usadas += generador.randint(0, len(consulta))
else:
    textos = [normalizar(f["respuesta"]) for _, f in candidatas]
    usadas += sum(1 for t in textos if t == normalizar(elegida["respuesta"]))
```

Y `elegir_del_tejido`, que decide cuál es `elegida`:

```python
conteo = Counter(normalizar(fila["respuesta"]) for _, fila in candidatas)
favorita, repeticiones = conteo.most_common(1)[0]
if repeticiones > 1:
    return next(f for _, f in candidatas if normalizar(f["respuesta"]) == favorita)
return max(candidatas, key=lambda par: float(par[1]["confianza"]))[1]
```

**Las dos ramas devuelven una fila de `candidatas`.** No hay ninguna rama que devuelva una respuesta
construida, ni una que descarte todas.

## 3 · La aritmética

$$\text{elegida} \in \text{textos} \quad\forall \text{tarea}
\quad\Longrightarrow\quad \text{usadas} \ge 1$$

$$\text{coherencia}_{82} = \frac{\text{usadas}}{3} \ge \frac{1}{3} = 0{,}3333$$

| banco | tareas | consultadas | usadas | por tarea | cociente | exceso sobre 1/3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ciego-1 | 80 | 240 | 90 | **1,125** | 0,3750 | **+0,0417** |
| ciego-2 | 60 | 180 | 70 | **1,167** | 0,3889 | **+0,0556** |

**El eje se movió +0,04 y +0,06 sobre su suelo.** No había margen para nada más: el techo práctico de
un pool con modelos distintos es $1/3$, así que el rango entero del instrumento era $[0{,}3333, 1]$
con la interpretación invertida — más alto significa pool más repetitivo.

## 4 · El control tampoco valía

$$\text{control} = \frac{\text{randint}(0, 3)}{3} \qquad \mathbb{E}[\text{randint}(0,3)] = 1{,}5$$

Con la semilla 82, sobre 80 tareas: $125/80 = 1{,}5625 \to \mathbf{0{,}5208}$ — la cifra publicada.

**Un estadístico con suelo $1{,}0$ comparado contra otro de media $1{,}5$ no produce una diferencia
interpretable.** La resta `0,3750 − 0,5208 = −0,1458` no es un efecto: es la distancia entre dos
definiciones.

## 5 · Qué queda en pie, y qué no

| afirmación del `v4.3.1` | estado |
| --- | --- |
| «la coherencia del tejido es 0,3750» | **correcta como número, mal etiquetada**: es una tasa de redundancia |
| «el azar da 0,5208» | **no es azar**: es la media de otra variable |
| «el tejido usa su cómputo peor que el azar» | **retractada** |
| «la premisa del tejido es falsa» | **no se sigue**: un instrumento roto no refuta un teorema |
| «el cuello de la coherencia es la política de selección» | **retractada**: no hay función de coste en la ruta medida |

## 6 · La cifra que la sustituye

Con R93 —`supervivientes / consultadas`— el eje se mide sobre los mismos dos bancos ciegos y se
publica en [`coherencia-v83.md`](coherencia-v83.md), con su barrido de sensibilidad:

| supervivientes por tarea | coherencia | nivel | qué significa |
| ---: | ---: | --- | --- |
| 1 | **0,3333** | `no manifiesta` | selección, que es lo que hace hoy la arquitectura |
| 2 | 0,6667 | `manifiesta parcial` | composición parcial |
| 3 | 1,0000 | `manifiesta` | composición completa |

**El suelo es cero y el techo es uno, y el eje sube cuando el sistema compone.** Eso es un eje.

## 7 · La nota que viaja al CHANGELOG

> **`v4.3.2` · errata de la coherencia de `v4.3.1`.** La cifra `0,3750` frente a `0,5208` que
> `v4.3.1` publicó como «el tejido usa su cómputo peor que el azar» **era un artefacto del
> instrumento**: `usadas / consultadas` tiene suelo $1/3$ por construcción, porque la respuesta
> elegida es siempre una de las consultadas, y su control no barajaba ese estadístico sino que lo
> sustituía por una uniforme de media $1{,}5$. La lectura se retracta; la cifra y la premisa del
> tejido, no. La métrica vigente es R93 (`supervivientes / consultadas`, suelo cero) y el cuello
> medido es **la composición**, no la selección.

## 8 · Lo que esta errata no hace

- **No sube ninguna cifra.** La coherencia con la métrica corregida es **0,3333**, que es peor que el
  0,3750 retractado como número y mucho peor que el 0,5208: **lo que cambia es que ahora significa
  algo**.
- **No exonera al tejido.** Los otros tres ejes siguen donde estaban, y la cobertura sigue siendo
  **0,42× y 0,52× la del router**.
- **No cierra la línea.** Abre el trabajo que sí falta: componer.
