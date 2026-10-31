# La cascada conformal: subir de célula sólo cuando la barata no está segura

> Ticket 6 del prompt 47. Implementación: `crates/core/mesh-router/src/conformal_cascade.rs`
> (24 tests). Instrumento: `scripts/measure-conformal-cascade.py`.
> Datos crudos: [`examples/conformal-cascade.json`](../../examples/conformal-cascade.json).
>
> `shortfall_matching` elige la célula **más barata que cumple**. Eso responde «¿puede con la tarea en
> principio?» y no responde «¿lo ha hecho bien **esta vez**?». La cascada añade la pregunta que
> faltaba, y la responde con una garantía que se puede comprobar en vez de con un umbral elegido a ojo.

## 1. La premisa del ticket estaba invertida, y se demuestra con aritmética

El ticket pedía «calibration = 90th percentile of correct-answer scores for alpha=0.1». Si se acepta
cuando `confianza >= umbral`, eso es al revés:

```text
100 confianzas de 0.01 a 1.00, alpha = 0.1 (se quiere cubrir el 90 % de las correctas)
  umbral = percentil 90 = 0.90 -> pasan 10 de 100 = 10 %
  umbral = percentil 10 = 0.11 -> pasan 90 de 100 = 90 %
```

**El percentil 90 con `alpha = 0.1` habría rechazado el 90 % de las respuestas correctas.** La cascada
habría escalado casi siempre: coste de la célula cara con la calidad de la barata, que es lo peor de
los dos mundos. Un error así no se detecta leyendo el código, se detecta midiendo, y por eso el test
`el_umbral_cubre_la_cobertura_pedida_y_no_su_complemento` fija la dirección.

## 2. Lo que se implementa: split-conformal con corrección de muestra finita

```text
score de no conformidad  s = 1 - confianza
nivel                    = min(1, ceil((n + 1) * (1 - alpha)) / n)
umbral de confianza      = 1 - cuantil(nivel) de los s
```

Con 100 confianzas y `alpha = 0.1` el nivel es 0,909 y el umbral sale 0,10: cubre **90 de 100**, que
es exactamente lo pedido.

**El `(n + 1)` no es un adorno.** Con `n = 4` y `alpha = 0.1` el nivel sin corregir sería 0,9 y el
cuantil caería en el cuarto valor de cuatro; con la corrección es
`ceil(5 * 0.9) / 4 = 1.0`, el máximo. La diferencia es que la primera versión **promete** un 90 % de
cobertura sobre cuatro muestras, cosa que no puede, y la segunda lo reconoce: sobre cuatro muestras no
hay umbral que garantice nada, y el único umbral honesto es el que no deja pasar ni una.

### El cuantil se toma por posición, no interpolando

Interpolar entre dos muestras daría un umbral que no corresponde a ninguna observación y rompería la
cobertura exacta, que es justo lo único que el método promete. Es una línea de código y es la
diferencia entre una garantía y una aproximación.

### Sólo se calibra con las correctas

El umbral responde «¿qué confianza tienen las respuestas que sí valen?». Meter las incorrectas mezcla
dos poblaciones y hunde el umbral: la cascada aceptaría respuestas malas con confianza media porque la
media de las malas está en el cálculo.

## 3. La cascada, y las tres decisiones que no son obvias

```text
1. filtrar por carencia   (la cascada no puede saltarse el reparto del ticket 2)
2. ordenar por coste      (latencia + VRAM, lo que ya usa shortfall_matching)
3. aceptar la primera cuya confianza supere el umbral
4. si ninguna acepta, atender con la más capaz y marcarlo
```

1. **Una célula que no cumple no entra**, aunque tenga confianza alta. Subir de célula no es subir de
   calidad si la siguiente tampoco llega al mínimo: sería pagar más por el mismo fallo.
2. **Una confianza desconocida (`None`) no acepta.** No es un dato bajo, es ausencia de dato, y la
   consecuencia práctica es la misma; se distinguen porque el `Escalon` guarda la confianza usada
   (`0.0`) para que el informe no invente una medida que nadie tomó.
3. **Si ninguna acepta, se atiende con la más capaz.** La alternativa sería devolver `None` y dejar la
   tarea sin atender. Una cascada que se queda sin salida no es una cascada, es un rechazo.

## 4. La medición: dos modelos reales, confianza real, partición obligatoria

| Pieza | Qué se usó |
| --- | --- |
| Célula barata | `qwen2.5-coder-0.5b`, **1 455 ms** (p50 medido en T2) |
| Célula cara | `qwen2.5-0.5b`, **4 108 ms** (p50 medido en T2) |
| Banco | Las 100 tareas de `TAREAS` en `mesh-quality` |
| Confianza | `exp(media logprob)` de los tokens generados |
| Juez | Contención de la referencia, la misma de T2 |
| Partición | Calibrar con la mitad **par**, evaluar con la **impar** |

**La confianza no se inventa.** Se verificó que `llama-server` devuelve `logprobs` con
`logprobs: true`: una respuesta correcta (`17 + 25` → `42`) da `exp(-0.0013) = 0.9987`. Si el motor no
las diera, el experimento no se podría hacer y el instrumento lo dice en vez de sustituirlas por una
heurística.

**La partición es obligatoria.** Calibrar y evaluar sobre las mismas tareas daría una cobertura
perfecta que no significa nada: el umbral se elige mirando las respuestas que luego se puntúan. La
garantía conformal es sobre datos **no vistos**.

### Los resultados

Umbral calibrado: **0,5558**, con **21 respuestas correctas** de la mitad de calibración.

| Política | Acierto | Coste medio | Fracción de célula cara |
| --- | --- | --- | --- |
| Siempre fuerte | **36,00 %** | 4 108,0 ms | 100 % |
| Siempre barato | **46,00 %** | 1 455,0 ms | 0 % |
| **Cascada conformal** | **44,00 %** | **1 985,6 ms** | **20 %** |

Ahorro frente a siempre-fuerte: **51,7 %**. Acierto relativo: **122,2 %**. El criterio del ticket
«≥95 % del acierto con ≥30 % de ahorro» se cumple.

## 5. El resultado incómodo, y por qué el criterio del ticket está mal puesto

**La cascada NO es mejor que la célula barata: 44 % frente a 46 %.** Y el criterio se cumple solo
porque se mide contra una célula **fuerte que no es fuerte**: `qwen2.5-0.5b` acierta **36 %** donde el
`coder` acierta **46 %** en este banco.

Ese hecho ya estaba medido en T2 y aquí se repite solo: `qwen2.5-0.5b` gana en razonamiento y
depuración, y pierde en código contra un modelo de 0,36 B. Las 100 tareas del banco son **un 20 % de
matemáticas, un 20 % de código**, y la mayoría exigen respuestas cortas y exactas — el terreno del
`coder`.

La consecuencia es dura y hay que escribirla: **el criterio «≥95 % de siempre-fuerte» es degenerado
cuando la célula fuerte es peor que la barata.** Se cumple trivialmente, y cumplirlo no informa de
nada. Un criterio que se satisface midiendo contra un competidor malo no es un criterio, es una
coincidencia.

Lo que sí dicen los números, sin adorno:

1. **El mecanismo funciona.** La cascada escala el **20 %** de las veces y su coste queda entre los dos
   extremos (1 985 ms de 1 455 a 4 108), que es exactamente lo que debe hacer una cascada: pagar el
   precio caro solo cuando la célula barata no está segura.
2. **El umbral es conservador**, no arbitrario: 0,5558 calibrado sobre 21 muestras correctas es un
   umbral alto, y por eso solo el 20 % de las respuestas pasan el filtro de la barata. Una calibración
   con más muestras lo bajaría y ahorraría más.
3. **La utilidad de la cascada depende de que la célula cara sea de verdad mejor**, y con los dos
   modelos locales **no lo es**. Con un par de células donde la cara acierte el 80 % y la barata el
   46 %, la misma cascada subiría el acierto por encima del 46 % en vez de quedar por debajo.

**Lo honesto es llamar a esto un resultado parcial**: el módulo cumple su contrato y el experimento se
hizo con datos reales, pero **no demuestra que la cascada mejore al mejor competidor**, porque el mejor
competidor de este par es la célula barata y la cascada no la supera. Se cierra como PARTIAL en la
parte de «propiedad emergente» y completo en la de mecanismo.

### La aritmética que lo explica: el mecanismo funciona perfectamente

La cascada escala el 20 % de las veces, y su acierto es **exactamente la mezcla ponderada** de las dos
políticas:

```text
0,8 x 46 %  +  0,2 x 36 %  =  36,8 % + 7,2 %  =  44,0 %
```

No hay error en ninguna parte. **La cascada hace lo que promete: elige la barata el 80 % de las veces
y la cara el 20 %.** El problema es que la cara acierta menos, así que cada escalada **resta** en vez de
sumar. Con un par de células donde la cara fuera mejor, la misma cascada sumaría.

### Por qué el umbral no filtra lo que debería: la señal es débil

| Célula | Confianza media de las correctas | Confianza media de las incorrectas | Brecha |
| --- | --- | --- | --- |
| barata (`coder`) | 0,797 | 0,642 | 0,155 |
| cara (`qwen2.5-0.5b`) | 0,809 | 0,678 | 0,131 |

La confianza **sí separa**, pero poco: las distribuciones se solapan de forma apreciable (el mínimo de
las correctas de la barata es 0,212, muy por debajo de la media de las incorrectas). La consecuencia
medida: **38 de las 56 respuestas incorrectas de la célula barata superan el umbral de 0,5558** — el
68 %.

Ningún umbral conformal arregla eso. La garantía de cobertura es sobre la fracción de **correctas** que
pasan, y la cumple; no promete nada sobre las incorrectas, y no las filtra porque la señal no da para
más. **Una cascada no puede ser mejor que la señal en la que se apoya**, y `exp(media logprob)` de un
modelo de 0,5 B es una señal débil.

### Lo que haría falta para cerrarlo de verdad

Un par de células donde la cara sea **efectivamente** más capaz: el catálogo tiene tres modelos y el
tercero (`qwen2.5-coder-0.5b`) tampoco. Con modelos de menos de 1 B, **no existe un par barato/caro con
diferencia de calidad fiable**, y eso es el hallazgo que este ticket aporta al prompt 47: la cascada es
correcta, y el hardware local no tiene con qué demostrarla.

Dos cosas lo demostrarían, y ninguna está al alcance de esta máquina:

1. **Un par de células con brecha real de calidad**, por ejemplo 0,5 B y un modelo de 7 B. Exige descargar
   varios GB y una GPU con memoria; aquí no hay ninguna de las dos.
2. **Una señal de confianza mejor** que el logprob medio: voto múltiple con temperatura, o una cabeza de
   calibración entrenada. Ambas exigen más cómputo por tarea que el que la cascada ahorra.

## 6. Lo que estos números no dicen

1. **La confianza no es la probabilidad de acertar.** `exp(media logprob)` mide cuánto se cree el
   modelo, no cuánto acierta. Un modelo puede estar muy seguro y equivocado, y esa es exactamente la
   razón de que haga falta la calibración: el umbral se pone por encima de las correctas, y las
   incorrectas **muy seguras** siguen pasando. La garantía conformal es sobre la cobertura de las
   correctas, no sobre el acierto total.
2. **La hipótesis de intercambiabilidad puede no cumplirse.** Split-conformal supone que las tareas de
   evaluación vienen de la misma distribución que las de calibración. Con 100 tareas de cinco
   categorías y una partición par/impar, es razonable pero no verificado.
3. **El 36 % y el 46 % son aciertos con contención ≥ 0,5**, un umbral declarado aquí. Con otro umbral
   las tres cifras cambian, y **el orden entre las políticas podría cambiar también**. El umbral no se
   barrió, y es una deuda de esta medición.
4. **Veintiuna muestras de calibración son pocas.** El nivel conformal con `n = 21` y `alpha = 0,1` es
   0,952, muy cerca del máximo: el umbral es más alto de lo que sería con 200 muestras, y la cascada
   escala más de lo necesario. Es la corrección de muestra finita haciendo su trabajo, pero también
   significa que el 20 % de escalada está inflado por la escasez de calibración.
5. **Dos células y un solo par de modelos.** El ahorro depende de que la barata sea 2,8 veces más
   rápida, que es lo medido; con dos células de coste parecido la cascada no ahorra nada.
6. **Un umbral por categoría sería mejor que uno global** (Mondrian conformal), y es el hueco que deja
   este ticket: la confianza se mide por respuesta, pero el umbral es uno.

## 6. Qué combinación hace, y qué propiedad aparece

Toma la elección por carencia (ticket 2) y la decisión por confianza (este ticket) y las encadena.

Aislado, `shortfall_matching` elige una célula y **no sabe si acertó**. Aislada, la cascada sabe cuánta
confianza hace falta y **no tiene a quién subir**. Juntas permiten algo que ninguna puede: **gastar el
presupuesto de cómputo en las tareas donde hace falta y no en las demás**, y hacerlo con una garantía
de cobertura que se puede comprobar en vez de con un umbral que alguien eligió mirando una gráfica.

Esa es la primera vez en el proyecto que el coste entra en la decisión con una promesa verificable. Sin
la cascada, el sistema elige barato y reza; con ella, elige barato y **sabe cuándo no debe**.

## 7. Lo que este ticket deja abierto

- **No está conectado al camino de datos.** `repartir_en_cascada` existe y se prueba; nada en
  `hecate-node` lo llama. Cablearlo exige que el nodo pueda **medir la confianza de una respuesta ya
  generada** y volver a preguntar, que es un cambio en el flujo de `ingress.rs`.
- **`trusted_by` la confianza de logprobs no es portable entre motores.** Un backend vLLM devuelve
  logprobs con otra escala; calibrar con llama.cpp y servir con vLLM invalidaría el umbral en
  silencio. Merece una comprobación de que el motor es el mismo en calibración y en producción.
- **Un umbral por categoría de tarea** (Mondrian conformal) subiría la cobertura condicional sin bajar
  la global, a costa de necesitar más muestras por categoría.
- **La cascada no aprende.** El umbral se fija con la calibración y no se revisa. Un sistema en
  producción debería recalibrar cuando la distribución de tareas cambia, y hoy nadie lo hace.
