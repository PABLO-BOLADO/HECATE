# Camino al hardware real: qué está medido y qué está bloqueado

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/operations/road-to-hardware.md`


> Tickets 7–10 y 13 del prompt 51. **Todas las cifras de este documento están medidas o verificadas
> en esta máquina**; lo que no se pudo ejecutar se marca como bloqueado con su alternativa, no se
> simula como si fuera real.

## 1. Estado de las cuatro piezas de hardware

| Pieza | Estado | Qué falta exactamente |
| --- | --- | --- |
| **ARM64** | **BLOQUEADO** | sólo el target `x86_64-pc-windows-gnu` está instalado; no hay toolchain `aarch64` |
| **Docker lab** | **BLOQUEADO** | `docker` no está instalado en esta máquina |
| **Dos máquinas** | **BLOQUEADO** | no hay acceso físico a las placas desde aquí |
| **Perfiles de hardware** | **MEDIDO en esta máquina**; el resto declarado | ver §5 |

Ninguno de los cuatro bloqueos es un fallo del código: son dependencias de entorno. Los tres primeros
se pueden desbloquear con las instrucciones de §2–§4 y una máquina con acceso.

## 2. ARM64: qué falta y cómo se resuelve

**Verificado:** `rustup target list --installed` devuelve **sólo** `x86_64-pc-windows-gnu`.

Instalarlo no basta: un binario ARM64 requiere además un **enlazador** cruzado, que en Windows no
existe por omisión. Tres rutas, de menos a más fiable:

```bash
# Ruta A · en la propia placa (la más fiable: Jetson y Radxa traen gcc nativo)
rustup target add aarch64-unknown-linux-gnu
cargo build --release -p hecate_node          # sin --target: compila para sí misma

# Ruta B · WSL Ubuntu con enlazador cruzado
sudo apt install gcc-aarch64-linux-gnu
rustup target add aarch64-unknown-linux-gnu
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc \
  cargo build --release --target aarch64-unknown-linux-gnu -p hecate_node

# Ruta C · Docker multi-arch (requiere Docker, que aquí tampoco está)
docker buildx build --platform linux/arm64 -f docker/Dockerfile.node .
```

**Recomendación:** la ruta A. Compilar en la placa no necesita enlazador cruzado, mide el hardware de
verdad y evita la clase de fallo silencioso en la que el binario arranca pero el `profile` devuelve
ceros porque leyó `/proc` de otra arquitectura.

**No se ha producido ningún binario ARM64**, y por tanto no hay tamaño que publicar. Escribirlo sin
tenerlo sería inventar una cifra.

## 3. Docker lab: qué falta

**Verificado:** `docker --version` → «no se reconoce como nombre de cmdlet». Docker no está instalado.

El `docker/docker-compose.yml` y `docker/test-failover.sh` existen desde el prompt 8 y no se han
tocado. Para ejecutarlos hace falta Docker Desktop con WSL2 en esta máquina, o un host Linux.

**Alternativa que sí está disponible sin Docker:** `mesh_net_emulator` (crates/experimental) simula la
red —latencia, pérdida, particiones— con procesos locales. Lo que **no** simula es el aislamiento de
contenedor, así que las pruebas de este laboratorio seguirían siendo de loopback. Se dice para que
nadie lea «lab ejecutado» donde sólo hubo emulador.

## 4. Dos máquinas: qué falta

`scripts/measure-two-machines.sh` existe y no se ha ejecutado: necesita dos hosts alcanzables por red
con Rust instalado. No hay acceso a las placas desde este entorno.

**Alternativa disponible:** dos procesos `hecate-node` en esta máquina con puertos distintos y el
`mesh-net-emulator` entre ellos. Mide el reparto y el failover reales sobre TCP; **no** mide la latencia
de una red física, que es la mitad del interés de la prueba. Se documenta como simulación, no como
medición de dos máquinas.

## 5. Perfiles de hardware: medido contra declarado

Ésta es la única de las cuatro que **sí se ha ejecutado**. `hecate-node profile --fast` en esta máquina:

| magnitud | valor | procedencia |
| --- | --- | --- |
| `cpu_cores` | 16 | `detected` |
| `cpu_ghz` | 1,5 | `detected` |
| **`cpu_gflops`** | **11,07** | **`measured`** |
| `ram_gb` | 63,49 | `detected` |
| `ram_available_gb` | 35,53 | `detected` |
| **`memory_bandwidth_gbps`** | **6,48** | **`measured`** |
| `gpu_vram_gb` | 6,4 | `detected` |
| `gpu_name` | NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU | `detected` |
| `npu_tops` | 0,0 | **`absent`** |
| `disk_read_mbps` | 0,0 | **`absent`** |
| `network_latency_ms` | 0,0 | **`absent`** |

El propio binario declara la procedencia de cada magnitud, que es mejor que una tabla escrita a mano:
no se puede publicar «medido» donde pone `absent`.

**Dos cifras llaman la atención y conviene decirlas:**

- **`cpu_gflops` 11,07 es la mitad de los 33,37 GFLOPS** que `STATUS.md` publica para la máquina de
  referencia. Son máquinas distintas, y por eso la tabla de portabilidad tiene sentido: el mismo
  binario rinde la mitad en este portátil.
- **`memory_bandwidth_gbps` 6,48 frente a 11,46** publicados. También la mitad, coherente con lo
  anterior.

**Los tres nodos de `docs/portability.md` (Geekom, T14, ThinkPad antiguo) siguen siendo declarados, no
medidos.** No hay acceso físico a ellos desde aquí y no se van a inventar sus cifras.

## 6. Lo que se ha medido en loopback frente a lo que exige hardware real

| propiedad | loopback | hardware real | bloqueo |
| --- | --- | --- | --- |
| Cobertura (+17 tareas) | **medido** | — | no lo necesita: es del banco, no de la red |
| Redundancia (4 de 6) | **medido** | — | ídem |
| Especialización (15 %) | **medido** | — | ídem |
| Failover entre células | **medido** (simulado sobre el volcado) | reintento real contra un par caído | Docker / dos máquinas |
| Escala a 20 procesos | **medido** (`scale.rs`) | 20 nodos en 20 hosts | dos máquinas |
| Latencia de red real | **no** | p50/p95 entre placas | dos máquinas |
| ARM64 | **no** | binario que arranca en la placa | toolchain |
| Perfil de hardware | **medido aquí** | los otros tres nodos | acceso físico |

## 7. Hoja de ruta desde aquí

1. **La especialización es el único defecto de código que queda abierto.** 15 % de producción, 35 % sin
   coste, techo 37,5 % con el perfil actual. Subirla exige calidad estimada **por tarea**, que no
   existe: es el siguiente órgano, y está registrado en el ADR 0028.
2. **La redundancia 6/6 no es alcanzable con estas células** (5 de 6 son esenciales). Exige capacidad:
   descargar y medir modelos que cubran las tareas exclusivas de cada una.
3. **El hardware real se desbloquea con acceso**, no con código. Las tres rutas están en §2–§4.
