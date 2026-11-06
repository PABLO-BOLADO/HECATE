#!/usr/bin/env bash
# Las siete mediciones de la ronda 78, EN SERIE.
#
# En serie y no en paralelo por dos razones: el juez carga el mismo modelo en cada arranque —dos
# copias en memoria no caben sin paginar— y porque dos procesos compitiendo por la CPU dan tiempos
# que nadie puede citar. La ronda 78 mide; no corre carreras.
#
# Cada linea reproduce la construccion de banco de la ronda 77 (`--por-par 6` y `--por-par 5
# --desde 6 --invertir-pares`) para que la unica diferencia sea la FORMULACION, no el banco.

set -u
cd "$(dirname "$0")/.." || exit 1
PY=".venv/Scripts/python.exe"

medir() {
  local etiqueta="$1"
  shift
  printf '\n===== %s =====\n' "$etiqueta"
  "$PY" scripts/measure-collective-intelligence.py "$@" || {
    printf 'x fallo %s\n' "$etiqueta"
    return 1
  }
}

# 1 · P1 en el banco ampliado: tiene que reproducir 7 de 61 de la ronda 77. Si no lo hace, la
#     agregacion por minimo ha cambiado P1 y hay que decirlo antes de comparar nada mas.
medir "P1 ampliado" --formulacion p1 --por-par 6 --sufijo v78-p1
# 2 · P2 ampliado: la formulacion que se adopta si gana.
medir "P2 ampliado" --formulacion p2 --por-par 6 --sufijo v78
# 3 · P3 ampliado: primera frase de cada paso.
medir "P3 ampliado" --formulacion p3 --por-par 6 --sufijo v78-p3
# 4 · P4 ampliado: como P2, eligiendo por confianza declarada.
medir "P4 ampliado" --formulacion p4 --por-par 6 --sufijo v78-p4
# 5 · P2 en el banco independiente: la condicion 2 de R68.
medir "P2 validacion" --formulacion p2 --por-par 5 --desde 6 --invertir-pares --sufijo v78-val
# 6 · P1 en el banco independiente, para el A/B con la misma vara.
medir "P1 validacion" --formulacion p1 --por-par 5 --desde 6 --invertir-pares --sufijo v78-val-p1
# 7 · Banco de formato homogeneo (F4): si el fallo es de formato, aqui P2 rinde distinto.
medir "P2 homogeneo" --formulacion p2 --por-par 6 --formato-homogeneo --sufijo v78-hom

printf '\n===== LAS SIETE MEDICIONES TERMINADAS =====\n'
