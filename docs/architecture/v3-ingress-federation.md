# El ingress como orquestador distribuido

> **Estado:** documento de estado real. Describe nueve cosas que ahora funcionan de verdad
> (profundidad incremental, ingesta y emisión de anuncios, autenticación del ingest, lectura
> replicada, una cabeza de códigos entrenada, el tapping dinámico por especialidad, el
> descubrimiento activo por consulta, la verificación del par antes de reenviar y la elección entre
> varios especialistas) y **siete que no** (difusión epidémica a escala, TLS, cancelación del
> trabajo en el motor externo, la NCM del paper, el entrenamiento del transformer, la reputación de
> los pares que contestan y un agregador con criterio de calidad). Cada afirmación lleva al test o a
> la medición que la respalda.

---

## 1. Qué cambió

Antes de esta versión el ingress tenía una decisión y una sola salida: elegía un experto y, si era
remoto, mandaba **una** petición. Tres piezas nuevas cambian eso.

| Pieza | Antes | Ahora |
| --- | --- | --- |
| Profundidad del cómputo | `forward()` completo o nada | `forward_levels(a, n)` con `n` tramos |
| Cómo se conoce un par | mDNS o `--ingress-seed` | además, `POST /v1/gossip` **y emisión propia** |
| Cómo se atiende un remoto | una petición a un nodo | fan-out a `k` réplicas, gana la primera que acierta |
| Códigos desde activaciones | no existía el puente | `FrameProjection` + `NcmCodeHead` entrenada |

---

## 2. Profundidad incremental (`forward_levels`)

```python
partials = fragment.forward_levels(activations, levels=3)
# len(partials) == 3, cada tensor con la forma de la entrada
# partials[-1] == fragment(activations)   ← sólo si levels == num_layers
```

Los `num_layers` bloques se reparten en `levels` tramos contiguos lo más iguales posible (7 en 3
da 3-2-2, no 2-2-3). Un tramo **nunca** queda vacío: `levels > num_layers` lanza `FragmentError`
en vez de inventar un nivel fraccionario.

**Qué es:** cómputo real del transformer, truncado. Un nodo puede contestar con `levels=1` y
afinar con más profundidad sin recalcular desde cero.

**Qué no es:** la predicción de códigos por niveles de la NCM del paper. Aquí no hay cabezas de
código, ni libros con granularidad distinta por nivel, ni *nested dropout*. Se intentó plantear
esa versión primero y se midió que era teatro: dos cabezas `nn.Linear` con semillas distintas,
sobre las mismas activaciones, coincidían en **0 de 5** posiciones. Una proyección aleatoria no
es un predictor, y el test que sólo comprueba formas lo habría aprobado.

Los tests que sostienen esto: `test_forward_levels_completo_coincide_bit_a_bit_con_forward`,
`test_cada_nivel_ejecuta_exactamente_su_bloque`, `test_el_reparto_en_tramos_no_deja_huecos`.

---

## 3. Anuncios por gossip

### 3.1 El bucle de emisión (la primera mitad)

```mermaid
sequenceDiagram
    participant Par as nodo-b
    participant In as ingress de nodo-a
    participant Reg as NodeRegistry
    participant Rt as ExpertRouter

    Par->>In: POST /v1/gossip {node_id, host, ingress_port, models, skills}
    In->>In: absorb_gossip(payload)
    In->>Reg: upsert(DiscoveredNode, source="gossip")
    In->>In: declara skills de los modelos anunciados
    Note over In: petición siguiente
    In->>Reg: snapshot()
    Reg-->>In: nodo-b
    In->>Rt: route(query, registry, fanout)
    Rt-->>In: nodo-b como réplica
```

`GossipPayload` sustituye al `String` opaco. Un anuncio sólo entra si trae `node_id`, `host` y un
`ingress_port` en `1..=u16::MAX`: sin URL no hay a dónde enviar, y un par a medias en el registro
es un candidato que el router elegiría para fallar después. Un nodo tampoco se registra a sí mismo:
eso le daría al router una puerta trasera para elegirse saltándose la preferencia local.

**Apagado por defecto.** `--gossip-ingest` lo enciende. El motivo es concreto: el endpoint muta el
enrutado **sin autenticación**, así que cualquiera que alcance el puerto puede anunciarse como
experto y recibir los prompts del clúster. Con el flag apagado se responde `404`, no `403`, para no
anunciar la existencia de la ruta a quien escanee el segmento. Cuando el token del enjambre se
conecte al ingress, éste es el primer sitio donde debe exigirse.

**Sigue faltando la difusión.** Este código recibe; nadie envía. No hay bucle que cada intervalo
elija vecinos con `select_peers` y mande mensajes. `clippy` lo detectó con un `dead_code` mientras
la función sólo existía para los tests, y la respuesta correcta fue conectar la recepción, no
silenciar el aviso.

Tests: `un_anuncio_de_gossip_entra_por_el_endpoint_y_llega_al_router`,
`un_anuncio_de_gossip_hace_que_el_router_conozca_al_par` (por HTTP contra el binario real),
`sin_la_bandera_el_endpoint_de_gossip_no_existe`.

---

### 3.2 Autenticación del ingest

```mermaid
sequenceDiagram
    participant A as nodo-a (sin semillas)
    participant B as nodo-b (semilla → A)

    loop cada --gossip-interval-ms
        B->>A: POST /v1/gossip {node-b, host, port, models, skills}
        A->>A: absorb_gossip → NodeRegistry
    end
    Note over A: B ya está en el registro de A
    loop cada --gossip-interval-ms
        A->>B: POST /v1/gossip {node-a, host, port, models, skills}
        B->>B: absorb_gossip → NodeRegistry
    end
```

El emisor reconstruye el anuncio **en cada ronda** a partir del estado vivo, de modo que un cambio
de modelos o de skills viaja en el siguiente periodo sin reiniciar. `--gossip-fanout` elige cuántos
pares reciben cada ronda con `select_peers`; por defecto **3**.

### 3.3 El reenvío, y por qué el fan-out sólo puede bajar después

```mermaid
sequenceDiagram
    participant A as nodo-a
    participant B as nodo-b
    participant C as nodo-c

    Note over A,C: topología en cadena A—B—C<br/>A y C sólo conocen a B
    C->>B: anuncio de C (hop 0)
    B->>B: absorb_gossip → registra C
    B->>A: reenvía el anuncio de C (hop 1)
    A->>A: absorb_gossip → registra C
    Note over A: A ya enruta el modelo de C<br/>sin haber hablado nunca con C
```

Un anuncio recibido se pasa al emisor por un canal `mpsc` sin cota y éste lo reenvía a `fanout`
vecinos **distintos del origen**. Dos salvaguardas impiden que eso sea un bucle: `MAX_GOSSIP_HOPS = 3`
corta por profundidad y la deduplicación por `message_id` corta por repetición.

**El orden importa y no es un detalle de estilo.** Sin reenvío, bajar el fan-out de «todos» a 3
*empeora* el descubrimiento: cada nodo avisa a menos pares y nadie pasa la voz, así que la
cobertura cae en el mismo factor y sólo se gana menos tráfico de anuncios. Con reenvío, cada
anuncio abre `fanout` frentes nuevos y el alcance crece de forma exponencial hasta saturar, que es
la propiedad que hace útil el gossip. Por eso las dos cosas llegaron en el mismo cambio.

Test: `un_anuncio_llega_a_un_nodo_que_no_lo_conocia_directamente`. Se comprobó **que falla** si se
desactiva el reenvío, que es lo único que distingue un test de una tautología.

**Qué sigue faltando.** El grafo de destinatarios es el registro local, no la topología: si el
grafo de conocidos está mal conectado, la difusión no alcanza y nada lo detecta. Eso es
anti-entropy —reconciliación de vistas— y no está.

**Qué es y qué no es.** Es **empuje con reenvío de vecindario**: cada nodo cuenta lo suyo, el
receptor lo incorpora y lo pasa a `fanout` vecinos distintos del origen. Basta para que un nodo
nuevo aparezca sin semilla manual y para que un nodo a dos saltos se entere, que eran los huecos.

Test: `un_nodo_aparece_en_el_registro_del_otro_sin_intervencion_manual`, con dos procesos reales:
B arranca con la semilla de A, A no conoce a nadie, y **A acaba enrutando el modelo de B** sin que
nadie escriba en su registro.

### 3.4 La mitad receptora

`--gossip-token <t>` exige `Authorization: Bearer <t>`. Sin la cabecera o con un token distinto se
responde **`401`**, no `404`: la ruta ya está documentada y fingir que no existe sería teatro. Se
eligió `401` porque el silencio sólo tiene sentido cuando el endpoint no está anunciado en ningún
sitio, y aquí está.

Tres decisiones que no son obvias:

1. **La comparación no corta al primer byte distinto.** Acumula diferencias con `|` y suma la
   diferencia de longitudes, así que el tiempo no depende del prefijo que acierta. Un `==` filtra el
   token por temporización; medirlo por LAN es incómodo, escribirlo bien cuesta cuatro líneas.
2. **Un token vacío no autentica nada.** Fallar cerrado es lo único defendible si la configuración
   quedó en blanco, y `--gossip-token ""` es un error de arranque, no una ruta abierta.
3. **Sin token, la ruta queda abierta y el arranque lo grita por `warn`.** La alternativa —cerrar
   cuando no hay token— rompería los laboratorios y empujaría a la gente a `--no-verify`; el aviso
   es lo que hace que la decisión sea consciente.

Tests: `el_anuncio_de_gossip_exige_el_token_cuando_esta_configurado` (por HTTP contra el binario),
`sin_token_un_anuncio_es_401_y_no_entra_en_el_registro`,
`el_esquema_bearer_no_distingue_mayusculas_pero_el_token_si`,
`un_token_de_longitud_distinta_no_coincide`.

---

## 3.bis Declarar un par a mano: `--ingress-seed` (v3.4.0)

mDNS es multicast y en algunas redes no funciona; el gossip necesita al menos un vecino conocido
para arrancar. La semilla es la vía explícita: el operador declara el par y el nodo no adivina nada.

```text
--ingress-seed id=url[,modelo][,skill:valor][,latencia:ms]
```

Hasta la `v3.3.0` sólo había dos campos —identificador y, opcional, modelo— y eso dejaba dos huecos
que la fila 28 de `docs/audit/divergences.md` tenía anotados:

| Campo | Qué resuelve | Antes |
| --- | --- | --- |
| `skill:valor` | La especialidad de **ese par** | Sólo `--skill modelo=skill`, y dos pares con el mismo modelo compartían etiqueta |
| `latencia:ms` | Su latencia **declarada** | El par entraba sin `latency_ms` y todos recibían `UNKNOWN_PEER_LATENCY_MS` |

**La skill del par gana a la del modelo.** `build_registry` consulta primero el mapa por `node_id` y
sólo si no hay nada cae al mapa por modelo, que es el que llena `--skill` y el que el gossip puede
transportar (`GossipPayload::with_skill` viaja por modelo, no por nodo). Se conserva porque sigue
siendo la forma barata de etiquetar un modelo entero y porque retirarla rompería a quien ya la usa.

**La latencia entra por donde ya entraba.** La semilla la escribe en `capacities[latency_ms]`, que es
el mismo canal que usa el anuncio de mDNS, así que `build_registry` no sabe —ni necesita saber— si el
dato vino por multicast o por línea de órdenes. Sigue siendo **declarada**: se envuelve en
`LatencyEstimate::declared` y no se publica como medición.

**Un campo desconocido es un error, no un modelo.** `skill=math` (con `=` en vez de `:`) se leería
como un par que sirve un modelo llamado `skill=math`: no enrutaría nunca y el síntoma aparecería en
un `404` lejos del arranque. El parser falla al arrancar y nombra la clave que sobra.

Con esto se puede montar una flota heterogénea —latencias distintas, especialidades distintas por
nodo— sin tocar el código, que es lo que faltaba para que el test de dos máquinas pudiera medir algo.
Lo que **sigue** sin poder hacerse desde la línea de órdenes es cambiar la latencia de un par que se
descubre por mDNS: su anuncio no lleva ese campo.

---

## 4. Lectura replicada (*hedged request*)

Si el modelo lo sirven `k` pares, se les pide a todos a la vez y se devuelve **la primera respuesta
que acierta**.

### 4.1 Por qué «la primera que acierta» y no «la primera que contesta»

Quedarse con el primero en responder devolvería el error más rápido teniendo una réplica sana a
punto de contestar. Eso no es una optimización, es un fallo. Se descartan las respuestas 5xx y se
sigue esperando; si todas fallan se devuelve la última que falló, que informa más que un 502
genérico.

### 4.2 La cuenta de la latencia de cola, sin adornos

Con latencias independientes de distribución `F`:

$$P(\min > x) = (1 - F(x))^k$$

De ahí, exacto:

| Fan-out | El percentil 99 de la lectura replicada equivale a… |
| --- | --- |
| `k = 1` | el percentil 99 de un par |
| `k = 2` | el **percentil 90** de un par |
| `k = 3` | el **percentil 78** de un par |

Es ganancia de **cola**, no de mediana. El supuesto de independencia es fuerte y probablemente
falso en la práctica: dos réplicas en el mismo segmento comparten conmutador, así que sus colas
están correlacionadas y la ganancia real será menor. **No se ha medido en este repositorio.**

### 4.3 El coste, que es real

- **`k` veces el cómputo del experto.** Con `k=2`, el clúster hace el doble de trabajo.
- **El perdedor se cancela en local, no en el par.** Al ganar una réplica se suelta el futuro, se
  cierra el socket y el par lo ve (`FIN` → `read()` devuelve `Ok(0)`). Pero **la petición ya
  salió**: el experto remoto ejecutó el cómputo igual. Cancelar eso necesita identificador de
  petición y endpoint de cancelación, que el protocolo no tiene.
- **Añadir máquinas no vuelve el sistema más rápido por sí solo.** Recorta la cola hasta el límite
  del fan-out; a partir de ahí lo único que crece es el coste.

Por eso la respuesta lleva `replicated_read: k` cuando hubo fan-out: el coste no se esconde.

### 4.4 La cancelación, medida desde el otro lado

```mermaid
sequenceDiagram
    participant I as ingress
    participant R as réplica rápida (10 ms)
    participant L as réplica lenta (800 ms)

    I->>R: POST /v1/completions
    I->>L: POST /v1/completions
    R-->>I: 200 (10 ms)
    I->>L: cancel_losers() → se suelta el futuro → FIN
    Note over L: al despertar, read() devuelve Ok(0)<br/>y el par cuenta la conexión colgada
    I-->>I: responde con la de R<br/>hedges_cancelled += 1
```

Soltar el futuro arrastra el `TcpStream` que lleva dentro, así que el socket se cierra. Se hace en
`cancel_losers`, con nombre y contador, en lugar de dejar que ocurra al salir de ámbito: lo que no
tiene nombre no se puede probar, y esto es un coste que el operador tiene derecho a ver.

El test lo comprueba **desde los dos lados** a propósito. El ingress dice cuántas perdedoras cerró
(`hedges_cancelled` en `/health`), y el par dice si dejó de tener a alguien escuchando (su lectura
devuelve `Ok(0)`). Un contador del ingress solo podría mentir; el `FIN` que llega por el cable, no.

### 4.5 El test que lo demuestra

Dos pares falsos escritos a mano en el propio test —uno a 10 ms y otro a 600 ms—, anunciados por
gossip, y una petición al nodo real:

```
text            == "rapido"
replicated_read == 2
transcurrido    <  400 ms     ← si fallara el hedged read, serían ~600 ms
```

Los pares falsos **no comparten código** con el cliente ni con el servidor que se prueban: si lo
compartieran, un mismo fallo de análisis pasaría inadvertido en los dos lados.

Test: `la_lectura_replicada_devuelve_la_del_par_rapido`.

---

## 5. La cabeza de códigos NCM

### 5.1 El puente que faltaba, medido antes de construirlo

El tokenizador produce tramas de `frame_dim = 16`; el fragmento espera activaciones de
`d_model = 24`. **No estaban conectados**, y no es una sospecha: pasarle tramas al fragmento lanza
`FragmentError: dimensión 16 != d_model 24`, y hay un test que fija ese desajuste antes de tender
el puente.

```
texto ──text_to_frames──▶ [N, 16] ──FrameProjection──▶ [N, 24] ──NcmLayerFragment──▶ [N, 24]
                                  (matriz congelada, sembrada)                        │
                                                                                      ▼
                                                         NcmCodeHead: Linear(24 → 32·3)
                                                                                      │
                                                              [N, 32] × 3 niveles ────┘
                                                                                      │
                                                            tokenizer.decode_levels ──▶ tramas
```

`FrameProjection` **no está entrenada**: es la matriz de *embedding* de entrada que un transformer
real aprende y que aquí se fija con una semilla para que los experimentos sean reproducibles.
Entrenarla exigiría un objetivo para el fragmento, que este repositorio no tiene.

### 5.2 La medición

Corpus: el `README.md` del repositorio (2 054 tramas). Corte **temporal**: 80 % inicial para
ajustar, 20 % final para medir. Evaluar sobre lo mismo que se entrena mediría memorización —una
capa de 24×96 memoriza 1 600 puntos sin despeinarse y daría un 100 % sin significado—, así que la
partición es lo único que hace interpretable el número.

| Métrica | Valor |
| --- | --- |
| Pérdida (entropía cruzada) | 2,5596 → **1,4580** |
| Precisión de validación (20 % final) | **53,77 %** |
| Azar (1/32) | 3,12 % |
| Veces el azar | **×17,2** |
| Precisión de entrenamiento | 55,16 % |
| Nivel 1 / 2 / 3 en validación | 0,72 / 0,56 / **0,34** |

Dos lecturas honestas:

- **No hay sobreajuste apreciable**: validación (53,77 %) está pegada a entrenamiento (55,16 %). La
  cabeza aprendió la geometría del libro de códigos, no posiciones concretas.
- **La jerarquía se ve en los números**: el nivel 1 se predice al 72 % y el 3 al 34 %. Es lo que
  cabe esperar de una cuantización residual —el primer nivel explica el grueso y cada uno siguiente
  corrige menos—, y es evidencia de que la curva `decode_levels` no es decorativa.

Reproducible con `python scripts/train_ncm_head.py --epochs 40`.

### 5.3 `generate_coarse_to_fine`: lo que el nombre promete y lo que no

Los códigos de los tres niveles se predicen **en paralelo**, de una sola pasada: la cabeza ve la
activación una vez y emite los tres bloques de logits. Lo único progresivo es la **reconstrucción**,
que suma centroides nivel a nivel.

En la NCM del paper cada nivel se predice **condicionado** al anterior. Aquí no, y el docstring lo
dice en la primera frase para que nadie lea el nombre y asuma la mecánica. Faltan además las otras
dos piezas del mecanismo: libros con granularidad distinta por nivel y *nested dropout*.

**Y una advertencia que hay que dar junto al número:** la cabeza aproxima lo que el tokenizador
calcula en forma cerrada (`argmin` de la distancia al libro). No lo sustituye. Su utilidad es
predecir códigos **desde activaciones**, donde el tokenizador no tiene nada que decir.

Tests: `test_entrenar_baja_la_perdida_y_supera_al_azar`,
`test_el_ultimo_nivel_equivale_a_decodificar_los_codigos_predichos`,
`test_generate_coarse_to_fine_es_progresivo_y_rechaza_niveles_invalidos`,
`test_la_proyeccion_une_las_dos_dimensiones`.

---

## 6. Tapping dinámico: el registro se reconstruye en cada petición

El ticket de la `v2.1.0` pedía «tapping dinámico»: que un nodo que anuncia una especialidad por
gossip empiece a recibir tráfico de esa especialidad **sin reiniciar el ingress**. El mecanismo ya
existía desde la `v2.0.0`; lo que faltaba era decirlo aquí y comprobar que no se rompe.

### 6.1 Cómo funciona

`IngressState::build_registry()` construye el `ExpertRegistry` **en cada petición**, leyendo el
`NodeRegistry` que el gossip mantiene. No hay caché del registro de expertos, así que no hay nada
que invalidar:

| Paso | Dónde | Qué hace |
| --- | --- | --- |
| 1 | `POST /v1/gossip` → `absorb_gossip` | Escribe nodo, modelos y `skills` en el `NodeRegistry` |
| 2 | `build_registry()` | Traduce el `NodeRegistry` a `ExpertRegistry`, en cada petición |
| 3 | `routes()` | El router elige por especialidad sobre el registro recién construido |

No hay `select!` ni notificación: el registro es una **función** del estado del gossip, no una copia
que haya que mantener sincronizada. Eso hace imposible la clase de fallo en la que el gossip sabe
algo y el router no.

### 6.2 La espera, que es la parte que sí se añadió

Un registro reconstruido en cada petición resuelve el «no hay que reiniciar», pero no el «el anuncio
llega 150 ms después de que la petición entre». Para eso está `--discovery-wait-ms` (200 ms por
omisión): si la petición llega sin destinatario y hay forma de que algo llegue (`--gossip-ingest` o
`--gossip-relay`), el ingress **reintenta el enrutado cada 10 ms** hasta que la ventana expira. Si
en ese tiempo aparece un nodo que declara la especialidad, la petición se rescata; si no, sale el
`404` con el diagnóstico.

Los dos contadores de `/health` cierran el argumento: `discovery_waits` dice cuántas veces se
esperó y `discovery_rescued` cuántas veces la espera sirvió de algo. Una espera que no rescata nada
es latencia regalada, y sin el contador nadie lo sabría.

### 6.3 Qué es y qué no es

> **Actualizado en la `v2.2.0`.** Esta sección describía la `v2.1.0`, donde lo único que había era
> una espera. La **espera** sigue siendo pasiva —y el texto de abajo la describe bien— pero ya no es
> el único mecanismo: la sección 7 añade la **consulta activa**, que sí pregunta. El `404` sólo usa
> la espera cuando no hay a quién preguntar.

**Es** una espera pasiva: el ingress aguanta la petición y mira si el gossip trae al experto.

**No es** una solicitud. La espera no pregunta «¿quién sabe matemáticas?» ni recibe respuestas: eso
es lo que hace la consulta de la sección 7, con su propio tipo de mensaje, su correlación y su
defensa contra amplificación.

La diferencia importa para quien lea esto desde fuera: con **solo** la espera, el descubrimiento
depende de que el otro nodo **emita** su anuncio en ese periodo. Si el periodo de gossip es de 5 s
y la espera de 200 ms, la espera acierta el 4 % de las veces. Subir la espera no arregla eso; la
consulta activa sí, y sin tocar el periodo.

### 6.4 Tests

| Test | Qué demuestra |
| --- | --- |
| `un_nodo_que_anuncia_su_skill_mientras_se_espera_rescata_la_peticion` | Arranca sin nadie que declare `math`, la petición entra, y el anuncio llega **150 ms después**: la petición se resuelve reenviando al par que apareció, y `/health` lo cuenta |
| `sin_espera_el_mismo_escenario_sigue_dando_404` | Con `--discovery-wait-ms 0` el mismo anuncio ya no llega a tiempo: control que impide que el anterior pase por casualidad |
| `el_404_dice_si_faltaba_la_especialidad_o_el_modelo` | El error distingue «nadie declara la skill X» de «nadie sirve el modelo Y», y lista lo que sí hay |
| `el_ingress_hace_tapping_en_la_ia_que_declara_la_especialidad` | Con `--skill llama=math` y una petición de derivadas, el tráfico va al nodo de matemáticas y no al general |
| `con_modelo_explicito_la_skill_sigue_filtrando_y_no_redirige` | Un modelo explícito manda: la especialidad filtra pero no redirige |

El primero comprueba también la latencia (`≥ 150 ms`) para demostrar que se **esperó**, y no que el
par estuviera ya registrado. Esa es la diferencia entre un test que mide el mecanismo y uno que lo
roza.

---

## 7. Descubrimiento activo: preguntar en vez de esperar

La sección 6.3 terminaba con una deuda explícita: el descubrimiento era **pasivo**. El ingress
aguantaba la petición y miraba si el gossip traía al experto, pero nunca preguntaba. Con un
periodo de anuncio de 5 s y una ventana de 200 ms, la espera acertaba el 4 % de las veces, y
subirla sólo añadía latencia a un `404` que de todos modos es un fallo.

Desde la `v2.2.0` el ingress **pregunta**.

### 7.1 El mensaje

`GossipMessage` gana un campo `kind` con dos valores: `announce` (lo que había) y `peer_query`.
Una consulta lleva `wanted_skills` y `wanted_model`, y su `payload` es **el anuncio de quien
pregunta**: así el nodo que contesta sabe a quién contestar y una consulta sirve para los dos
sentidos.

El campo es opcional en el formato. Un anuncio de una versión anterior no lo trae y se interpreta
como `announce`: un nodo nuevo puede hablar con una flota vieja sin que nadie configure nada. Hay
una prueba que lo fija con el JSON literal de antes.

### 7.2 El flujo

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as ingress
    participant P as relevo
    participant B as experto

    C->>A: POST /v1/completions (skill math)
    A->>A: enruta → nadie declara math
    A->>P: POST /v1/gossip {kind: peer_query, wanted_skills:[math]}
    P->>P: no cubre math
    P->>B: POST /v1/gossip {kind: peer_query, hop:1}
    B->>P: {answers:[anuncio de B]}
    P->>A: {answers:[anuncio de B]}
    A->>A: absorbe el anuncio y reenruta
    A->>B: POST /v1/completions
    B->>A: 200
    A->>C: 200 (forwarded)
```

La consulta se responde con el **anuncio del que contesta**, no con un «sí». Eso hace que el
camino de vuelta use el mismo `absorb_gossip` que un anuncio normal: no hay un segundo formato que
mantener sincronizado ni un segundo sitio donde equivocarse.

### 7.3 Por qué la consulta no viaja por el canal del emisor de gossip

La implementación evidente —encolar la consulta en `gossip_relay`, que es el canal que ya existe—
**no funciona**, y conviene dejarlo escrito porque es el error que se comete por omisión.

El emisor de gossip drena ese canal **una vez por periodo** (5 s por omisión). Una consulta
encolada ahí sale hasta cinco segundos después, es decir cuando la ventana de descubrimiento de
200 ms lleva cuatro segundos y medio expirada. El mecanismo parecería implementado, sus contadores
subirían y no rescataría ni una petición.

Por eso la consulta se envía en el **camino de la petición**, con un plazo que es lo que queda de
la ventana. La latencia es un ida y vuelta —unos pocos milisegundos en una LAN— y no un periodo.

### 7.4 Los tres topes que impiden que esto sea un amplificador

Una consulta reenviada por `n` nodos con fanout `f` y `h` saltos puede generar hasta `f^h`
peticiones. Tres mecanismos lo acotan y los tres son necesarios:

| Tope | Valor | Qué evita |
| --- | --- | --- |
| Saltos | `MAX_GOSSIP_HOPS` = 3 | Que la consulta recorra la malla sin fin |
| Plazo heredado | el instante límite de quien preguntó | Que el tiempo total crezca con la profundidad |
| Sólo si no cubre | — | Que un nodo que sabe la respuesta genere amplificación |

El tercero es el que hace que el caso normal —el vecino tiene la skill— no cueste más que una
petición.

### 7.5 Qué se mide

| Contador en `/health` | Qué dice |
| --- | --- |
| `peer_queries_sent` | Consultas emitidas por este nodo |
| `peer_queries_answered` | Anuncios obtenidos **como respuesta**, no por empuje |
| `peer_queries_relayed` | Consultas ajenas reenviadas a sus pares |

Los tres existen porque un rescate por sí solo no prueba que se preguntara nada: un anuncio que
llegue de casualidad produce el mismo `200`. El test de integración comprueba los tres.

### 7.6 Lo que sigue sin hacer

- **No hay autenticación propia de la consulta.** Viaja con el mismo token y la misma firma que un
  anuncio, así que un nodo sin firma puede preguntar aunque `--require-signed-gossip` esté apagado.
  Encenderlo cierra también esto, porque la firma se exige a cualquier `POST /v1/gossip`.
- **No hay caché de respuestas.** Dos peticiones sin destinatario preguntan dos veces. Con el
  registro rellenándose en la primera, la segunda ya encuentra destino, así que el caso repetido
  no ocurre en la práctica; si ocurriera con varios ingress a la vez, sería la siguiente deuda.
- **No hay reputación.** Un par puede contestar «sí» y no servir el modelo; el fallo aparece como
  un `502` en el reenvío, no como un rechazo en la consulta.

---

## 8. Verificar al par antes de creerle (v2.3.0)

La sección 7 resolvió **encontrar** al experto. Faltaba lo otro: comprobar que el que contesta
sigue ahí.

### 8.1 El problema

Un anuncio de gossip es una **declaración**, no una prueba. `build_registry` construye el registro
con lo que cada par **dice** de sí mismo, y hasta la `v2.2.0` nadie lo comprobaba: la petición
viajaba, el par no estaba, y el fallo aparecía como `502` **después** de pagar el viaje.

### 8.2 Qué se hace ahora

Antes de reenviar a un par se pide `GET /health` a su ingress. Que conteste `2xx` prueba dos cosas
de golpe: que el proceso está arriba **y** que su ingress habla HTTP, que es lo que el reenvío
necesita. Un sondeo a nivel de socket sólo probaría la primera.

Si no contesta, el nodo se descarta, se cuenta en `peers_rejected` y se busca otra réplica entre
los candidatos que el router ya había propuesto. Si no queda ninguna, la respuesta es un **`502` y
no un `404`**, y la diferencia importa: un `404` significa «no hay nadie que sirva esto» y se
arregla desplegando un experto; un `502` significa «alguien lo anuncia y no contesta» y se arregla
levantando el que ya está anunciado.

### 8.3 Cuándo **no** se verifica, y por qué

Con `--replicated-read-fanout` o `--skill-top-k` por encima de 1 **no se sondea**: ya hay una
carrera, y si el par está muerto su intento falla rápido y gana otro. Pagar el RTT de un `health`
**además** de la carrera no compra nada y se nota.

No es una hipótesis: lo midió `la_lectura_replicada_devuelve_la_del_par_rapido`. Con un par que
tarda 600 ms en contestar, la verificación previa doblaba la latencia de la petición (1,03 s frente
a los ~250 ms esperados). El sondeo se quedó donde aporta: el camino de **un solo destino**, donde
no hay plan B.

### 8.4 Un defecto del servidor que esto destapó

Al implementarlo, un par **vivo** parecía muerto. El motivo no estaba en la verificación: el
ingress exigía `Content-Length` en **todas** las peticiones, incluido un `GET /health`. Un `GET` no
tiene cuerpo y omitir la cabecera es HTTP válido (RFC 9110 §8.6), que es lo que hace el cliente del
crate. Y al no encontrarla, `read_request` devolvía error y la conexión se cerraba **sin responder
nada**: quien llamaba veía un socket cortado, indistinguible de un nodo caído.

Arreglado en dos partes: `Content-Length` sólo se exige en métodos con cuerpo (`POST`, `PUT`,
`PATCH`), y una petición mal formada ahora recibe un **`400` con el motivo** en vez de un cierre
mudo. El test que cubría el `/health` mandaba `Content-Length: 0` a mano y por eso no lo detectó —
un instrumento que escribe lo que el servidor espera no prueba que el servidor acepte lo que un
cliente real manda.

### 8.5 Lo que sigue sin resolverse

Esto descarta al **caído**, no al **mentiroso**. Un par puede contestar `health` y no servir el
modelo que anuncia; eso exigiría un `Describe` contra su **worker** (otro puerto, otro contrato) o
reputación acumulada. Sigue abierto en `STATUS.md`.

---

## 9. Elegir entre especialistas (v2.3.0)

`--skill-top-k N` recluta `N` especialistas con modelos distintos. Hasta la `v2.2.0` se quedaba con
el primero que acertaba. Ahora `--skill-aggregate` permite dos comportamientos.

| Valor | Qué hace | Latencia |
| --- | --- | --- |
| `first` (**omisión**) | Gana el primero que acierta; los demás se cancelan en local y por `POST /v1/cancel` en remoto | la del **más rápido** |
| `longest` | Se espera a **todos** y se elige el `text` más largo | la del **más lento** |
| `quality` (`v2.4.0`) | Se espera a **todos** y se elige el que el juez puntúa más alto | la del **más lento** |

`first` sigue siendo el valor por omisión por la misma razón que `json` y TCP lo son: encender un
cambio de latencia sin querer sería peor que no tenerlo.

Con `longest`, la respuesta declara `skill_moe`, `skill_moe_models`, `skill_moe_agreement`
(`unanime`/`divergente`) y `skill_moe_discarded`. Sin el acuerdo, quien lea la respuesta no puede
distinguir un consenso de una elección.

Con `quality`, además: `skill_moe_scores` (la nota de **cada** especialista), `skill_moe_selected`
(el índice del ganador), `skill_moe_tie` y `quality_score`. Sin la lista de notas, una elección por
puntuación es indistinguible de una por azar; sin `tie`, un empate resuelto por orden parece una
decisión.

### El juez, y por qué no es una métrica de calidad

`--evaluate-quality` anota `quality_score` en el JSON y `--skill-aggregate quality` lo usa para
elegir. El juez de referencia (`mesh_quality::quality`, que en la `v3.2.0` era `src/quality.rs`)
puntúa `0.55 · longitud_saturada + 0.45 · cobertura_de_palabras_del_prompt`, con la longitud saturada
a 240 caracteres para que repetir texto no suba la nota y con una respuesta vacía valiendo `0` sin
más cuentas.

**No es una medida de calidad.** Ordena candidatos mejor que la longitud sola —una respuesta larga
que ignora la pregunta saca menos que una corta que la contesta, y eso es lo que el test fija— pero
no hay conjunto de tareas con respuestas de referencia que respalde el número. Los pesos no están
medidos contra nada. Lo que sí es cierto es que el trait `QualityEvaluator` deja enchufar un juez de
verdad sin tocar el camino de la petición, y que la duda está escrita donde se lee.

### Por qué esto **no** es Skill-MoE en el sentido del paper

Un MoE combina las salidas de sus expertos: suma activaciones ponderadas por las puertas, o vota
tokens con las probabilidades de cada uno. Aquí las respuestas son **texto generado por modelos
distintos**, y no hay forma de combinarlas sin volver a pasar por un modelo —que sería otro modelo,
no una suma— ni de puntuar cuál es mejor sin una métrica de calidad que este repositorio no tiene.

Dos decisiones concretas: **no se concatenan los textos** (pegar dos respuestas produce algo que
ninguno de los dos modelos habría dicho), y **«la más larga» es una heurística comprobable, no una
medida de calidad** — en el caso típico acierta, y la respuesta más larga puede ser la que se fue
por las ramas. Se elige porque es determinista y verificable, y se dice así.

Un **empate** en `quality` se resuelve por índice y se declara con `skill_moe_tie: true`. El ticket
que introdujo el modo pedía «fusionarlas si empatan»; no se fusiona por el mismo motivo que no se
concatena: una elección declarada es honesta, una fusión inventada no.

---

## 9.bis Mini-servidor y clúster a la vez (v2.4.0)

El nodo híbrido no es un modo: es lo que `serve` hace desde antes de la `v1.0.0`, y esta sección
existe porque el ticket de la `v2.4.0` pedía añadir un `--hybrid-mode` «porque actualmente `serve`
hace una cosa u otra». **No hace una cosa u otra.**

| Bandera | Qué enciende | Quién lo usa |
| --- | --- | --- |
| `--listen <addr>` | El `Worker`: tramas, pipeline, gossip, reenvío | Los pares del enjambre |
| `--ingress <addr>` | El `Ingress`: HTTP, `/health`, `/v1/completions` | El dueño del equipo, o un cliente local |

Los dos se enlazan en el **mismo proceso** y el JSON de arranque publica los dos puertos. Un nodo
sin `--ingress` es un worker puro; con él, es un mini-servidor **y** un miembro del clúster. No hay
un tercer modo que activar.

### Por qué esto importa para el diseño

Es la pieza que hacía falta para que «cada hardware tiene su IA» y «el enjambre es más ancho»
convivan: el dueño del equipo habla con el ingress y **nunca** sale a la red — no paga un salto, no
depende de que haya pares, y sigue servido con el enjambre caído. A la vez, el mismo proceso
participa en el pipeline por `--listen`.

Lo que **no** hace: el ingress no reenvía a pares para el tráfico local. Si el experto elegido es
remoto, la petición viaja — así que «sin tocar la red» vale mientras el router elija el experto
local, que es lo que ocurre cuando el nodo sirve el modelo pedido. Un ingress que forzara lo local
sería un tercer modo y no existe.

### La prueba

`crates/core/hecate-node/tests/hybrid.rs` lo fija con tres afirmaciones y un control negativo: las
dos escuchas abiertas en el mismo proceso, el ingress respondiendo con
`peer_queries_sent = 0` y `discovery_waits = 0` (no preguntó a nadie), y un nodo **sin** `--ingress`
que no anuncia puerto local. Una prueba que sólo mirara el ingress no distinguiría «híbrido» de
«siempre las dos cosas por accidente».

---

## 10. El tap de conocimiento (v3.1.0)

La declaración inicial del proyecto pedía que la IA mayor hiciera un *tap* a las pequeñas y **se
llevara algo**. Hasta la `v3.1.0` no había nada: `git grep -w -i tap` no devolvía una sola
aparición en el código. `--skill-top-k` lanzaba especialistas y se quedaba con uno, y el juez
ordenaba candidatos sin conservar la decisión: lo aprendido al preguntar se tiraba en cuanto se
respondía a la petición.

### 10.1 Qué es, con las cuatro líneas que hay que decir

- **Sí** conserva el resultado de cada consulta a un par: prompt, respuesta, nota del juez, quién
  contestó y cuándo. Eso es un conjunto de datos que sobrevive al proceso.
- **Sí** lo publica para que se pueda consumir desde fuera.
- **No** mueve pesos. Eso es la telomerasa, y lo hace por promedio (FedAvg), no por consulta.
- **No** entrena nada por sí solo. Deja el material; el entrenamiento es otro paso y no está en
  este repositorio.

Llamarlo «el tap» sin esas cuatro líneas repetiría el error que la auditoría señaló: el nombre
prometiendo una arquitectura que el código no ejecuta.

### 10.2 Cómo se configura

```bash
hecate-node serve --node-id a --model ncm-chat --layers 0-11 \
  --ingress 127.0.0.1:8080 --mock-backend --tap ./datos/tap.jsonl
```

El fichero se abre **en el arranque**, no en la primera petición: un fallo al abrir tiene que verlo
el operador. Se abre en modo de añadido y no se trunca nunca —un registro que se borra al arrancar
no sirve para entrenar—, así que quien quiera empezar de cero borra el fichero.

### 10.3 Qué se guarda, y dónde se engancha

Cada línea es un objeto JSON con `timestamp` (RFC 3339 UTC), `prompt`, `response`,
`quality_score`, `source_node` (quien contestó) y `routed_node` (quien preguntó).

Se engancha en `forward_once`, que es la **única** primitiva que habla con un par. Las respuestas
del motor local no se guardan: el tap mide lo que el enjambre contesta, y mezclar las dos
poblaciones en el mismo fichero lo haría inútil para ordenar pares. Una respuesta sin `text` —un
error, un `health`— tampoco: no hay nada que entrenar y una línea vacía solo ensucia el recuento.

Un fallo al escribir **no rompe la petición**. El tap es observación, no servicio: si el disco se
llena, el cliente sigue recibiendo su respuesta y el contador de pérdidas sube, que es lo que
`/health` publica como `tap_dropped`.

### 10.4 Cómo se consume

```bash
curl -s localhost:8080/v1/tap/export                    # NDJSON, todas
curl -s 'localhost:8080/v1/tap/export?limit=100'        # las 100 más recientes
curl -s 'localhost:8080/v1/tap/export?format=json'      # array
```

Sin `--tap`, el endpoint responde `404` diciendo cómo se enciende, en vez de un `[]` que haría
creer que hay un tap vacío. `limit` devuelve las **más recientes** y no las primeras: el consumidor
natural es un bucle de entrenamiento que quiere lo que acaba de pasar.

Una línea partida por un corte de corriente se descarta al leer en vez de romper la exportación.
Está probado escribiendo media línea a mano.

### 10.5 El ciclo que cierra, y el que no

El tap **alimenta** dos cosas hoy:

1. `PeerReliability` mide la calidad media de cada par con una EWMA y el router ordena por ella
   antes que por latencia. Es decir: lo que se observa al preguntar cambia a quién se pregunta
   después. `peer_quality` en `/health` lo publica.
2. Un fichero que un script puede leer para entrenar un adaptador.

El paso que **no** existía —coger ese fichero y producir un adaptador que la telomerasa promedie y
un nodo aplique— se cerró en la v3.2.0 y se cuenta en §10.6.

### 10.6 Del tap al adaptador (v3.2.0)

`python/hecate/telomerase/tap_adapter.py`. El ciclo completo queda:

```text
petición ──► tap.jsonl ──► extract_training_pairs ──► build_samples ──► train_adapter
                                                                              │
nodo que aplica ◄── apply_to_swarm ◄── merge_payloads ◄── report.payload ◄────┘
```

El puente tiene un solo tramo no obvio y conviene tenerlo claro: el tap guarda **texto** y
`lora_train.py` entrena con **tensores** de anchura `d_model`. Lo que los une es
`NcmTokenizer.text_to_frames`, que convierte texto en tramas con un byte por componente. Cuando
`frame_dim == d_model` —que es como se construye el fragmento por omisión— esas tramas son
activaciones de la anchura correcta y el emparejamiento es el desplazamiento de un elemento:
`tramas[:-1]` predice `tramas[1:]`. Si los dos anchos no coinciden, el módulo **falla con las dos
cifras en el mensaje** en vez de proyectar, porque una proyección sería una capa con pesos
inventados.

`train_from_tap` devuelve `TapTrainReport`, que lleva el adaptador entrenado y su carga ya
serializada: `report.payload` entra en `merge_payloads` sin ninguna conversión intermedia, y
`merge_payloads` es la firma que usa el servicio gRPC. Un test lo comprueba fusionando dos
adaptadores entrenados desde dos taps distintos.

Lo que el módulo **se niega** a hacer, y es la mitad del diseño:

- Un `quality_score` ausente no aprueba. El tap escribe `null` cuando la puntuación está apagada;
  un `null` no es una nota buena, así que con la puntuación apagada el filtro devuelve vacío y
  `train_from_tap` se niega a entrenar en vez de devolver un adaptador intacto con aspecto de
  entrenado.
- El umbral absoluto es un cedazo **declaradamente grueso**, porque `quality.rs` dice en su propio
  contrato que las notas sólo se comparan dentro del mismo prompt. `preferred_pairs` es el filtro
  que respeta el contrato: agrupa por prompt y conserva la mejor de cada grupo.
- Una sola muestra se rechaza: se podría entrenar y no se podría validar.

Medición en [`benchmarks/tap-to-lora.md`](../benchmarks/tap-to-lora.md): 24 pares, 264 tramas, 22
épocas, validación 0,280508 → 0,025674. **Y el límite, dicho allí y aquí**: las tramas son un
frontend de bytes, no una representación semántica; lo que se aprende es a predecir la trama
siguiente, no lo que al usuario le gustó. El sustrato es `NcmLayerFragment`, sintético, así que los
deltas valen para ese fragmento y para ningún otro.

---

## 10.bis Métricas de servicio: `GET /v1/metrics` (v3.3.0)

`/health` dice **qué es** el nodo: si tiene motor, qué skills declara, cuántos pares conoce. No dice
**cómo va**. Para eso está `/v1/metrics`, que responde a una sola pregunta —«¿esto está sirviendo o
se está cayendo?»— con cifras que cambian mientras el nodo trabaja.

```console
$ curl -s localhost:8080/v1/metrics
{"node":"nodo-a","requests_total":3,"requests_failed":1,
 "requests_duration_ms":{"p50":12,"p95":41,"p99":44},
 "peers_alive":2,"peers_degraded":0,"quality_score_avg":1.03125,
 "in_flight":0,"window_samples":512}
```

| Campo | Qué mide | Trampa si no estuviera |
| --- | --- | --- |
| `requests_total` | Peticiones que llegaron **al camino de completado** | Una tasa de error sin denominador no es una tasa |
| `requests_failed` | Las que salieron con `status >= 400` | Un nodo que devuelve `502` a todo parecería ocioso, no roto |
| `requests_duration_ms` | p50/p95/p99 de lo que se sirvió | La media esconde justo la cola que se sufre |
| `peers_alive` | Pares con ingress a los que se puede reenviar | Un nodo solo y un nodo con la flota caída se ven iguales |
| `peers_degraded` | Pares con el cortacircuitos abierto | Ya se publica en `/health`; aquí se pone al lado del resto |
| `quality_score_avg` | Media de las calidades **relativas** | Es la cifra que ordena el enrutado, no un adorno |
| `in_flight` | Peticiones en vuelo en el instante de leer | Un `requests_total` que crece y un `in_flight` que no baja es un atasco |
| `window_samples` | Muestras que caben en la ventana | Sin él, un p99 sobre 512 muestras parece un p99 sobre la historia |

### Por qué JSON y no Prometheus

El ticket pedía «formato JSON simple, no Prometheus nativo, para evitar dependencias». Se cumple, y
la razón de fondo es la misma que rige el resto del repositorio: **una dependencia directa nueva
pide su ADR**. Un endpoint de texto Prometheus es un formato de exportación con convenciones
(histogramas con `_bucket`, `_sum`, `_count`, etiquetas) que un cliente espera encontrar completas;
escribirlo a medias sería peor que no escribirlo. Quien quiera llevar esto a Prometheus lo hace con
un `curl` y una regex, que es lo que ya hace el script de benchmarks.

### Lo que se mide y lo que no

Se mide la **latencia de pared del camino completo**: parseo, enrutado, reenvío si lo hay y
agregación. Es lo que paga el cliente. Medir sólo el despacho local daría un p50 que no corresponde
a nada que nadie pueda sentir.

No se mide, y se dice:

- **La latencia por par.** El enrutador sigue usando `capacities["latency_ms"]` del anuncio, que es
  un valor **declarado**. Este endpoint no cambia esa decisión; sólo publica el resultado.
- **Un histograma de verdad.** Se guardan las últimas `MUESTRAS_DE_LATENCIA` (512) duraciones y se
  calculan los percentiles por rango más cercano. Es una ventana móvil sobre memoria del proceso,
  no un acumulador monótono: reiniciar el nodo borra la ventana y la cifra vuelve a `null`. Un
  histograma acumulativo daría percentiles de toda la vida del proceso, que es precisamente lo que
  esconde una degradación reciente.

### `null` no es `0`

Con la ventana vacía los tres percentiles son `null`, y `quality_score_avg` también lo es si ningún
par tiene calidad relativa. Un `0` ahí fingiría una latencia de cero milisegundos que nadie ha
medido, y un operador que ve `p50: 0` no sabe si el nodo va perfecto o no ha servido nada. Es la
misma regla que el tap aplica a `quality_score` (sección 10.2): un dato ausente se declara ausente.

### Dónde NO se cuenta

La ruta de métricas **no se cuenta a sí misma**. Tampoco se cuentan los `404` por ruta desconocida
ni los `405` por método: `requests_total` cuenta peticiones de completado y `requests_failed` las
que fallaron **sirviendo**, no las que ni siquiera entraron. Es una decisión, no un olvido — contar
el escaneo de puertos como tráfico haría que la tasa de error midiera al escáner.

---

## 10.ter Observabilidad: cuatro rutas y para qué sirve cada una (v3.4.0)

El nodo publica cuatro cosas por HTTP y ninguna sustituye a las otras. La tabla es el mapa; las
secciones de arriba son el detalle.

| Ruta | Qué responde | Coste | Cuándo mirarla |
| --- | --- | --- | --- |
| `GET /health` | **Qué es** el nodo: motor, modelo, skills, modo, contadores acumulados | Lectura de memoria | Siempre. Es el latido y el carné de identidad |
| `GET /v1/metrics` | **Cómo va** el nodo: peticiones, fallos, p50/p95/p99, pares vivos, calidad | Lectura de memoria | Cuando algo parece lento o roto |
| `GET /v1/metrics/aggregate` | **Cómo va el enjambre**: lo anterior de cada par, más un resumen | `n` HTTP en paralelo al resto de nodos | Cuando `/v1/metrics` de un nodo no basta para saber dónde está el problema |
| `GET /v1/tap/export` | **Qué se preguntó y qué se contestó**, en NDJSON o JSON | Lectura de un fichero | Para entrenar, o para auditar una respuesta concreta |

### Qué mirar en cada escenario

| Síntoma | Primera cifra | Segunda cifra | Qué descarta |
| --- | --- | --- | --- |
| «Va lento» | `requests_duration_ms.p95` en `/v1/metrics` | `p95_worst` en el agregado | Si el p95 sube en **un** nodo es ese nodo; si sube en `p95_worst` y no en el propio, el cuello está en un par |
| «Devuelve errores» | `requests_failed` / `requests_total` | `peers_degraded` | Una tasa alta con `peers_degraded` alto es un par caído; sin él, es el motor o el cliente |
| «Se queda colgado» | `in_flight` | `window_samples` | `in_flight` que crece y no baja es atasco; si además `requests_total` no se mueve, no entra trabajo |
| «El agregado miente» | `peers_metrics_unreachable` en `/health` | `summary.unreachable` | El contador sube aunque se consulte `/health` y no el agregado: dice que hubo un bache sin necesidad de repetirlo |
| «No encuentra al experto» | `discovery_waits` | `discovery_rescued` | Esperas sin rescates significan que el experto no está; esperas con rescates, que llegó tarde |
| «Un par no contesta» | `peers_degraded` | `peers_rejected` | `degraded` es cortacircuitos abierto; `rejected` es que ya se intentó y falló |
| «La calidad es rara» | `peer_quality_relative` | `quality_score_avg` | La absoluta en `/health` sirve para ver el sesgo; la relativa es la que ordena |
| «¿Aprendió algo?» | `telomerase_rounds` | `telomerase_revision` | Rondas sin revisión = el grifo está abierto y no entra nada |

### Por qué el resumen publica máximos y no medias

`summary.p50_worst`, `p95_worst` y `p99_worst` son el **máximo** entre nodos, no la media. Sumar o
promediar percentiles produce un número que no es el percentil de nadie: el p50 de dos nodos con p50
de 4 y 40 ms no es 22, es que la mitad de las peticiones de un nodo tardan 40. Lo que un operador
necesita saber es **la peor latencia que está sufriendo alguien**, y eso es el máximo.

Los **contadores** sí se suman: `total_requests` y `total_failed` son aditivos por naturaleza.

### Un par que no contesta no aborta el informe

`/v1/metrics/aggregate` pide en paralelo a todos los pares, con `PEER_METRICS_TIMEOUT` (2 s) por
cada uno. El que no contesta aparece como `{"unreachable": true, "reason": "..."}`, se cuenta en
`summary.unreachable` y **no** cancela el resto. Es deliberado: la mitad del valor de esta ruta es
que sigue contestando cuando algo está mal, y abortar al primer par muerto la haría inútil
exactamente entonces.

El contador `peers_metrics_unreachable` de `/health` es lo que evita leer un informe incompleto como
un enjambre sano: el `summary` suma menos nodos y, sin ese contador, nadie sabría que faltaban.

### Lo que sigue abierto

- **No hay recolección ni retención.** Estas rutas son una foto del instante; nada las guarda. La
  serie temporal la pone quien consulta, y por eso el soak test escribe su propio CSV.
- **No es formato Prometheus.** Ver §10.bis: un exportador a medias es peor que no tenerlo, y
  llevarlo a Prometheus se hace con un `curl` y una regex o con un colector externo.
- **El agregado es de un salto.** Pregunta a los pares **directos**; no recorre la topología. En una
  malla de más de un salto, la foto depende de a quién conozca la cabeza.
- **Nada de esto mide el motor.** `requests_duration_ms` mide el camino del ingress completo, y con
  un backend real la mayor parte del tiempo está dentro del motor. Separarlo pediría instrumentar
  cada backend.

---

## 11. Qué sigue sin existir

En orden de lo que haría primero:

1. **Difusión epidémica a escala.** El emisor empuja a los pares conocidos; falta reconciliación de
   vistas, detección de particiones y reparación, que es lo que hace falta cuando la flota crece.
2. **TLS en el ingress.** El token cubre `POST /v1/gossip`; el resto de rutas sigue sin cifrar y sin
   autenticación, y el prompt de un cliente viaja en claro por la LAN.
3. **Entrenar el transformer.** `FrameProjection` está congelada. Sin un objetivo para el fragmento
   no se puede aprender la proyección de entrada, y sin ella la cabeza predice sobre una base
   arbitraria.
4. **Reputación de los pares que contestan — cerrado en parte en la `v3.1.0`.** Se descarta al par
   **caído** (sección 8) y su calidad **medida** ordena el enrutado (sección 10.5), pero no al
   **mentiroso**: un par puede contestar `health` y no servir el modelo que anuncia. Para eso hace
   falta un `Describe` contra su worker, y no existe.
5. **Cancelación en el perdedor cuando el motor externo ya empezó.** Requiere un `cancel` en el
   protocolo del motor.
6. **Predicción condicionada entre niveles** y libros con granularidad distinta, que es lo que
   convertiría `generate_coarse_to_fine` en el mecanismo del paper y no en un nombre con una
   mecánica parcial detrás.
7. **Un agregador con criterio de calidad.** «La más larga» elige, no mejora. Desde la `v3.1.0` hay
   cuatro agregadores (`first`, `longest`, `quality`, `vote`) y un juez con banco de 100 tareas,
   pero el banco es propio y el juez se da la razón a sí mismo: falta una correlación medida contra
   una referencia externa.
8. **Anti-entropy con reconciliación** para entrega garantizada.
9. **Métricas agregadas del enjambre.** `/v1/metrics` (sección 10.bis) habla de **este** nodo y de
   nadie más. Saber cuántas peticiones por segundo sirve la flota, o qué nodo es el cuello de
   botella, exige ir nodo a nodo; no hay recolección ni retención, y por eso las cifras son de
   ventana móvil y se pierden al reiniciar.

Del 1 al 9, ninguno está medio implementado salvo donde se dice. Nombrarlos aquí es la diferencia
entre un plan y una ilusión.
