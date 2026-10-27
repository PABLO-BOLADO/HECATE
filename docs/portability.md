# Portabilidad a cualquier hardware

## Estado, sin adornos

| Nodo | Perfil | Medido | Variante asignada | Procedencia |
| --- | --- | --- | --- | --- |
| Este equipo (desarrollo) | 16 hilos, 64 GB, RTX PRO 500 6,4 GB | **sí** | `ncm-chat-int4` | medida (`profile`) |
| Geekom A9 | 128 GB, 2× RTX 3080 | **no** | `ncm-chat-fp16` | **declarada** |
| ThinkPad T14 | 64 GB, NPU Intel | **no** | `ncm-chat-int8` | **declarada** |
| ThinkPad antiguo | 8 GB, sin acelerador | **no** | `ncm-chat-int4` | **declarada** |

Las variantes de esta tabla salen de `scripts/simulate_portability.py`, no de una lectura a ojo:

```
$ PYTHONPATH=python python scripts/simulate_portability.py
nodo               tier   variante              huella GB  procedencia
geekom-a9          high   ncm-chat-fp16              7.00     DECLARED
thinkpad-t14       mid    ncm-chat-int8              3.50     DECLARED
thinkpad-antiguo   low    ncm-chat-int4              2.19     DECLARED

variantes distintas asignadas: 3 de 3
OK: el selector distingue los tres perfiles
```

**Tres variantes distintas para tres perfiles distintos** es la comprobación que importa: si dos
perfiles recibieran la misma, el selector no estaría distinguiendo nada. En `v1.3.0` se corrigió
esta tabla, que seguía mostrando `fp16` para el T14 y `int8` para el ThinkPad antiguo: eran los
valores **anteriores al ADR 0001**, cuando la falta de acelerador no se penalizaba y un portátil
sin NPU competía con una torre. El código ya asignaba `int8` e `int4`; el documento no.

**Sólo uno de los cuatro perfiles está medido.** Los otros tres se han construido con las
especificaciones declaradas del plan (ficha técnica), no ejecutando `hecate-node profile` en
esas máquinas, porque **no hay acceso de red a ellas desde el equipo de desarrollo**: no hay
`~/.ssh/config`, ni hosts conocidos, ni ruta de red. Reproducir la tabla con datos inventados
habría sido peor que no tenerla.

Recomprobado el **2026-10-27** en la fase `v1.3.0`: siguen sin ser accesibles. Las tres filas
siguen marcadas como declaradas. No es un olvido que se arrastre: es una limitación del entorno,
y por eso está escrita aquí en vez de disimulada en una tabla que parecería medida.

## Cómo perfilar un nodo cuando haya acceso

Los comandos exactos, para que la fila deje de ser `DECLARED`:

```bash
# 1. Compilar en el equipo de desarrollo para el sistema del nodo (o compilar allí).
cargo build --release -p hecate_node

# 2. Copiar el binario y el perfilador al nodo.
scp target/release/hecate-node <nodo>:/tmp/

# 3. En el nodo: perfilar. `--fast` omite disco y red, que es lo que se quiere para comparar.
#    El binario de release es obligatorio: en debug el matmul da ~70× menos GFLOPS y el tier
#    sale mal clasificado.
/tmp/hecate-node profile --fast --out hardware-<nodo>.json

# 4. Traerlo de vuelta y comprobar que es un perfil medido, no declarado.
scp <nodo>:/tmp/hardware-<nodo>.json docs/benchmarks/hardware-<nodo>.json
python -m json.tool docs/benchmarks/hardware-<nodo>.json | head -20

# 5. Regenerar la tabla y ver qué variante recibe ahora.
PYTHONPATH=python python scripts/simulate_portability.py
```

El paso 5 es el que cierra el círculo: si al cambiar el perfil de declarado a medido la variante
asignada **no** cambia, el perfil declarado era correcto. Si cambia, la ficha técnica mentía en
algún campo, y el diff del JSON dice en cuál.

### Qué mirar en el JSON

| Campo | Si sale mal |
| --- | --- |
| `cpu_gflops` | por debajo de ~20 suele significar binario de debug, no un CPU lento |
| `gpu_vram_gb` en un nodo sin GPU | el detector leyó el adaptador básico de Windows |
| `disk_type` | `--fast` no lo mide: se queda en el valor declarado |
| `profiled_unix_ms` | si falta, el perfil es declarado aunque tenga números |

## Qué se detecta solo y qué hay que declarar

| Capacidad | Detección | Plataformas |
| --- | --- | --- |
| Núcleos, frecuencia, RAM | automática (`sysinfo`) | todas |
| VRAM y nombre de GPU | automática (`nvidia-smi`) | NVIDIA |
| Tipo de disco y lectura secuencial | automática (sondeo) | todas |
| Latencia de red | automática (eco TCP) | todas |
| GFLOPS y ancho de banda | **medidos** (benchmark) | todas |
| **NPU (Intel AI Boost)** | **manual** | ninguna API estándar |
| GPU AMD, Apple Silicon | no soportadas como acelerador | — |

La NPU es el caso importante: no hay API estándar multiplataforma para interrogarla, así que
el perfilador la declara `absent` y el operador la **declara a mano**. Declararla mal no rompe
nada —el campo sólo afecta a la puntuación de capacidad— pero declararla de más sí: un nodo
que se cree con NPU recibirá trabajo que no puede acelerar.

## Cómo añadir un nodo sin tocar código

Un nodo nuevo no requiere compilar nada:

1. **Perfilar** en la máquina nueva: `hecate-node profile --out hardware-nuevo.json`.
2. **Añadirlo a la topología** del clúster (`orchestrate --topology`), que toma
   `node_id`, `vram_gb`, `ram_gb`, `npu_tops` y latencia.
3. **Verificar** que el selector le asigna algo: `hecate-node zoo --profile hardware-nuevo.json`.

Si el nodo es heterogéneo respecto a los existentes, no hay que tocar el catálogo: el selector
elige entre las variantes que ya existen. Sólo se toca `examples/model-zoo.json` si se quiere
**añadir una variante** (otro nivel de cuantización), y entonces hay que regenerar el
contrato con `hecate-node zoo --emit` y pasar el test de paridad.

## Defectos encontrados al verificar la portabilidad

Los tres se encontraron ejecutando el simulador y los property tests, no leyendo el código.
Los tres están corregidos.

### 1. Un nodo sin GPU dedicada sólo podía ejecutar ternario (corregido)

`ModelVariant.fits` trataba `min_vram_gb` como un **requisito de VRAM**. Un ThinkPad sin GPU
discreta tiene `gpu_vram_gb = 0.0`, así que **todas** las variantes con `min_vram_gb > 0`
(int8, int4, fp16) se rechazaban aunque el equipo tuviera 48 GB de RAM libre. Resultado: el
T14 recibía `ncm-chat-ternary`, la misma variante que un portátil de 8 GB.

`min_vram_gb` describe **cuánta memoria** pide la variante, no dónde debe ejecutarse. La
corrección (en los dos planos) distingue: con acelerador se compara contra la VRAM; sin él,
contra la RAM.

### 2. La huella declarada ignoraba las escalas de grupo (corregido)

`resident_gb` cuenta sólo los códigos. Cada grupo de 32 pesos lleva además una escala `f32`,
que también se reserva:

| Variante | Declarado | Real | Error |
| --- | --- | --- | --- |
| `ncm-chat-int4` | 1,75 GB | 2,19 GB | **+25 %** |
| `ncm-chat-ternary` | 0,30 GB | 0,45 GB | **+50 %** |
| `ncm-chat-fp16` / `int8` | 7,00 / 3,50 GB | igual | 0 % |

Como `fits` decidía con esa cifra, un nodo con 2,3 GB de VRAM aceptaba `int4` (1,75 ≤ 2,07)
y se quedaba sin memoria al cargarla (2,19 > 2,07). Ahora `fits` usa `storage_gb`, que incluye
las escalas. `resident_gb` se conserva como densidad de información para comparar variantes.

Reproducible con `python scripts/compare_footprint.py`.

### 3. El selector no penaliza la falta de acelerador (corregido en el ADR 0001)

`NodeCapabilityProfile.acceleration_ratio` valía `1.0` cuando el nodo no tenía GPU, y el
dispositivo de referencia del catálogo **sí** tiene acelerador. Un nodo CPU-only se comparaba
entonces contra una referencia con GPU como si estuvieran en igualdad, y su latencia predicha
salía competitiva. Con 48 GB libres, el T14 cargaba `fp16` —la misma variante que el Geekom—.

No era un fallo de portabilidad: el nodo *podía* ejecutar `fp16`, sólo que lento. Era un fallo
de **política**, y se corrigió donde correspondía: en
[`docs/adr/0001-acceleration-ratio.md`](adr/0001-acceleration-ratio.md). El ratio pasa a valer
`1.0` con GPU, `0.70` con NPU y `0.35` sin acelerador, y cada cuantización declara la
aceleración que exige: `fp16` sólo en GPU, `int8` desde NPU, `int4` y ternario en cualquier
nodo. El resultado, con el simulador:

```text
geekom-a9          high   ncm-chat-fp16
thinkpad-t14       mid    ncm-chat-int8
thinkpad-antiguo   low    ncm-chat-int4
OK: el selector distingue los tres perfiles
```

**Por qué importa:** el plan asume que el enjambre es heterogéneo y que el reparto por capas
aprovecha esa diferencia. Antes del ADR, una máquina de 64 GB sin GPU y otra con dos RTX 3080
recibían el mismo modelo; el reparto seguía funcionando, pero no aprovechaba el hierro.

## Limitaciones conocidas

| Caso | Estado |
| --- | --- |
| NVIDIA (CUDA) | soportado, detectado con `nvidia-smi` |
| Intel NPU | **declarable a mano**, no detectada |
| AMD ROCm | no soportado: se perfila como «sin acelerador» |
| Apple Silicon | no soportado: se perfila como «sin acelerador» |
| Multi-GPU en un nodo | se declara **una** GPU, no la suma: dos 3080 no son 20 GB contiguos |
| Windows / Linux / macOS | el perfilador funciona en los tres; los scripts de medición, sólo Windows hoy |

Declarar una GPU AMD o Apple como «sin acelerador» es conservador y honesto: el nodo
funcionará (en CPU), y no se le asignará trabajo creyendo que acelera cuando no puede. Un
perfil optimista sería peor que uno incompleto.
