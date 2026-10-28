# Escalabilidad y redes heterogéneas

> **Estado:** documento de estado real, **no de hoja de ruta cumplida**. Describe qué hay
> construido, qué se ha medido y qué falta. Cada sección dice explícitamente si la pieza está
> **conectada al transporte** o sólo definida.
>
> Sesión de referencia: 2026-10-28. Base: `docs/research/` (8 documentos de análisis) y
> [`v3-ingress-federation.md`](v3-ingress-federation.md) (gossip y lectura replicada).

---

## 1. Qué hay, en una tabla

| Pieza | Estado | Medido | Conectado a la red | Dónde |
| --- | --- | --- | --- | --- |
| Ingress HTTP (`/v1/completions`) | **Funcional** | 11 comprobaciones con 2 procesos | Sí (HTTP/1.1) | `hecate-node/src/ingress.rs` |
| `ExpertRouter` (local vs remoto) | **Funcional** | 20 tests | Sí, desde el ingress | `mesh-router/src/expert_router.rs` |
| Lectura replicada (*hedged read*) | **Funcional** | test con pares de 10 ms y 600 ms | Sí, en el reenvío | `hecate-node/src/ingress.rs` |
| `ModeController` (dual local/clúster) | **Funcional** | 15 tests + 3 de integración | Sí, en el worker | `mesh-orchestrator/src/mode_controller.rs` |
| Descubrimiento mDNS | **Funcional** | 8+2 tests | Sí, con `--no-mdns` para desactivar | `mesh-discovery/src/lib.rs` |
| Gossip (difusión epidémica) | **Algoritmo probado + emisión y recepción** | 994/1000 en 10 rondas; test de dos nodos reales | **Sí, por empuje a pares conocidos** | `mesh-discovery/src/gossip.rs` |
| Anti-straggler (Halda) | **Funcional** | 6 tests | Sí, vía `HaldaOptions` | `mesh-scheduler/src/halda.rs` |
| `ensure_redundancy` | **Funcional** | 7 tests | Validación pura | `mesh-scheduler/src/plan.rs` |
| BLE / LoRa | **Declarados** | 6 tests de la degradación | **No** — `Unsupported` | `mesh-worker-net/src/transport.rs` |
| NCM coarse-to-fine | **Parcial y declarado** | curva `0.08416 → 0.08131` | N/A | `ncm_tokenizer/tokenizer_wrapper.py` |
| `forward_levels` (profundidad incremental) | **Funcional** | 8 tests; último nivel = `forward()` bit a bit | N/A | `ncm_transformer/layer_fragment.py` |
| `NcmCodeHead` (códigos desde activaciones) | **Entrenada y medida** | validación 53,77 % frente a 3,12 % de azar | N/A | `ncm_transformer/layer_fragment.py` |
| Autenticación de `POST /v1/gossip` | **Funcional** | 401 sin token; comparación sin corte temprano | Sí | `hecate-node/src/ingress.rs` |

---

## 2. Enrutamiento de consultas

### 2.1 El flujo real

```
cliente → POST /v1/completions
            │
            ├─ classify_skill(prompt)        ← heurística léxica
            │
            ├─ build_registry()              ← estado local + NodeRegistry
            │     local:  el motor de este nodo (si lo hay)
            │     remote: pares con ingress_port Y local_models anunciados
            │
            ├─ LocalFirstExpertRouter::route(query, registry, fanout)
            │     filtro: modelo exacto + skill
            │     orden:  latencia estimada, desempate por id
            │     regla:  local si no tarda > 20 ms más que el remoto
            │
            ├─ local  → InferenceBackend::complete()
            └─ remoto → 1 réplica   → POST http://par:ingress_port/v1/completions
                        2+ réplicas → fan-out y se queda la primera que acierta
```

### 2.2 Contrato de skill, que es fácil de romper

`matches()` filtra por skill sólo si el experto **declara** alguna:

| Experto declara | Consulta pide `code` | ¿Elegible? |
| --- | --- | --- |
| nada | `code` | **Sí** — «de propósito general» |
| `code` | `code` | Sí |
| `chat` | `code` | **No** — declarar restringe |

Si fuera al revés —no declarar excluyera— activar la clasificación convertiría en 404 todo nodo
que no declare skills, que son todos los de hoy. Hay dos tests que fijan esto
(`un_experto_sin_skill_declarada_atiende_cualquier_skill`,
`declarar_skill_no_deja_fuera_al_experto_local_sin_skill`).

### 2.3 Lo que **no** es la clasificación

`classify_skill` compara subcadenas contra tres listas de palabras. **No es inferencia de skill.**
Un clasificador real necesita un modelo entrenado. Se llama «heurística léxica» en el código, en
el docstring y en el CHANGELOG, porque llamarlo inferencia sería el tipo de exageración que este
proyecto lleva tres versiones retirando.

---

## 3. Escala: por qué mDNS no llega a 10 000 nodos

mDNS es *multicast* sobre el segmento: cada anuncio llega a todos. Con `N` nodos, el coste por
unidad de tiempo crece como `O(N²)`. A 10 nodos es irrelevante; a 1 000 en el mismo segmento es
una tormenta de *broadcast* que además impide dormir a las radios WiFi.

`gossip` cambia eso por difusión a `fanout` vecinos por ronda: `O(N · log N)`.

### 3.1 Lo medido

| Métrica | Valor | Nota |
| --- | --- | --- |
| Cobertura, 1 000 nodos, grado 6, fanout 3 | **994 / 1000 (99,4 %)** | en las 10 rondas del presupuesto |
| Envíos | **13 362** | frente a 1 000 000 de un broadcast completo: ~75× menos |
| Anillo local (grado 4, fanout 3) | **< 100 nodos en 10 rondas** | lineal, no exponencial |

### 3.2 Las dos conclusiones incómodas

1. **El gossip no garantiza entrega.** El 0,6 % que falta son nodos que ningún vecino eligió. La
   probabilidad de que los 6 vecinos ignoren a un nodo es `(1/2)^6 ≈ 1,6 %`. Garantizar entrega
   exige *anti-entropy* (reconciliación periódica), que **este módulo no implementa**.
2. **Sobre una topología en anillo el gossip crece lineal.** Con aristas sólo locales el frente
   de propagación mide 2 nodos. El algoritmo asume grafo aleatorio, y hay un test que fija esta
   limitación en lugar de esconderla.

### 3.3 El camino de vuelta: del anuncio al enrutado

Desde `v1.6.0` el anuncio del gossip dejó de ser un `String` opaco y transporta
`GossipPayload { node_id, host, ingress_port, worker_port, models, skills }`. La mitad
**receptora** está conectada: `POST /v1/gossip` (con `--gossip-ingest`) aplica el anuncio con
`IngressState::absorb_gossip`, que lo inserta en `NodeRegistry` y declara sus skills, de modo que
`build_registry()` lo ofrece al router en la petición siguiente sin reiniciar.

Lo que **sigue sin existir** es quien envía esos mensajes: no hay bucle de difusión. El endpoint
recibe; nadie llama. `clippy` lo delataba con un `dead_code` mientras sólo había tests, y esa
señal es la que llevó a conectar la recepción de verdad en lugar de silenciarla con un `#[allow]`.

El endpoint está **apagado por defecto** porque muta el enrutado sin autenticación: cualquiera que
alcance el puerto podría registrarse como experto y recibir los prompts del clúster. Detalle y
razonamiento en [`v3-ingress-federation.md`](v3-ingress-federation.md).

### 3.4 Lo que falta

- **Difusión epidémica a escala.** El emisor empuja a los pares **conocidos**; el grafo de
  destinatarios es el registro local, no la topología. Con flotas grandes «anunciarse a todos los
  conocidos» deja de ser `O(N · log N)` y no hay reconciliación de vistas ni reparación tras
  partición.
- **ADR de transporte.** Regla del proyecto: dependencia nueva pide ADR. `libp2p` traería decenas
  de crates y un modelo de identificadores que aquí no se usa.
- **Anti-entropy con reconciliación** si se quiere entrega garantizada.
- **TLS en el ingress.** El token precompartido ya autentica `POST /v1/gossip`, pero el resto de
  rutas y el viaje por la LAN siguen en claro.

---

## 4. Redes heterogéneas

### 4.1 Lo que hay

`TransportBackend` tiene cuatro variantes: `RoceV2`, `Tcp`, `Ble`, `LoRa`. Las cuatro se nombran,
se serializan y tienen RTT de referencia:

| Backend | RTT de referencia | Realidad |
| --- | --- | --- |
| `RoceV2` | 8 µs | `Unsupported` en Windows (`probe_rdma` sin NIC) |
| `Tcp` | 250 µs | **El único implementado y medido** |
| `Ble` | 7 500 µs | `Unsupported`, declarado |
| `LoRa` | 2 000 000 µs | `Unsupported`, declarado |

`select_backend` degrada a TCP **con nota explícita**; `open_strict` devuelve
`TransportError::Unsupported` con el motivo. No se finge hablar un medio que no se habla.

### 4.2 Por qué LoRa no va a llevar activaciones

El RTT de referencia de LoRa es ~8 000× el de TCP. Un enlace LoRaWAN tiene *duty cycle* regulado
del 1 % y MTU de decenas de bytes. Sirve para **latidos y membresía** —donde 2 s es aceptable y
20 bytes bastan—, **no** para reenviar activaciones `f32`, donde una trama de 1 token con
`d_model=24` ocupa 96 bytes antes de cabeceras.

La variante existe para que la política pueda nombrar el medio y el despliegue declarar su
preferencia; el motor no.

### 4.3 Lo que falta para un medio nuevo

1. **ADR** que justifique la pila (dependencia, licencia, soporte de plataforma).
2. **Adaptador** que implemente `TransportEngine` (`send`/`recv`), que ya existe desde `v0.4.0`.
3. **Medición** de p50/p95 con pérdida y jitter inyectados, con la disciplina de
   `docs/benchmarks/methodology.md`.
4. **Decisión de qué viaja**: frames completos o sólo control.

---

## 5. Nodos lentos y redundancia

### 5.1 Anti-straggler

`HaldaOptions::max_latency_ms` excluye del pipeline a los nodos que lo superan. La razón es
física: **en un pipeline por capas el TPOT lo fija la etapa más lenta**, así que un nodo con
latencia 5 000 ms no «aporta poco», aporta negativo.

Los nodos excluidos **no desaparecen**: se registran en `HaldaPlan::stragglers` para que el
operador vea qué quedó fuera y por qué. Excluir en silencio sería peor que incluirlos.

Si **todos** superan el umbral, se reparte entre todos: peor que no hacerlo, mejor que devolver
un error que deje al usuario sin servicio y sin explicación.

### 5.2 Redundancia k-de-n

`ensure_redundancy(plan, k)` valida que cada capa tenga `k` nodos **distintos**. Dos trampas que
cubre:

- `["a", "a"]` tiene dos entradas y **una** copia: no cuenta.
- Una capa sin nodos es error de configuración, no de capacidad.

Es un **validador**, no un planificador. El reparto ya existe; lo que faltaba era poder
**rechazar** un plan sin réplica en lugar de descubrirlo cuando cae el nodo.

---

## 6. NCM: qué es coarse-to-fine aquí y qué no

### 6.1 Lo que está implementado y medido

El tokenizador tiene `num_stages` etapas residuales: cada una codifica el residuo de la anterior.
Eso **es** una jerarquía grueso→fino y se puede medir:

```python
decode_levels(codes, levels)  # suma sólo los primeros `levels` niveles
level_error_curve(frames)  # error con 1..num_stages niveles
```

Medición con un tokenizador apenas entrenado (30 épocas, 24 tramas):

```
curva de error por nivel: [0.08416, 0.08134, 0.08131]
no creciente: True
reducción nivel 1→3: 1.04×
```

**1,04× es casi nada** y decirlo es parte del resultado. La propiedad estructural se cumple; la
magnitud depende de un entrenamiento que no existe.

### 6.2 Lo que **no** está y por qué no se fingió

El transformer no genera por niveles. No se añadió `generate()` porque:

- Repartir las capas en dos mitades **no es** generar por niveles: no hay códigos, ni jerarquía,
  ni predicción por nivel. Sería un método con el nombre correcto y la mecánica equivocada.
- `docs/ncm.md` apunta a ese fichero. Un método llamado `generate_coarse_to_fine` que no lo sea
  se citaría como implementación, y ese es exactamente el fallo que `v1.3.0` retiró.

**Lo que falta para que NCM sea NCM** (detalle en `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` §2.4):

| # | Pieza | Estado |
| --- | --- | --- |
| C1 | Codebooks con granularidad **distinta** por nivel | No |
| C2 | *Nested dropout* en entrenamiento | No |
| C3 | Encoder/decoder —o renombrar el módulo | No |
| C4 | Cabeza que prediga los códigos de un nivel | No |
| C5 | Puente códigos `[N,S]` → activaciones `[tokens,d_model]` | No (16 ≠ 24) |
| C6 | Bucle de generación nivel a nivel | No |

---

## 7. Lo que este documento no afirma

- **No afirma** que el sistema soporte 10 000 nodos. Afirma que el algoritmo de difusión escala
  mejor que multicast, **medido en memoria**, sin transporte.
- **No afirma** que haya soporte BLE ni LoRa. Hay declaración y rechazo explícito.
- **No afirma** que NCM esté implementado.
- **No afirma** ninguna cifra de latencia de red entre máquinas: todo lo medido es loopback o
  simulación en proceso.
