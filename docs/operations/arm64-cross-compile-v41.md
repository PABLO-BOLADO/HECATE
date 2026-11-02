# ARM64 compila: zig rompe el bloqueo de `ring`

> Ticket 14 del prompt 70 (`C1`). **El bloqueo de la vía C no era `ring`: era no haber probado un
> compilador C cruzado que no exige una distro de WSL.** Se probó, funcionó, y el binario existe.

- **Fecha:** 2026-11-02
- **Binario:** `target/aarch64-unknown-linux-gnu/release/hecate-node`, **7 247 808 B (6,9 MB)**
- **Verificación:** cabecera ELF leída byte a byte, no un mensaje de `cargo`

## 1 · El bloqueo, tal como estaba

Desde el prompt 67, la vía C se cerró con esta frase, repetida en el ADR 0046:

```console
$ cargo check -p mesh-worker-net --target aarch64-unknown-linux-gnu
cargo:warning=Compiler family detection failed due to error: ToolNotFound:
  failed to find tool "aarch64-linux-gnu-gcc": program not found
error occurred in cc-rs: failed to find tool "aarch64-linux-gnu-gcc": program not found
```

El diagnóstico era correcto —`ring` es la única dependencia C y `cc-rs` no encontraba compilador— y la
conclusión era **incompleta**: se buscó `gcc-aarch64-linux-gnu` (paquete de Debian, exige distro WSL) y
se paró ahí. Un compilador C cruzado no tiene por qué ser GCC de Debian.

## 2 · Lo que se probó, en orden

| ruta | resultado |
| --- | --- |
| `gcc-aarch64-linux-gnu` en WSL | **no**: WSL 2 está instalado **sin distribución** |
| `clang --target=aarch64-linux-gnu` | **no**: no hay clang |
| `cargo-zigbuild` + `zig` | **funciona** |

## 3 · El comando, y lo que salió

```console
$ winget install --id zig.zig
Successfully installed          # zig 0.17.0

$ cargo install cargo-zigbuild --locked
Installed package `cargo-zigbuild v0.24.0`

$ cargo zigbuild --target aarch64-unknown-linux-gnu.2.28 -p mesh-worker-net --lib
   Compiling rustls v0.23.46
   Compiling quinn-proto v0.11.19
   Compiling mesh-worker-net v4.0.0
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 37.70s

$ cargo zigbuild --target aarch64-unknown-linux-gnu.2.28 -p hecate_node --release
   Compiling hecate_node v4.0.0
    Finished `release` profile [optimized] target(s) in 1m 42s
```

`ring` compiló. La cadena `quinn → rustls → ring` pasa entera.

## 4 · La prueba de que es ARM64

Un mensaje de `cargo` no prueba que el binario sea del arquitectura correcta: prueba que el enlazador
terminó. Se leyó la cabecera ELF del fichero:

```
7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00 03 00 b7 00
```

| campo | valor | significado |
| --- | --- | --- |
| `e_ident[0..4]` | `7f 45 4c 46` | `\x7fELF` |
| `e_ident[4]` | `02` | **ELFCLASS64** |
| `e_ident[5]` | `01` | **ELFDATA2LSB** (little endian) |
| `e_type` (offset 16) | `03 00` | `ET_DYN` (PIE) |
| **`e_machine` (offset 18)** | **`b7 00`** | **`EM_AARCH64` = 183** |

Más el tamaño: **6,9 MB**, coherente con un binario de release del workspace en ARM64 (el de x86_64
pesa 9,9 MB; la diferencia es razonable entre arquitecturas y enlazadores).

## 5 · Lo que esto cambia, y lo que no

### Cambia: la vía C deja de estar al 0 %

| antes | ahora |
| --- | --- |
| «nunca se ha compilado ARM64» | **hay un binario ARM64 de 6,9 MB** |
| «bloqueada en `ring`» | `ring` compila con un compilador cruzado |
| «falta un `gcc-aarch64-linux-gnu`» | hace falta **un compilador C cualquiera** para aarch64: zig sirve |

### No cambia: la vía C no se cumple todavía

La vía C pide `uname -a` de **dos placas físicas** (Regla 15). Compilar no es ejecutar, y un emulador no
es hardware. Este documento cierra `C1`, no la vía.

Lo que sí hace es **abaratarla**: el paso que faltaba (una placa) ahora tiene un binario esperándola en
vez de un error de compilación.

## 6 · El defecto de método que había detrás

Cuatro prompts seguidos dijeron «falta `aarch64-linux-gnu-gcc`» y ninguno probó otra cosa. El error de
compilación era real y la conclusión era una generalización indebida: **de «no hay GCC de Debian» se
pasó a «no hay compilador cruzado»**.

La forma de no repetirlo está en el propio ADR 0046, que ya exigía tres rutas con coste y riesgo. Faltaba
ejecutar la de coste S. Estaba escrita desde el prompt 69 y nadie la había corrido.

## 7 · Reproducirlo

```powershell
winget install --id zig.zig --accept-package-agreements --accept-source-agreements
cargo install cargo-zigbuild --locked
$env:PATH = "$env:USERPROFILE\.cargo\bin;" + $env:PATH
$env:CARGO_TARGET_DIR = 'C:\Users\josep\Projects\hecate-target'
cargo zigbuild --target aarch64-unknown-linux-gnu.2.28 -p hecate_node --release
```

Y comprobar la cabecera, no el mensaje:

```powershell
$b = "$env:CARGO_TARGET_DIR\aarch64-unknown-linux-gnu\release\hecate-node"
[System.IO.File]::ReadAllBytes($b)[0..19] | ForEach-Object { $_.ToString('x2') }
# 7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00 03 00 b7 00
```

La nota `--target aarch64-unknown-linux-gnu.2.28` no es cosmética: fija la versión de glibc que zig
enlaza. Sin el sufijo, zigbuild elige la suya y el binario puede no arrancar en placas con glibc más
antigua; 2.28 es lo que trae Debian 10 en adelante, que es lo que instalan las imágenes de Jetson.
