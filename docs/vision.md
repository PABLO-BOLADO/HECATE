# Visión

> Documento corto y estable. Dice **qué es esto, qué no es, y hacia dónde**. No publica cifras
> nuevas: las cita con el documento que las mide, y si una cifra no se ha medido aquí, se dice.
>
> Si este documento contradice a un informe de benchmarks, gana el informe y hay que corregir este.

Estado de partida, comprobable: `37,56 %` de progreso real, con el 79 % del peso en ítems que
tienen un comando detrás ([`docs/operations/real-progress.md`](operations/real-progress.md)).
Versión `3.9.1`, 10 crates, 1288 tests de Rust, 771 de Python, 22 puertas de verificación
locales (`examples/metrics.json`).

---

## 1. Qué es HECATE

Un **enjambre de células autosuficientes**. Cada nodo tiene una copia completa del modelo; la
topología crece mientras corre; cada célula puede entregar lo que aprendió como adaptador sin
entregar sus datos.

No es una metáfora suelta: está en el [ADR 0026](adr/0026-pluricellular-ontology.md) y tiene
consecuencias verificables. El orquestador es un **órgano** —enruta, y enrutar es trabajo real—
pero no es el producto.

| pieza | lenguaje | qué hace |
| --- | --- | --- |
| plano de control | Rust + Tokio | descubrimiento, reparto, enrutado, fallback, contadores |
| plano de datos | Python + PyTorch | inferencia, jueces, telomerasa, crecimiento |
| contrato | Protobuf | lo que ambos lados prometen |

**Lo que está medido hoy**, sin adornos:

| promesa de la ontología | resultado | veredicto |
| --- | --- | --- |
| cobertura: el conjunto resuelve lo que ninguna célula | unión 78 vs mejor célula 61 → **+17** | **cumplida** |
| redundancia: quitar una célula no rompe el tejido | **5 de 6** quitables sin perder > 5 % | **cumplida** |
| célula débil que aporta | `smollm2-135m` gana **5** tareas de 140 | **cumplida** |
| especialización: se elige la mejor célula por tarea | **+0,00 %** | **no cumplida** |

Y la frase que resume el estado: **medido como nota media, el organismo empata con su mejor
célula** —0,5645 contra 0,5645 con el juez activo—. La tesis central está demostrada en cobertura y
en redundancia, y **no** en especialización. Eso es lo que hay.

## 2. Qué no es HECATE

Esta sección existe porque cada una de estas confusiones ya ha costado una release.

- **No es un «orquestador de LLMs».** Es llamar animal a un pulmón porque respira
  ([ADR 0026](adr/0026-pluricellular-ontology.md)). El enrutado es un órgano, no el producto.
- **No es un framework de entrenamiento distribuido.** La telomerasa fusiona adaptadores; no
  reentrena el modelo base.
- **No es un modelo.** No entrena nada desde cero.
- **No es un compresor.** La NCM quedó cerrada como compresor de bytes: **2,717 bits/byte**,
  **+22,2 %** sobre `bz2`, medido sobre los 16 documentos de
  `examples/ncm-test-manifest.txt` ([`docs/benchmarks/ncm-entropy-final.md`](benchmarks/ncm-entropy-final.md)).
  Cinco hipótesis sobre usos mayores se falsaron y están publicadas.
- **No promete que el enjambre gane a su mejor célula.** Hoy empata. La distancia que queda no es
  una impresión: es el margen entre la constante y el oráculo, **+0,0509**
  ([`docs/operations/real-progress.md`](operations/real-progress.md)).
- **No es un servicio en la nube.** No hay CI en la nube; la verificación es local y son 22 pasos.
- **No da una garantía de latencia máxima.** Hay un factor medido bajo carga (2,47× en el motor) y
  **no** hay compromiso de máximo. Está escrito así desde el ADR 0002.
- **No está listo para «hardware beta».** ARM64 nunca se ha compilado, el laboratorio Docker se
  comprueba de forma estática y no se ejecuta, y no hay una segunda máquina física.

## 3. Visión corta · `v4.0` — hardware beta

**La `v4.0` no añade ninguna capacidad.** Es el mismo software, corriendo en máquinas que no son
esta. Su único trabajo es convertir «funciona en mi portátil» en «funciona».

Criterio de salida, y cada punto es falsable:

- [ ] **ARM64 compila y los tests pasan.** Nativo o cruzado, pero ejecutado, no declarado.
- [ ] **El laboratorio Docker se ejecuta.** Hoy el paso 17 comprueba coherencia estática; en
      `v4.0` levanta contenedores y mide.
- [ ] **Dos máquinas físicas, con failover real.** El hop con alternativa declarada ya sobrevive a
      la muerte de un nodo en simulación; falta hacerlo entre dos placas.
- [ ] **La garantía de latencia se reformula** con un factor máximo medido, o se rechaza por
      escrito. Las dos cosas valen; prometer sin medir, no.
- [ ] **El porcentaje se recalcula con evidencia** y se publica la subida. La Fase 2 (hardware)
      pesa el 35 % y hoy está al **0,0 %**; es la única que puede mover la aguja de golpe.

**Lo que `v4.0` no significa:** no significa que el enjambre empiece a ganar a su mejor célula. Eso
es la `v5.0`, y depende de un dato, no de un despliegue.

## 4. Visión larga · `v5.0` — que el enjambre gane a su mejor célula

**La frase que se quiere poder decir, con la vara de hoy:**

> en 140 tareas, el conjunto acierta más que la mejor célula sola, y el enrutado es la razón.

Hoy no se puede decir. La distancia exacta:

| | valor | quién lo mide |
| --- | ---: | --- |
| constante (siempre `qwen2.5-3b`) | 0,5645 | `metrica_26` |
| oráculo (la mejor célula por tarea) | 0,6154 | `metrica_26` |
| **margen disponible** | **+0,0509** | `metrica_26` |
| capturado por la política activa | **+0,00 %** | `metrica_23` |

Requisito de salida de la `v5.0`: **especialización > 0 con el juez activo**, es decir, capturar
parte de esos 0,0509 y demostrarlo con el mismo arnés que hoy dice +0,00 %.

### 4.1 · El objetivo v3: lo que se mide desde la ronda 78

Desde la ronda 78 la frase de arriba se sustituye por una **más pequeña y más falsable**
([ADR 0091](adr/0091-objective-v3.md)):

> **`T = n_tejido / total`** sobre un banco compuesto: tareas de dos pasos en las que **el tejido
> acierta y la mejor célula sola falla**.

La diferencia no es de redacción. La frase anterior medía una **ausencia de pérdida** («no empeora al
escalar»); las rondas 74 y 77 falsaron esa formulación con cifras —`I(3) − I(2) = 0,0034`, y el
efecto de la banda 0,60 apareció en un banco y **no se reprodujo** en otro (`7/61 p = 0,0078` frente
a `1/49 p = 0,50`)—. Una ausencia que no se sostiene no es un producto. La frase nueva mide una
**presencia** y se puede falsar con un número.

Tres condiciones, las tres obligatorias, para que `T` cuente como capacidad:

1. `p < 0,05` en el banco ampliado;
2. `p < 0,05` en un **banco independiente** construido antes de ver el resultado
   ([ADR 0093](adr/0093-independent-validation-bank.md));
3. el **control negativo barajado no alcanza** el valor real.

Si falla la 2, `T` **se pondera por la fracción de bancos que confirman** y eso resta capacidad
([ADR 0092](adr/0092-capacity-includes-composite.md)). Un efecto que no se reproduce **vale menos**,
y desde la ronda 78 la fórmula lo dice.

**Por qué es difícil, dicho sin rodeos.** El techo no es el código: es el dato. El perfil de cada
célula son cuatro constantes medidas con cinco sondas cada una. Con un perfil de esa resolución, la
política no puede distinguir mejor que una constante, y con requisitos de calidad de oráculo se
queda en 37,5 % y ahí se para. Para mover esto hace falta **más información por célula**, no otro
algoritmo de reparto.

**Y lo que hay que arreglar antes, porque si no el número miente:** el juez. El juez anterior
premiaba la longitud y un loro ganaba 140 de 140 tareas ([ADR 0033](adr/0033-judge-length-bias.md)).
Ese juez ya no corre: en el camino de la petición está el juez por embeddings, que movió la nota
**+10,68 puntos** y bajó los tokens un **51,3 %** (`metrica_24`). Sin ese cambio, cualquier medida de
especialización habría sido una medida de verbosidad.

**Y lo segundo que hay que arreglar, medido en la ronda 78:** el instrumento de latencia. Su piso de
ruido entre diez corridas idénticas es del **13,45 %** —**30,4 ms** de resolución—, así que ninguna
palanca de velocidad por debajo de eso es medible ([ADR 0097](adr/0097-latency-resolution-ceiling.md)).
Antes de prometer velocidad hay que saber si el cronómetro la distingue de cero.

## 5. Lo que la visión larga NO exige

Esta es la lista que evita que la `v5.0` se convierta en una excusa para reescribirlo todo. Cada
punto está aquí porque alguien lo propuso y no hace falta.

| no exige | porque |
| --- | --- |
| **un modelo más grande** | el margen de 0,0509 está entre las seis células actuales; un modelo nuevo cambia la vara, no la captura |
| **GPU** | las seis células corren en CPU y el oráculo también; lo que falta es perfil, no FLOPS |
| **nube** | el arnés es local y las 22 puertas también; mover la medida a la nube cambiaría el instrumento |
| **QUIC** | está bloqueado desde la Fase 6 y no toca la especialización; el enrutado no espera al transporte |
| **entrenamiento distribuido** | la telomerasa fusiona adaptadores ya entrenados; la `v5.0` mide elección, no entrenamiento |
| **la NCM** | cerrada como compresor; reabrirla no mueve ni un punto de especialización |
| **garantía de latencia máxima** | es una promesa de la `v4.0` y del ADR 0002, no de la `v5.0` |
| **consenso multi-juez** | un juez mejor sí; tres jueces votando añaden superficie de fallo sin añadir información |
| **reescribir el scheduler** | el reparto Halda ya cumple su criterio; el problema está en lo que se sabe de cada célula |

La lista es tan importante como la visión: **la `v5.0` se consigue con mejor información sobre las
células que ya existen**, no con una arquitectura nueva.

## 6. Hitos

Ordenados por lo que mueven, no por lo que lucen. El porcentaje de la última columna es el que
`scripts/compute-progress.py` recalculará cuando el hito esté hecho.

| hito | versión | qué mueve | cifra que lo cierra |
| --- | --- | --- | --- |
| mapa antes del kilómetro | `3.9.0-rc2` | nada: hace medible lo que ya hay | `37,56 %` comprobado por el paso 22 |
| reglas no negociables en el código | `4.0.0` | nada: impide retroceder | 6 `doc(alias = "regla_X")` y una puerta que las busca |
| **backlog finito y comprobado** | `4.0.0` | nada al producto: impide que la deuda crezca | **≤15 abiertos** con dueño y fecha, paso 24 ([ADR 0045](../adr/0045-backlog-is-finite.md)) |
| **inventario ejecutable** | `4.0.1` | nada al producto: cada ticket con su evidencia | **151 verificadores, 0 huérfanos**, paso 25 ([ADR 0055](../adr/0055-no-orphan-tickets.md)) |
| ARM64 compilado | `4.0.1` | Fase 2: desbloquea la vía C en software | binario de **7 247 808 B**, `e_machine = 0xb7` ([ADR 0054](../adr/0054-route-c-nature-changed.md)) |
| ARM64 probado en placa | `v5.0` | Fase 2 hardware | `uname -a` de la placa ejecutando ese binario |
| laboratorio Docker ejecutado | `v5.0` | Fase 2 hardware | paso 17 deja de ser estático |
| dos máquinas, failover real | `v5.0` | Fase 2 hardware | un nodo muere y la petición sobrevive |
| perfil de célula con más de 5 sondas | `v5.0` | Fase 1 routing | especialización **> 0** con el juez activo |
| organismo > mejor célula | `v5.0` | la tesis | constante 0,5645 → conjunto > 0,5645 |

Los cuatro hitos de hardware son de despliegue. Los de `v5.0` son de medición. **Ninguno de los seis
es una capacidad nueva**, y eso es deliberado: el proyecto no está corto de ideas, está corto de
evidencia sobre las que ya tiene.

## 7. Cómo se gestiona lo que falta

Un proyecto que se mide a sí mismo también tiene que medir **su lista de tareas**, y durante cinco
prompts no lo hizo: se abrieron 121 tickets y se cerraron 63, y cada sesión repetía el mismo trabajo
con otro número. La `v4.0.0` sustituye el contador de tickets por un límite, con cuatro reglas
([ADR 0045](../adr/0045-backlog-is-finite.md)):

1. **Como máximo quince abiertos** ([`backlog.md`](operations/backlog.md)). Si se abre uno, se cierra
   otro. No es un objetivo: es una restricción que se aplica al abrir.
2. **Cada uno con dueño (archivo), fecha, criterio de cierre y criterio de eliminación.** Un ticket sin
   dueño no existe.
3. **Lo que se abandona se documenta con ADR**, con lo que se intentó y cuándo se reabriría. No
   desaparece.
4. **El release se emite con el backlog gestionado, no con el backlog a cero.** Atar la publicación del
   estado del proyecto a un experimento de investigación fue lo que dejó tres prompts sin publicar y un
   backlog creciendo.

Y una puerta lo comprueba: el paso 24 de `verify.sh` falla si hay dieciséis abiertos, si una fila no
declara dueño o fecha, o si un ticket eliminado cita un ADR que no existe. **Una regla sin comando no
se cumple**; esa lección ya estaba aprendida para las once de código y faltaba aplicarla a la lista.

## 8. Cómo se cierra un ticket

El paso 24 controla **cuántos** tickets hay abiertos. La `v4.0.1` añadió lo que faltaba: controlar si
los demás **están cerrados de verdad** ([ADR 0055](../adr/0055-no-orphan-tickets.md)).

Cada una de las 151 filas del inventario declara uno de cuatro estados y una orden de shell que lo
respalda: `test -e <ruta>`, `ls docs/adr/NNNN-*.md`, `git cat-file -e <commit>` o una fila de
`backlog.md`. `scripts/audit-tickets.py` **las ejecuta todas** y publica el resultado. Una fila cuyo
verificador falla no es cerrada: es **huérfana**, y con una sola no hay release.

Dos detalles que hacen que esto no sea un adorno:

1. **El generador se niega a inventar un verificador.** Si una fila no cita una ruta, un ADR, un commit
   o una métrica, `build-ticket-inventory.py` **falla** en vez de escribir un `true` que pasaría
   siempre. Siete filas cayeron en ese caso y se declararon a mano, con su razón escrita en el código.
2. **El control negativo está probado.** Cuatro filas con verificadores imposibles —ruta, ADR, commit
   y fila de backlog inexistentes— salen `huerfano`, y una quinta buena sale `cerrado`.

El prompt 70 pidió «158 tickets». Contados desde los títulos de los cinco prompts de origen son
**151** (121 heredados más 30 del prompt 69, que tuvo treinta y no treinta y dos). El inventario publica
151 y el enunciado se corrige, que es exactamente lo que la puerta existe para hacer.
