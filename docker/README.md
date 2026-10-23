# Laboratorio Docker: comportamiento, no rendimiento

Un laboratorio reproducible de cinco contenedores para comprobar que el pipeline HECATE **se
comporta** como debe cuando la red se degrada y cuando un nodo desaparece. No está para medir
rendimiento: todos los contenedores comparten la CPU del mismo equipo, y cualquier cifra de
latencia obtenida aquí no es comparable con las de `docs/benchmarks/`, que se midieron en el
equipo anfitrión sin virtualización.

Si buscas números, ve a [`docs/benchmarks/`](../docs/benchmarks/methodology.md). Si buscas la
garantía de convivencia con el host, a
[`docs/benchmarks/host-guarantee.md`](../docs/benchmarks/host-guarantee.md).

## Contenido

| Fichero | Qué es |
| --- | --- |
| `docker-compose.yml` | Los cinco servicios, la subred fija y los healthchecks. |
| `Dockerfile.node` | Imagen única con plano de control (Rust) y de datos (Python). |
| `Dockerfile.slm` | llama.cpp + Qwen2.5-0.5B-Instruct Q4_K_M, un modelo real en la topología. |
| `apply-netem.sh` | Aplica, particiona, retira y muestra la disciplina `netem`. |
| `test-failover.sh` | Los siete pasos de la prueba de failover. |

## La topología

```text
      dp-a (capas 0-5)          dp-b (capas 6-11)
            │                         │
        node-a ───── ruta capa 6 ───► node-b

      slm (llama.cpp, perfil opcional, fuera del camino crítico)
```

`node-a` ejecuta las capas 0-5 en `dp-a` y enruta la capa 6 hacia `node-b`, que ejecuta 6-11 en
`dp-b`. Es el pipeline mínimo que tiene un salto de red real: con un solo nodo no hay nada que
falle y nada que conmutar.

## Arrancarlo

```bash
docker compose -f docker/docker-compose.yml up -d --build
docker compose -f docker/docker-compose.yml ps
docker compose -f docker/docker-compose.yml logs -f node-a
```

El primer build compila el workspace de Rust y descarga las dependencias de Python: tarda. Los
siguientes reutilizan las capas.

Con el modelo real incluido (descarga ~400 MB y compila llama.cpp, bastante más lento):

```bash
docker compose -f docker/docker-compose.yml --profile slm up -d --build
```

## La prueba

```bash
bash docker/test-failover.sh
```

Siete pasos, con código de salida `0` sólo si pasan todos:

| # | Comprueba |
| --- | --- |
| 1 | Los cuatro servicios del pipeline están en ejecución. |
| 2 | La red sana responde en los dos planos de datos (mediana de cinco muestras). |
| 3 | `netem` de 5 ms y 0,1 % se aplica **y se nota**: la mediana sube al menos 3 ms. |
| 4 | Con `dp-b` parado, la petición falla en **menos de 8 s**, no se cuelga. |
| 5 | `dp-b` vuelve y responde sin reiniciar nada más. |
| 6 | Una partición del 100 % de pérdida falla igual de rápido que una caída, y se recupera. |
| 7 | Retirada la disciplina, la latencia vuelve a su línea base (±3 ms). |

Los umbrales se pueden ajustar por entorno (`HECATE_MIN_NETEM_RISE_MS`,
`HECATE_MAX_FAIL_FAST_MS`, `HECATE_RECOVERY_TIMEOUT_S`, `HECATE_BASE_TOLERANCE_MS`) para una
máquina lenta. Los valores por defecto están elegidos para no ser frágiles **y** para seguir
detectando el problema: un `netem` de 5 ms que no se aplica no puede producir una subida de 3 ms.

## La degradación, a mano

```bash
bash docker/apply-netem.sh apply       # 5 ms de retardo y 0,1 % de pérdida
bash docker/apply-netem.sh partition   # 100 % de pérdida: enlace caído sin matar el proceso
bash docker/apply-netem.sh show        # qué disciplina tiene cada contenedor
bash docker/apply-netem.sh clear       # retirarla
```

`tc` se ejecuta **dentro** del contenedor, no en el anfitrión. El contenedor ya tiene
`NET_ADMIN` sobre su propia interfaz, así que no hace falta `nsenter` ni privilegios sobre el
árbol de procesos del sistema —y no hay forma de degradar por accidente la red del equipo.

## Qué NO prueba esto

Es la parte importante del documento.

- **No mide rendimiento.** Cinco contenedores en un equipo doméstico, con CPU compartida y sin
  aislamiento de núcleos. Cualquier cifra de latencia sirve para comparar el antes y el después
  **dentro de la misma ejecución**, nada más.
- **No prueba el plano de datos real.** `dp-a` y `dp-b` ejecutan `hecate.dataplane`, que sí es
  el servicio de producción, pero con un modelo pequeño y en CPU. Lo que se prueba es el
  contrato gRPC y el enrutado, no la inferencia.
- **No prueba el guardián de host.** `HostResourceGuard` no está conectado al bucle de
  servicio (ver [`docs/adr/0002-host-guarantee.md`](../docs/adr/0002-host-guarantee.md)), así
  que el laboratorio no puede observar degradación por carga del host. Cuando exista el
  cableado, este es el sitio donde añadir el paso que lo mida.
- **No prueba la telomerasa federada.** Los contenedores tienen el código, pero la ronda de
  fusión necesita dos nodos con adaptadores y no se ejercita aquí.
- **No prueba IPv6 ni TLS.** La red del laboratorio es IPv4 en una subred privada, sin TLS,
  porque el objetivo es el comportamiento del enrutado y del failover.

## Requisitos y coste

- Docker Engine o Docker Desktop con el plugin `compose` (v2).
- ~6 GB de disco para las imágenes, más ~2 GB de `target/` durante el build.
- `NET_ADMIN` en cuatro contenedores. Es el único privilegio que se concede y está declarado
  por servicio, no por imagen.
- Un `.dockerignore` en la raíz es **obligatorio**: sin él, el contexto de build sería de 30 GB
  de artefactos de compilación.

## Limpiar

```bash
docker compose -f docker/docker-compose.yml down -v
docker image rm hecate/node:lab hecate/slm:lab
```

## Estado de verificación

Este laboratorio se escribió en una máquina **sin Docker instalado** (se desinstaló en una fase
anterior del proyecto). Lo que está verificado y lo que no, con el método de cada cosa, está en
[`docs/benchmarks/docker-lab.md`](../docs/benchmarks/docker-lab.md). No se afirma que los siete
pasos pasen hasta que alguien los ejecute y pegue la salida.
