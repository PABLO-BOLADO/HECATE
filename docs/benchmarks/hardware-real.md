# Perfilado del hardware real

Estado: **1 de 4 nodos medidos**. Los otros tres no son alcanzables desde este equipo y se
declaran bloqueados en lugar de rellenarse con estimaciones.

| Nodo | Estado | Motivo |
| --- | --- | --- |
| Este equipo (dev, Windows 11) | **medido** | es el único alcanzable |
| Geekom A9 — 128 GB RAM, 2× RTX 3080 | **bloqueado** | no hay acceso de red desde esta máquina |
| ThinkPad T14 — 64 GB, NPU | **bloqueado** | no hay acceso de red desde esta máquina |
| ThinkPad antiguo — 8 GB | **bloqueado** | no hay acceso de red desde esta máquina |

Las filas bloqueadas no llevan números. Un perfil inventado es peor que un perfil ausente:
el selector de variante y el `HostResourceGuard` toman decisiones reales con esos campos, y
un valor plausible pero falso produce una degradación que parece correcta y no lo es.

---

## Nodo medido

Comando:

```bash
cargo build --release -p hecate_node
./target/release/hecate-node profile --out docs/benchmarks/hardware-local.json
```

La salida completa está en `docs/benchmarks/hardware-local.json`. Resumen:

| Campo | Valor | Procedencia | Cómo se obtiene |
| --- | --- | --- | --- |
| `node_id` | `local` | fijado | nombre por defecto del CLI |
| `cpu_cores` | 16 | **detectado** | `sysinfo` (`physical_core_count` ausente → lógicos) |
| `cpu_ghz` | 2.0 | **detectado** | frecuencia base declarada por `sysinfo` |
| `cpu_gflops` | 33.37 | **medido** | matmul 192×192, 3 rondas, 1.2725 ms |
| `ram_gb` | 63.49 | **detectado** | `sysinfo` (64 GB instalados, 63.49 utilizables) |
| `ram_available_gb` | 33.13 | **detectado** | `sysinfo` en el momento del perfilado |
| `memory_bandwidth_gbps` | 11.46 | **medido** | copia de 32 MiB (33 554 432 B) |
| `gpu_vram_gb` | 6.4 | **detectado** | `sysinfo`/NVML |
| `gpu_name` | NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU | **detectado** | NVML |
| `npu_tops` | 0.0 | **ausente** | el perfilador no detecta NPU; ver limitación 2 |
| `disk_type` | `ssd` | **detectado** | sondeo de disco |
| `disk_read_mbps` | 1210.46 | **medido** | lectura de 24 MiB |
| `network_latency_ms` | 0.0357 | **medido** | 21 muestras de RTT contra loopback |
| `current_load` | 0.0 | **medido** | carga instantánea al arrancar |
| `tier` | `mid` | **derivado** | clasificación interna del perfilador |

### Benchmarks crudos

| Prueba | Parámetros | Resultado |
| --- | --- | --- |
| matmul | 192×192, 3 rondas | 1.2725 ms → **33.37 GFLOPS** |
| memoria | 32 MiB | **11.46 GB/s** |
| disco | 24 MiB | escritura 909.91 MB/s, lectura **1210.46 MB/s** |
| red | loopback, 21 muestras | **0.0357 ms** RTT |
| total | — | 90.4 ms (77.9 ms en la segunda pasada) |

---

## Limitaciones de esta medición

1. **No hay RDMA ni RoCE.** La latencia de red se midió contra *loopback*: 0.0357 ms es el
   coste del stack TCP del propio equipo, no el de un enlace entre nodos. Cualquier número de
   latencia entre nodos de esta tabla sería ficción. El pipeline entre máquinas atraviesa TCP
   normal y su coste real está en `docs/benchmarks/host-guarantee.md` (RTT de proceso a
   proceso), no aquí.

2. **La NPU no se detecta.** El equipo tiene una NPU Intel AI Boost, pero el perfilador
   informa `npu_tops: 0.0` con procedencia `absent`. La consecuencia práctica es que el
   selector de variante nunca laconsidera: no es un fallo silencioso —la procedencia
   `absent` lo declara— pero sí una capacidad desaprovechada. Se anota como deuda, no se
   rellena a mano.

3. **`cpu_ghz` es la frecuencia base.** 2.0 GHz no es la frecuencia real bajo carga (el
   equipo llega a 5.1 GHz). El campo se usa para ordenar nodos, no para calcular tiempos, y
   así queda declarado con procedencia `detected`. El cálculo de latencia del selector usa
   `cpu_gflops`, que sí es medido.

4. **`ram_available_gb` es una foto.** 33.13 GB de 63.49 en el instante del perfilado, con
   el navegador y el editor abiertos. No es una constante del equipo.

5. **Las mediciones son de un solo proceso y sin contención.** El perfilado tarda ~90 ms y
   corre antes de levantar ningún clúster: mide el equipo vacío. Un perfil tomado bajo carga
   daría GFLOPS más bajos, que es precisamente lo que el `HostResourceGuard` existe para
   gestionar.

---

## Qué falta para cerrar este entregable

Los tres nodos objetivo necesitan, en cada uno:

```bash
cargo build --release -p hecate_node
./target/release/hecate-node profile --out hardware-<nodo>.json
```

y que los tres ficheros resultantes se incorporen a la misma tabla con su procedencia. Hasta
entonces, cualquier afirmación sobre heterogeneidad del enjambre —que es la premisa del
reparto por capas— descansa sobre un solo nodo y **no está demostrada**.
