# Reparto por utilidad: calidad frente a coste, en lugar de «la más barata que cumple»

> Ticket 1 del prompt 49. Implementación: `crates/core/mesh-router/src/expert_profile.rs`
> (`UtilityConfig`, `calidad_ponderada`, `utility_matching`) y 15 tests en
> `src/expert_profile/tests_utilidad.rs`.
>
> El prompt 48 midió que con **cinco células heterogéneas** el reparto sigue eligiendo **una**: el 3B
> dobla la calidad en razonamiento y no se elige ni una vez. La causa se localizó en el umbral de
> `Requisitos::estimar`, donde medir 0,40 y medir 0,80 cumplen igual.

## 1. Una precisión sobre dónde está el umbral

El ticket sitúa el umbral en `shortfall_matching` con `≥ 0.40`. **No es allí**: `shortfall_matching`
no tiene ningún umbral propio; recibe los requisitos y elige la más barata que los cumple. El 0,40
está en `Requisitos::estimar`, que es el que **estima** cuánto exige una tarea leyendo su enunciado.

La diferencia importa para no romper lo que funciona: `shortfall_matching` responde «¿puede esta
célula con la tarea?», y cambiarle el contrato a «¿cuánto da por lo que cuesta?» lo dejaría sin
responder la primera pregunta. Por eso el reparto por utilidad es una **función nueva**, no una
modificación de la existente, y las dos conviven con contratos distintos.

## 2. La fórmula

```text
calidad_ponderada  = Σ(peso_d · calidad_d) / Σ(peso_d)      peso_d = mínimo exigido en d
coste_normalizado  = (coste_max − coste) / (coste_max − coste_min)    1.0 = la más barata
puntuacion         = quality_weight · calidad + (1 − quality_weight) · coste_normalizado
```

**La calidad se pondera por los requisitos, no se promedia a secas.** Un especialista en código no
puede quedar castigado por no razonar en una tarea de código: es exactamente el error que
`shortfall_matching` existe para no cometer, y no se reintroduce por la puerta de atrás.

**Las dimensiones que la tarea no exige pesan cero.** Es deliberado. Meterlas «por prudencia»
volvería a penalizar la especialización.

## 3. El hallazgo: `quality_weight = 0,7` **no basta**

El ticket propone peso 0,70 y suelo 0,30. Medido sobre los números reales del experimento:

```text
candidatas: qwen2.5-0.5b (calidad 0,40, 1 997 ms)   qwen2.5-3b (calidad 0,80, 2 867 ms)

normalización min-max sobre DOS candidatas:
  qwen2.5-0.5b  coste_normalizado = 1,0
  qwen2.5-3b    coste_normalizado = 0,0

puntuación con w = 0,70:
  qwen2.5-0.5b  0,70 · 0,40 + 0,30 · 1,0 = 0,580
  qwen2.5-3b    0,70 · 0,80 + 0,30 · 0,0 = 0,560   <- PIERDE por 0,02
```

**El cruce está en `w = 0,714`, no en 0,70.** Con dos candidatas, la normalización min-max da al coste
el rango completo (de 0 a 1), así que el término de coste pesa todo lo que puede pesar y doblar la
calidad no compensa un 44 % más de latencia.

La consecuencia práctica, que el documento de emergencia recoge: **con la configuración por omisión
del ticket, la utilidad tampoco cambia esta elección.** Se ha dejado fijado en un test
(`la_utilidad_distingue_donde_el_umbral_no_y_el_cruce_esta_medido`) para que nadie lea la tabla de
`emergence-v3.md` creyendo que el 0,70 bastaba.

### Y una propiedad de la normalización que hay que declarar

Al normalizar **contra el conjunto de candidatas de cada tarea**, añadir una célula muy cara hace
parecer más baratas a todas las demás y puede cambiar la elección sin que ningún perfil cambie. Es una
propiedad del método, no un fallo, y se documenta porque un número que cambia de significado al
cambiar el catálogo tiene que decirlo.

Con **una sola candidata** el coste normalizado es 1,0 por construcción (es a la vez la más barata y
la más cara), y el reparto decide por calidad. También se comprueba.

## 4. Los invariantes del ticket, verificados

| Peso | Esperado por el ticket | Resultado |
| --- | --- | --- |
| 0,8 | elige la de 0,80 | ✅ (0,64 frente a 0,52) |
| 0,2 | elige la de 0,40 | ✅ (0,88 frente a 0,16) |
| 0,0 | sólo coste | ✅ elige la más barata de las tres |
| 1,0 | sólo calidad | ✅ elige la mejor sin mirar el coste |

Y las condiciones de borde: suelo que rechaza y dice por qué, todas bajo el suelo devuelve `None`, una
sola candidata, costes idénticos, empate resuelto por identificador, configuración fuera de rango
rechazada, perfil sin las dimensiones pedidas no se puntúa.

## 5. Un defecto propio, encontrado por los tests

La primera versión calculaba la puntuación, elegía el máximo y **luego** desempataba por
identificador. El desempate cambiaba el índice pero los valores publicados (`calidad`,
`coste_normalizado`) seguían siendo los del índice anterior. Se detectó porque seis tests comparaban
la calidad de la célula elegida y no cuadraba.

Se corrigió separando el cálculo del uso: las puntuaciones se guardan en un vector y el desempate
selecciona **una entrada** de ese vector, con sus valores. El código que calcula y el que publica ya no
pueden discrepar.

Y un segundo error, éste en los tests: seis fallaban con tolerancia `1e-9` porque los perfiles son
`f32` y al pasar a `f64` arrastran ~1e-8. **La tolerancia estaba mal, no el código**, y la corrección
fue en el test con una nota que lo explica.

## 6. Lo que estos números no dicen

1. **No miden calidad real por tarea**, sólo la calidad del **perfil**, que es una media de cinco
   tareas por dimensión. Un perfil que dice 0,80 puede fallar la tarea concreta.
2. **El coste es latencia**, con la VRAM a cero porque las células corren en CPU. Con VRAM real el 3B
   sería aún más caro y el cruce subiría de 0,714.
3. **`min_quality` se aplica a la calidad ponderada**, no a cada dimensión. Una célula puede pasar el
   suelo global y fallar una dimensión concreta; es la diferencia de contrato con
   `shortfall_matching`, y está escrita.
4. **El peso 0,7 no está validado como óptimo.** Es el que propuso el ticket y se publica medido; qué
   peso conviene depende del catálogo, y con la normalización por conjunto esa dependencia es real.
