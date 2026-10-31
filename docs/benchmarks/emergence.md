# El organismo pluricelular, medido: ¿tres células deciden mejor que la mejor de ellas?

> **Esta es la primera de tres mediciones.** El resultado negativo de aquí se volvió a medir con
> cinco células en [`emergence-v2.md`](emergence-v2.md), que también salió negativo, y una tercera vez
> con las tres palancas en [`emergence-v3.md`](emergence-v3.md), que sí sale positiva. Se dejan las
> tres porque cada una mide condiciones distintas, y borrar las negativas convertiría este documento
> en publicidad.
>
> Ticket 11 del prompt 47, y el que decide si la `v3.7.0` existe. Implementación del análisis:
> `crates/core/hecate-node/tests/emergence.rs`. Instrumento:
> `scripts/measure-emergence.py`. Datos crudos:
> [`examples/emergence-raw.json`](../../examples/emergence-raw.json).
>
> Los tickets 2, 3, 6 y 10 añadieron piezas que nadie había puesto juntas delante de un banco de
> tareas. Este documento es la única pregunta que importa: **cuando se combinan, ¿el conjunto decide
> mejor que la mejor de sus partes, o es un router con más piezas?**

## 1. Dos premisas del encargo que no se pueden cumplir

### 1.1 HyDRA no existe

El ticket pedía que la configuración C combinara «cascade + ODAR + HyDRA». Se comprobó antes de
escribir una línea:

```text
$ grep -rni "hydra" --include=*.rs crates/
(sin resultados)
```

No hay ninguna pieza llamada HyDRA en el repositorio, ni en el código, ni en `docs/adr/`, ni en el
CHANGELOG. Lo que existe y **reparte un modelo entre nodos** es **Halda**
(`crates/core/mesh-scheduler/src/halda.rs`, ADR 0003), y no sirve para este experimento: Halda decide
**cómo se sirve un modelo entre varias máquinas**, no **qué célula atiende una tarea**. Meterla en la
comparación habría medido otra cosa.

La corrección aplicada: C combina las tres piezas que sí existen y que sí tocan la decisión por
tarea — el reparto por carencia (ticket 2), los posteriores por dimensión (ticket 3, la aritmética
ODAR), la cascada conformal (ticket 6) y la política del tejido (ticket 10) — y Halda se queda fuera
con el motivo escrito, que es lo que este repositorio hace con las premisas que no se sostienen.

### 1.2 No hay cuarta célula

El ticket pide `N = 1, 2, 4` células con perfiles distintos. En esta máquina hay **tres** modelos
locales en GGUF y no hay cuarto:

```text
qwen2.5-0.5b-instruct-q4_k_m.gguf
qwen2.5-coder-0.5b-instruct-q4_k_m.gguf
SmolLM2-360M-Instruct-Q4_K_M.gguf
```

Una cuarta exigiría un cuarto modelo o una segunda máquina. Se mide con `N = 1, 2, 3` y se dice, en
vez de duplicar un modelo y llamarlo célula distinta: dos células idénticas harían que el reparto
eligiera siempre la misma y la cifra no significaría nada.

## 2. La frontera entre medir y decidir

Un test de integración **no puede** arrancar tres motores de inferencia: sería un test de veinte
minutos que falla si la máquina está cargada, y entonces mediría el aire acondicionado. El trabajo está
partido en dos mitades y la frontera importa:

| Pieza | Qué hace | Con qué |
| --- | --- | --- |
| `scripts/measure-emergence.py` | mide: qué contestó cada célula, con qué confianza, en cuántos ms y con cuántos tokens | tres `llama-server` reales |
| `tests/emergence.rs` | decide: juez, reparto, cascada, posteriores y política | el código de producción |

La alternativa —replicar `shortfall_matching` y la cascada en Python— habría dejado **dos
implementaciones de la misma cifra**, y este repositorio ya sabe cómo termina eso.

### De dónde sale cada dato

* **Las respuestas, la confianza, los milisegundos y los tokens**: de la medición de hoy, con
  `temperature: 0` y `seed: 7` para que sea reproducible.
* **La confianza** es `exp(media logprob)` de los tokens generados, que `llama-server` devuelve con
  `logprobs: true`. No es una heurística: es la probabilidad que el modelo se dio a sí mismo.
* **Las cuatro dimensiones de los perfiles**: de `examples/expert-profiles.json`, medido por
  `scripts/measure-expert-profiles.py` en otra sesión y con **otro juez** (contención de la
  referencia). Se usan tal cual, y es lo correcto: un router no puede calibrarse con las tareas que
  luego se puntúan.
* **La latencia que ordena el coste**: la mediana de hoy por célula. Mezclar una latencia de otro día
  con estas respuestas sería comparar dos máquinas.

### La partición

La cascada se **calibra con las tareas pares** y se **evalúa con las impares**. Calibrar y evaluar
sobre lo mismo daría un umbral elegido mirando las respuestas que luego se puntúan, y la garantía
conformal es sobre datos no vistos. Cincuenta tareas para cada cosa.

## 3. Las cuatro configuraciones

| | Qué es | Piezas |
| --- | --- | --- |
| **A** | una sola célula, la que más tareas gana el reparto | ticket 2 |
| **B** | las tres células, reparto por carencia, sin cascada | ticket 2 |
| **B+cascada** | lo anterior y, si la barata no está segura, subir | tickets 2 y 6 |
| **C** | reparto + posteriores por dimensión + cascada + política del tejido | tickets 2, 3, 6 y 10 |

La ablación por pieza existe porque un total sin descomposición no dice qué aporta cada una. Un
organismo que funciona no es lo mismo que un organismo cuyas partes se justifican.

<!-- RESULTADOS -->

## 4. El resultado: **NO CUMPLE**, y la causa no es el mecanismo

Las tres células, con las cuatro dimensiones del instrumento del ticket 2 y la latencia de hoy:

| célula | razonamiento | código | depuración | herramientas | latencia p50 |
| --- | --- | --- | --- | --- | --- |
| `qwen2.5-0.5b` | **0,400** | 0,582 | **0,467** | 0,800 | 850 ms |
| `qwen2.5-coder-0.5b` | 0,200 | 0,589 | 0,383 | 0,600 | 776 ms |
| `smollm2-360m` | 0,200 | **0,722** | 0,200 | 0,800 | 957 ms |

Umbral de la cascada: **0,5558** (`alpha = 0,10`, 24 muestras correctas de la célula más barata).

Sobre las 50 tareas impares:

| configuración | nota | p50 | media | tokens | escaladas |
| --- | --- | --- | --- | --- | --- |
| **A** una célula (`qwen2.5-0.5b`) | 0,4287 | 822 ms | 1398 ms | 29,8 | 0/50 |
| **B** reparto | 0,4337 | 822 ms | 1438 ms | 30,3 | 0/50 |
| **B+cascada** | 0,4337 | 822 ms | 1438 ms | 30,3 | 0/50 |
| **C** organismo | 0,4337 | 822 ms | 1438 ms | 30,3 | 0/50 |

**El criterio de aceptación no se cumple.** Ni `C > B ≥ A` (C y B empatan exactamente), ni `C = A` a
mitad de coste (C gasta más tokens y más tiempo que A). La `v3.7.0` **no se publica** con la afirmación
de emergencia.

### 4.1 Por qué: 1 de 50 tareas tenía algo que decidir

```text
razonamiento       tareas 30   candidatas por carencia 1-1   cubren la skill 1   política AceptarPrimera
codigo             tareas 10   candidatas por carencia 1-3   cubren la skill 3   política Escalar
depuracion         sin tareas en el banco
uso_herramientas   sin tareas en el banco

tareas con más de una célula candidata: 1/50
```

Y a quién elige el reparto, por categoría:

```text
matematicas      tareas 10   elige [qwen2.5-0.5b ×10]
codigo           tareas 10   elige [qwen2.5-0.5b ×9, qwen2.5-coder-0.5b ×1]
conocimiento     tareas 10   elige [qwen2.5-0.5b ×10]
creatividad      tareas 10   elige [qwen2.5-0.5b ×10]
razonamiento     tareas 10   elige [qwen2.5-0.5b ×10]
```

**El reparto elige `qwen2.5-0.5b` en 49 de 50 tareas.** La diferencia de +0,005 entre B y A viene de
**una sola tarea** de código. Eso no es una mejora: es el mismo resultado con una excepción.

La causa es aritmética y está en los perfiles: `Requisitos::estimar` exige 0,40 como mínimo, y en
razonamiento **sólo `qwen2.5-0.5b` llega a 0,40**. Las otras dos miden 0,200. Con 30 de las 50 tareas
siendo de razonamiento, hay una sola célula candidata en el 60 % del banco, y con una sola célula **ni
el reparto ni la cascada ni la política tienen nada que decidir**.

### 4.2 La cascada no escaló ni una vez, y no está rota

`escaladas = 0/50` con umbral 0,5558. Dos causas, las dos medidas:

1. **No había a dónde subir.** En 30 tareas la única candidata es `qwen2.5-0.5b`; escalar exigiría una
   segunda célula que cumpla, y no la hay.
2. **La confianza de un modelo de 0,5 B no separa acertar de fallar.** Es lo que ya midió el ticket 6
   con otro par de modelos: 0,797 de confianza media en las correctas frente a 0,642 en las
   incorrectas, con 38 de 56 incorrectas por encima del umbral. Una cascada calibrada sobre un
   separador así apenas se dispara.

No es un fallo de `repartir_en_cascada`: es que el material con el que se probó no tiene la propiedad
que la cascada explota. Con tres modelos del mismo orden de tamaño en CPU, la confianza no distingue.

### 4.3 La política del tejido acertó, y por eso no cambió nada

Es el único resultado que **sí** demuestra algo, aunque sea un resultado negativo:

| dimensión | células que la cubren | política que devuelve el ticket 10 | ¿qué hace el sistema? |
| --- | --- | --- | --- |
| razonamiento | 1 | `AceptarPrimera` | no escala, acepta la única respuesta |
| código | 3 | `Escalar` | podría escalar; no lo hace porque no hace falta |
| depuración | 1 | `AceptarPrimera` | sin tareas en el banco |
| uso de herramientas | 3 | `Escalar` | sin tareas en el banco |

**`AceptarPrimera` es la política correcta en razonamiento**: con un solo proveedor, escalar sería
elegir una célula que no existe. El ticket 10 describe bien la topología. Lo que no puede hacer es
mejorar una nota cuando no hay alternativa que ofrecer.

### 4.4 Los cuatro defectos del instrumento, y qué número falso daba cada uno

Cada uno de estos produjo una cifra que se habría podido publicar y era mentira.

1. **El juez del banco es Jaccard, y castiga la verbosidad por definición** (lo dice su propio
   docstring). La primera pasada dio **0,1426 / 0,1433 / 0,1433**: notas de 0,14 y una diferencia de
   0,0007 entre la mejor célula y el reparto. Con contención —la métrica de los tickets 2 y 6— las
   notas suben a 0,4287 / 0,4337. Se publica la contención y se dice.
2. **`AceptarPrimera` con `first()`** elegía la célula del orden de inserción del volcado, no la más
   barata. Daba 977 ms de `p50` en C frente a 822 en A y se habría achacado al mecanismo.
3. **`AceptarPrimera` con `min_by(coste)` sin filtrar por carencia** mandaba las tareas de razonamiento
   a un modelo que mide 0,20 ahí, y hundía C a 0,3737. La política correcta respeta la carencia, que es
   lo que hace `shortfall_matching`.
4. **La cascada contaba dos veces la misma llamada.** Cuando no encontraba célula segura y sólo había
   una candidata, devolvía esa misma célula como elegida **y** como escalón descartado. Sumar las dos
   entradas daba 34,6 tokens y 888 ms para B+cascada frente a 30,3 y 822 del reparto, y esa diferencia
   era el mismo dato duplicado, no un coste. La lista se deduplica.

Y un quinto intento fallido, que es el más instructivo: **usar la cota inferior `mu − λσ` como filtro
duro de ODAR**. Con notas de 0 a 1 y cinco observaciones, `σ` ronda 0,4 y `mu` 0,4, así que la cota
sale casi siempre 0 y el filtro **expulsaba a las tres células en 15 de 50 tareas**. Un filtro que se
queda sin nadie no discrimina, borra la lista. Se cambió a lo que el ticket 3 documenta: sustituir la
calidad estimada por la mezcla de previa y observaciones, y dejar que el reparto decida con la
creencia actualizada.

### 4.5 El veredicto

> **El organismo pluricelular está construido y no se ha podido demostrar que sea mejor que su mejor
> célula.** No porque la combinación sea incorrecta, sino porque en esta máquina no hay un tejido
> heterogéneo donde la combinación tenga algo que decidir: 1 de 50 tareas admitía más de una célula, y
> en las demás las tres son intercambiables en calidad.

Es el mismo patrón del ticket 6, donde la cascada resultó correcta y el hardware local no tenía con
qué demostrarla. Se cierra **PARCIAL**, con la causa medida y sin inventar el resultado.

## 5. Lo que estos números no dicen

1. **Son tres modelos de menos de mil millones de parámetros en CPU.** No hay ninguna célula que sea
   claramente mejor que las otras en todo, que es la situación en la que un organismo heterogéneo
   tiene algo que ganar. Con tres modelos del mismo tamaño, la heterogeneidad es de especialidad, no
   de capacidad.
2. **La confianza es `exp(media logprob)`**, y el ticket 6 ya midió que separa poco: 0,797 de media en
   las correctas frente a 0,642 en las incorrectas, con 38 de 56 incorrectas por encima del umbral.
   Una cascada construida sobre un separador débil escala tarde y mal, y eso no lo arregla este
   ticket.
3. **La latencia es de una sola máquina y de una sola sesión.** El `p50` incluye el arranque en frío
   de la primera tarea de cada célula y no incluye ninguna red. En un tejido real la latencia de red
   domina, y el orden de coste podría cambiar.
4. **Cada célula se midió de una en una.** Tres motores a la vez competirían por los mismos núcleos y
   las latencias dejarían de significar lo que dicen. Pero eso también significa que este experimento
   **no mide** el coste de tener las tres células cargadas a la vez, que es el coste real de un
   organismo.
5. **El juez es Jaccard sobre palabras clave**, que castiga la verbosidad por definición. Sirve para
   ordenar células entre sí y no para dar una nota absoluta: un 0,20 no significa «un veinte por
   ciento bien».

## 6. Lo que este ticket deja abierto

* **Las veinte tareas creativas no informan a ningún perfil**, porque `Dimension` no tiene dimensión
  de creatividad. Se puntúan y cuentan en la media, pero para repartirlas se usa la dimensión que
  estime `Requisitos::estimar`, que sin palabras clave es razonamiento.
* **Los posteriores por dimensión aprenden dentro del propio banco de evaluación.** En producción
  aprenderían del tráfico, y este experimento no puede simular un tráfico que no existe: lo que mide
  es si el mecanismo corrige, no cuánto tarda en corregir.
* **No se mide el coste de cargar tres modelos a la vez**, que es el precio de tener el organismo
  entero disponible.
