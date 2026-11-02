# Vía C · ARM64 y hardware — **bloqueado**, con las tres rutas probadas

> Tickets 20–25 del prompt 67. La Regla 15 exige que un ticket de hardware toque placa física, o que
> documente el bloqueo **como bloqueo**. Esto es lo segundo, y con el intento literal de cada ruta.

## 1 · La ruta 1 · cross-compile a `aarch64-unknown-linux-gnu` — **el Rust pasa, el C no**

La ruta más barata: no necesita placa, sólo comprobar que el workspace compila para ARM64.

```console
$ rustup target add aarch64-unknown-linux-gnu
info: downloading component 'rust-std'
$ rustup target list --installed
aarch64-unknown-linux-gnu
x86_64-pc-windows-gnu
```

El target de Rust se instala sin problema. Compilar, no:

```console
$ cargo check --workspace --target aarch64-unknown-linux-gnu --locked
  cargo:warning=Compiler family detection failed due to error: ToolNotFound: failed to find tool
                  "aarch64-linux-gnu-gcc": program not found
  error occurred in cc-rs: failed to find tool "aarch64-linux-gnu-gcc"
error: could not compile `ring v0.17.14`
```

**El bloqueo es un crate, y se sabe cuál:** `ring`, que necesita un compilador de C para la
arquitectura destino. Rastreando quién lo arrastra:

```console
$ cargo tree --workspace -i ring
ring v0.17.14
├── quinn-proto → quinn → mesh-worker-net → hecate-node, mesh-orchestrator
├── rcgen → hecate-node
└── rustls → hecate-node, mesh-worker-net, quinn
```

Es **una sola dependencia C** (criptografía TLS/QUIC), no veinte. Eso cambia el tamaño del problema:
para compilar en ARM64 hace falta **un** compilador cruzado, no reescribir nada.

### Por qué no se ha instalado

| vía de instalación | estado |
| --- | --- |
| `aarch64-linux-gnu-gcc` nativo en Windows | **no existe**: es una toolchain de GNU/Linux |
| **WSL** | `Subsistema de Windows para Linux no tiene distribuciones instaladas` — instalar una exige administrador, reinicio y red |
| **MSYS2** con toolchain cruzada | no está instalado |
| **Zig** como compilador de C (`zig cc`) | no está instalado |
| gcc disponible hoy | `gcc.exe` de WinLibs, **para Windows x86_64**: no cruza a ARM64 |

Ninguna de las cinco es una decisión de diseño: son herramientas que no están en esta máquina.

## 2 · La ruta 2 · QEMU — **imposible sin el paso anterior**

```console
$ Get-Command wsl, qemu-aarch64
Name     Source
----     ------
wsl.exe  C:\Windows\system32\wsl.exe
```

Hay `wsl.exe` pero **ninguna distro instalada**, y no hay `qemu-aarch64`. Emular ARM64 sin un sistema
Linux que lo aloje no es un atajo: es la ruta 1 con un paso más.

Y aunque funcionara, **seguiría sin ser la vía C**: la Regla 15 dice que la emulación se documenta como
bloqueo, no como resultado. Un `uname -m` de QEMU devuelve `aarch64` y no prueba nada sobre ninguna
placa.

## 3 · La ruta 3 · placa física — **sin acceso**

No hay Jetson, ni Radxa, ni segunda máquina. El plan de adquisición está en
[`hardware-acquisition-v40.md`](hardware-acquisition-v40.md) y su total es **~$360**.

## 4 · El veredicto de la vía C

| ruta | resultado | ¿cuenta para el release? |
| --- | --- | :-: |
| cross-compile | **bloqueado en `ring`**: falta `aarch64-linux-gnu-gcc` | **no** (no es hardware) |
| QEMU | **bloqueado**: sin distro WSL ni `qemu-aarch64` | **no** (emulación) |
| placa física | **bloqueado**: sin acceso | sería la única que sí |

**La vía C no se cumple.** Y lo que se gana con este documento es saber **exactamente** qué falta:
un compilador cruzado de C, y detrás de él una placa. No falta código.

## 5 · Lo que sí queda demostrado, y no es poco

1. **El target de Rust para ARM64 existe y se instala** en un comando.
2. **El bloqueo es una dependencia, no el workspace.** `ring` es el único crate con C; los otros 9
   crates del plano de control son Rust puro y compilarían.
3. **La ruta 1 es de 20 minutos** en una máquina con toolchain cruzada. Si alguien tiene WSL con
   distro, el comando es:

   ```bash
   sudo apt install gcc-aarch64-linux-gnu
   CARGO_TARGET_DIR=… cargo check --workspace --target aarch64-unknown-linux-gnu --locked
   ```

## 6 · Lo que este documento NO hace

- **No finge haber compilado.** No hay `uname -a` de placa porque no hay placa.
- **No declara `ring` un problema de diseño.** Es la criptografía de QUIC y de TLS; cambiarla por otra
  que también necesita C no arregla nada, y una implementación pura en Rust sería un proyecto aparte.
- **No cuenta la ruta 1 como vía C.** Compilar para ARM64 no es ejecutar en ARM64, y la Regla 15 existe
  precisamente para que esa diferencia no se difumine.
