# HECATE

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-3776AB.svg)](pyproject.toml)
![Verificación local](docs/badges/local-verify.svg)

**Clúster doméstico de NCM distribuida con redundancia de capas y enrutamiento adaptativo.**

Forja oficial: **[HECATE FORGE COMPARADO](https://hecate-forge-comparado.example)**

---

## 1. Qué es HECATE

HECATE reparte un modelo **NCM** (Neural Codebook Model) entre varios equipos de una
red local y los hace trabajar como un único pipeline. Cada nodo ejecuta un *fragmento*
contiguo de capas; las activaciones viajan por Ethernet de nodo en nodo hasta la salida.

El problema que resuelve es muy concreto: **no cabe**. Un modelo NCM interesante no entra
en la VRAM de un portátil ni en la de un mini-PC, pero sí se puede trocear entre un
portátil con 6 GB de VRAM, un mini-PC con NPU y un equipo de sobremesa con mucha RAM.

### Diferenciador frente a Exo, Petals y DistLLM

| Proyecto | Enfoque | Lo que HECATE añade |
|---|---|---|
| **Exo** | Particiona modelos transformer por capas entre dispositivos homogéneos, con descubrimiento automático. | **Redundancia de capas desde el diseño**: la cabeza del modelo se replica en los nodos más ligeros y el plan se recompone sin reiniciar todo el clúster. |
| **Petals** | Inferencia colaborativa *entre Internet*, con nodos anónimos y tolerancia a fallos por consenso. | **Un clúster de confianza en la LAN**: sin coordinación global, sin *swarm*, latencias de microsegundos en vez de cientos de milisegundos. |
| **DistLLM** | Enrutamiento de peticiones completas a workers que sirven modelos completos. | **Paralelismo por capas real** (no réplica de modelos) y un **router que pondera latencia, carga y capacidad**, con degradación controlada. |
| Cualquiera con CI en la nube | La calidad se delega a GitHub Actions/CircleCI. | **Cero dependencia de CI en la nube**: `scripts/verify.sh` + hook `pre-push`. Soberanía, coste cero, independencia de GitHub. |

HECATE no inventa un transformer nuevo: aporta el **plano de control** (reparto,
redundancia, enrutamiento, failover) y una implementación ejecutable del **plano de
datos** (fragmentos transformer + transporte TCP binario) que se puede auditar de arriba
a abajo en una tarde.

---

## 2. Arquitectura

```mermaid
flowchart LR
    subgraph LAN["LAN doméstica · Ethernet 1 GbE"]
        direction LR
        A["Nodo A · portátil<br/>VRAM 6 GB<br/>capas 0-6<br/>+ réplica cabeza"]
        B["Nodo B · mini-PC<br/>NPU 8 TOPS<br/>capas 7-9<br/>+ réplica cabeza"]
        C["Nodo C · sobremesa<br/>RAM 64 GB<br/>capas 10-11"]
    end

    Client["Cliente / API<br/>activaciones [tokens, d_model]"] -->|"1 · forward"| A
    A -->|"2 · activaciones float32<br/>next_layer=7"| B
    B -->|"3 · activaciones float32<br/>next_layer=10"| C
    C -->|"4 · resultado"| Client

    Redundancy["Mapa de redundancia<br/>capa 0 → [A, B]<br/>capa 1 → [A, B]<br/>..."] -.->|"failover"| A
    Redundancy -.->|"failover"| B

    Orchestrator["ClusterOrchestrator<br/>plan + salud + failover"] -.->|"health / rewire"| A
    Orchestrator -.->|"health / rewire"| B
    Orchestrator -.->|"health / rewire"| C
```

Componentes:

| Módulo | Responsabilidad |
|---|---|
| `hecate.scheduler.weighted_sharding` | Puntuación de capacidad, reparto proporcional por resto mayor, mapa de redundancia. |
| `hecate.router.cost_aware_router` | Coste por ruta (latencia + carga + capacidad + saltos), failover por réplica, degradación. |
| `hecate.ncm_transformer.layer_fragment` | Fragmento transformer ejecutable (RMSNorm + atención causal + SwiGLU) y empaquetado binario. |
| `hecate.ncm_tokenizer.tokenizer_wrapper` | Tokenizador VQ-VAE residual: texto → tramas → códigos → texto. |
| `hecate.worker.node_worker` | Demonio de nodo: TCP, ejecución de capas, reenvío, salud. |
| `hecate.discovery.mdns_discovery` | Anuncio y descubrimiento mDNS (`_hecate._tcp.local.`) con registro de nodos. |
| `hecate.orchestrator.cluster_orchestrator` | Despliegue, monitorización, failover y rebalanceo. |

Detalle completo en [`docs/architecture.md`](docs/architecture.md).

---

## 3. NCM vs. LLM: por qué el paralelismo por capas encaja

Un LLM denso reparte su cómputo casi uniformemente entre capas: trocearlo por capas es
posible, pero cualquier desequilibrio se paga en *burbujas* de espera y el tráfico de
activaciones crece con la profundidad.

Una NCM es jerárquica por construcción:

1. **Tokenizador VQ-VAE residual** — comprime la señal en códigos discretos
   (`num_stages` etapas de cuantización, cada una corrigiendo el residuo de la anterior).
2. **Torre de fragmentos** — cada bloque refina la representación en un nivel de
   abstracción distinto.
3. **Cabeza de reconstrucción** — decodifica la representación final.

Consecuencias prácticas:

- **Coste decreciente por capa**: las primeras capas mueven más información y son más
  caras; las últimas refinan. Un reparto ponderado (VRAM × 2 + RAM × 0.5 + NPU × 1.5)
  sigue la forma real del modelo en lugar de asumir uniformidad.
- **Tolerancia natural a la latencia de la cola**: un error de red en las últimas capas
  degrada menos la calidad que en las primeras, porque el trabajo restante es menor.
- **Replicar la cabeza es barato y rentable**: son las capas que reciben la entrada y
  las que primero se saturan; una réplica en el nodo con NPU elimina el punto único de
  fallo más doloroso.

Los detalles técnicos (matemáticas de la atención, cuantización residual, tamaños) están
en [`docs/ncm.md`](docs/ncm.md).

---

## 4. Modos de operación

| Modo | Cuándo usarlo | Qué hace | Coste | Tolerancia a fallos |
|---|---|---|---|---|
| **Nodo** (`standalone`) | Desarrollar, validar un fragmento, medir un equipo. | Ejecuta todos sus fragmentos en secuencia y responde por TCP. Sin reenvío. | 0 saltos de red | Nula (un solo proceso) |
| **Clúster** (`cluster`) | 2-4 equipos en la misma LAN por Ethernet. | Pipeline completo: cada nodo ejecuta sus capas y reenvía. | 1 salto por nodo | Réplica de cabeza + `failover()` |
| **Degradado** (`degraded`) | Un nodo cae y no hay réplica para todas sus capas. | Se redistribuyen las capas entre los supervivientes y se sirve un modelo más pequeño (`ncm-tiny`). | Menos calidad | Alta (sigue sirviendo) |

El orquestador expone su estado en `status()`: `initializing`, `healthy`, `degraded`,
`failed`, `stopped`.

---

## 5. Guía de inicio rápido

### 5.1 Requisitos

- Python **3.10+** (probado en 3.14).
- Nada más para el núcleo: sharding, routing, fragmentos y transporte usan solo la
  biblioteca estándar.
- Opcional: `zeroconf` para descubrimiento mDNS.

```bash
git clone https://github.com/PABLO-BOLADO/HECATE.git
cd HECATE
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"            # añade .[discovery] si quieres mDNS
```

### 5.2 Un nodo en modo autónomo

```python
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment
from hecate.worker.node_worker import NodeWorker

fragment = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=3, seed=42))
worker = NodeWorker("portatil", mode="standalone", fragment=fragment, port=7010)
worker.start()

activaciones = [[0.1 * (t + d) for d in range(fragment.d_model)] for t in range(4)]
salida = worker.infer(activaciones)
print(worker.health_check())  # {'alive': True, 'load': 0.0, 'latency_ms': ...}
worker.stop()
```

### 5.3 Un clúster de tres nodos

```python
from hecate.orchestrator.cluster_orchestrator import ClusterOrchestrator
from hecate.scheduler.weighted_sharding import NodeCapacity

nodos = [
    NodeCapacity("portatil", vram_gb=6.0, ram_gb=32.0, port=7010),
    NodeCapacity("mini", vram_gb=0.0, ram_gb=16.0, npu_tops=8.0, port=7011),
    NodeCapacity("sobremesa", vram_gb=2.0, ram_gb=64.0, port=7012),
]

orquestador = ClusterOrchestrator(nodos, total_layers=12)
ruta = orquestador.start()
print(ruta.nodes)  # ('portatil', 'mini', 'sobremesa')
print(orquestador.status()["plan"])  # asignaciones, réplicas y cobertura

activaciones = [[0.05] * 24 for _ in range(8)]
cabecera, salida = orquestador.forward(activaciones)
print(cabecera["trace"])  # ['portatil', 'mini', 'sobremesa']

orquestador.shutdown()
```

### 5.4 Descubrimiento mDNS

```python
from hecate.discovery.mdns_discovery import MdnsDiscovery

descubrimiento = MdnsDiscovery("portatil", port=7010, capacities={"vram_gb": 6.0, "ram_gb": 32.0})
for nodo in descubrimiento.discover(timeout=3.0):
    print(nodo.node_id, nodo.host, nodo.port, nodo.capacities)
descubrimiento.stop()
```

---

## 6. Verificación local (sin CI en la nube)

Este repositorio **no contiene `.github/workflows/`** y no se apoya en GitHub Actions,
CircleCI, GitLab CI ni Travis. Es una decisión de diseño, no un olvido:

- **Soberanía**: el criterio de calidad vive en el repositorio y se ejecuta en tu máquina.
- **Coste cero**: sin minutos de CI, sin cuotas, sin runners que cambian de versión.
- **Independencia de GitHub**: si mañana el proyecto se migra a otro *forge*, la
  verificación sigue funcionando igual.
- **Reproducibilidad**: las mismas herramientas y los mismos ficheros de configuración
  (`pyproject.toml`) en cualquier equipo.

```bash
./scripts/verify.sh          # lint + formato + tipos + tests + docs
./scripts/install-hooks.sh   # instala el hook pre-push
```

`verify.sh` ejecuta, en orden y abortando al primer fallo:

| Paso | Comando | Qué garantiza |
|---|---|---|
| 1 | `ruff check` | Sin imports muertos, sin patrones sospechosos. |
| 2 | `ruff format --check` | Formato estable (diffs mínimos). |
| 3 | `mypy` (estricto) | Contratos de tipos reales en `src/hecate`. |
| 4 | `pytest --cov` | Comportamiento verificado, cobertura ≥ 70 %. |
| 5 | comprobación de docs | `README.md` y `docs/` existen y no son esqueletos vacíos. |

El hook `pre-push` invoca `verify.sh` y aborta el `git push` si algo falla. Guía completa
y resolución de problemas en [`docs/verify.md`](docs/verify.md).

---

## 7. Limitaciones conocidas

- **WiFi degrada el rendimiento.** El pipeline envía activaciones en cada salto; con
  WiFi la latencia de cola se dispara y el *throughput* cae. Usa Ethernet (1 GbE mínimo)
  o, mejor, un switch dedicado.
- **El pipeline no acelera la inferencia: permite modelos más grandes.** Tres nodos no
  suman su potencia sin coste: suman VRAM y RAM, pero añaden saltos de red. Un modelo que
  ya cabe en un nodo siempre irá más rápido en ese nodo.
- **La heterogeneidad exige reparto ponderado.** Un reparto uniforme desaprovecha el nodo
  con GPU y ahoga al que solo tiene NPU; por eso el planificador pondera y admite pesos
  ajustables.
- **La réplica de cabeza solo cubre la cabeza.** Si cae un nodo cuyas capas intermedias
  no están replicadas, se degrada el modelo (por diseño, y de forma controlada).
- **Los fragmentos son deterministas, no entrenados.** Los pesos se derivan de una
  semilla: sirven para validar el plano de control. Los checkpoints reales se publican en
  la forja (ver sección 9).
- **Un solo hilo de aceptación por nodo.** Suficiente para una LAN doméstica; para
  producción haría falta un *event loop* asíncrono y *backpressure* explícito.
- **mDNS es opcional y best-effort.** Si `zeroconf` no está instalado, usa semillas
  estáticas (`seed_nodes`).

---

## 8. Roadmap de 4 semanas

| Semana | Entregable | Criterio medible |
|---|---|---|
| **1 · Núcleo verificable** | Repositorio público, `verify.sh`, hook `pre-push`, scheduler + router + tests. | `./scripts/verify.sh` en verde con cobertura ≥ 70 % en un equipo limpio; hook abortando un push roto. |
| **2 · Plano de datos** | Worker TCP + fragmentos + tokenizador VQ-VAE + pipeline de 2 nodos reales. | 2 equipos por Ethernet ejecutan 12 capas encadenadas; activaciones idénticas a la ejecución local (tolerancia 1e-5). |
| **3 · Tolerancia a fallos** | Réplica de cabeza, `failover()` en el orquestador, modo degradado documentado. | Matar un nodo no rompe el servicio: < 2 s de detección, ruta recompuesta, `status()` en `healthy` o `degraded`. |
| **4 · Benchmarks y forja** | `docs/benchmarks/methodology.md` aplicada, release 0.1.0, checkpoints de ejemplo en la forja. | Tabla de TTFT/throughput por configuración publicada; artefactos descargables desde HECATE FORGE COMPARADO. |

Hitos técnicos posteriores: planificador con presupuesto de latencia, descubrimiento mDNS
con rebalanceo automático, transporte con `io_uring`/ZeroMQ, y *pipeline parallelism* con
micro-lotes.

---

## 9. Forja oficial y artefactos

La forja oficial del proyecto es **[HECATE FORGE COMPARADO](https://hecate-forge-comparado.example)**.
Allí se publican:

- **Checkpoints NCM de ejemplo** (`*.ncm`, `*.vqvae`) listos para cargar con
  `NcmLayerFragment.load()` y `NcmTokenizer.load()`.
- **Binarios** de los nodos para Linux/macOS/Windows.
- **Datasets de benchmark** y resultados reproducibles según
  [`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

Los artefactos también se adjuntan a las *Releases* del repositorio cuando el tamaño lo
permite; los ficheros grandes nunca se versionan con el código (ver `.gitignore`).

---

## 10. Licencia

MIT — ver [`LICENSE`](LICENSE). Copyright (c) 2026 PABLO-BOLADO / HECATE contributors.
