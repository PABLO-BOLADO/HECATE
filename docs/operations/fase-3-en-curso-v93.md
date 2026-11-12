# Fase 3 · el brazo truncado, re-medido · **EN CURSO**

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Fase:** 3 · **Tickets:** T27–T35
- **Presupuesto declarado:** **175** generaciones (140 del brazo sin instrucción + 35 de la cola del
  brazo con instrucción) · **Ejecutado hasta ahora: 3** (piloto)

## 1 · Estado, sin adornos

La fase **no está cerrada**. Lo que hay hecho y lo que falta:

| ticket | estado | qué |
| --- | --- | --- |
| **T27** | **cerrado** | el medidor con el contrato nuevo y un tope que no corta |
| **T28** | abierto | las 140 tareas del brazo sin instrucción |
| **T29** | abierto | las 35 de la cola del brazo con instrucción |
| **T30** | **cerrado** | `cuenta-truncadas-v93.py`: `finish_reason` contado, no estimado |
| **T31** | **cerrado** | `examples/truncamiento-v93.json` con truncadas y `n` por brazo (de la ronda 92) |
| **T32** | parcial | P3 contrastada: falta el recuento con el tope nuevo |
| **T33** | abierto | P2 contrastada: la nota del brazo sin instrucción sin corte |
| **T34** | abierto | la intersección sin truncamiento, si el umbral del 20 % la exige |
| **T35** | **cerrado** | `docs/operations/truncamiento-v93.md` con la dirección del sesgo |

## 2 · El medidor (T27), hecho y probado

`scripts/measure-banco-v93.py` cumple R154 por construcción: **lee los tres parámetros del contrato**
y no lleva ninguno escrito en el código.

| lo que hace | por qué |
| --- | --- |
| lee `max_tokens` del contrato | el tope de la ronda 92 vivía en una constante del arnés, sin ADR |
| comprueba la huella contra `/health` | un contrato que el binario no ejecuta no es un contrato |
| publica `truncada` por respuesta | `tokens >= max_tokens` es la señal; sin ella el corte es invisible |
| vuelca tras cada generación | un corte a mitad no cuesta lo hecho |
| arranca y para motor y nodo con `try/finally` | un fallo no deja procesos huérfanos |

## 3 · El piloto: 3 tareas, y lo que dijo

No es una medición y no se publica como tal —el volcado se borró—, pero **es la señal más
importante de la fase** y se escribe aquí para que conste antes de gastar las 172 restantes:

```
contrato: tope 256, plantilla completion-crudo
sha256_conjunto: cee0a9b1…
sin_instruccion   1/3 tokens=256 truncada=True   32 894 ms
sin_instruccion   2/3 tokens=  88 truncada=False  11 918 ms
sin_instruccion   3/3 tokens=256 truncada=True   31 710 ms
```

**Dos de tres siguen truncando con un tope de 256.** Es decir: el brazo sin instrucción no pedía
«poco más» de 96 tokens; pide **al menos** 256 en dos de cada tres tareas, y probablemente el tope del
modelo. Si el piloto se sostiene sobre 140 tareas, **P3 se falsa** (la predicción era ≤ 25 % de
truncamiento en el brazo *con* instrucción, y aquí se está mirando el otro brazo) y el trade de la
ronda 92 no se puede re-emitir ni con el tope nuevo: habría que ir a la intersección (T34) o declarar
el brazo `no_comparable` sin más.

El dato mono: **32,9 s y 31,7 s por respuesta truncada frente a 11,9 s por la completa**. El
truncamiento no es gratis en tiempo: es el modelo escribiendo hasta el final de su presupuesto.

## 4 · Por qué no está corriendo ahora

La puerta de las fases 0–2 está verificando el árbol en un worktree. Medir latencia mientras la puerta
ocupa la CPU **contamina la cifra**: R3 pide A/B intercalado en la misma sesión, y una sesión con la
puerta cargando el procesador no es la misma sesión que una sin ella. La medición se lanza con el árbol
quieto, que es también lo que pide R122.

## 5 · Las 172 generaciones restantes, con su comando

```bash
# el brazo que trunca: 140 tareas
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos sin_instruccion
# la cola del otro brazo: 35 tareas
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 35 --brazos con_instruccion
```

A ~12–33 s por respuesta, son **entre 2 y 4 horas** de inferencia. El volcado se escribe tras cada
generación, así que se puede cortar y reanudar sin perder lo hecho.
