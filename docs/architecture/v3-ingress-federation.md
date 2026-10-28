# El ingress como orquestador distribuido

> **Estado:** documento de estado real. Describe tres cosas que ahora funcionan de verdad
> (profundidad incremental, ingesta de anuncios y lectura replicada) y **cuatro que no**
> (difusión de gossip, autenticación del ingest, cabezas de código de la NCM y cancelación del
> trabajo en el perdedor). Cada afirmación lleva al test que la respalda.

---

## 1. Qué cambió

Antes de esta versión el ingress tenía una decisión y una sola salida: elegía un experto y, si era
remoto, mandaba **una** petición. Tres piezas nuevas cambian eso.

| Pieza | Antes | Ahora |
| --- | --- | --- |
| Profundidad del cómputo | `forward()` completo o nada | `forward_levels(a, n)` con `n` tramos |
| Cómo se conoce un par | mDNS o `--ingress-seed` | además, `POST /v1/gossip` |
| Cómo se atiende un remoto | una petición a un nodo | fan-out a `k` réplicas, gana la primera que acierta |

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

## 3. Anuncios por gossip: la mitad receptora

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
- **El perdedor no se cancela en el par.** Al ganar una réplica se cierran las demás conexiones,
  pero la petición ya salió: el experto remoto la ejecuta igual. Cancelar de verdad necesitaría un
  protocolo de cancelación que este repositorio no tiene.
- **Añadir máquinas no vuelve el sistema más rápido por sí solo.** Recorta la cola hasta el límite
  del fan-out; a partir de ahí lo único que crece es el coste.

Por eso la respuesta lleva `replicated_read: k` cuando hubo fan-out: el coste no se esconde.

### 4.4 El test que lo demuestra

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

## 5. Qué sigue sin existir

En orden de lo que haría primero:

1. **Bucle de difusión de gossip.** Elegir vecinos y mandarles `GossipMessage`. La política ya
   existe (`select_peers`, `propagate`); falta el reloj y el cliente.
2. **Autenticación del ingest.** Token precompartido; el concepto `requires_auth` ya viaja en el
   anuncio.
3. **Cancelación en el perdedor.** Requiere un identificador de petición y un endpoint de cancelación.
4. **Cabezas de código de la NCM.** Necesitan datos `(activación → código)` que hoy no se generan,
   y libros con granularidad distinta por nivel.
5. **Anti-entropy** para entrega garantizada en el gossip.

Ninguna de estas cinco está medio implementada. Nombrarlas aquí es la diferencia entre un plan y
una ilusión.
