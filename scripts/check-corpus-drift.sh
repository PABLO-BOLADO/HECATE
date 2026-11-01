#!/usr/bin/env bash
# Qué documentos del conjunto de test congelado han cambiado de contenido desde una medición.
#
# # Por qué existe
#
# El manifiesto de `examples/ncm-test-manifest.txt` congela **qué documentos** entran en `test`, no
# **qué contienen**. En el prompt 58, cinco de los dieciséis cambiaron de texto —notas de coherencia
# y una enmienda a un ADR— sin que ninguno entrara ni saliera, y la cifra del NCM pasó de 2,720 a
# 2,731 bits/byte sin que el codificador cambiara una línea.
#
# `scripts/check-release-gate.py` detecta esa deriva con el SHA-256 de `examples/ncm-entropy.json`.
# Este script responde a la pregunta anterior y más útil cuando la puerta falla: **cuáles** de los
# dieciséis cambiaron, y desde qué commit. La puerta dice «la cifra está desactualizada»; esto dice
# «cambiaron estos cinco, y por estos commits».
#
# # Uso
#
#     scripts/check-corpus-drift.sh                 # desde la medición registrada en el JSON
#     scripts/check-corpus-drift.sh <commit>        # desde un commit concreto
#
# Sin argumento toma el commit que escribió `examples/ncm-entropy.json` por última vez, que es la
# medición vigente. Es el valor correcto por omisión: preguntar «¿qué cambió desde la medición?» no
# debería exigir recordar un SHA.
#
# Sale con 0 siempre: es un informe, no una puerta. La puerta es el paso 20 de `verify.sh`, y
# duplicar la decisión aquí crearía dos verdades.
set -u

cd "$(dirname "$0")/.." || exit 1

medicion="examples/ncm-entropy.json"
manifiesto="examples/ncm-test-manifest.txt"

if [ ! -f "$medicion" ]; then
  echo "falta $medicion: no hay medición contra la que comparar" >&2
  exit 1
fi
if [ ! -f "$manifiesto" ]; then
  echo "falta $manifiesto: no hay conjunto congelado que revisar" >&2
  exit 1
fi

base="${1:-}"
if [ -z "$base" ]; then
  base=$(git log -1 --format=%H -- "$medicion" 2>/dev/null || true)
  if [ -z "$base" ]; then
    echo "$medicion no está versionado: pasa un commit como argumento" >&2
    exit 1
  fi
fi

echo "deriva del corpus desde $base (medición: $medicion)"
echo

cambiados=0
total=0
# `tr -d '\r'` es obligatorio: los ficheros del repo pueden venir con CRLF y sin quitarlo el `\r`
# se pega a la ruta, git no la reconoce y el informe dice «no cambió nada» siempre. Costó un
# diagnóstico equivocado en el prompt 58.
while read -r ruta; do
  case "$ruta" in
    \#* | '') continue ;;
  esac
  total=$((total + 1))
  n=$(git log --oneline "$base..HEAD" -- "$ruta" | wc -l | tr -d ' ')
  if [ "$n" -gt 0 ]; then
    cambiados=$((cambiados + 1))
    printf '  %2s commit(s)  %s\n' "$n" "$ruta"
  fi
done < <(tr -d '\r' <"$manifiesto")

echo
if [ "$cambiados" -eq 0 ]; then
  echo "sin deriva: los $total documentos conservan el contenido que se midió."
else
  echo "$cambiados de $total documentos cambiaron de contenido desde la medición."
  echo "La cifra publicada ya no describe el repositorio: re-mide con"
  echo "  python scripts/measure-ncm-entropy.py --json examples/ncm-entropy.json"
fi
