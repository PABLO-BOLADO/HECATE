#!/usr/bin/env bash
#
# HECATE · preflight: lo que se comprueba antes de CADA commit (R127, ADR 0158).
#
# # Por que existe
#
# La puerta completa cuesta 25-45 min. Un commit por ticket con la puerta completa son 25-45 h de
# espera por ronda, y la ronda 87 se paso mas tiempo esperando que escribiendo. Este script paga
# **menos de 90 s** por commit y deja para el push (una vez por fase) lo que de verdad tarda.
#
# # Que comprueba, y por que esos seis
#
#   ruff check          -> un import sin usar o un `noqa` de mas rompe el paso 1 de la puerta
#   ruff format --check -> formatea tambien los bloques ```python de los .md (caro de descubrir)
#   cargo fmt --check   -> el paso 2 aborta por un espacio
#   check-rules.py      -> las 127 reglas, sin el resto del gate
#   check_metrics.py    -> la documentacion dice las mismas cifras que el arbol
#   audit-tickets.py    -> cero huerfanos: cada ticket tiene su comando
#   check-constancia.py --libro ... -> el SEGUNDO libro de la ronda 99 (ADR 0243). R132 parte la
#                          ronda cuando pasa de 90 tickets, y la puerta solo abre el libro de la
#                          ronda mas alta: sin esta linea el del idioma se versiona y no lo lee
#                          nadie, que es el defecto de R159 aplicado al libro de obra.
#
# # Lo que NO comprueba, y se dice
#
# Tests, compilacion, latencia, mediciones. Eso es la puerta, y va en el push de la fase. Este
# script no sustituye a `verify.sh`: **adelanta lo que falla rapido** para que el push no se coma
# 30 min por un espacio en un import.
#
# Uso:
#   bash scripts/preflight.sh            # los seis, con su tiempo
#   bash scripts/preflight.sh --rapido   # solo ruff y ruff format (< 15 s)
#
# Codigo de salida: 0 si los seis pasan; 1 en el primero que falle.
set -Eeuo pipefail

RAIZ="$(git rev-parse --show-toplevel 2>/dev/null || echo .)"
cd "$RAIZ"

# El interprete: el del venv del proyecto, no el del PATH. En esta maquina `python` es el lanzador
# de la Store y responde con codigo 9009.
PY="${PYTHON:-$RAIZ/.venv/Scripts/python.exe}"
if [[ ! -x "$PY" ]]; then
  PY="$(command -v python3 || command -v python || true)"
fi
if [[ -z "${PY:-}" ]]; then
  printf 'preflight: no encuentro interprete de Python (pasa PYTHON=<ruta>)\n' >&2
  exit 1
fi

RAPIDO=0
[[ "${1:-}" == "--rapido" ]] && RAPIDO=1

T0=$(date +%s%N 2>/dev/null || echo 0)
fallos=0
ms_de() { # ms desde $1
  local ahora
  ahora=$(date +%s%N 2>/dev/null || echo 0)
  if [[ "$T0" == "0" ]]; then echo "?"; else echo $(( (ahora - $1) / 1000000 )); fi
}

paso() { # paso <nombre> <comando...>
  local nombre="$1"; shift
  local t
  t=$(date +%s%N 2>/dev/null || echo 0)
  if "$@" >/tmp/preflight-salida.$$ 2>&1; then
    printf '  \u2714 %-26s %6s ms\n' "$nombre" "$(ms_de "$t")"
  else
    printf '  \u2718 %-26s %6s ms\n' "$nombre" "$(ms_de "$t")"
    sed 's/^/      /' /tmp/preflight-salida.$$ | head -20
    fallos=$((fallos + 1))
  fi
  rm -f /tmp/preflight-salida.$$
}

printf '\n=== PREFLIGHT (R127) ===\n\n'
paso "ruff check"            "$PY" -m ruff check .
paso "ruff format --check"   "$PY" -m ruff format --check .

if [[ "$RAPIDO" == "0" ]]; then
  if command -v cargo >/dev/null 2>&1; then
    paso "cargo fmt --check"   cargo fmt --all -- --check
  else
    printf '  -  cargo fmt --check        omitido (sin toolchain Rust)\n'
  fi
  paso "check-rules.py"      "$PY" scripts/check-rules.py
  paso "check_metrics.py"    "$PY" scripts/check_metrics.py
  paso "audit-tickets.py"    "$PY" scripts/audit-tickets.py
  # El segundo libro solo si existe: una ronda con un unico libro no tiene por que inventarlo.
  if [[ -f rounds/v99/ledger-idioma.json ]]; then
    paso "constancia (2. libro)" "$PY" scripts/check-constancia.py \
      --libro rounds/v99/ledger-idioma.json
  fi
fi

TOTAL="$(ms_de "$T0")"
printf '\n'
if [[ "$fallos" -gt 0 ]]; then
  printf 'PREFLIGHT EN ROJO: %d comprobacion(es) en %s ms. No se commitea (R127).\n\n' \
    "$fallos" "$TOTAL" >&2
  exit 1
fi
printf 'preflight en verde en %s ms (< 90 s es el criterio de P1)\n' "$TOTAL"
if [[ "${TOTAL}" != "?" && "$TOTAL" -gt 90000 ]]; then
  printf 'AVISO: ha pasado de 90 s. R127 pide menos; mira que paso se ha encarecido.\n' >&2
fi
printf '\n'
