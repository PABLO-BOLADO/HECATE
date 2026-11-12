# La curva calidad/brevedad, desde el binario

> **Ronda 92 · fase 6** · tickets **T52–T59** · 83 generaciones declaradas, 83 gastadas
> R143 (cuatro cifras) · R146 (la curva completa) · R151 (el binario, no el arnés) · R152 (un contrato)

## 1 · Las cuatro variantes, y por qué son banderas y no prompts

Una variante que solo existe dentro del script de medición no es una variante del producto: es un
prompt que alguien escribió para el experimento. **Las cuatro son banderas del binario** (R142):

| clave | bandera | sistema que ejecuta | qué aísla |
| --- | --- | --- | --- |
| `larga` | `--sin-instruccion` | `null` (`continuation`) | la referencia: el producto hasta la ronda 91 |
| `corta` | *(ninguna)* | `Responde de forma breve y directa.` | **el contrato de la ronda 92** |
| `corta_con_razonamiento` | `--instruccion-sistema …` | «Piensa el problema paso a paso y después escribe SOLO la respuesta final…» | corto o sin pensar |
| `una_frase` | `--instruccion-sistema …` | «Responde en una sola frase, sin pasos intermedios.» | un punto intermedio |

Las dos últimas son **las redacciones literales de la ronda 91** (`measure-verbosidad-v91.py`,
`measure-fase3-v91.py`), copiadas para que la curva sea comparable en sus extremos. Las dos primeras
no: la `corta` de la 91 decía «Responde solo con la respuesta final», y el contrato de esta ronda
dice otra cosa. **Se mide el contrato, no la redacción vieja.**

**Y cada variante se comprueba contra el propio binario.** Antes de la primera generación de cada
una, el arnés pregunta a `/health` qué instrucción ejecuta y **falla si no es la que la variante
dice**. Una bandera mal escrita habría medido otra cosa y el volcado la habría etiquetado bien: es el
defecto que esta ronda entera persigue, cerrado también en el instrumento.

## 2 · El sello de las 20 tareas: heredado, no rehecho

Las veinte son **las mismas que selló la fase 3** por el `sha256` de su identificador, publicadas en
`examples/binario-v92.json`. La fase 6 no vuelve a elegir: lee la lista, comprueba que las veinte
existen en el banco canónico del juez y que el reparto por categoría coincide con el declarado
(3·3·2·3·3·3·3).

Reusar el sello tiene dos consecuencias, y las dos son buenas: la curva es comparable **tarea por
tarea** con los dos brazos de la fase 3, y `corta`/`larga` traen su propia comprobación de
reproducibilidad sin gastar una generación de más.

## 3 · Presupuesto: 83, y son 83

80 medidas (20 tareas × 4 variantes) + **3 de calentamiento** (R47) = **83**. Declaradas en
`docs/operations/presupuesto-generacion-v92.md` antes de la primera generación. El calentamiento se
imprime, se descarta y **cuenta como generación gastada**: escribir 80 y hacer 83 es la clase de
cifra que no cuadra al sumar.

Coste real: **9 minutos**. El presupuesto estimaba 16.

## 4 · La curva, en unidades de la fórmula

Nota a **0,04**, que es el peso de `calidad_del_banco` en `compute-capacity.py`. Latencia y tokens
con sus metas (`1 430 ms`, `15 tokens`) y sus pesos (0,06 y 0,03). La variante `larga` es la base.

| punto | tokens | nota | corr. | razon. | p50 (ms) | estado lat. | estado tok. | **neto** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`una_frase`** | **13,90** | 0,5437 | 0,7230 | 0,3643 | **1 047,4** | **1,0000** | **1,0000** | **+7,705** |
| `corta` | 30,65 | 0,5658 | 0,6880 | 0,4437 | 1 783,4 | 0,8018 | 0,4894 | +5,072 |
| `corta_con_razonamiento` | 38,25 | 0,6187 | 0,7663 | 0,4710 | 2 355,9 | 0,6070 | 0,3922 | +3,823 |
| `larga` | 96,00 | 0,5699 | 0,5185 | 0,6213 | 11 889,7 | 0,1203 | 0,1562 | **0,000** |

**El óptimo está dentro del rango medido y es `una_frase`, no `corta`.** Con 13,90 tokens y
1 047,4 ms satura las dos metas de la fórmula (`estado = 1,0000` en las dos) y todavía conserva
0,5437 de nota. La instrucción canónica —«Responde de forma breve y directa»— **deja 16,8 tokens en
la mesa** frente a «una sola frase», porque el modelo se enrolla en las tareas de explicar.

**Eso no se adopta en esta fase.** Cambiar el texto del contrato invalida **todas** las mediciones de
longitud (R149.4) y obliga a re-medirlas juntas (R152). Se publica como el hallazgo que es, con su
precio, para que la fase 7 decida con la cifra delante.

### El desglose del neto, que es lo que R143 exige separar

| punto | latencia | tokens | nota | neto |
| --- | ---: | ---: | ---: | ---: |
| `una_frase` | +5,278 | +2,531 | −0,105 | **+7,705** |
| `corta` | +4,089 | +0,999 | −0,016 | **+5,072** |
| `corta_con_razonamiento` | +2,920 | +0,708 | +0,195 | **+3,823** |

**Acortar no cuesta nota en el binario.** La `corta` pierde 0,0041 de nota frente a la `larga`
(0,5658 vs 0,5699) y la `corta_con_razonamiento` **gana** 0,0488. La `una_frase` pierde 0,0262 —
doce veces menos de lo que la ronda 91 publicó para su variante corta (−0,1356).

### Y la sensibilidad, para que se vea que el peso no elige el resultado

| peso de la nota | 0,04 (la fórmula) | 0,10 | 0,15 | 0,20 |
| --- | ---: | ---: | ---: | ---: |
| neto de `corta` | **+5,072** | +5,048 | +5,027 | +5,007 |

El neto **baja** al subir el peso de la nota, porque la nota cae. Es decir: la conclusión no depende
del peso elegido, y el peso de la fórmula (0,04) es el que **más** favorece a la alternativa corta, no
el que menos. No hay peso que convierta esto en un empate.

## 5 · P5 · falsada, y en la dirección que no se esperaba

> *Predicción:* `calidad_del_banco` con el contrato nuevo queda en **0,46 ± 0,05**.
> *Criterio:* fuera de banda → la curva de la ronda 91 no se reproduce en el binario.

**Medido: 0,5658. Falsada por 0,0558 por arriba.**

La banda se escribió antes de medir. Se falsa, y se publica tal cual: **la nota no cae a 0,46, se
queda en 0,57**, prácticamente donde está la `larga`. La lectura tentadora —«entonces el formato
corto es gratis»— es justo la que no se puede hacer, por dos motivos declarados:

1. **El banco no es el mismo.** Estos 0,5658 son **20 tareas** de las 140, elegidas por hash; el
   0,4592 de la ronda 91 eran **140 tareas** generadas con `measure-emergence.py`. Un número que
   sube al cambiar de banco no es un número que sube.
2. **El modelo no es el mismo.** Aquí `qwen2.5-coder-1.5b-instruct-q4_k_m`; la ronda 91 midió con
   `qwen2.5-3b-instruct-q4_k_m`. Distinto tamaño, distinto entrenamiento.

Lo que **sí** se puede afirmar, porque está medido en la misma sesión, con el mismo motor y las
mismas 20 tareas: **entre las cuatro variantes de esta fase, acortar no cuesta nota.** Es una
comparación interna y vale como tal. La comparación con la ronda 91 no se hace.

### La reproducibilidad, que sí se puede comprobar

Como las 20 tareas y el protocolo son los de la fase 3, la fase 6 trae su propia prueba:

| variante | fase 3 | fase 6 | Δ |
| --- | ---: | ---: | ---: |
| `corta` | 31,30 tok | 30,65 tok | **−2,08 %** |
| `larga` | 95,60 tok | 96,00 tok | **+0,42 %** |

Dos sesiones distintas, un día de diferencia, el mismo instrumento: **el 2 %**. El recuento de
tokens del binario se reproduce, que es lo que R70 pide del instrumento antes de optimizar.

## 6 · T59 · las tareas que pierden acierto: 11 de 20

`larga` → `corta`, nota por tarea:

| tarea | larga | corta | Δ | tokens |
| --- | ---: | ---: | ---: | --- |
| `h05` | 0,9600 | 0,1000 | **−0,8600** | 96 → 3 |
| `k11` | 0,5000 | 0,1000 | −0,4000 | 96 → 13 |
| `r10` | 0,6667 | 0,4333 | −0,2334 | 96 → 10 |
| `x01` | 0,3929 | 0,1714 | −0,2215 | 96 → 17 |
| `m02` | 0,9600 | 0,7500 | −0,2100 | 96 → 3 |
| `x18` | 0,2500 | 0,1000 | −0,1500 | 96 → 27 |
| `k09` | 0,7500 | 0,6000 | −0,1500 | 96 → 9 |
| `m10` | 0,8767 | 0,7500 | −0,1267 | 96 → 5 |
| `d06` | 0,8767 | 0,7933 | −0,0834 | 96 → 37 |
| `c18` | 0,8333 | 0,7500 | −0,0833 | 96 → 51 |
| `c08` | 0,7083 | 0,6683 | −0,0400 | 96 → 96 |

**11 de 20 = 55 % > 30 %**, así que por el criterio escrito **el formato corto no es universal y hay
que decidirlo por categoría**. Y hay que decir lo que la tabla esconde:

- **`c08` no pierde por acortar**: sigue en 96 tokens. Pierde por variabilidad del muestreo. Es la
  única de las once que no es un caso de brevedad.
- **`h05` es el caso extremo y no es del criterio**: 96 → 3 tokens, de `0,96` a `0,10`. La `corta`
  contestó `75` a «15 × 15», y la `una_frase` contestó `225`. **La variante más breve acierta lo que
  la `corta` falla.** El problema no es la brevedad: es que `h05` exige además nombrar la
  herramienta, y con tres tokens no hay sitio para nombrarla.
- **`m02` (0,96 → 0,75) y `m10` (0,88 → 0,75)** son matemáticas: la referencia trae el resultado y
  el procedimiento, y el Jaccard sobre palabras clave baja cuando solo se entrega el número. **Es el
  juez penalizando la brevedad, no el modelo fallando.** Está anotado y no se corrige el juez aquí
  (R14: si cambia el instrumento, es otro sistema).
- La nota **sube** en 9 de 20: las de razonamiento y creatividad, donde la `larga` divagaba.

## 7 · La ley de latencia no describe el camino de continuación

La ley de la fase 4 (`55,71 ms/token + 66,4 ms`, R² 0,9988) se ajustó con **el camino de chat**. Al
lado del `p50` medido:

| punto | tokens | p50 medido | p50 por la ley | cociente |
| --- | ---: | ---: | ---: | ---: |
| `una_frase` | 13,90 | 1 047,4 ms | 840,8 ms | 1,25 |
| `corta` | 30,65 | 1 783,4 ms | 1 773,9 ms | **1,01** |
| `corta_con_razonamiento` | 38,25 | 2 355,9 ms | 2 197,3 ms | 1,07 |
| `larga` | 96,00 | 11 889,7 ms | 5 414,4 ms | **2,20** |

**La ley acierta en las tres variantes de chat (1,01–1,25) y falla en `larga` por 2,20×.** No es un
fallo de la ley: es que `--sin-instruccion` va a `/completion`, un endpoint de continuación con otro
prefill, y la ley se ajustó sobre el otro camino. **La ley describe el producto desde la ronda 92, no
el de antes**, y eso hay que decirlo cada vez que se cite.

## 8 · Lo que se cobra y lo que no

**No se cobra nada en esta fase.** La fase 6 mide la curva; cobrar es la fase 7, y R152 lo exige
junta: `calidad_del_banco`, `acierto_del_banco`, `cobertura_de_categorias`,
`capacidad_solo_tejido`, `tareas_compuestas_resueltas` y los tres de eficiencia **comparten
contrato de generación**, así que se re-miden juntos o no se cobra ninguno.

`verbosidad_instruccion_sistema` sigue con **`puntos_cobrados: 0.0`**.

## 9 · Lo que la fase deja anotado

- **`una_frase` gana a `corta` por 2,63 puntos netos** (7,705 vs 5,072) con 16,8 tokens menos. Es el
  candidato natural a texto del contrato, y **cambiarlo invalida las mediciones de longitud**
  (R149.4). Decisión de la fase 7 u 8, con ADR, y re-midiendo todo junto.
- **El juez penaliza la brevedad en matemáticas** (`m02`, `m10`): la referencia trae procedimiento y
  el Jaccard lo premia. Es del instrumento, se declara y no se retoca en esta ronda (R14).
- **La ley de latencia vale para el camino de chat**, no para `/completion`. Publicado en §7 con su
  cociente por variante.
- **`c08` no se queda corta con ninguna instrucción** (96 tokens en las tres de chat). Es la tarea
  que la fase 3 ya señaló como «explica cómo», y sigue siéndolo.

## 10 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-curva-v92.py --seco   # 0 generaciones: el sello
.venv/Scripts/python.exe scripts/measure-curva-v92.py          # las 83
.venv/Scripts/python.exe scripts/analiza-curva-v92.py          # la curva y P5
```

Artefactos: `examples/curva-calidad-tokens-v92.json` (80 generaciones) ·
`examples/curva-calidad-tokens-v92-analisis.json` (la curva, P5, T59, la reproducibilidad) ·
`docs/operations/presupuesto-generacion-v92.md` (83 declaradas, 83 gastadas, 9 minutos).
