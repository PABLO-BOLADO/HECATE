# Fase 7 · la deuda del traspaso · cierre de T67–T76

**Ronda 95 · 10 tickets · 0 generaciones.**

La fase cierra la deuda que la ronda 94 dejó traspasada: el techo publicado con una cifra que ya no
era la canónica, los dos ítems nombrados para el minor, el hueco de la calibración, las etiquetas
humanas que faltan, y las palancas medidas y no cableadas.

**El hallazgo de la fase, y es incómodo:** los **dos ítems nombrados para el minor tienen la fuente
retirada**. La ronda 94 los eligió mirando el margen, y el margen se calcula con un estado que sale
de un artefacto cuya fuente ya estaba retirada entonces.

## 1 · T67 · `check-constancia.py` sobre la ronda 94

```
constancia en verde: 10 fases, 86 tickets, cerradas [0, 1, 2, 3, 4, 5, 6], siguiente 7
```

Las diez fases de la ronda 95 están declaradas, los 86 tickets existen y las siete cerradas tienen
su sha y sus horas en el libro de obra. **El plan de la ronda 94 se cumplió entero**: ninguna fase
quedó sin cerrar y ninguna se declaró cerrada sin estarlo.

## 2 · T68 · El contador de reglas como test permanente

| qué | valor |
| --- | ---: |
| banderas `--solo-*` en el registro | **114** |
| comprobaciones que ejecutan | **114** |
| `regla_con_hueco` en `verify.sh` | **46** |
| colisiones | **0** |

`scripts/cuenta-reglas.py` comprueba que cada bandera ejecuta **su propia** comprobación. Es un test
permanente porque se ejecuta en cada puerta, no una foto de esta ronda: si dos banderas apuntan a la
misma función, o una bandera no ejecuta nada, se ve en el acto.

**Las tres cifras viajan juntas y no son la misma:** 114 banderas, 114 comprobaciones y 46 pasos con
hueco. Un paso `regla_con_hueco` puede ejecutar una bandera; una bandera puede no tener paso propio
porque otra la cubre. Confundirlas es cómo se publica «114 reglas» cuando la puerta corre 46.

## 3 · T69 · El techo, reconciliado con la cifra canónica

| qué | valor |
| --- | ---: |
| capacidad vigente | **69,27** |
| techo (`100 − capacidad`) | **30,73** |
| margen bruto (suma de los 25 ítems) | **30,7335** |
| margen que no se puede cobrar | **10,3333** |
| **margen alcanzable** | **20,4002** |

**El margen bruto y el techo coinciden por construcción** (`coincide_por_construccion: true`): la
suma de los márgenes por peso es exactamente lo que falta para 100.

### La reconciliación: `techo-v94.md` publicó una cifra que ya no era la canónica

| qué | valor |
| --- | ---: |
| capacidad que publicó | **68,61** |
| capacidad canónica al cerrar la ronda 94 | **68,52** |
| **desfase** | **0,09** |
| techo que publicó | 31,39 |
| **techo verdadero de la ronda 94** | **31,48** |

Se escribió en la **fase 7** de la ronda 94; la **fase 8** retiró `tareas_compuestas_resueltas` y la
cifra bajó 0,09. **El documento no se reescribe** (es fechado): se marca
`superado_por: docs/operations/techo-v95.md` y el desfase queda declarado en su cabecera.

### El techo baja, por primera vez en cuatro rondas

$$\text{techo}_{95} = 100 - 69{,}27 = 30{,}73 \qquad \Delta = -0{,}66$$

**Y baja por una medición completa, no por un cableado nuevo.** De los 0,66, **0,09 son la
corrección del desfase** (31,39 → 31,48) y **0,57 son progreso real** (31,48 → 30,73).

## 4 · T70 y T71 · Los dos ítems nombrados del minor, y su hallazgo

| ítem | peso | estado | margen | `fuente_retirada` | ¿puede el solo? |
| --- | ---: | ---: | ---: | :---: | :---: |
| `tokens_por_tarea` | 0,03 | 0,3803 | **1,8590** | **sí** (ADR 0097) | **no** |
| `calidad_del_banco` | 0,04 | 0,5082 | **1,9672** | **sí** (R84/R96) | **no** |
| | | **suma** | **3,8262** | | |

**Los dos suman 3,8262 y lo que falta para 70,92 es 1,65.** La aritmética dice que llegarían. **Y la
aritmética no basta.**

`fuente_retirada: true` significa que **el margen existe en la fórmula pero no en el instrumento**:

- `tokens_por_tarea` — su artefacto dice «NO repetida»: otro pool, otra política y otro juez.
- `calidad_del_banco` — el juez vigente tiene tres componentes y este mide coseno, que es acuerdo y
  no corrección.

> **Nombrar un ítem para el minor sin comprobar que su fuente sigue viva es la deuda del traspaso.**
> La ronda 94 los nombró mirando el margen, y el margen se calcula con un peso y un estado; el estado
> sale de un artefacto cuya fuente ya estaba retirada entonces. **No es un error de cálculo: es no
> haber abierto el artefacto.**

### Lo que sí puede solo, y no está bloqueado por hardware

| ítem | margen | estado hoy | estado que necesitaría para +1,65 |
| --- | ---: | ---: | ---: |
| `capacidad_solo_tejido` | **3,0000** | 0,5000 | **0,7750** |
| `tareas_compuestas_resueltas` | **3,9836** | 0,0041 | **0,4166** |

El segundo es el que la ronda 94 nombró como «la palanca del minor» y **R10 no aplica**: no está
bloqueado por hardware. Su condición **sí** exige una rampa ejecutada, y por eso T76 la deja
`propuesta_con_ADR` en vez de escribirla con el margen (R162).

## 5 · T72 · El hueco de la calibración, con su precio

| qué | valor |
| --- | ---: |
| peso del ítem | 0,04 |
| estado | 0,6701 |
| margen | 1,3196 |
| **cota del hueco en la fórmula** | **0,2** |
| **cota del hueco en puntos** | **0,8** |

$$\text{cota} = 0{,}2 \times 0{,}04 \times 100 = \mathbf{0{,}8} \text{ puntos}$$

**Es una cota y no un número, y la diferencia importa:** la cota es el **máximo** que puede mover el
término ausente (si su valor medido fuera 1,0 y el repartido 0,0). **Sin medir la calibración no se
sabe el signo del error.** Cerrarlo exige una rampa, no un cableado: queda `propuesta_con_ADR` con
su comando literal (R124).

## 6 · T73 · Las etiquetas humanas que faltan

| hoja | filas | etiquetadas | firmadas |
| --- | ---: | ---: | ---: |
| `hoja-ciega-creatividad-v95.json` | **20** | **0** | **0** |

`sHA256` de las filas: `a1ff3099…`. El ingestor rechaza las 20:

```
HOJA NO ACEPTABLE
  - 20 fila(s) sin etiqueta valida (x01, x02, …): una cobertura a medias no es una cobertura
  - 20 fila(s) sin persona (x01, x02, …): la etiqueta humana no la pone el sistema (R125)
```

**No se rellena** (R124, R125). La hoja está emitida, sellada y esperando a una persona. Lo que sí se
cuenta es el precio de no tenerla: `creatividad` es la categoría con la nota más baja (**0,2190**) y
su eje de cobertura sigue midiendo lo mismo sin etiqueta humana que lo contraste.

## 7 · T74 · `audit-tickets.py`: cero huérfanos y el backlog

| estado | tickets |
| --- | ---: |
| cerrado | **92** |
| falsado | **10** |
| `eliminado_con_ADR` | **45** |
| abierto con dueño | **8** |
| **huérfano** | **0** |
| **total** | **155** |

**Cero huérfanos (R29) y 7 abiertos de los 15 posibles (R25).** Cada ticket tiene su orden de shell
que lo respalda; un ticket huérfano es un ticket que no existe.

## 8 · T75 · `examples/palancas-v95.json` (R150/R151)

| id | qué | estado | puntos |
| --- | --- | --- | ---: |
| **V95-1** | el formato F3 sobre las 140 | medida y no cableada | **−0,219340** |
| **V95-2** | el eje de capacidad con el banco entero | **cableada** | **+0,75** |
| **V95-3** | las 20 etiquetas humanas de `creatividad` | medida y no cableada | — |
| **V95-4** | el hueco de la calibración | medida y no cableada | — |

- **V95-1 no se cablea porque su neto es negativo** (R164), y el bloqueo lo sujeta un test.
- **V95-3 no se puede cablear porque la etiqueta la pone una persona** (R125).
- **V95-4 no es un cableado: es una medición que falta.**
- **V95-2 se cableó** y es lo único que movió la cifra esta ronda.

### R159 aplicada a la propia R150

La comprobación de R150 abría `palancas-v92.json` **escrito a mano en el nombre**. La ronda publicó
`palancas-v95.json` con cuatro palancas y **la puerta seguía validando las de la ronda 92** — el
mismo defecto que R159 cerró en `compute-capacity.py`. Ahora la función deriva el fichero de la ronda
vigente y **dice cuál leyó**:

```
  . palancas: 4 declaradas en palancas-v95.json, ronda vigente 95
```

### Lo que no es una palanca

| idea | puntos | por qué no |
| --- | ---: | --- |
| cobrar el mínimo de las dos mediciones del eje | −0,75 | el ADR 0211 §4 decidió cobrar el nivel; el borrador se conserva en el ADR 0213 §2 |
| adoptar el 0,2000 de versatilidad de la ronda 89 | +0,40 | sube al cambiar de banco |

## 9 · T76 · ADR 0214 · las condiciones de los dos ítems del minor

**`docs/adr/0214-las-condiciones-del-minor.md`**, con las condiciones en estado
`propuesta_con_ADR` y su comando literal, porque **R162 exige que la `a` sea la fila de 4 de 4 de una
rampa ejecutada** y ninguna de las dos se ha ejecutado.

| ítem | condición | estado | comando literal |
| --- | --- | --- | --- |
| `tokens_por_tarea` | `0,3803 → 0,9303` | **`propuesta_con_ADR`** | `scripts/rampa-minor-v96.py --item tokens_por_tarea` |
| `calidad_del_banco` | `0,5082 → 0,9207` | **`propuesta_con_ADR`** | `scripts/rampa-minor-v96.py --item calidad_del_banco` |
| `calibracion` | cota 0,8 puntos | **`propuesta_con_ADR`** | `scripts/rampa-calibracion-v96.py` |

**Las tres están bloqueadas por lo mismo:** su fuente está retirada o su componente ausente, y
escribir la condición con el margen es el defecto que R162 cierra.

## 10 · El resumen de los diez tickets

| # | estado | artefacto | qué se hizo | cifra |
|---|---|---|---|---|
| **T67** | cerrado | `scripts/check-constancia.py` | la constancia de la ronda 94 | **10 fases · 86 tickets** |
| **T68** | cerrado | `scripts/cuenta-reglas.py` | el contador como test permanente | **114 · 114 · 46 · 0 colisiones** |
| **T69** | cerrado | `docs/operations/techo-v95.md` | el techo y la reconciliación | **30,73 · desfase 0,09** |
| **T70** | cerrado | `examples/minor-v95.json` | `tokens_por_tarea` | **fuente RETIRADA** |
| **T71** | cerrado | `examples/minor-v95.json` | `calidad_del_banco` | **fuente RETIRADA** |
| **T72** | cerrado | `examples/minor-v95.json` | el hueco de la calibración | **cota 0,8 puntos** |
| **T73** | cerrado | `examples/hoja-ciega-creatividad-v95.json` | las etiquetas humanas | **0 de 20 firmadas** |
| **T74** | cerrado | `docs/operations/ticket-audit.md` | cero huérfanos y backlog | **0 huérfanos · 7 de 15** |
| **T75** | cerrado | `examples/palancas-v95.json` | las palancas con su precio | **4 · 1 cableada** |
| **T76** | cerrado | `docs/adr/0214-las-condiciones-del-minor.md` | las condiciones del minor | **3 `propuesta_con_ADR`** |

## 11 · Lo que esta fase deja dicho

1. **Un ítem nombrado para el minor puede tener la fuente retirada, y el margen no lo dice.**
   `tokens_por_tarea` y `calidad_del_banco` suman 3,8262 de margen y ninguno puede cobrarse: su
   instrumento está retirado. **Abrir el artefacto, no leer el margen.**
2. **Un techo que baja por primera vez no es progreso automático.** De los 0,66, **0,09 son corregir
   un desfase** del documento anterior y 0,57 son medición completa. Separarlos es lo que impide
   contar dos veces la misma ganancia.
3. **R159 no era una regla sobre `compute-capacity.py`: era una regla sobre leer artefactos.** R150
   tenía el mismo defecto con otro nombre de fichero y nadie lo había visto.
4. **Un hueco se declara con su cota.** La calibración mueve como máximo 0,8 puntos y no se sabe en
   qué dirección; publicar «0,8» como si fuera el error medido sería rellenar el hueco (R124).
