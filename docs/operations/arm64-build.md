# Build ARM64: bloqueado, con tres rutas para desbloquearlo

> Ticket 7 del prompt 51. **No se ha producido ningún binario ARM64.** Este documento dice exactamente
> por qué y cómo conseguirlo, en vez de publicar un tamaño que no existe.

## Qué se comprobó

```text
rustup target list --installed
x86_64-pc-windows-gnu          <- el único target instalado
```

No hay toolchain `aarch64`, y en Windows tampoco hay enlazador cruzado por omisión: instalar el target
no basta, `cargo build --target aarch64-...` fallaría en el enlace.

## Las tres rutas, de más a menos fiable

### A · Compilar en la propia placa (recomendada)

Jetson y Radxa traen `gcc` nativo. No hay enlazador cruzado que configurar:

```bash
rustup target add aarch64-unknown-linux-gnu
cargo build --release -p hecate_node
./target/release/hecate-node profile --fast
```

Ventaja que no es cosmética: **mide el hardware de verdad**. Un binario cruzado mal enlazado puede
arrancar y devolver ceros en `profile` porque leyó `/proc` de la arquitectura equivocada, y ese fallo no
se ve hasta que alguien confía en la cifra.

### B · WSL Ubuntu con enlazador cruzado

```bash
sudo apt install gcc-aarch64-linux-gnu
rustup target add aarch64-unknown-linux-gnu
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc \
  cargo build --release --target aarch64-unknown-linux-gnu -p hecate_node
file target/aarch64-unknown-linux-gnu/release/hecate-node
```

Más rápido que A para iterar en el código, pero **no mide** el hardware: el perfil hay que tomarlo en la
placa.

### C · Docker multi-arch

```bash
docker buildx build --platform linux/arm64 -f docker/Dockerfile.node .
```

Requiere Docker, que en esta máquina tampoco está.

## Criterio del ticket

«Binario ARM64 producido **o** bloqueo documentado con alternativa reproducible.» Se cumple la segunda
parte. **No hay tamaño de binario que publicar** porque no hay binario.
