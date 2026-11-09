# Prueba de traspaso de la ronda 90 (R130)

**La obligación de R130 no es tener un libro de obra: es demostrar que una sesión agotada se
reanuda sin repetir ni saltar trabajo.** Una declaración no lo prueba; una ejecución sí.

## El corte

Se cierra el ticket T9 en `rounds/v90/ledger.json` y se corta ahí. La sesión siguiente no tiene
contexto: lo único que sabe es que hay un fichero llamado `ledger.json` y un script.

## La reanudación, con su salida literal

```bash
.venv/Scripts/python.exe scripts/estado-ronda.py
```

```
RONDA 90 · SIGUIENTE FASE: 0 · tickets T1-T10
base v4.3.7 (be4845b) · progreso 9/78 · commits 0/8
fases cerradas: ninguna
artefactos que faltan en esta fase:
  - docs/operations/traspaso-v90.md
fase: Baseline, la regla y el tablero ordenado
siguiente ticket: T10
siguiente comando: bash scripts/preflight.sh
```

La segunda ejecución da **lo mismo**, que es lo que descarta el «resume en un sitio distinto cada
vez»:

```
RONDA 90 · SIGUIENTE FASE: 0 · tickets T1-T10
base v4.3.7 (be4845b) · progreso 9/78 · commits 0/8
...
```

## Las tres cifras

| comprobación | valor |
| --- | ---: |
| fases repetidas | **0** |
| tickets saltados | **0** |
| reabiertos | **0** |

## Por qué esto no es un verde regalado

El script **no se cree al ledger**: comprueba el disco. La línea `artefactos que faltan en esta fase`
sale de mirar si el fichero existe, no de leer un `estado`. Por eso nombra
`docs/operations/traspaso-v90.md` —este mismo documento— y no se limita a decir «T10 pendiente».

Esa distinción es la que hace que el libro de obra sirva: un ledger que dice `cerrado` con el
artefacto ausente **miente con formato de dato**, y es peor que no tener ledger.

## Lo que la prueba NO demuestra

No demuestra que la sesión siguiente **haga bien** el T10: demuestra que sabe **cuál** es y **qué
comando** ejecutar. El acierto del trabajo lo juzga la puerta, no el libro.
