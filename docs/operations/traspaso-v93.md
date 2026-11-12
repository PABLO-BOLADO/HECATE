# Traspaso de la ronda 93, probado cortando y reabriendo (R130)

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Regla:** R130 · **Script:** `scripts/traspaso-v93.py`
- **Comando único que reanuda:** `.venv/Scripts/python.exe scripts/estado-ronda.py`

## 1 · Qué se probó

No se declara: se ejecuta. El script hace un corte de verdad sobre el libro de obra y comprueba que
una sesión nueva, **sin nada más que un comando**, sabe dónde estaba.

1. Copia `rounds/v93/ledger.json` a `/c/tmp/ledger-v93-respaldo.json`.
2. Cierra **T1–T9** (la fase 0 entera) y **T10–T13** (cuatro de la fase 1): el corte cae **a mitad de
   la fase 1**, que es el caso incómodo —una fase cerrada y otra empezada—.
3. Ejecuta **solo** `estado-ronda.py` y lee lo que dice.
4. Restaura el libro desde el respaldo y comprueba que vuelve al punto de partida.

No hay estado de sesión que borrar: `estado-ronda.py` **solo lee el libro**. Esa es la propiedad que
se está probando. Si el traspaso dependiera de algo que vive en la conversación, el corte lo perdería.

## 2 · Las tres cifras

| cifra | valor | qué significa |
| --- | ---: | --- |
| `fases_repetidas` | 0 | la sesión nueva no volvió a abrir la fase 0, que estaba cerrada |
| `fases_saltadas` | 0 | reanudó en la fase 1 y no saltó a la 2 |
| `tickets_reabiertos` | 0 | no volvió a T1..T13: arrancó en **T14** |
| `comandos` | 1 | un solo comando antes de trabajar |

## 3 · La salida, literal

```
  antes    : RONDA 93 · SIGUIENTE FASE: 0 · tickets T1-T9
  reanudado: RONDA 93 · SIGUIENTE FASE: 1 · tickets T10-T17
  ticket   : siguiente ticket: T14 · La plantilla como tercer parametro, no como detalle del arnes
  fases_repetidas=0 fases_saltadas=0 tickets_reabiertos=0 comandos=1
  restaurado: RONDA 93 · SIGUIENTE FASE: 0 · tickets T1-T9
```

El corte fue en T13 y la sesión nueva arrancó en **T14**: ni uno repetido ni uno saltado. La última
línea es la que impide que esto sea una anécdota: el libro vuelve a su estado, así que la prueba es
**reversible** y no deja el árbol mintiendo sobre el progreso.

## 4 · Lo que la prueba no demuestra

- **No demuestra que el trabajo esté hecho.** Demuestra que el libro dice la verdad sobre lo que está
  hecho, que es otra cosa y es la que R129 vigila.
- **No demuestra nada sobre la máquina.** Cortar la sesión y reabrirla en el mismo PC no es lo mismo
  que reanudar en otra máquina; eso sigue bloqueado y declarado (R10).
- **Solo cubre un punto de corte.** Un corte en mitad de una fase con tickets en estados distintos
  (`cerrado` y `falsado`) no está probado aquí; el libro los admite y `check-constancia.py --orden`
  es quien los vigila fase a fase (R131).

## 5 · Cómo se repite

```bash
.venv/Scripts/python.exe scripts/build-ledger-v93.py   # reconstruye el libro desde cero
.venv/Scripts/python.exe scripts/traspaso-v93.py       # corta, reanuda y restaura
```

El script devuelve 1 si alguna de las tres cifras no es cero o si el libro no vuelve a su sitio. Es la
misma forma que usa el resto de la puerta: no publica el número, lo recalcula.
