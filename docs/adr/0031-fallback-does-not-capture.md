# ADR 0031 · El fallback no resta, y no captura: el límite está en el juez

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **margen de +0,1240** sobre la constante. El margen real es **+0,0509**, porque la constante correcta es `qwen2.5-3b` y no `llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`.
>
> `docs/adr/0031-fallback-does-not-capture.md`


- **Estado:** aceptado
- **Fecha:** 2026-10-31
- **Sustituye a:** nada. Desarrolla el ADR 0029.
- **Número:** 0031. El **0030** lo ocupa otra línea de trabajo (célula pesada, bloqueada por hardware).

---

## Contexto

La v3.6.2 midió que el router restaba: **0,4926** frente a **0,5918** de la mejor célula constante,
con intervalo de confianza de la diferencia emparejada `[+0,0496, +0,1504]` y `p = 0,0001`. El oráculo
marcaba un margen de **+0,1240**.

La v3.7.0 se propuso dos objetivos, en este orden: **primero dejar de restar, después capturar parte
del margen**.

## Lo que se construyó

`PoliticaDeRepartoConFallback` (`crates/core/mesh-router/src/fallback_policy.rs`): empieza en la mejor
célula y sólo se aparta si una tabla de desvíos tiene evidencia medida. Con la tabla vacía **es la
constante al bit**, y eso es un test con `assert_eq!`, no una promesa.

Más el **gate de no-regresión** (puerta 19 de `verify.sh`), que falla con «ROUTER REGRESIVO» si la
política rinde más de un punto por debajo de la constante. Su lógica de detección se prueba con el caso
real de la v3.6.2 (0,4926 contra 0,5918), así que el gate **se ha visto fallar**.

## Decisiones

**1. La política primaria sigue siendo la célula constante.**

No porque el fallback reste, sino porque **no captura**. Medido:

| Política | score (validación cruzada) |
| --- | --- |
| Constante | **0,5918** |
| Tabla binaria (Beta > 0,90) | 0,5918 (**0 desvíos**) |
| Tabla Clopper–Pearson | 0,5918 (**0 desvíos**) |
| Tabla delta con IC | 0,5918 (**0 desvíos**) |
| Disparador por confianza | 0,5918 (**0 desvíos**) |
| **Síntesis disparador + dimensión** | **0,5843** (−6,0 % del margen) |

**`%_margen_capturado = 0,0 %`.** La mejor política que se movió restó.

**2. `utility_matching` NO se marca `#[deprecated]`.**

El ticket 8 lo condicionaba a que el fallback capturara margen. No lo captura, así que la condición no
se cumple y el código se queda como está. Marcarlo deprecado sin sustituto sería dejar el organismo
sin ninguna política de reparto y con una advertencia que nadie puede resolver.

**3. El fallback se queda en el árbol como experimental.**

Es la pieza que hace **imposible** volver a introducir un router que resta: si alguien cambia la
política por defecto y rinde por debajo, la puerta 19 lo dice antes del tag. Eso ya es valor aunque el
número sea cero.

**4. Por qué no captura, y esto es lo importante.**

El diagnóstico del prompt 54 localizó el margen y descartó tres explicaciones:

- **No es la clave de la tabla.** Por dimensión, el mejor delta es +0,0228 (código) y +0,0417
  (depuración) sobre 19–20 tareas: el intervalo cubre el cero. El margen no se reparte por categoría,
  se concentra en **38 tareas con margen medio 0,4569**.
- **No es el disparador.** La confianza del defecto sí separa (media 0,7589 donde hay margen frente a
  0,8234 donde no), pero los rangos intercuartílicos se solapan casi por completo. Con la alternativa
  **oráculo** y el 40 % de presupuesto de desvíos, el techo es 47,7 % del margen: la ordenación aporta
  poco más que el azar.
- **No es la elección de alternativa.** La síntesis, que elige por dimensión con evidencia medida,
  desvía en 22 tareas y pierde 0,0075.

Lo que queda es el **juez**. La puntuación es contención de palabras clave: una respuesta más larga
tiene más palabras clave *y* más confianza, así que la señal que debería identificar el error mide
verborrea, y la calidad se mide con la misma vara que premia la verborrea. **Con este instrumento, la
política y la señal no son separables de su ruido.**

## Consecuencia

| Qué | Estado |
| --- | --- |
| Política primaria | Célula constante (`llama-3.2-3b`), 0,5918 |
| `PoliticaDeRepartoConFallback` | Disponible, con validación cruzada y gate |
| `utility_matching` | Sin cambios, sin deprecar |
| `CascadaClopperPearson` | Disponible desde la v3.6.2, no cableada al fallback por falta de desvíos |
| Gate del router | **Activo** (puerta 19), probado contra el caso regresivo real |

## Condición de reapertura

Se reabre cuando ocurra **cualquiera** de estas cosas, y la primera es la que manda:

1. **El juez deja de ser contención de palabras clave.** Es el bloqueo medido: con un juez que no
   premie la longitud, la confianza y la calidad dejan de compartir la fuente de sesgo, y las señales
   del prompt 54 vuelven a ser medibles con honestidad.
2. **Se añaden ≥ 2 células con perfiles divergentes.** Con seis células que empatan en 96 de 140
   tareas, el margen disponible está limitado por el roster.
3. **Aparece una señal distinta de la confianza** (por ejemplo, verificación de la respuesta por una
   segunda célula) que identifique las 38 tareas con margen sin depender del juez.

## Lo que este ADR se niega a decir

- **No dice que el fallback fracasara.** Cumplió su objetivo primero —no restar— al bit, y el segundo
  objetivo no era alcanzable con este juez. Las dos cosas se publican.
- **No dice que el margen sea inalcanzable en general.** Dice que con 6 células, este juez y estas
  señales da **0,0 %**. La cota de 47,7 % con alternativa oráculo muestra que hay algo que capturar y
  que la falta está en la información disponible, no en la existencia del margen.
- **No convierte la ausencia de señal en ausencia de problema.** El router sigue en 0,4926 y sigue sin
  desplegarse; lo que cambia es que ahora hay una puerta que impide que vuelva a pasar en silencio.
