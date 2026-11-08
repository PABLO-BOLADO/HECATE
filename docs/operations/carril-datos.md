# El carril de datos · cuánto ocupa y por qué no se paraleliza más

> Ronda 88, T19. La fase 1 no mueve capacidad. Lo que mueve es **cuánto cuesta saber si la ronda
> se puede publicar**, y esa cifra decide si 360 generaciones caben en la ronda o la parten.
>
> Todo lo de aquí está medido en esta máquina: 16 núcleos lógicos, Windows, `CARGO_TARGET_DIR`
> fuera del repositorio.

## El suelo no es la suma: es el fichero más lento

`scripts/verify.sh` reparte los tests de Python **por fichero** (`--dist loadfile`), no por test.
Es lo que permite medir cobertura sin que dos procesos peleen por el mismo `.coverage`.

Con ese reparto, el tiempo total no baja del **fichero más lento**: repartir 59 ficheros entre N
procesos no acelera el que ya tarda 754 s por su cuenta.

| medida | valor | de dónde sale |
| --- | ---: | --- |
| ficheros de test del plano de datos | 59 | `ls tests/python/*.py` |
| el más lento | `test_tokenizador_guiado.py` | 754 s medidos |
| núcleos lógicos | 16 | `nproc` |

**Consecuencia que había que escribir antes de tocar el paralelismo:** `-n 16` no puede bajar de
754 s, porque ese fichero es un solo proceso. La ganancia máxima teórica está acotada por él, no
por el número de núcleos.

## Por qué el valor por omisión es el que es

`HECATE_JOBS` existe desde antes de esta ronda y **está apagado por omisión**, y esta fase lo deja
así. El motivo no es prudencia genérica: es que los pasos de latencia del plano de control y el del
tokenizador **miden tiempo de pared**. Con `-n 8` en marcha, cualquier medición de latencia que
corra en paralelo sube por contención y el umbral relativo de R9 la marca como flaky. Un flaky se
arregla, no se marca (R9), y la forma de arreglar este es no crear la contención.

De ahí la regla operativa de esta ronda:

```bash
# para saber si el commit pasa: paralelo, importa el veredicto
HECATE_JOBS=8 bash scripts/verify.sh

# para publicar (R122): por omisión, sin contención
bash scripts/gate-worktree.sh --push
```

El `gate-worktree.sh` **no** exporta `HECATE_JOBS`, a propósito: la puerta que decide la publicación
corre en el régimen en el que se midieron los umbrales.

## Lo que no se hace y por qué

- **No se paraleliza por test** (`--dist load`). Sin `loadfile`, dos procesos escriben el mismo
  `.coverage` y el porcentaje que se publica deja de ser el de la suite. Se cambiaría velocidad por
  una cifra que miente, y esta ronda entera va de lo contrario.
- **No se sube `COVERAGE_MIN`** para compensar. R38 y el 70 % no se mueven.
- **No se salta el fichero lento** con `--deselect`. Es el que mide el tokenizador guiado, que es lo
  que R83 protege: un bus cableado que no se comprueba es un bus que se puede desconectar sin que
  nadie lo note.

## Dónde duele de verdad

El plano de datos son ~18–20 min de los 25–45 de la puerta completa. Con R127 (un push por fase) el
coste se paga **seis veces por ronda** en vez de sesenta. Eso es la ganancia real de esta ronda: no
que la puerta sea más rápida, sino que se pase menos veces.

Y el preflight —lo que sí se paga por commit— son **10,5 s**.

| | antes (r87) | ahora (r88) |
| --- | ---: | ---: |
| comprobaciones antes de commitear | 0 | 6, en **10,5 s** |
| puerta completa por ronda | 60 × 25–45 min | 6 × 25–45 min |
| verificación de latencia con la máquina ocupada | posible | **prohibida por diseño** |
