# Jetson Orin Nano · guía de formateo e instalación

> Ticket T21 del prompt 72. **Esta guía la ejecuta el usuario, no el agente**: formatear una placa exige
> acceso físico, una tarjeta y un monitor o cable serie, y el agente no tiene ninguno de los tres.
>
> Regla 35: el hardware que existe se usa, no se espera. Lo que **no** se hace es escribir «medido en
> placa» sin `uname -a` de la placa. Mientras no haya ese comando, `C3` y `C4` siguen abiertos con
> dueño y fecha, y `nodos_fisicos` sigue en 1 de 3.

## 1 · Lo que hace falta

| pieza | detalle |
| --- | --- |
| placa | Jetson Orin Nano |
| tarjeta | microSD **de 64 GB o más**, clase A2 (el sistema ocupa ~30 GB con JetPack) |
| host | un PC con lector de tarjetas y **Ubuntu** (o WSL2 con acceso USB) para flashear |
| red | cable Ethernet al mismo router que el rig |
| opcional | monitor + teclado para el primer arranque, o cable USB para consola serie |

## 2 · Grabar la imagen

1. Descargar **JetPack 6.x** para Jetson Orin Nano desde el NVIDIA SDK Manager, o la imagen SD oficial
   (`jetson-orin-nano-sd-card-image.zip`).
2. Flashear con **balenaEtcher** o `dd`:

   ```bash
   unzip -p jetson-orin-nano-sd-card-image.zip | sudo dd of=/dev/sdX bs=1M status=progress
   ```

   **`/dev/sdX` es la tarjeta, no el disco del host.** Comprobarlo con `lsblk` antes; es el único paso
   de esta guía que puede destruir datos ajenos.
3. Insertar la tarjeta en la placa y arrancar con alimentación por USB-C (5V/4A mínimo).

## 3 · Primer arranque

1. El primer arranque dura **5–10 minutos** (expande la partición y configura el sistema).
2. Elegir idioma y crear el usuario. Se asume `jetson` para los comandos de esta guía.
3. Conectar el cable Ethernet. La WiFi del Orin Nano necesita configuración aparte; para el tejido se
   usa Ethernet, que es además la interfaz que la Regla 34 ya cuenta como presente.

## 4 · Comprobar que la placa está viva

**Este es el comando que cuenta.** Sin su salida, este documento no vale como evidencia:

```bash
uname -a
```

Es lo que `scripts/compute-capacity.py` busca en este fichero para contar la placa. Si la línea no está
aquí, `nodos_fisicos` sigue en 1 de 3, y así está hoy.

```bash
free -h      # RAM: el Orin Nano tiene 8 GB
nproc        # núcleos: 6 (Cortex-A78AE)
```

## 5 · Instalar lo que el binario necesita

El binario ARM64 **ya está compilado**: 7 247 808 B, ELF 64-bit, `e_machine = 0x00b7`, con `zig` y
`cargo-zigbuild`. No hace falta compilar en la placa; basta con copiarlo.

```bash
sudo apt update && sudo apt install -y curl build-essential
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y   # solo si se quiere compilar allí

# el binario del rig:
scp target/aarch64-unknown-linux-gnu/release/hecate-node jetson@orin:/usr/local/bin/
ssh jetson@orin 'chmod +x /usr/local/bin/hecate-node && hecate-node --version'
```

## 6 · Cargar un modelo y servirlo

El Jetson puede con `qwen2.5-0.5b` (491 MB) sin problemas; el de 3B también cabe en 8 GB pero deja
poco margen al sistema.

```bash
# en el Orin
llama-server -m models/qwen2.5-0.5b-instruct-q4_k_m.gguf --port 8080 -c 2048 -t 6 --no-warmup &

# desde el rig
curl http://orin:8080/health
```

## 7 · Añadirlo al tejido

```bash
# en el Orin: servir e ingress, declarando al rig como par
hecate-node serve --node-id orin --layers 0-11 \
  --listen 0.0.0.0:9100 --model qwen2.5-0.5b \
  --backend llama_cpp --backend-endpoint http://127.0.0.1:8080 \
  --ingress 0.0.0.0:8080 --no-guard --no-discovery

# en el rig: comprobar que aparece como peer
curl http://127.0.0.1:18122/health | jq '.peers'
```

## 8 · Lo que este documento todavía NO prueba

Nada de la §4 a la §7 se ha ejecutado. Las cifras que faltan y que la Regla 35 pide:

| lo que falta | por qué no está |
| --- | --- |
| `uname -a` del Orin | la placa no se ha formateado en esta sesión |
| `hecate-node profile` en el Orin | depende de lo anterior |
| failover rig → Orin medido | depende de lo anterior |
| pérdida con el Orin de secundario | depende de lo anterior |

Cuando exista la salida real de `uname -a`, este fichero la incorpora en la §4 y **el paso 26 de
`verify.sh` sube `nodos_fisicos` de 0,333 a 0,667 sin tocar el script**, porque el cálculo lee el
documento. Eso es lo que la métrica nueva tiene de bueno: mide el hecho, no la promesa.
