#!/usr/bin/env bash
#
# HECATE · mide dos máquinas físicas y escribe el resultado con fecha.
#
# # Qué mide, y qué no
#
# Mide lo que hasta la `v3.4.0` no se había medido nunca: **el salto entre dos máquinas
# distintas por red real**, con su distribución de latencia. No mide inteligencia: para eso
# hace falta el banco de calidad y un modelo que responda texto, que es otro trabajo.
#
# Mide `p50` y `p95` **por categoría** porque el `p95` es el que decide si el enjambre sirve
# para algo interactivo: la media esconde justo la cola que nota el usuario.
#
# # Por qué no ejecuta nada por su cuenta
#
# No arranca nodos ni despliega: asume que las dos placas ya están vivas y las comprueba antes
# de medir. Un script que arranca y mide a la vez no distingue «el nodo estaba mal» de «la
# medición estaba mal».
#
# Uso:
#   bash scripts/measure-two-machines.sh --radxa-ip 192.168.1.41 --jetson-ip 192.168.1.42
#   bash scripts/measure-two-machines.sh --radxa-ip A --jetson-ip B --peticiones 100 --salida f.md
#   bash scripts/measure-two-machines.sh --radxa-ip A --jetson-ip B --dry-run
#
# Código de salida: 0 si la medición se hizo y se escribió; 1 si alguna máquina no responde;
# 2 si falta un argumento o una herramienta.

set -Eeuo pipefail

RADXA=""
JETSON=""
PETICIONES=50
SALIDA=""
DRY_RUN=0
PUERTO=8080

C_BOLD=$'\033[1m'
C_RED=$'\033[31m'
C_GREEN=$'\033[32m'
C_YELLOW=$'\033[33m'
C_RESET=$'\033[0m'

ok() { printf '%s  ✔ %s%s\n' "$C_GREEN" "$1" "$C_RESET"; }
aviso() { printf '%s  ! %s%s\n' "$C_YELLOW" "$1" "$C_RESET"; }
fallo() { printf '%s  ✘ %s%s\n' "$C_RED" "$1" "$C_RESET" >&2; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --radxa-ip)
            RADXA="${2:-}"
            shift 2
            ;;
        --jetson-ip)
            JETSON="${2:-}"
            shift 2
            ;;
        --peticiones)
            PETICIONES="${2:-}"
            shift 2
            ;;
        --salida)
            SALIDA="${2:-}"
            shift 2
            ;;
        --puerto)
            PUERTO="${2:-}"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h | --help)
            sed -n '3,24p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            fallo "argumento desconocido: $1"
            exit 2
            ;;
    esac
done

[[ -n "$RADXA" ]] || {
    fallo "falta --radxa-ip"
    exit 2
}
[[ -n "$JETSON" ]] || {
    fallo "falta --jetson-ip"
    exit 2
}
for herramienta in curl python3; do
    command -v "$herramienta" >/dev/null 2>&1 || {
        fallo "falta $herramienta"
        exit 2
    }
done

if [[ -z "$SALIDA" ]]; then
    SALIDA="docs/benchmarks/two-machines-real-$(date +%Y%m%d-%H%M).md"
fi

printf '%sHECATE · dos máquinas%s\n' "$C_BOLD" "$C_RESET"
printf '  radxa:  http://%s:%s\n' "$RADXA" "$PUERTO"
printf '  jetson: http://%s:%s\n' "$JETSON" "$PUERTO"
printf '  peticiones por categoría: %s\n' "$PETICIONES"

# ---------------------------------------------------------------- 1. las dos están vivas
# Se comprueba antes de medir. Medir contra un nodo caído produce percentiles que parecen
# datos y no lo son.
for par in "radxa:$RADXA" "jetson:$JETSON"; do
    nombre="${par%%:*}"
    ip="${par##*:}"
    if ! curl -fsS --max-time 5 "http://$ip:$PUERTO/health" >/dev/null 2>&1; then
        fallo "$nombre no responde en http://$ip:$PUERTO/health"
        printf '    arráncalo primero; ver docs/operations/deploy-radxa-jetson.md\n'
        exit 1
    fi
    ok "$nombre responde"
done

# ---------------------------------------------------------------- 2. el ingress ve al par
if curl -fsS --max-time 5 "http://$RADXA:$PUERTO/health" 2>/dev/null |
    python3 -c '
import json, sys
salud = json.load(sys.stdin)
pares = salud.get("peers") or salud.get("peers_alive") or 0
numerico = pares if isinstance(pares, int) else len(pares)
print("pares vivos:", numerico)
sys.exit(0 if numerico >= 1 else 1)
'; then
    ok "el radxa ve al menos un par"
else
    aviso "el radxa no declara ningún par; revisa --ingress-seed antes de creerte los p50"
fi

if [[ "$DRY_RUN" == "1" ]]; then
    aviso "--dry-run: las máquinas están vivas, no se mide ni se escribe nada"
    exit 0
fi

# ---------------------------------------------------------------- 3. medir
# Cada muestra mide una petición completa en el ingress del radxa, que es el camino que recorre
# un usuario: entra por el ingress, el router elige un par, el par responde, la respuesta vuelve.
CATEGORIAS=("matematicas:cuanto es 17 * 23" "codigo:escribe una funcion que sume dos numeros" "texto:resume en una frase que es un enjambre")

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

for entrada in "${CATEGORIAS[@]}"; do
    categoria="${entrada%%:*}"
    prompt="${entrada#*:}"
    fichero="$TMP/$categoria.txt"
    : >"$fichero"
    for ((i = 0; i < PETICIONES; i++)); do
        # `time_total` en segundos con tres decimales; se pasa a ms al agregar.
        curl -sS -o /dev/null -w '%{time_total}\n' \
            --max-time 60 \
            -X POST "http://$RADXA:$PUERTO/v1/completions" \
            -H 'Content-Type: application/json' \
            -d "{\"prompt\":\"$prompt\",\"model_id\":\"ncm-chat\"}" \
            >>"$fichero" 2>/dev/null || printf 'TIMEOUT\n' >>"$fichero"
    done
done

# ---------------------------------------------------------------- 4. agregar y escribir
python3 - "$TMP" "$SALIDA" "$RADXA" "$JETSON" "$PETICIONES" <<'PY'
import datetime as dt
import pathlib
import statistics
import sys

origen, salida, radxa, jetson, peticiones = sys.argv[1:6]
peticiones = int(peticiones)
tmp = pathlib.Path(origen)


def leer(nombre):
    valores, fallos = [], 0
    for linea in (tmp / f"{nombre}.txt").read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea == "TIMEOUT":
            fallos += 1
            continue
        try:
            valores.append(float(linea) * 1000.0)
        except ValueError:
            fallos += 1
    return valores, fallos


def percentil(valores, p):
    """Percentil por rango más cercano, igual que `/v1/metrics` del proyecto."""
    if not valores:
        return None
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, round(p / 100 * (len(ordenados) - 1))))
    return ordenados[indice]


filas, exitos_total = [], 0
for categoria in ("matematicas", "codigo", "texto"):
    valores, fallos = leer(categoria)
    exitos_total += len(valores)
    if not valores:
        filas.append((categoria, 0, 0, None, None, None, fallos))
        continue
    filas.append(
        (
            categoria,
            len(valores),
            round(100.0 * len(valores) / max(1, len(valores) + fallos), 1),
            round(statistics.median(valores), 1),
            round(percentil(valores, 95) or 0.0, 1),
            round(max(valores), 1),
            fallos,
        )
    )

lineas = [
    "# Dos máquinas físicas · medición",
    "",
    f"Medido el {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} por "
    "`scripts/measure-two-machines.sh`.",
    "",
    "| | Valor |",
    "| --- | --- |",
    f"| Ingress | `{radxa}` |",
    f"| Par | `{jetson}` |",
    f"| Peticiones por categoría | {peticiones} |",
    f"| Respuestas conseguidas | {exitos_total} de {peticiones * 3} |",
    "",
    "## Latencia por categoría",
    "",
    "| categoría | respuestas | éxito | p50 (ms) | p95 (ms) | máx (ms) | fallos |",
    "| --- | --- | --- | --- | --- | --- | --- |",
]
for categoria, n, exito, p50, p95, maximo, fallos in filas:
    lineas.append(
        f"| `{categoria}` | {n} | {exito} % | {p50} | {p95} | {maximo} | {fallos} |"
    )

lineas += [
    "",
    "## Qué dice esto, y qué no",
    "",
    "- **Dice** cuánto tarda una petición de extremo a extremo por red real, con dos "
    "arquitecturas distintas. Es el primer dato del proyecto que no es loopback.",
    "- **No dice** si el enjambre es más inteligente que un nodo. Eso exige el banco de "
    "calidad, no la latencia.",
    "- **No dice** cómo escala por encima de dos. La curva de calidad contra N es otro "
    "instrumento (`docs/benchmarks/quality-vs-n.md`).",
    "",
    "El reparto entre nodos y el `p95` se leen mejor junto a `/v1/metrics/aggregate`, que "
    "publica los contadores de cada par.",
]

ruta = pathlib.Path(salida)
ruta.parent.mkdir(parents=True, exist_ok=True)
ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="")
print(f"escrito {ruta}")
for categoria, n, exito, p50, p95, maximo, fallos in filas:
    print(
        f"  {categoria:12} n={n:3} p50={p50} p95={p95} max={maximo} fallos={fallos}"
    )
PY

ok "medición escrita en $SALIDA"
