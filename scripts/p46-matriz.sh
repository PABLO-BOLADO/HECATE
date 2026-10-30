#!/usr/bin/env bash
# Matriz del prompt 46: arquitectura x corpus, todo sobre el manifiesto fijo.
#
# Cuatro corridas para poder atribuir el efecto a UNA variable cada vez:
#
#   A  base   32 dim  4 blq  congelado  docs                 <- referencia
#   B  base   32 dim  4 blq  entrenado  docs                 <- reproduce el prompt 45 en igualdad
#   C  pequena 20 dim 1 blq  entrenado  docs + regularizacion <- aisla la ARQUITECTURA
#   D  pequena 20 dim 1 blq  entrenado  docs + externo        <- aisla el CORPUS
#
# B->C cambia arquitectura y regularizacion. C->D cambia corpus. A->B cambia solo requires_grad.
#
# 20 dimensiones y no 16: `d_model` debe ser divisible por `n_heads=4`, y 20 da 4 cabezas de 5.
# 16 funciona pero deja 4 cabezas de 4 dimensiones, que es demasiado poco para que la atencion
# signifique algo.
set -u
cd /c/Users/josep/OneDrive/Escritorio/HECATE || exit 1

PY=.venv/Scripts/python.exe
TMP=/c/Users/josep/AppData/Local/Temp
EPOCHS=30

run() {
  local nombre=$1
  shift
  echo "############ $nombre ############"
  $PY scripts/train-ncm-transformer.py --epochs "$EPOCHS" --json "$TMP/p46-$nombre.json" "$@" 2>&1 \
    | tail -25
  echo
}

run A_base_congelado --d-model 32 --blocks 4 --freeze-fragment --out data/p46-A.pt
run B_base_entrenado --d-model 32 --blocks 4 --out data/p46-B.pt
run C_pequena --d-model 20 --blocks 1 --dropout 0.1 --weight-decay 0.01 --out data/p46-C.pt
run D_pequena_externo --d-model 20 --blocks 1 --dropout 0.1 --weight-decay 0.01 \
  --externo data/ncm-corpus-externo.txt --out data/p46-D.pt

echo "############ FIN ############"
