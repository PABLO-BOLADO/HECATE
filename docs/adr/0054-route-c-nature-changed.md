# ADR 0054 — La vía C cambia de naturaleza: de software a hardware

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v4.0.0` → `v4.1.0`
- **Sustituye en parte**: el [ADR 0046](0046-route-c-ring-and-arm64.md), que situaba el bloqueo en una dependencia C
- **Medición**: [`arm64-cross-compile-v41.md`](../operations/arm64-cross-compile-v41.md)

## Contexto

El ADR 0046 cerró la vía C con este diagnóstico: «`ring` es la única dependencia C y falta
`aarch64-linux-gnu-gcc`». Las tres rutas que dejó abiertas eran instalar una distro WSL, usar QEMU, o
sustituir `ring` por `rustls`.

**Las tres partían de una premisa que no se había comprobado**: que un compilador C cruzado exige
GCC de Debian. No lo exige.

## Lo que se midió

```console
$ winget install --id zig.zig
Successfully installed          # zig 0.17.0
$ cargo install cargo-zigbuild --locked
Installed package `cargo-zigbuild v0.24.0`

$ cargo zigbuild --target aarch64-unknown-linux-gnu.2.28 -p hecate_node --release
    Finished `release` profile [optimized] target(s) in 1m 42s
```

Y el binario, verificado en su cabecera (no en el mensaje de cargo):

| campo ELF | valor |
| --- | --- |
| `e_ident[0..4]` | `7f 45 4c 46` (`\x7fELF`) |
| `e_ident[4]` | `02` (ELFCLASS64) |
| `e_ident[5]` | `01` (little endian) |
| **`e_machine`** | **`b7 00` = 183 = `EM_AARCH64`** |
| tamaño | **7 247 808 B** |

## Decisión

### 1 · `C1` se cierra: hay binario ARM64

No «compila en teoría»: existe el fichero, pesa 6,9 MB y declara `EM_AARCH64`. La cadena
`quinn → rustls → ring` pasa entera con zig como compilador C.

### 2 · `C6` se **elimina**: sustituir `ring` ya no hace falta

La Regla 23 exigía ADR para cambiar una dependencia C. Ese ADR **no se va a escribir**, y la razón es
la mejor posible: el problema que lo motivaba no existe. `ring` compila.

Cambiar el proveedor criptográfico de TLS y QUIC para resolver un bloqueo que ya no hay sería
exactamente el error que este proyecto persigue en otras partes: tocar el producto para satisfacer al
instrumento.

### 3 · `C2` (QEMU) queda **bloqueado con razón concreta**

QEMU para Windows distribuye `qemu-system-aarch64` pero **no** `qemu-aarch64` (emulación de usuario).
Ejecutar el binario exigiría una imagen de disco con kernel y `init`. Y aunque funcionara, no contaría
para la vía C (Regla 15): es emulación, no hardware.

### 4 · `C3` y `C4` siguen abiertos: ahora dependen de una compra

Es el cambio de naturaleza que da título a este ADR:

| antes del prompt 70 | después |
| --- | --- |
| bloqueo **de software**: no había compilador cruzado | **hay binario ARM64** |
| resolverlo costaba una distro WSL o un cambio de crypto | resuelto, coste cero |
| el bloqueo restante era difuso | el bloqueo restante es **una placa**, y se llama por su nombre |

La vía C **no se cumple**: exige `uname -a` de dos placas físicas. Lo que cambia es que ahora hay un
binario esperándolas, y el paso siguiente no es de programación.

## Consecuencias

- **Lo que se gana**: la vía C deja de estar al 0 %. No al 100 %: al **50 %**, que es lo que se puede
  hacer sin comprar. Y el bloqueo restante se puede presupuestar (una placa, no un portátil).
- **Lo que se pierde**: la excusa de que «ARM64 no se puede ni intentar». Se puede, y está intentado.
- **Riesgo asumido**: el binario **no se ha ejecutado**. Compilar no es correr: puede fallar en runtime
  por una glibc distinta, por una instrucción no soportada o por cualquier otra cosa que solo aparece
  al arrancar. Se declara, y por eso `C4` sigue abierto.

## Condición de reapertura de lo cerrado

- `C6` vuelve **solo** si `ring` deja de compilar con el `cargo-zigbuild` documentado.
- `C2` vuelve si aparece un QEMU para Windows con emulación de usuario aarch64, o una distro WSL — y
  aun así no contaría para la vía.

## Nota sobre el método

Este ADR corrige al 0046 sin contradecirlo en su razonamiento: el 0046 pedía **tres rutas con coste y
riesgo** y las enumeró bien. Lo que faltó fue **ejecutar la de coste S**. Una ruta escrita que nunca se
corre no es un plan: es una nota.

La lección, que vale más que el binario: **un error de compilación prueba que falta algo, no que no
exista nada que lo resuelva**.
