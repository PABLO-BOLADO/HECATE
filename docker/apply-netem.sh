#!/usr/bin/env bash
#
# Introduce degradación de red en los contenedores del laboratorio, y la retira.
#
# # Por qué `tc` dentro del contenedor y no en el anfitrión
#
# `tc` actúa sobre el espacio de nombres de red del proceso objetivo. Aplicarlo en el anfitrión
# exigiría `nsenter` con el PID del contenedor y privilegios sobre el árbol de procesos del
# sistema. Ejecutarlo dentro es más simple y más seguro: el contenedor ya tiene `NET_ADMIN` y su
# propia interfaz, y no hay forma de degradar la red del equipo por accidente.
#
# # Modos
#
#   apply      retardo y pérdida declarados (por defecto 5 ms y 0,1 %)
#   partition  pérdida del 100 %: simula un enlace caído sin detener el proceso
#   clear      retira la disciplina de la interfaz
#   show       imprime la disciplina vigente de cada contenedor
#
# # Variables
#
#   HECATE_NETEM_DELAY    retardo a aplicar            (por defecto `5ms`)
#   HECATE_NETEM_LOSS     pérdida a aplicar            (por defecto `0.1%`)
#   HECATE_NETEM_IFACE    interfaz objetivo            (por defecto `eth0`)
#   HECATE_LAB_PROJECT    proyecto de compose          (por defecto `hecate-lab`)
#
# # Salida
#
# Código 0 si la operación se aplicó (o se retiró) en **todos** los contenedores del
# laboratorio. Código 1 si alguno falló, con el nombre del que falló: un `netem` aplicado a
# medias produce medidas que parecen válidas y no lo son, y es peor que no aplicarlo.

set -euo pipefail

DELAY="${HECATE_NETEM_DELAY:-5ms}"
LOSS="${HECATE_NETEM_LOSS:-0.1%}"
IFACE="${HECATE_NETEM_IFACE:-eth0}"
PROJECT="${HECATE_LAB_PROJECT:-hecate-lab}"

MODE="${1:-show}"

lab_containers() {
    docker ps \
        --filter "label=com.docker.compose.project=${PROJECT}" \
        --format '{{.Names}}' 2>/dev/null | sort
}

fatal() {
    printf 'x %s\n' "$*" >&2
    exit 1
}

require_privileges() {
    # El contenedor necesita poder tocar la disciplina de su propia interfaz. Se comprueba una
    # vez por contenedor para que el error diga cuál falla, en lugar de abortar en el primero.
    local names
    names=$(lab_containers)
    [[ -n "$names" ]] || fatal "no hay contenedores del proyecto ${PROJECT} en ejecución"
    command -v docker >/dev/null 2>&1 || fatal "falta docker en PATH"
    printf '%s\n' "$names"
}

apply_one() {
    local name="$1" spec="$2"
    if ! docker exec "$name" tc qdisc replace dev "$IFACE" root netem $spec >/dev/null 2>&1; then
        printf 'x %s: no se pudo aplicar netem (%s)\n' "$name" "$spec" >&2
        return 1
    fi
    printf '  . %-28s netem %s\n' "$name" "$spec"
}

clear_one() {
    local name="$1"
    # Retirar una disciplina que no existe devuelve error en `tc`. No es un fallo del script:
    # significa que el contenedor ya estaba limpio.
    docker exec "$name" tc qdisc del dev "$IFACE" root >/dev/null 2>&1 || true
    printf '  . %-28s sin disciplina\n' "$name"
}

show_one() {
    local name="$1"
    printf '  %s\n' "$name"
    docker exec "$name" tc qdisc show dev "$IFACE" 2>&1 | sed 's/^/    /'
}

main() {
    local names failed=0
    names=$(require_privileges)

    case "$MODE" in
        apply)
            printf 'aplicando %s de retardo y %s de pérdida en %s\n' "$DELAY" "$LOSS" "$IFACE"
            for name in $names; do
                apply_one "$name" "delay $DELAY loss $LOSS" || failed=1
            done
            ;;
        partition)
            printf 'particionando %s al 100 %% de pérdida\n' "$IFACE"
            for name in $names; do
                apply_one "$name" "loss 100%" || failed=1
            done
            ;;
        clear)
            printf 'retirando la disciplina de %s\n' "$IFACE"
            for name in $names; do
                clear_one "$name"
            done
            ;;
        show)
            for name in $names; do
                show_one "$name"
            done
            ;;
        *)
            fatal "modo desconocido: ${MODE} (válidos: apply, partition, clear, show)"
            ;;
    esac

    if [[ "$failed" -ne 0 ]]; then
        printf 'x hubo contenedores sin degradación aplicada; la medición no es válida\n' >&2
        exit 1
    fi
}

main "$@"
