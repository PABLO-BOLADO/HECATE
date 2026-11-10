# El numerador de la cobertura: `sintesis_por_tipo`, y por qué (v90 · T52)

> **Artefacto de T52.** El eje `cobertura_coste` divide **resueltas** por **miles de tokens**. La
> fase 5 no cambia el numerador ni el método de composición —eso lo hizo R113 en la ronda 86—: cambia
> **cuántas células se consultan**. Este documento deja escrito qué numerador se usa y por qué no se
> toca ahora, para que el cambio de esta ronda no se confunda con un cambio de instrumento.

## 1 · Qué cuenta el numerador

Una tarea se cuenta como **resuelta** si la nota del juez sobre la respuesta compuesta alcanza
**0,70**. La composición es `sintesis_por_tipo`, no `seleccion`.

| método | qué devuelve | resueltas (banco 1, `k = 3`) |
| --- | --- | ---: |
| `seleccion` | la respuesta de la célula que declara más confianza | 41 |
| **`sintesis_por_tipo`** | la respuesta construida por la regla de la categoría | **43** |

Dos tareas de diferencia, y son las mismas dos que mueven el eje de capacidad (§4 de
`capacidad-solo-tejido-v90.md`).

## 2 · Por qué `sintesis_por_tipo` y no `seleccion`

Porque `sintesis_por_tipo` **no llama a ningún modelo**. Su coste en tokens es **cero** y por eso el
denominador no se mueve al cambiar de método: el tejido compone con lo que ya tiene. `seleccion`
tampoco gasta tokens extra, pero elige peor.

La ronda 86 lo recableó con un ADR (R113) y midió el efecto. **Este documento no lo re-mide**: lo
cita.

## 3 · Lo que esta fase NO cambia del numerador

| | |
| --- | --- |
| método de composición | **`sintesis_por_tipo`**, igual que en la ronda 86 |
| juez | **`puntuar_una` con la calibración de la confianza**, igual que en la ronda 86 |
| umbral | **0,70** |
| banco | `ciego-1-v82.json`, el mismo sello |
| **lo único que cambia** | **cuántas células se consultan: 3 → 2** |

Un cambio a la vez. Si se movieran el juez y el tamaño juntos, la cifra no diría cuál la movió
(R138), y la fase 2 ya midió que los dos jueces **no coinciden** (κ = 0,0149, acuerdo 32/140).

## 4 · El numerador no se mueve al pasar de 3 a 2 células

| `k` | resueltas por síntesis |
| ---: | ---: |
| 1 | 37 |
| **2** | **43** |
| 3 | 43 |
| 6 | 45 |

De `k = 2` a `k = 3` el numerador es **idéntico**. La tercera célula no añade ni una tarea resuelta en
este banco, y sí añade 2 674 tokens.

**Consecuencia, y es la que hay que decir en voz alta:** la subida del eje **no viene de resolver
más**, viene de **gastar menos** resolviendo lo mismo. El `de_donde_viene_la_subida` del artefacto lo
publica con `resueltas_delta: 0`.

## 5 · Lo que este documento no afirma

- **No afirma** que el numerador sea el mejor posible. `k = 6` resuelve **dos** tareas más (45) y
  cuesta cuatro veces más tokens.
- **No re-mide** el efecto de R113. Si alguien quiere esa cifra, está en
  `eje-cobertura-v86.json` y en su ADR.
- **No cambia el juez** a `puntuar_tanda`, que es el vigente para `calidad_del_banco`. Hacerlo sería
  un cambio de instrumento con su propio ADR (R138) y esta ronda no lo pide.

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py
```

El campo `curva_por_tamano` del artefacto lleva las cuatro columnas de la tabla del §4.
