#!/usr/bin/env bash
#
# Prueba de failover del laboratorio: siete pasos, de la red sana a la recuperación.
#
# # Qué demuestra
#
# Que el pipeline **se comporta** como debe cuando la red se degrada y cuando un nodo
# desaparece: que responde, que la degradación se nota, que un fallo se manifiesta como error
# rápido y no como cuelgue, y que la recuperación ocurre sin reiniciar nada más.
#
# # Qué no demuestra
#
# Nada sobre rendimiento. Todos los contenedores comparten la CPU del anfitrión; las cifras de
# latencia que imprime este script sirven para comparar el antes y el después dentro de la misma
# ejecución, no para publicar.
#
# # Códigos de salida
#
#   0  los siete pasos pasaron
#   1  algún paso falló (se dice cuál y con qué valores)
#   2  el laboratorio no está levantado o falta una herramienta
#
# # Uso
#
#   docker compose -f docker/docker-compose.yml up -d --build
#   bash docker/test-failover.sh
#   docker compose -f docker/docker-compose.yml down -v

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${HERE}/docker-compose.yml"
NETEM="${HERE}/apply-netem.sh"

PROBE_NODE="node-a"
DP_A="http://dp-a:50051"
DP_B="http://dp-b:50051"

# Umbrales. Están elegidos para no ser frágiles en una máquina ocupada, y para seguir detectando
# el problema que buscan: un `netem` de 5 ms que no se aplica no puede producir una subida de
# 3 ms, y un fallo que cuelga no puede resolverse en 8 s.
MIN_NETEM_RISE_MS="${HECATE_MIN_NETEM_RISE_MS:-3}"
MAX_FAIL_FAST_MS="${HECATE_MAX_FAIL_FAST_MS:-8000}"
RECOVERY_TIMEOUT_S="${HECATE_RECOVERY_TIMEOUT_S:-25}"
BASE_TOLERANCE_MS="${HECATE_BASE_TOLERANCE_MS:-3}"

STEP=0
FAILURES=0

say() { printf '%s\n' "$*"; }
step() {
    STEP=$((STEP + 1))
    printf '\n=== paso %d/7 · %s\n' "$STEP" "$1"
}
ok() { printf '  ok  %s\n' "$*"; }
bad() {
    printf '  x   %s\n' "$*" >&2
    FAILURES=$((FAILURES + 1))
}

die() {
    printf 'x %s\n' "$*" >&2
    exit 2
}

# ---------------------------------------------------------------- utilidades

compose() { docker compose -f "$COMPOSE_FILE" "$@"; }

# Milisegundos desde la época. `date +%s%N` no existe en todas las plataformas: si devuelve el
# literal `N` o nada, se cae a precisión de segundos y las medidas cortas pierden sentido, así
# que se detecta y se avisa una sola vez.
time_ms() {
    local raw
    raw=$(date +%s%N 2>/dev/null || true)
    case "$raw" in
        '' | *N*)
            if [[ "${WARNED_MS:-0}" -eq 0 ]]; then
                printf '  !  date no soporta nanosegundos: la resolucion es de 1 s\n' >&2
                WARNED_MS=1
            fi
            date +%s | awk '{printf "%d\n", $1 * 1000}'
            ;;
        *)
            awk -v n="$raw" 'BEGIN { printf "%.0f\n", n / 1000000 }'
            ;;
    esac
}

# Ejecuta `hecate-node probe` contra un plano de datos y devuelve dos cosas por variable global:
# PROBE_MS (milisegundos) y PROBE_OK (0 o 1).
run_probe() {
    local endpoint="$1" start end out rc
    start=$(time_ms)
    set +e
    out=$(compose exec -T "$PROBE_NODE" hecate-node probe --data-plane "$endpoint" 2>&1)
    rc=$?
    set -e
    end=$(time_ms)
    PROBE_MS=$((end - start))
    PROBE_OUT="$out"
    if [[ "$rc" -eq 0 ]]; then
        PROBE_OK=0
    else
        PROBE_OK=1
    fi
}

# Mediana de cinco muestras, en milisegundos. Una sola medida en una máquina compartida no
# distingue una subida real de un pico del planificador.
median_probe_ms() {
    local endpoint="$1" i values=""
    for i in 1 2 3 4 5; do
        run_probe "$endpoint"
        [[ "$PROBE_OK" -eq 0 ]] || {
            printf 'x\n'
            return 1
        }
        values="${values}${PROBE_MS}\n"
    done
    printf '%b' "$values" | sort -n | sed -n '3p'
}

# Espera a que un plano de datos responda, hasta un límite. Devuelve 0 si llegó a responder.
wait_for_probe() {
    local endpoint="$1" limit_s="$2" waited=0
    while [[ "$waited" -lt "$limit_s" ]]; do
        run_probe "$endpoint"
        if [[ "$PROBE_OK" -eq 0 ]]; then
            return 0
        fi
        sleep 1
        waited=$((waited + 1))
    done
    return 1
}

require_tools() {
    command -v docker >/dev/null 2>&1 || die "falta docker en PATH"
    docker compose version >/dev/null 2>&1 || die "falta el plugin docker compose"
    [[ -f "$COMPOSE_FILE" ]] || die "no se encuentra $COMPOSE_FILE"
    [[ -x "$NETEM" ]] || die "no se encuentra o no es ejecutable $NETEM"
}

# ---------------------------------------------------------------- pasos

step "el laboratorio esta levantado y sano"
if ! compose ps --services --filter status=running 2>/dev/null | grep -qx "$PROBE_NODE"; then
    die "el laboratorio no esta levantado; ejecuta: docker compose -f docker/docker-compose.yml up -d --build"
fi
for service in dp-a dp-b node-a node-b; do
    if compose ps --services --filter status=running | grep -qx "$service"; then
        ok "$service en ejecucion"
    else
        bad "$service no esta en ejecucion"
    fi
done
[[ "$FAILURES" -eq 0 ]] || die "el laboratorio no esta completo"

step "la red sana responde en los dos planos de datos"
BASE_A=$(median_probe_ms "$DP_A") || BASE_A=""
BASE_B=$(median_probe_ms "$DP_B") || BASE_B=""
if [[ -n "$BASE_A" ]]; then
    ok "dp-a responde · mediana ${BASE_A} ms"
else
    bad "dp-a no responde con la red sana"
fi
if [[ -n "$BASE_B" ]]; then
    ok "dp-b responde · mediana ${BASE_B} ms"
else
    bad "dp-b no responde con la red sana"
fi
if [[ -z "$BASE_A" || -z "$BASE_B" ]]; then
    say "  sin linea base no se puede comparar nada; se detiene aqui"
    exit 1
fi

step "netem de 5 ms y 0,1 % de perdida se aplica y se nota"
if bash "$NETEM" apply; then
    ok "disciplina aplicada en todos los contenedores"
else
    bad "apply-netem.sh no pudo aplicarla en todos los contenedores"
fi
DELAYED_A=$(median_probe_ms "$DP_A") || DELAYED_A=""
if [[ -n "$DELAYED_A" ]]; then
    RISE_A=$((DELAYED_A - BASE_A))
    if [[ "$RISE_A" -ge "$MIN_NETEM_RISE_MS" ]]; then
        ok "dp-a pasa de ${BASE_A} a ${DELAYED_A} ms (+${RISE_A} ms)"
    else
        bad "dp-a solo sube ${RISE_A} ms; el netem no se esta notando"
    fi
else
    bad "dp-a dejo de responder con netem aplicado, que no es lo que un retardo debe causar"
fi

step "con un nodo caido, el fallo es rapido y explicito"
bash "$NETEM" clear >/dev/null || bad "no se pudo retirar la disciplina antes de parar el nodo"
compose stop dp-b >/dev/null
run_probe "$DP_B"
if [[ "$PROBE_OK" -ne 0 ]]; then
    if [[ "$PROBE_MS" -le "$MAX_FAIL_FAST_MS" ]]; then
        ok "dp-b falla en ${PROBE_MS} ms, por debajo del limite de ${MAX_FAIL_FAST_MS} ms"
    else
        bad "dp-b tarda ${PROBE_MS} ms en fallar: el fallo se esta manifestando como cuelgue"
    fi
else
    bad "dp-b responde estando parado: el sondeo no esta midiendo lo que cree medir"
fi

step "el nodo vuelve y el pipeline se recupera sin reiniciar nada"
compose start dp-b >/dev/null
if wait_for_probe "$DP_B" "$RECOVERY_TIMEOUT_S"; then
    ok "dp-b responde de nuevo dentro de ${RECOVERY_TIMEOUT_S} s"
else
    bad "dp-b no se recupero en ${RECOVERY_TIMEOUT_S} s"
fi

step "una particion total se comporta igual que una caida"
if bash "$NETEM" partition; then
    ok "perdida del 100 % aplicada"
else
    bad "no se pudo aplicar la particion"
fi
run_probe "$DP_B"
if [[ "$PROBE_OK" -ne 0 ]]; then
    if [[ "$PROBE_MS" -le "$MAX_FAIL_FAST_MS" ]]; then
        ok "con la particion, la peticion falla en ${PROBE_MS} ms"
    else
        bad "con la particion, la peticion tarda ${PROBE_MS} ms en fallar"
    fi
else
    bad "el plano de datos responde con el 100 % de perdida: el netem no actua sobre esta ruta"
fi
bash "$NETEM" clear >/dev/null
if wait_for_probe "$DP_B" "$RECOVERY_TIMEOUT_S"; then
    ok "al retirar la particion, dp-b vuelve a responder"
else
    bad "dp-b no se recupero al retirar la particion"
fi

step "la red vuelve a su linea base"
FINAL_A=$(median_probe_ms "$DP_A") || FINAL_A=""
if [[ -n "$FINAL_A" ]]; then
    DRIFT=$((FINAL_A - BASE_A))
    if [[ "$DRIFT" -le "$BASE_TOLERANCE_MS" && "$DRIFT" -ge "-$BASE_TOLERANCE_MS" ]]; then
        ok "dp-a vuelve a ${FINAL_A} ms (base ${BASE_A} ms, deriva ${DRIFT} ms)"
    else
        bad "dp-a queda en ${FINAL_A} ms frente a ${BASE_A} ms de base: la disciplina no se retiro del todo"
    fi
else
    bad "dp-a no responde al final, con la red ya limpia"
fi

# ---------------------------------------------------------------- resumen

printf '\n'
if [[ "$FAILURES" -eq 0 ]]; then
    say "ok: los siete pasos pasaron"
    say "  base dp-a ${BASE_A} ms · con netem ${DELAYED_A:-n/d} ms · final ${FINAL_A:-n/d} ms"
    say "  recuerda: esto mide comportamiento, no rendimiento"
    exit 0
fi
printf 'x %d comprobacion(es) fallaron\n' "$FAILURES" >&2
exit 1
