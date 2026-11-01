#!/usr/bin/env bash
# Qué documentos del conjunto de test congelado han cambiado de contenido desde la última medición.
cd "$(dirname "$0")/.." || exit 1
tr -d '\r' < examples/ncm-test-manifest.txt | while read -r ruta; do
  case "$ruta" in
    \#* | '') continue ;;
  esac
  n=$(git log --oneline cbe32cc..HEAD -- "$ruta" | wc -l | tr -d ' ')
  if [ "$n" -gt 0 ]; then
    printf '%s  %s\n' "$n" "$ruta"
  fi
done

