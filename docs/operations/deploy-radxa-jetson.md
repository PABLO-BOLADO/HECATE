# Despliegue en Radxa Cubie A7Z y Jetson Orin Nano Super

> El primer banco de pruebas con **dos máquinas físicas** y arquitecturas distintas. Todo lo
> que hay aquí usa los flags que `hecate-node serve --help` publica hoy; ninguno es inventado.

**Estado: no ejecutado.** Este documento es el procedimiento, no un registro de una medición.
Lo que sí está probado es cada comando contra `hecate-node serve --help` y contra el
comportamiento de los tests de integración. Lo que **no** está probado es que funcione en
estas dos placas, porque no se ha tenido acceso físico a ellas mientras se escribía.

La medición, cuando se haga, se guarda en `docs/benchmarks/two-machines-real-<fecha>.md`.

---

## 1. Qué papel tiene cada placa

| | **Radxa Cubie A7Z 8 GB** | **Jetson Orin Nano Super 8 GB** |
| --- | --- | --- |
| Silicio | Allwinner A733, 2×A76 + 6×A55 | Ampere, 1024 CUDA + 32 Tensor |
| Perfil que le asigna `mesh-profiler` | `cpu-de-portatil` | ≈ `npu-de-borde` |
| TPOT esperado (`docs/portability-matrix.md`) | 128 ms → 7,8 tok/s | 75,5 ms → 13,2 tok/s |
| Recurso limitante declarado | cómputo | memoria |
| **Papel** | **Ingress y plano de control**: enruta, agrega métricas, corre Telomerase | **Nodo de inferencia**: `llama.cpp` con CUDA |
| Motor que arranca | `--backend mock` | `--backend llama_cpp` |

**Por qué el Radxa no lleva motor.** `hecate-node serve` exige un `--backend` cuando se abre
`--ingress`: sin motor no hay a quién pedirle el texto, y el nodo se niega a arrancar en vez de
devolver 404 a todo. Para un nodo que sólo enruta, el motor honesto es `mock` — no genera texto
real, pero deja el ingress, el gossip, las métricas y el `/health` funcionando, que es lo que se
quiere medir en el lado del plano de control. **No existe `--no-backend`**: el guion del ticket
lo usaba y habría fallado al arrancar.

**Por qué el Jetson necesita NVMe.** El módulo viene sin SSD y el M.2 Key M está libre. Arrancar
por microSD es lento y da problemas conocidos con `torch` y la memoria compartida. Si se va a
correr el plano de datos Python, el NVMe no es opcional.

---

## 2. Preparar el Radxa (plano de control)

```bash
# 1. Sistema: Debian ARM64 o Armbian para A733. Cualquiera con kernel 6.x sirve.
uname -m                      # debe decir aarch64

# 2. Toolchain de Rust (la placa compila para sí misma: no hace falta nada cruzado)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"

# 3. Dependencias de compilación (el target es *-linux-gnu, así que usa el cc del sistema)
sudo apt-get update
sudo apt-get install -y build-essential pkg-config libssl-dev git

# 4. Compilar. El script detecta que la anfitriona es aarch64 y va por el camino nativo.
git clone https://github.com/PABLO-BOLADO/HECATE
cd HECATE
bash scripts/build-aarch64.sh --native

# 5. Comprobar el artefacto
file target/release/hecate-node    # ELF 64-bit LSB, ARM aarch64
```

### Servicio de arranque automático

```ini
# /etc/systemd/system/hecate-ingress.service
[Unit]
Description=HECATE ingress (Radxa cubie-a7z)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=hecate
WorkingDirectory=/home/hecate/HECATE
ExecStart=/home/hecate/HECATE/target/release/hecate-node serve \
  --node-id radxa \
  --layers 0-0 \
  --listen 0.0.0.0:17010 \
  --ingress 0.0.0.0:8080 \
  --backend mock \
  --no-discovery \
  --ingress-seed 'jetson=http://192.168.1.42:8080,ncm-chat,skill:math,latencia:50'
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now hecate-ingress
```

Notas de los flags, todas verificadas en `serve --help`:

- `--layers 0-0` es obligatorio y aquí sólo declara que este nodo no ejecuta fragmentos del
  modelo; el trabajo lo hace el ingress.
- `--no-discovery` evita mDNS: los dos nodos se declaran a mano con `--ingress-seed`, que es el
  camino que no depende de que el router deje pasar multicast.
- `--ingress-seed` acepta `id=url[,modelo][,skill:valor][,latencia:ms]`. La `skill` y la
  `latencia` por par entraron en la `v3.4.0` y son lo que permite que el router trate distinto a
  dos nodos del mismo modelo.

---

## 3. Preparar el Jetson (nodo de inferencia)

```bash
# 1. JetPack 6 sobre NVMe. Verificar la GPU antes de nada:
nvidia-smi                     # debe listar la GPU Orin
python3 -c "import torch; print(torch.cuda.is_available())"

# 2. llama.cpp con CUDA. El binario de referencia del proyecto es el de la v1.3.0.
sudo apt-get install -y build-essential cmake git libcurl4-openssl-dev
git clone https://github.com/ggerganov/llama.cpp
cd llama.cpp
cmake -B build -DGGML_CUDA=ON
cmake --build build --config Release -j"$(nproc)"

# 3. El modelo. Qwen2.5-0.5B Q4_K_M es el que produjo las cifras publicadas.
#    Descargarlo a mano y verificar el sha256; no hay script que lo baje.
./build/bin/llama-server -m /models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --host 127.0.0.1 --port 8090 -c 2048

# 4. HECATE, compilado en la propia placa
git clone https://github.com/PABLO-BOLADO/HECATE
cd HECATE
bash scripts/build-aarch64.sh --native

# 5. El nodo
./target/release/hecate-node serve \
  --node-id jetson \
  --layers 0-0 \
  --listen 0.0.0.0:17010 \
  --ingress 0.0.0.0:8080 \
  --backend llama_cpp \
  --backend-endpoint http://127.0.0.1:8090 \
  --model ncm-chat
```

El plano de datos Python (PyTorch + gRPC) es opcional para servir texto: sólo hace falta si se
quiere la ruta NCM con `--data-plane`. Para la primera medición de dos máquinas **no** se
necesita, y añadirlo mete una variable más en la medida.

---

## 4. Verificación, en este orden

```bash
# 1. Los dos nodos vivos
curl -s http://192.168.1.41:8080/health     # radxa  -> "status":"healthy"
curl -s http://192.168.1.42:8080/health     # jetson

# 2. El ingress ve al par. Es la comprobación que dice si --ingress-seed entró.
curl -s http://192.168.1.41:8080/health | python3 -m json.tool | grep -E 'peers|skills'

# 3. Una petición que tiene que ir al Jetson
curl -s -X POST http://192.168.1.41:8080/v1/completions \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"cuanto es 2+2","model_id":"ncm-chat"}' | python3 -m json.tool

# 4. La foto del enjambre en una sola petición (v3.4.0)
curl -s http://192.168.1.41:8080/v1/metrics/aggregate | python3 -m json.tool
#    -> self, peers y summary. Un par que no contesta sale marcado unreachable,
#       y el contador peers_metrics_unreachable sube en /health.
```

---

## 5. Qué **no** aplica en estas máquinas

Ninguna de las piezas del entorno de Windows tiene sentido aquí, y conviene decirlo para que
nadie las busque:

| Pieza | Por qué no aplica |
| --- | --- |
| `scripts/fix-git-dir.ps1` | Es para OneDrive reemplazando el puntero `.git`. Aquí el repo es un clon normal |
| `scripts/drive-normalizar.sh` | Igual: no hay sincronización de ficheros que revierta nada |
| `CARGO_TARGET_DIR` a `Projects/hecate-target` | Ese desvío existe para que OneDrive no sincronice `target/`. En la placa, `target/` se queda donde toca |
| `scripts/soak-test.ps1` | Es PowerShell. En la placa hay que portarlo a bash o lanzarlo desde un equipo Windows contra la IP del Radxa |

El reparto de puertos de `free_port()` tampoco interviene: lo usan los tests, no el binario.

---

## 6. La medición que falta

Con las dos placas vivas:

```bash
# Desde un tercer equipo, o desde el Radxa:
bash scripts/measure-two-machines.sh \
  --radxa-ip 192.168.1.41 \
  --jetson-ip 192.168.1.42 \
  --salida docs/benchmarks/two-machines-real-2026-11-01.md
```

Ese script mide p50 y p95 por categoría y escribe el resultado con la fecha en el nombre. Es lo
que convierte «2–100 máquinas» de una promesa del README en una cifra con procedencia.
