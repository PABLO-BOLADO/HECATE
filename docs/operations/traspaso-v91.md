# Prueba de traspaso de la ronda 91 (R130)

**Lo que R130 exige no es tener un libro de obra: es demostrar que una sesión agotada se reanuda sin
repetir ni saltar trabajo.** Una declaración no lo prueba; una ejecución sí. Este documento trae las
dos ejecuciones y las tres cifras **medidas contra la copia**, no afirmadas.

## 1 · Lo que cambia en esta ronda

En la 90 el corte se hizo sobre el libro real y la reanudación se limitó a leerlo. Aquí se añade lo
que faltaba: **un corte a mitad de una fase que tiene tickets cerrados por delante y por detrás**, que
es el caso en el que un libro de obra se equivoca de verdad.

Y hay un cambio en la herramienta, porque la prueba lo encontró:

| antes | ahora |
| --- | --- |
| `LEDGER = rounds/v90/ledger.json`, escrito a mano | se deriva del `rounds/v<N>/ledger.json` **más alto** |
| `siguiente ticket: T16` (solo el id) | `T16 · El A/B del instrumento (R3)` y su artefacto |
| `siguiente comando: bash scripts/preflight.sh` siempre | el comando **del libro**, o se dice que no lo trae |

La primera fila es la que importa. Con la constante escrita a mano, el script arrancó la ronda 91
contestando **`RONDA 90 · RONDA COMPLETA`**: mandaba a cerrar una ronda ya cerrada. Es el mismo
defecto que el cuarto número de la puerta —una cifra que se escribe una vez y deja de seguir al
árbol—, y por eso se deriva en vez de corregirse a `v91`.

## 2 · El corte, y por qué es sobre una copia

```bash
.venv/Scripts/python.exe C:/tmp/ensayo-traspaso-v91.py
```

El ensayo copia `rounds/v91/ledger.json` en `C:/tmp/ensayo-traspaso-v91.json`, cierra **T1–T15**, deja
la fase 0 cerrada con `sha`, la fase 1 abierta y **T16 como primer ticket abierto**, y lanza la sesión
nueva con `HECATE_LEDGER` apuntando a la copia.

**Se dice lo que es:** el corte es un **ensayo**, no un corte real, porque cortar de verdad a mitad de
la fase 1 exigiría haber cerrado quince tickets que todavía no existen. Lo que el ensayo sí demuestra
es lo único que R130 pide: que el script, ante ese estado, reanuda en el ticket correcto sin repetir
ni saltar. El estado que se le da es **exactamente** el que tendrá el libro de verdad al terminar T15.

## 3 · La sesión nueva, con su salida literal

Un solo comando antes de trabajar. Nada más: ni leer el prompt, ni buscar el ledger a mano.

```bash
HECATE_LEDGER=C:/tmp/ensayo-traspaso-v91.json .venv/Scripts/python.exe scripts/estado-ronda.py
```

```
RONDA 91 · SIGUIENTE FASE: 1 · tickets T11-T19
base v4.3.8 (4ae90a7) · progreso 15/78 · commits 1/8
fases cerradas: 0 (10 tk)
artefactos que faltan en esta fase:
  - docs/operations/fase-1-closures-v91.md
fase: El instrumento de latencia
siguiente ticket: T16 · El A/B del instrumento (R3)
siguiente comando: (el libro no declara comando literal para este ticket)
```

Reanuda en **T16**, que es el que toca: T1–T15 cerrados, T16 el primero abierto. Y nombra el artefacto
que falta en la fase, que es el acta de cierre de T19 y **no** el de T16: la primera versión del libro
le atribuía a cada ticket el acta de su fase, y el script contestaba que a T16 le faltaba el fichero de
T19. Un libro de obra que atribuye a un ticket el trabajo de otro manda a repetirlo.

## 4 · Las tres cifras

| comprobación | valor | criterio | ¿cumple? |
| --- | ---: | ---: | --- |
| `fases_repetidas` | **0** | 0 | sí |
| `fases_saltadas` | **0** | 0 | sí |
| `tickets_reabiertos` | **0** | 0 | sí |
| comandos ejecutados por la sesión nueva antes de trabajar | **1** | 1 | sí |

No están escritas: las calcula el ensayo comparando lo que el script dice con lo que la copia cerró.

```
  fase que dice el script          : 1   (fases cerradas: 1)
  ticket que dice el script        : T16   (esperado: T16)
  cerrados en la copia             : 15  (T1..T15)
  fases_repetidas                  : 0
  fases_saltadas                   : 0
  tickets_reabiertos               : 0
  reanuda en el mismo ticket       : si
  el script escribio el libro      : no
  arbol igual antes y despues      : si
```

Las dos últimas líneas son las que hacen que esto valga para R122: el libro es de **solo lectura**, y
el árbol queda igual antes y después. Un script de estado que escribe deja el árbol sucio y la puerta
no puede correr sobre el commit.

## 5 · El estado real de la ronda, hoy

**Es una captura, no un dato vivo.** Vale para la hora a la que se escribió este documento; lo que
manda es el comando, que se vuelve a ejecutar en cada reanudación.

```bash
.venv/Scripts/python.exe scripts/estado-ronda.py
```

```
RONDA 91 · SIGUIENTE FASE: 0 · tickets T1-T10
base v4.3.8 (4ae90a7) · progreso 9/78 · commits 0/8
fases cerradas: ninguna
artefactos que faltan en esta fase:
  - docs/operations/traspaso-v91.md
fase: Baseline, reglas y libro de obra
siguiente ticket: T10 · La prueba de traspaso (R130)
artefacto del ticket: docs/operations/traspaso-v91.md
siguiente comando: (el libro no declara comando literal para este ticket)
```

Leyendo este documento, la línea `artefactos que faltan` nombra **el fichero que se está leyendo**. En
cuanto exista, desaparece de la lista sin que nadie toque el libro: el script mira el disco, no el
`estado`. Es la diferencia entre un libro de obra y un montón de ficheros con un `"cerrado"` dentro.

## 6 · El defecto que encontró esta prueba

**R130 llevaba dos rondas gobernando un documento ajeno.** Su comprobación leía
`docs/operations/traspaso-v89.md`, escrito a mano. En la ronda 90 el traspaso se hizo, se publicó en
`traspaso-v90.md`… y el check siguió leyendo el de la 89. Verde las dos veces.

Y no era un verde inocente: el documento de la 90 titula sus filas `fases repetidas`, `tickets
saltados` y `reabiertos`, sin los nombres canónicos, así que **habría dado rojo** si alguien lo hubiera
apuntado. El check no podía distinguir un traspaso hecho de uno no hecho porque no estaba mirando el
traspaso de la ronda en curso.

Es el caso que esta ronda codifica como R145 —*una regla que existe y no gobierna se ejecuta o se
retira*— encontrado en el sitio más incómodo: la regla que mide el traspaso era la que no se traspasó.

Arreglado derivando el fichero de la ronda más alta, y **sin reescribir** `traspaso-v90.md`: se queda
como está, fechado, con su formato. Lo que cambia es qué documento se lee hoy.

```bash
python scripts/check-rules.py --solo-traspaso
```

## 7 · Lo que esta prueba NO demuestra

- **No demuestra que T16 se haga bien.** Demuestra que la sesión siguiente sabe cuál es el ticket y
  qué artefacto le falta. El acierto del trabajo lo juzga la puerta, no el libro.
- **No demuestra que un corte real sea tan limpio.** Un ensayo sobre una copia no arrastra el cansancio,
  el contexto a medias ni un fichero abierto a medio escribir. El corte real de la fase 1 —si ocurre—
  se publicará al lado de este, no en lugar de este.
- **No demuestra que el ledger no se corrompa.** Eso lo comprueba `check-constancia.py`, que es otro
  comando y otro fallo posible.
