# ADR 0157 · Cada eje declara su resolución, y no se afirma nada por debajo

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R126, R73, R59

## Contexto

La ronda 87 movió el eje de capacidad **0,42 puntos** y el documento lo publicó como el acto 2 de la
bajada. El dato que faltaba:

| | valor |
| --- | ---: |
| tejido gana solo | **3 de 8** |
| p bilateral | **0,7266** |
| p mínimo alcanzable con n=8 | **0,0352** (7 de 8) |

Con **ocho** tareas discordantes, la única forma de alcanzar significación es que el tejido gane
**7 de 8**. Cualquier resultado por debajo es indistinguible de cero. El eje movió 0,42 puntos y su
instrumento **no puede distinguir 0,42 de 0**.

Nadie lo sabía porque ningún eje declara su paso mínimo. Se publicó «capacidad 0,4444 → 0,3750» como
si fuera una medición, y es una descripción.

Es la lección del [ADR 0097](0097-latency-resolution-ceiling.md) —Δ mínima detectable 30,4 ms,
declarada antes de prometer mejoras de velocidad— sin aplicar a los ejes. Un instrumento sin
resolución declarada no mide: solo describe.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · declarar la resolución en el documento, a mano | se desincroniza del artefacto en la primera medición |
| **B** · subir n hasta que todo sea significativo | el banco es el que es; fabricar tareas para alcanzar n es el defecto de la ronda 79 (el banco crecía) |
| **C** · **cada artefacto de eje declara `resolucion` y `pasos_significativos`, y la fórmula publica la suma** | **elegida** |

## La decisión

1. **Cada artefacto de eje declara**:
   - `resolucion` = cuántos puntos de capacidad mueve **un paso mínimo** de su magnitud
     (`Δestado × peso × 100`);
   - `pasos_significativos` = cuántos pasos hacen falta para `p < 0,05` con su N.
2. **Se publica la suma** de las resoluciones de los ejes que entran en la fórmula.
3. **Ninguna afirmación de movimiento por debajo de la resolución.** Un eje con `resolucion = 0,75`
   no puede afirmar una mejora de 0,4 puntos: la afirmación es «no medible con este eje».
4. **Si `suma_resoluciones < umbral_R38`**, se declara que R38 **no es alcanzable con un paso de cada
   eje** y se nombra el ítem por el que se pretende llegar.

### La trampa que este ADR encontró mientras se escribía

El primer cálculo de la resolución tomó **1/N del banco** para los tres ejes. Es correcto para dos y
falso para uno:

| eje | fórmula | Δestado de un paso | ¿es 1/N? |
| --- | --- | --- | --- |
| capacidad | `solo_tejido / (solo_tejido + solo_router)` | `1/N` | **sí**: el denominador es N |
| cobertura | `tejido / router` (razón entre magnitudes) | `estado/N` | **no**: la razón escala |
| versatilidad | `ganadas / 2` | `1/2` | **no**: el denominador es constante |

Con `1/N` para cobertura salía **0,093** y la suma **1,84**. Con `estado/N` sale **0,041** y la suma
**1,79**. La diferencia no es cosmética: es la diferencia entre «un paso de cobertura vale 0,09» y
«vale 0,04», o sea entre creer que 11 pasos de cobertura pagan R38 y que hacen falta 24.

**Un eje cuyo estado es una razón no se mueve 1/N por paso.** Queda escrito en el ADR porque el error
ocurrió **escribiendo el ADR que lo prohíbe**.

## La aritmética, que es la conclusión

| eje | resolución |
| --- | ---: |
| capacidad | **0,7500** |
| cobertura | **0,0410** |
| versatilidad | **1,0000** |
| **suma** | **1,7910** |

$$\sum = 1{,}79 < 2{,}00 = \text{R38}$$

**R38 no se paga con un paso de cada eje.** Hacen falta dos pasos acumulados, o un ítem que no sea un
eje. Decirlo ahora evita que la ronda 89 prometa un +2 que el instrumento no puede entregar.

Y el techo, si los tres llegaran a 1,0: **+7,99 puntos**. R38 **sí** es alcanzable con los ejes —pero
subiendo los tres a la vez, no dando un paso en cada uno.

## Consecuencias

- `docs/operations/resolucion-ejes-v88.md` con `Δestado | peso | puntos por paso | pasos para p<0,05`
  y **la suma**.
- `check-rules.py --solo-resolucion-eje` (paso 104) comprueba que los artefactos de eje declaran
  `resolucion`, que la suma publicada cuadra con la de los artefactos, y que **ninguna afirmación del
  documento de manifestación está por debajo de la resolución de su eje**.
- El eje de capacidad queda con una frase obligatoria en cada cifra que lo use: **«no medible con
  este eje: 3 de 8, p = 0,7266»**.

## Lo que este ADR no hace

No arregla el eje: **declara que no puede probar lo que mueve**. Arreglarlo exige más tareas
discordantes en el banco ciego, que es trabajo de otra ronda y con su propio ADR. Lo que cambia hoy
es que la cifra deja de presentarse como demostración.
