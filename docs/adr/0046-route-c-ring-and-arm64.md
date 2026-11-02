# ADR 0046 — Vía C: `ring`, ARM64 y las tres rutas

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cierra**: los tickets bloqueados de la vía C (`P64-22`, `P67-20`, `P67-24`, `P67-25`, `P68-14`,
  `P68-15`, `P68-16`, `P68-20`) y el diferido `P68-17`
- **Medición de partida**: [`hardware-blocked-v40.md`](../operations/hardware-blocked-v40.md)

## Contexto

La vía C pide el `uname -a` de dos placas ARM64. Nunca se ha compilado un binario ARM64 en este
repositorio, y el motivo no es el código: es **una dependencia C**.

```console
$ cargo tree -i ring
ring v0.17.14
├── quinn v0.11.x
├── rcgen v0.13.x
└── rustls v0.23.x
```

Una sola caja, `ring`, y llega por el transporte QUIC y por TLS. Todo lo demás del workspace es Rust
puro y compilaría cruzado sin más.

## La medición (2026-11-02)

```console
$ rustup target add aarch64-unknown-linux-gnu
$ cargo check -p mesh-worker-net --target aarch64-unknown-linux-gnu
...
cargo:warning=Compiler family detection failed due to error: ToolNotFound: failed to find tool
  "aarch64-linux-gnu-gcc": program not found
error occurred in cc-rs: failed to find tool "aarch64-linux-gnu-gcc": program not found
```

Y lo que hay instalado, comprobado en la misma sesión:

| herramienta | estado |
| --- | --- |
| `rustup target` aarch64 | **instalado** |
| `aarch64-linux-gnu-gcc` | **no** |
| `clang` (puede hacer de compilador cruzado con `--target`) | **no** |
| `zig` (`cargo-zigbuild` empaqueta libc) | **no** |
| `qemu-aarch64` | **no** |
| WSL | versión 2 instalada, **sin distribución** |

El bloqueo es, exactamente, **un compilador C para aarch64**. Ni el código ni el enlazador de Rust: la
cadena se corta en `cc-rs`.

## Decisión

**La vía C se queda con tres rutas, una sola intentable hoy, y ninguna ejecutada.** Se declara así en
vez de «bloqueada» a secas, que es lo que la Regla 19 prohíbe.

| ruta | qué exige | coste | riesgo | decisión |
| --- | --- | --- | --- | --- |
| **C1 · compilador cruzado** | `apt install gcc-aarch64-linux-gnu` en una distro WSL, o `cargo-zigbuild` | **S** (una descarga) | bajo: el error es determinista | **abierta**, en el backlog con fecha (`2026-W47`) |
| **C6 · quitar `ring`** | cambiar `rustls-ring` por `rustls-aws-lc` o por el proveedor de RustCrypto | **M** | alto: cambia el proveedor criptográfico de TLS y QUIC | **diferida** hasta que C1 falle por otra razón (`2026-W48`) |
| **C2/C3/C4 · QEMU o placa** | `qemu-aarch64` con una imagen, o el hardware | **M** | medio | **bloqueadas**: no hay ni emulador ni placa |

### Por qué no se hace C6 ahora

Sustituir el proveedor criptográfico para que compile cruzado es **cambiar el producto para satisfacer
al instrumento de medida**. Y hay una razón medida además de la de principio: la vía C no vale nada
sin una placa o un emulador que ejecute el binario, así que C6 sola no desbloquea nada — solo cambia
una dependencia de la que hoy no hay queja.

La Regla 23 exige ADR para sustituir una dependencia C, y este ADR **no** lo autoriza: lo difiere con
su condición.

### Por qué C1 es la ruta que queda abierta

Porque su coste es el de una descarga y su resultado es binario: o `cargo check` termina, o imprime el
mismo error de arriba. No hay zona gris. Un ticket con resultado binario y coste S es exactamente lo
que un backlog debe tener.

## Consecuencias

- **Lo que se gana**: la vía C deja de ser «el hardware está al 0 %» y pasa a ser «falta un compilador
  C, y aquí está el comando». Eso es accionable.
- **Lo que se pierde**: nada medible. Ningún release dependía de la vía C (Regla 28).
- **Riesgo asumido**: instalar una distro WSL o `cargo-zigbuild` en esta máquina puede alterar el
  entorno de compilación del plano de control. Se hará en un commit aislado y con `verify.sh` en verde
  antes y después.

## Condición de reapertura

La vía C se reabre cuando exista **una** de estas dos cosas:

1. un `aarch64-linux-gnu-gcc` (o `cargo-zigbuild`) en el PATH de esta máquina;
2. una placa ARM64 con acceso físico.

Si aparece (1), el ticket `C1` se ejecuta y su criterio de cierre es el binario. Si aparece (2), los
tickets `C3` y `C4` se ejecutan y su criterio es el `uname -a` de la placa.
