#!/usr/bin/env bash
#
# HECATE · regenera los stubs gRPC de Python a partir del `.proto` compartido.
#
# El `.proto` es la única fuente de verdad: Rust lo consume en tiempo de compilación
# (tonic-prost-build) y Python aquí, con grpcio-tools. Los ficheros generados se
# versionan para que `pip install` y `pytest` funcionen sin pasos extra.
#
# Uso:
#   ./scripts/gen-proto.sh            # regenera src/hecate/mesh/v1/*_pb2*.py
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
PROTO_FILE="$PROTO_ROOT/hecate/mesh/v1/dataplane.proto"
OUT_ROOT="src"
OUT_DIR="$OUT_ROOT/hecate/mesh/v1"
CHECK=0

for argument in "$@"; do
  case "$argument" in
    --check) CHECK=1 ;;
    --help | -h)
      sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf '✘ opción desconocida: %s\n' "$argument" >&2
      exit 1
      ;;
  esac
done

[[ -f "$PROTO_FILE" ]] || {
  printf '✘ no se encuentra %s\n' "$PROTO_FILE" >&2
  exit 1
}

mkdir -p "$OUT_DIR"
touch "$OUT_ROOT/hecate/mesh/__init__.py" "$OUT_DIR/__init__.py"

if [[ "$CHECK" -eq 1 ]]; then
  BEFORE="$(mktemp -d)"
  cp -r "$OUT_DIR" "$BEFORE/"
  "$PYTHON" -m grpc_tools.protoc -I "$PROTO_ROOT" \
    --python_out="$OUT_ROOT" --pyi_out="$OUT_ROOT" --grpc_python_out="$OUT_ROOT" \
    "$PROTO_FILE"
  if ! diff -q "$BEFORE/v1/dataplane_pb2.py" "$OUT_DIR/dataplane_pb2.py" >/dev/null 2>&1; then
    printf '✘ los stubs de Python están desactualizados: ejecuta ./scripts/gen-proto.sh\n' >&2
    exit 1
  fi
  rm -rf "$BEFORE"
  printf '✔ stubs de Python actualizados respecto al .proto\n'
  exit 0
fi

"$PYTHON" -m grpc_tools.protoc -I "$PROTO_ROOT" \
  --python_out="$OUT_ROOT" --pyi_out="$OUT_ROOT" --grpc_python_out="$OUT_ROOT" \
  "$PROTO_FILE"

printf '✔ stubs generados en %s\n' "$OUT_DIR"
ls -1 "$OUT_DIR" | sed 's/^/  · /'
