# Prompt 67 · T30 — Veredicto del objetivo: ninguna vía cumple

> La Regla 17 es la primera condición de release del proyecto que **puede fallar por mérito**.
> `v4.0.0` sólo se emite si se cumple una de las tres vías. Aquí se aplica, y no se cumple ninguna.

## 1 · La tabla del veredicto

| vía | objetivo | resultado medido | ¿cumple? |
| --- | --- | --- | :-: |
| **A** | `score ≥ 0,6009` **con** `tokens ≤ 14,8` | 0,6009 se alcanza, pero el mínimo de tokens con ese score es **21,5**; y con 14,779 tokens el score es **0,5711** | **no** |
| **A (débil)** | `tokens ≤ 20,2` con `score ≥ 0,6009` | con 20,8 tokens el score es **0,6008** — milésima por debajo; con 20,2 tokens, **0,5952** | **no** |
| **B** | `score ≥ 0,5645` con `p50 ≤ 1430 ms` | **tejido funcionando** (11 comprobaciones, +0,5 ms de overhead) pero **sin medir inferencia**: exige dos backends reales | **no** |
| **C** | `uname -a` de ≥2 placas | **no ejecutado**: no hay placas | **no** |
| **Regla 17 (b)** | `score ≥ 0,5645` con `tokens ≤ 11,8` y `p50 ≤ 2859` | score **0,5652** ✓, p50 **2859,1** ✓, tokens **11,7714** frente a 11,7571 — falla por **0,0143** | **no** |

## 2 · La decisión

**No hay `v4.0.0`.** Se emite **`v3.9.1`** con lo conseguido y el objetivo pendiente, exactamente como
la Regla 17 manda. La `v3.9.1` no es un parche de la `v3.9.0` por comodidad: es el release en el que
**la vía B deja de estar sin intentar** y en el que el gap de 0,0143 tokens deja de atribuirse a la
causa equivocada.

Y conviene decir por qué la decisión es incómoda y correcta a la vez: `v3.9.0` sugiere «la versión
estable que cerraba la `v3.9`», y ese release no existe —la `v3.9.0-rc2` es un candidato con la tesis
falsada—. Pero la alternativa sería etiquetar `v4.0.0` un release en el que **ninguna de las tres
vías se cumple**, que es lo que la Regla 17 se escribió para impedir. Se emite `v3.9.0` y su CHANGELOG
dice lo que es: el primer release cuya tesis está falsada **y publicada como falsada**.

## 3 · Las dos falsaciones nuevas, que valen más que un release

### 3.1 La cascada no se puede abaratar bajando la fracción verificada

El barrido de `metrica_29` es **monótono**: no hay un punto escondido. El score crece con la fracción
verificada porque verificar más no puede quitar aciertos, y el punto que da 0,6009 **ya cuesta 21,5
tokens**. Abaratar exige una señal con más AUC que la confianza (0,767), no una regla mejor.

Es la tercera vez que el proyecto cierra una línea por la vía de «la señal no está», y la primera con
la forma exacta del problema escrita en una tabla.

### 3.2 La tesis falla por catorce milésimas de token

En la fracción 0,02 la cascada da **0,5652** de score —gana— con **11,7714** tokens frente a 11,7571
de la constante. Falla por **0,0143**. Y no es mala suerte: `coste_de_la_cascada` **suma todos los
intentos**, así que verificar aunque sea **una** tarea pone los tokens por encima. La condición de
coste de la tesis es imposible para una cascada **por construcción**.

Ese número es más útil que un release: dice que el problema no es de calibración, ni de umbral, ni de
regla. Es aritmética.

**Y no es de contabilidad**, que es lo que el prompt 68 proponía atacar. `coste_de_la_cascada` suma
todos los intentos porque **esos intentos se hacen**; restar la respuesta barata no es una medición
más justa, es dejar de contar una llamada que consumió cómputo. La comprobación está en
[`prompt68-baseline.md`](prompt68-baseline.md) §3: el criterio propuesto (`Δ ≤ 11,757`) se cumple
**hasta en la fila de 21,5 tokens**, así que no discrimina nada. Con la misma unidad (`Δ ≤ 0`) falla
en las cinco filas.

## 4 · Lo que sí se ha movido

| pieza | antes | ahora |
| --- | --- | --- |
| línea de routing | abierta, «probemos otro» | **cerrada con ADR y con un test que falla si se reabre** |
| estrategia de la `v4` | no existía | `docs/architecture/v4-strategy.md`, tres vías con umbral |
| papers | repartidos en 4 ficheros | **índice maestro de 32**, con estado por paper |
| cascada | un punto (0,6009 / 21,2) | **frontera completa de 50 puntos** |
| métrica del release | ambigua (`metrica_27` vs `metrica_28`) | `metrica_29`, con las tres condiciones |
| `PoliticaDeReparto` | convención en un prompt | **guard que falla si aparece una tercera política** |

## 5 · Lo que este veredicto NO dice

- **No dice que la cascada sirva para producción.** Sigue en el arnés, no en `ingress`. Llevarla al
  binario exige que el nodo reintente con otra célula, y eso cambia el contrato de
  `calidad_para_el_registro` (que decide **antes** de enviar). Es un ticket propio, no una línea.
- **No dice que la vía B sea imposible.** Dice que no se ha medido. Dos procesos locales con
  `--listen` distintos serían dos nodos reales y no se han intentado en esta sesión.
- **No dice que la vía C esté cerrada.** Dice que no hay placas. La ruta de cross-compile sí se puede
  intentar sin comprar nada, y su resultado está abajo.

## 6 · Lo que haría falta para la próxima `v4.0.0`

| condición | quién la desbloquea | coste |
| --- | --- | --- |
| señal con AUC > 0,85 antes de generar | investigación; una candidata de tres ya cayó | alto |
| dos nodos reales (dos procesos) | **nadie: es trabajo, no dinero** | ~1 sesión |
| presupuesto de placa | ~$360 (Jetson + Radxa + cables) | dinero |

La del medio es la que debería ir primero: **la vía B no necesita dinero, necesita un ticket que se
haya intentado**.
