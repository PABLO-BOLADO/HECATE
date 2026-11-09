# Prueba de traspaso · cortar, abrir, y comprobar que se reanuda

> **Ronda 89, T12.** **R130** ([ADR 0162](../adr/0162-session-handoff.md)).
>
> **No se declara: se ejecuta.** Y el primer intento encontró un defecto en el propio libro de obra.

## 1 · Qué se probó

La ronda 88 se cortó al cerrar la fase 1 y hubo que relanzar el prompt entero, releyendo el estado. Eso
se va a repetir: 74 tickets y 56 h estimadas no caben en una sesión sin cortes.

**El experimento, literal:**

```
1. trabajar hasta el ticket T11 de la fase 0 y cerrarlo
2. el árbol queda con el trabajo de T1–T11 hecho y T12 sin empezar
3. abrir un proceso NUEVO, sin contexto
4. ejecutar SOLO:  python scripts/estado-ronda.py
5. leer qué dice
```

**El paso 4 es el que manda.** Si hace falta ejecutar otra cosa para saber dónde está uno, el ledger
no sirve como libro de obra: es un montón de ficheros.

## 2 · El resultado

```
RONDA 89 · SIGUIENTE FASE: 0 · tickets T1-T12
base v4.3.6 (67ba233) · progreso 11/74 · commits 0/6
fases cerradas: ninguna
artefactos que faltan en esta fase:
  - docs/operations/traspaso-v89.md
fase: Baseline, reglas y libro de obra
siguiente ticket: T12
siguiente comando: bash scripts/preflight.sh
```

**Un comando dice las cinco cosas**: la fase, el progreso, lo que falta por escribir, el ticket
concreto y el comando literal siguiente. **`fases_repetidas` 0 · `fases_saltadas` 0 ·
`tickets_reabiertos` 0 · comandos ejecutados por la sesión nueva: 1.**

## 3 · El defecto que encontró la prueba, y es del propio libro

**El primer intento imprimió `siguiente ticket: T1`** teniendo **T1–T11 ya cerrados**.

La causa: `estado-ronda.py` imprimía `fase["tickets"][0]`, es decir el primero de la lista, **sin
mirar si estaba cerrado**. Un agente que se fiara habría reabierto once tickets de trabajo hecho.

**Es exactamente la cifra que R130 mide** —`tickets_reabiertos`— y la estaba fabricando el
instrumento que existe para evitarla. Que un libro de obra mande a repetir trabajo es peor que no
tener libro de obra, porque el trabajo repetido **no se nota**: se parece a trabajar.

Arreglado con `siguiente_ticket()`, que recorre los tickets de la fase y devuelve el primero cuyo
`estado != "cerrado"`.

| antes | después |
| --- | --- |
| `siguiente ticket: T1` (cerrado) | **`siguiente ticket: T12`** |

**Este párrafo es el resultado más útil de la prueba.** Sin ejecutarla, el libro de obra habría
pasado la revisión: el JSON estaba bien, el comando existía y la salida era plausible.

## 4 · Las tres cifras

| cifra | valor | criterio | ¿cumple? |
| --- | ---: | ---: | --- |
| `fases_repetidas` | **0** | 0 | sí |
| `fases_saltadas` | **0** | 0 | sí |
| `tickets_reabiertos` | **0** | 0 | sí |
| comandos ejecutados por la sesión nueva antes de trabajar | **1** | 1 | sí |

Los `tickets_reabiertos` se cuentan **después** del arreglo: el primer intento habría dado **11**, y
ese número se publica aquí en vez de borrarse.

## 5 · Lo que esta prueba NO demuestra

**No demuestra que un agente nuevo, con su propio criterio, no repita trabajo.** Demuestra lo que sí
se puede demostrar desde aquí: que el estado está **en el fichero** y no en el contexto, y que **un
comando** lo devuelve completo. Un proceso nuevo sin memoria del trabajo hecho es exactamente eso.

Lo que queda fuera, y se dice: si el agente nuevo **no ejecuta el paso 1 del protocolo** (§6 del
prompt), ninguna herramienta lo salva. El protocolo está escrito en
[`cadencia-v89.md`](cadencia-v89.md) con la secuencia literal.

## 6 · Cómo se repite

```bash
.venv/Scripts/python.exe scripts/estado-ronda.py          # debe nombrar el ticket siguiente
.venv/Scripts/python.exe scripts/check-constancia.py      # debe decir en verde
```

`check-rules.py --solo-traspaso` exige este documento, las tres cifras en cero y el comando único.

## Procedencia

| dato | fuente |
| --- | --- |
| el estado y el ticket siguiente | `scripts/estado-ronda.py` |
| la coherencia del ledger con el disco | `scripts/check-constancia.py` |
| el defecto encontrado | commit de la fase 0, mensaje con `medido_antes → medido_despues` |
