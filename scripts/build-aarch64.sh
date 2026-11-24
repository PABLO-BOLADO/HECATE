#!/usr/bin/env bash
#
# HECATE · compila `hecate-node` para ARM64, o dice exactamente qué falta.
#
# # Por qué existe este script
#
# El proyecto nunca se ha compilado en ARM64. El target de desarrollo es
# `x86_64-pc-windows-gnu`, y las dos placas de prueba (Radxa Cubie A7Z y Jetson Orin Nano
# Super) son aarch64. Sin un binario ARM64, ninguna de las dos puede ejecutar nada.
#
# # El doble camino
#
# Hay dos formas de llegar a un binario aarch64 y este script elige la que el entorno permita:
#
#   1. **Compilación cruzada** desde el equipo de desarrollo. Exige un enlazador para
#      `aarch64-unknown-linux-gnu`; el de Rust solo aporta el compilador, no el `cc`.
#   2. **Compilación nativa en la placa.** No necesita nada cruzado: la placa ya es aarch64.
#      Es más lenta y es la que funciona cuando no hay toolchain cruzada.
#
# Si no hay ni una ni otra, el script **no finge**: sale con código 2 y nombra el paquete que
# falta. Un build que devuelve 0 sin producir un binario es peor que un build que falla.
#
# Uso:
#   bash scripts/build-aarch64.sh              # intenta cruzada; si no puede, informa
#   bash scripts/build-aarch64.sh --check      # solo comprueba la toolchain, no compila
#   bash scripts/build-aarch64.sh --native     # la placa compilando para sí misma
#
# Código de salida: 0 si el binario existe y es ARM64; 1 si la compilación falló; 2 si falta
# toolchain (no es un fallo del código).

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="aarch64-unknown-linux-gnu"
BIN="hecate-node"
# The newest C library the binary may ask of the board. 2.31 is Ubuntu 20.04 (JetPack 5);
# JetPack 6 is Ubuntu 22.04 with 2.35. With zig the build is told this version, and whatever
# built it, the binary is read afterwards: one that asks for a newer library than the board
# has does not start there, and `file` does not say so.
GLIBC_MAX="${HECATE_GLIBC_MAX:-2.31}"
TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/target}"
SALIDA="$TARGET_DIR/$TARGET/release/$BIN"

C_BOLD=$'\033[1m'
C_RED=$'\033[31m'
C_GREEN=$'\033[32m'
C_YELLOW=$'\033[33m'
C_RESET=$'\033[0m'

paso() { printf '  %s\n' "$1"; }
ok() { printf '%s  ✔ %s%s\n' "$C_GREEN" "$1" "$C_RESET"; }
aviso() { printf '%s  ! %s%s\n' "$C_YELLOW" "$1" "$C_RESET"; }
fallo() { printf '%s  ✘ %s%s\n' "$C_RED" "$1" "$C_RESET" >&2; }

MODO="cruzada"
for arg in "$@"; do
    case "$arg" in
        --check) MODO="check" ;;
        --native) MODO="nativa" ;;
        -h | --help)
            sed -n '3,32p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            fallo "argumento desconocido: $arg"
            exit 2
            ;;
    esac
done

printf '%sHECATE · binario %s para %s%s\n' "$C_BOLD" "$BIN" "$TARGET" "$C_RESET"

# ---------------------------------------------------------------- plataforma anfitriona
ANFITRIONA="$(uname -m 2>/dev/null || printf 'desconocida')"
paso "anfitriona: $ANFITRIONA"

if [[ "$ANFITRIONA" == "aarch64" || "$ANFITRIONA" == "arm64" ]]; then
    # Estamos en la placa. Compilar para sí misma es el camino corto y el que no depende de nada.
    MODO="nativa"
    paso "la anfitriona ya es aarch64: se compila en nativo"
fi

if [[ "$MODO" == "nativa" ]]; then
    if ! command -v cargo >/dev/null 2>&1; then
        fallo "no hay cargo; instala la toolchain de Rust en la placa (https://rustup.rs)"
        exit 2
    fi
    pasos_previos=$(cd "$ROOT" && cargo build --release -p hecate_node 2>&1) || {
        fallo "la compilación nativa falló"
        printf '%s\n' "$pasos_previos" >&2
        exit 1
    }
    SALIDA="$TARGET_DIR/release/$BIN"
else
    # ------------------------------------------------------------ toolchain cruzada
    falta=""
    if ! rustup target list --installed 2>/dev/null | grep -qx "$TARGET"; then
        falta="rustup target add $TARGET"
        aviso "el target $TARGET no está instalado"
    fi

    # El enlazador es lo que de verdad falta casi siempre: Rust trae el compilador, no el `cc`.
    ENLAZADOR=""
    for candidato in aarch64-linux-gnu-gcc aarch64-unknown-linux-gnu-gcc zig; do
        if command -v "$candidato" >/dev/null 2>&1; then
            ENLAZADOR="$candidato"
            break
        fi
    done

    if [[ -z "$ENLAZADOR" ]]; then
        [ -n "$falta" ] && falta="$falta; "
        case "$(uname -s 2>/dev/null || printf '')" in
            Darwin) falta="${falta}brew install messense/macos-cross-toolchains/aarch64-unknown-linux-gnu" ;;
            MINGW* | MSYS* | CYGWIN*)
                falta="${falta}no hay enlazador cruzado en Windows: instala WSL (wsl --install) y ejecuta este script dentro, o compila en la placa con --native"
                ;;
            *) falta="${falta}apt-get install gcc-aarch64-linux-gnu" ;;
        esac
        aviso "no hay enlazador para $TARGET"
    else
        paso "enlazador: $ENLAZADOR"
    fi

    if [[ -n "$falta" ]]; then
        printf '\n%s  BLOQUEO DE ENTORNO, no del código%s\n\n' "$C_YELLOW" "$C_RESET"
        printf '  Para compilar cruzado hace falta:\n'
        printf '    %s\n' "$falta"
        printf '\n  Alternativa que no necesita nada: compilar en la propia placa.\n'
        printf '    git clone https://github.com/PABLO-BOLADO/HECATE && cd HECATE\n'
        printf '    curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh\n'
        printf '    bash scripts/build-aarch64.sh --native\n'
        printf '\n  Ver docs/operations/deploy-radxa-jetson.md para el despliegue completo.\n'
        exit 2
    fi

    if [[ "$MODO" == "check" ]]; then
        ok "la toolchain cruzada está completa (no se ha compilado nada)"
        exit 0
    fi

    # With `zig` the build goes through `cargo zigbuild`, not through `cargo build` with zig named
    # as the linker. The workspace depends on `ring`, which compiles C: `cargo build` then looks
    # for `aarch64-linux-gnu-gcc` as the **compiler**, does not find it and stops, whatever the
    # linker is. `cargo zigbuild` gives the build zig as compiler and linker both. Measured on
    # 2026-11-19: this path produced the binary in 2 min 08 s; the previous one failed.
    CONSTRUIR=(cargo build)
    if [[ "$ENLAZADOR" == "zig" ]]; then
        if cargo zigbuild --help >/dev/null 2>&1; then
            CONSTRUIR=(cargo zigbuild)
            paso "compilador y enlazador: zig, con cargo-zigbuild"
        else
            fallo "hay zig pero no cargo-zigbuild: instala con 'cargo install cargo-zigbuild'"
            exit 2
        fi
    elif [[ -n "$ENLAZADOR" && "$ENLAZADOR" != "aarch64-linux-gnu-gcc" ]]; then
        export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$ENLAZADOR"
    fi
    OBJETIVO="$TARGET"
    if [[ "${CONSTRUIR[1]}" == "zigbuild" ]]; then
        OBJETIVO="$TARGET.$GLIBC_MAX"
        paso "C library asked of the board: glibc $GLIBC_MAX or newer"
    fi
    pasos_previos=$(cd "$ROOT" && "${CONSTRUIR[@]}" --release --locked --target "$OBJETIVO" -p hecate_node 2>&1) || {
        fallo "la compilación cruzada falló"
        printf '%s\n' "$pasos_previos" >&2
        exit 1
    }
fi

# ---------------------------------------------------------------- verificación del artefacto
if [[ ! -f "$SALIDA" ]]; then
    fallo "no se produjo $SALIDA"
    exit 1
fi

# Un binario que existe no es un binario ARM64: sin este paso, un fallo del enlazador podría
# dejar el artefacto del target equivocado y el script diría que todo ha ido bien.
DESCRIPCION="$(file "$SALIDA" 2>/dev/null || printf '')"
if [[ -n "$DESCRIPCION" ]]; then
    case "$DESCRIPCION" in
        *"ARM aarch64"* | *aarch64*) ok "el binario es ARM64: $SALIDA" ;;
        *)
            fallo "el binario NO es ARM64: $DESCRIPCION"
            exit 1
            ;;
    esac
else
    aviso "no hay \`file\` para comprobar la arquitectura; el binario existe pero no se ha verificado"
fi

# What the binary asks of the board's system: its loader and the newest version of the C
# library among the symbols it needs.
if command -v readelf >/dev/null 2>&1; then
    CARGADOR="$(readelf -l "$SALIDA" 2>/dev/null | sed -n 's/.*program interpreter: \(.*\)]/\1/p')"
    PIDE="$(readelf -V "$SALIDA" 2>/dev/null | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)"
    paso "loader: ${CARGADOR:-not stated} · newest glibc symbol needed: ${PIDE:-none}"
    if [[ -n "$PIDE" && "$(printf '%s\n%s\n' "$PIDE" "$GLIBC_MAX" | sort -V | tail -1)" != "$GLIBC_MAX" ]]; then
        fallo "the binary needs glibc $PIDE, newer than $GLIBC_MAX: it would not start on the board"
        exit 1
    fi
    ok "the binary asks for nothing newer than glibc $GLIBC_MAX"
else
    aviso "no \`readelf\`: what the binary asks of the board's C library was not read"
fi

ok "hecho: $SALIDA"
