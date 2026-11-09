# ADR 0162 · R130 · Traspaso sin pérdida, probado

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R130 (nueva), R129

## Contexto

**Lo que costó:** la ronda 88 se cortó al cerrar la fase 1. Relanzar el prompt obligó a releer el
estado, y el trabajo repetido no se contó porque nadie lo midió. Una ronda de 74 tickets y 56 h
estimadas **se va a cortar al menos una vez**: eso no es una hipótesis, es la ronda 88.

**La tentación:** declarar «el ledger permite reanudar». Eso es una afirmación sin prueba, y esta
ronda existe precisamente para no publicar afirmaciones sin prueba.

## La decisión

**R130.** Una sesión nueva tiene que poder continuar **sin rehacer nada**, y eso **se prueba**:

1. **Prueba de traspaso obligatoria en la fase 0.** Cortar a mitad de una fase (un ticket empezado, el
   árbol con trabajo), abrir sesión nueva, ejecutar **solo** `estado-ronda.py`, y comprobar que
   reanuda en el mismo ticket.
2. **Tres cifras que se publican:** `fases_repetidas`, `fases_saltadas`, `tickets_reabiertos`.
   El criterio de éxito es **0 / 0 / 0**.
3. **Si el traspaso repite trabajo, el ledger está mal.** Se arregla el ledger, no la memoria del
   agente. Un libro de obra que solo funciona si el que llega ya sabe dónde está no es un libro.

## Cómo se hace la prueba, literalmente

```
1. trabajar hasta el ticket T15 de la fase 1 y PARAR sin cerrar T15
2. ls rounds/v89/ledger.json      -> existe, con T15 en estado "in_progress"
3. cerrar el terminal
4. abrir sesión nueva (contexto vacío)
5. ejecutar SOLO:  python scripts/estado-ronda.py
6. comprobar que imprime: "SIGUIENTE TICKET: T15"
```

**El paso 5 es el que manda:** si hace falta ejecutar otra cosa para saber dónde está uno, el ledger
no sirve como libro de obra.

## Lo que se mide y dónde

`docs/operations/traspaso-v89.md` con:

| cifra | valor | criterio |
| --- | ---: | --- |
| `fases_repetidas` | 0 | 0 |
| `fases_saltadas` | 0 | 0 |
| `tickets_reabiertos` | 0 | 0 |
| comandos ejecutados por la sesión nueva antes de trabajar | **1** | 1 |

## Consecuencias

- `check-rules.py --solo-traspaso` verifica que el documento existe, que trae las tres cifras y que
  las tres valen 0.
- Si la prueba falla, **no se publica el ledger como resuelto**: se arregla y se repite la prueba.
  Publicar un `0` que no se midió es el defecto de la ronda 87 con otro nombre.

## Lo que no se hace

**No se cuenta como traspaso haber reanudado con el mismo contexto.** Eso no es un traspaso: es la
misma sesión. La prueba exige contexto vacío o no prueba nada.
