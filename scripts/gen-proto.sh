#!/usr/bin/env bash
#
# HECATE · regenera los stubs gRPC de Python a partir del `.proto` compartido.
#
# El `.proto` es la única fuente de verdad: Rust lo consume en tiempo de compilación
# (tonic-prost-build) y Python aquí, con grpcio-tools. Los ficheros generados se
# versionan para que `pytest` funcione sin pasos extra en un clon recién hecho.
#
# El `.proto` vive en `proto/hecate.proto` y su salida se coloca en
# `python/hecate/mesh/v1/`. Protoc nombra el fichero por su ruta relativa a `-I`, así
# que se genera en un directorio temporal y se mueve, reescribiendo el `import`
# absoluto de `*_pb2_grpc.py` por uno relativo al paquete: sin ese arreglo el stub solo
# funcionaría con `python/hecate/mesh/v1` dentro del `sys.path`.
#
# Uso:
#   ./scripts/gen-proto.sh            # regenera python/hecate/mesh/v1/*_pb2*.py
#   ./scripts/gen-proto.sh --check    # falla si los stubs están desactualizados
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON="${PYTHON:-}"
if [[ -z "$PYTHON" ]]; then
  if [[ -x ".venv/Scripts/python.exe" ]]; then
    PYTHON=".venv/Scripts/python.exe"
  elif [[ -x ".venv/bin/python" ]]; then
    PYTHON=".venv/bin/python"
  else
    PYTHON="python3"
  fi
fi

PROTO_ROOT="proto"
PROTO_FILE="$PROTO_ROOT/hecate.proto"
PROTO_BASENAME="hecate"
OUT_DIR="python/hecate/mesh/v1"
CHECK=0

for argument in "$@"; do
  case "$argument" in
    --check) CHECK=1 ;;
    --help | -h)
      sed -n '2,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf 'x opcion desconocida: %s\n' "$argument" >&2
      exit 1
      ;;
  esac
done

[[ -f "$PROTO_FILE" ]] || {
  printf 'x no se encuentra %s\n' "$PROTO_FILE" >&2
  exit 1
}

mkdir -p "$OUT_DIR"
touch "python/hecate/mesh/__init__.py" "$OUT_DIR/__init__.py"

generate() {
  local target
  target="$(mktemp -d)"
  "$PYTHON" -m grpc_tools.protoc -I "$PROTO_ROOT" \
    --python_out="$target" --pyi_out="$target" --grpc_python_out="$target" \
    "$PROTO_FILE"
  sed -i.bak \
    -e "s/^import ${PROTO_BASENAME}_pb2 as/from hecate.mesh.v1 import ${PROTO_BASENAME}_pb2 as/" \
    "$target/${PROTO_BASENAME}_pb2_grpc.py"
  rm -f "$target/${PROTO_BASENAME}_pb2_grpc.py.bak"
  printf '%s' "$target"
}

GENERATED="$(generate)"
trap 'rm -rf "$GENERATED"' EXIT

FILES=("${PROTO_BASENAME}_pb2.py" "${PROTO_BASENAME}_pb2.pyi" "${PROTO_BASENAME}_pb2_grpc.py")

# La marca de version del generador no es contrato, y compararla ata la puerta a la
# version de `grpcio-tools` instalada: `GRPC_GENERATED_VERSION = '1.84.0'` contra
# `'1.85.0'` es la unica diferencia entre un stub correcto y uno que "falla", sin que
# el `.proto` haya cambiado ni una linea. Paso medido el 2026-10-29: tras reconstruir
# el `.venv`, los tres stubs eran identicos salvo esa linea, y la puerta 5/23 abortaba
# el push. Ignorar la marca no debilita la comprobacion —los servicios, los metodos y
# los tipos se siguen comparando byte a byte— y evita versionar un cambio que solo
# dice que version de la herramienta lo escribio.
sin_version() {
  sed -e "s/^GRPC_GENERATED_VERSION = .*\$//" "$1"
}

if [[ "$CHECK" -eq 1 ]]; then
  stale=0
  for name in "${FILES[@]}"; do
    if ! diff -q <(sin_version "$GENERATED/$name") <(sin_version "$OUT_DIR/$name") >/dev/null 2>&1; then
      printf 'x %s/%s esta desactualizado\n' "$OUT_DIR" "$name" >&2
      stale=1
    fi
  done
  [[ "$stale" -eq 0 ]] || {
    printf '  ejecuta ./scripts/gen-proto.sh y versiona el resultado\n' >&2
    exit 1
  }
  printf 'ok stubs de Python actualizados respecto al .proto\n'
  exit 0
fi

for name in "${FILES[@]}"; do
  mv -f "$GENERATED/$name" "$OUT_DIR/$name"
done

printf 'ok stubs generados en %s\n' "$OUT_DIR"
ls -1 "$OUT_DIR" | sed 's/^/  - /'