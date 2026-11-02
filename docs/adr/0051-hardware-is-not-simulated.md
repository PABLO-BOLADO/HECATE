# ADR 0051 — El hardware no se simula y el laboratorio Docker no se ejecuta

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cierra**: `P64-25`, `P68-13` (eliminados) y bloquea `P64-23`, `P67-14` (el laboratorio Docker)

## Contexto

Dos intentos de «medir sin hardware» han aparecido en los prompts 64 a 68:

1. **medir el organismo en el emulador heterogéneo** (`P64-25`, `P68-13`) usando `mesh-net-emulator`;
2. **ejecutar el laboratorio Docker** (`P64-23`, `P67-14`) para tener dos nodos en contenedores.

Ninguno de los dos es hardware, y solo uno de los dos es imposible de ejecutar.

## Lo que hay, medido

| pieza | qué es | qué no es |
| --- | --- | --- |
| `crates/core/mesh-net-emulator` | emulador **de red**: retardo y descarte entre procesos (`netem-proxy`) | no emula un nodo ni un modelo; no aporta cómputo |
| `scripts/check_docker_lab.py` | comprobación **estática** de coherencia del `docker-compose.yml` | no ejecuta Docker |
| `docker/` | `docker-compose.yml`, dos `Dockerfile`, `test-failover.sh`, `apply-netem.sh` | no puede arrancarse: **el motor Docker no está instalado** |

`test-swarm.ps1` ya levanta **dos procesos reales** en esta máquina, y su medición (+0,5 ms p50) es más
fiel que cualquier contenedor: mismos binarios, mismo kernel, sin capa de virtualización que sume
latencia propia.

## Decisión

### 1 · El emulador no sustituye al hardware (eliminación)

Se eliminan `P64-25` y `P68-13`. Medir el organismo «en el emulador heterogéneo» es medir el organismo
en **esta** máquina: los dos nodos emulados comparten CPU, memoria y GPU. La Regla 15 prohíbe publicar
eso como hardware, y publicarlo como «simulación declarada» no añade nada a la cifra que ya da
`test-swarm.ps1` con procesos reales.

### 2 · El laboratorio Docker queda bloqueado, no eliminado

`C5` sigue en el backlog con fecha, porque **no le falta una idea: le falta el motor**. Su criterio de
cierre es concreto (red entre nodos creada y `test-failover.sh` en verde) y su coste es instalar Docker
Desktop, no una placa.

Y una nota que evita trabajo inútil: **aunque se instale**, el laboratorio no desbloquea la vía C.
Docker no compila para ARM64 ni aporta una segunda máquina: aporta aislamiento, que es útil para el
failover y no para `uname -a`.

## Consecuencias

- **Lo que se gana**: dos filas menos que fingían medir hardware, y una que dice exactamente qué le
  falta.
- **Lo que se pierde**: la posibilidad de presentar el laboratorio como «vía C en simulación». Era una
  posibilidad mala.
- **Riesgo asumido**: el `docker-compose.yml` sigue sin ejecutarse nunca y puede haber derivado. Lo
  vigila `check_docker_lab.py`, que comprueba coherencia estática, y está declarado en
  `docs/verify.md`.

## Condición de reapertura

- `C5` se desbloquea cuando `docker` responda en esta máquina; el comando de comprobación está en
  `scripts/check_docker_lab.py --help`.
- El emulador **no se reabre**: para eso están los dos procesos reales, que ya funcionan.
