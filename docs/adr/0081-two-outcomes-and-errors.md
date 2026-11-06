# ADR 0081 · Dos resultados honestos (R59) y los tres errores de estimación (R60)

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** R59 y R60 del prompt 76.
- **Dos cosas en un ADR porque son la misma:** la honestidad de publicar un resultado que puede ser
  negativo, y la honestidad de publicar los errores propios.

## Parte 1 · R59 · Solo hay dos resultados

Al cerrar la fase 4, `collective-intelligence-v76.md` publica **una** de estas dos cosas:

| resultado | qué se publica | release |
| --- | --- | --- |
| el tejido resuelve **más** tareas compuestas que la mejor célula, `p < 0,05` sobre ≥20 tareas | la cifra, el test y la traza `roles_activados` por tarea. **Inteligencia colectiva demostrada por primera vez** | **`v4.2.0`** |
| el tejido resuelve **igual o menos** | la cifra, el test y **el cuello concreto** (pool, coordinación o banco), más un ADR con propuesta | **`v4.1.1`** |

**No hay tercera opción.** En concreto, **no valen** estas salidas que ya se usaron en rondas
anteriores y que este ADR prohíbe:

| salida prohibida | por qué está prohibida |
| --- | --- |
| «está en la frontera de Pareto» | verdad, pero puede convivir con cobertura **cero**. Ocurrió en el prompt 75 |
| «mantiene la fiabilidad al escalar» | mide que no empeora, no que componga |
| «empata en la media» | la media oculta el caso que importa: tareas que solo resuelve el tejido |
| «mejora en 3 de 7 dimensiones» | es el resultado de A/B/C estático; no dice nada de la emergencia |

**Por qué esta dureza:** el proyecto lleva siete rondas publicando cifras verdaderas que se leían como
victoria. La frontera de Pareto, la fiabilidad escalable y el reparto por dimensiones eran todas
correctas **y ninguna respondía a la pregunta del proyecto**. Esta regla obliga a que la respuesta sea
**sí** o **no**.

## Parte 2 · R60 · Los tres errores del prompt 75, y qué regla sale de cada uno

### Error 1 · Estimación de capacidad calculada a mano

**Qué pasó:** el análisis de mitad de ronda valoró el transporte Bluetooth en **+0,0070 puntos** de
capacidad. Aportó **+1,40**. Factor de error: **200×**.

**Causa, y es doble:** se calculó `0,1 × 0,07 = 0,007` y se leyó como **puntos** cuando era
**fracción** (0,70 puntos); y se contó un quinto del ítem cuando el salto fue de dos quintos
(0,600 → 0,800, porque entraron dos transportes de cinco).

**Consecuencia:** con la cifra buena, la decisión de release habría sido `v4.1.0` desde el principio en
vez de corregirse a mitad de ronda.

> **Regla derivada (R60.1):** la cifra de capacidad la produce `compute-capacity.py`. Una estimación
> escrita a mano **no es una cifra** y no se publica como tal. Si se publica una previsión, se marca
> como previsión y se corrige al medir, como se hizo.

### Error 2 · Un motivo de bloqueo falso

**Qué pasó:** el bloque 3 del ADR 0075 declaró el transporte Bluetooth `propuesta_con_ADR` con este
motivo:

> «una pila GATT (o `bluer` con adaptador); sin adaptador el código no se puede ejecutar y sería un
> stub»

**El mismo ADR, dos bloques antes, había implementado el transporte móvil sin módem.** Dos varas para
la misma situación, y la que se aplicó al Bluetooth servía para no trabajar. Al escribirlo, costó 11 h
y aportó +1,40 puntos.

> **Regla derivada (R60.2):** un bloque de código **no** se puede declarar bloqueado por falta de
> hardware si hay otro bloque **del mismo tipo** que se cerró sin él. Antes de escribir «bloqueado» hay
> que leer los bloques vecinos del mismo documento.

### Error 3 · Un veredicto copiando un campo desactualizado

**Qué pasó:** el instrumento de A/B/C publicaba «3 de 7 categorías con nicho» porque leía
`categorias_con_nicho` del perfil. Ese campo cuenta las categorías cuyo IC95 excluye el cero, y **no**
aplica la corrección por comparaciones múltiples. El recuento correcto tras Holm es **2**.

> **Regla derivada (R60.3):** un veredicto se **deriva de un cálculo del instrumento** en el momento de
> emitirlo, no de un campo que otro fichero escribió en otro momento. Si el cálculo no está en el
> instrumento, se añade allí.

## Verificación

```bash
python scripts/check-rules.py --solo-veredicto    # R59
python scripts/check-rules.py --solo-estimaciones # R60
```

| check | falla si |
| --- | --- |
| `--solo-veredicto` | `collective-intelligence-v76.md` no declara `sí` o `no` explícito |
| `--solo-estimaciones` | un ticket con estimación no declara `fuente_del_estimado=<comando>` |

## Lo que este ADR cambia en la práctica

**Nada de lo que se mide.** Cambia **qué se considera un resultado**: una cifra sola no lo es; hace
falta la cifra, el test y la respuesta a la pregunta que se hizo. Las tres salidas prohibidas de la
parte 1 eran cifras verdaderas rodeadas de una pregunta que no respondían.
