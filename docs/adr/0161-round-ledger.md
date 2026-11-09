# ADR 0161 · R129 · Libro de obra y loop de lectura

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R129 (nueva), R131, R130, R51

## Contexto

**El defecto que cierra, y es real:** la ronda 88 se cortó al cerrar la fase 1 y hubo que relanzar el
prompt entero. El estado vivía en el contexto del agente; el árbol **no dice qué falta**.

Un agente nuevo que llega a este repositorio tiene 656 documentos, 150 ADR y 151 tickets. Sin un
fichero que diga «vas por la fase 3, ticket T44, y esto es lo siguiente que hay que ejecutar», la
única forma de saberlo es leerlo todo — y eso es exactamente lo que se hizo en la ronda 88, dos veces.

## La decisión

**`rounds/v89/ledger.json`**, versionado, con esta forma:

```json
{
  "ronda": 89,
  "base": "v4.3.6 (67ba233)",
  "tickets_declarados": 74,
  "fases": [
    {
      "id": 0,
      "tickets": ["T1", "…", "T12"],
      "estado": "cerrado",
      "artefacto": "docs/operations/prompt89-baseline.md",
      "verificado_con": "python scripts/check-fase.py 0",
      "verificado_el": "2026-11-09",
      "est_h": 8, "real_h": 8
    }
  ],
  "tickets": [
    {"id": "T1", "estado": "cerrado", "artefacto": "docs/operations/prompt89-baseline.md",
     "estimado_h": 0.75, "real_h": 0.75}
  ]
}
```

**Tres scripts, cada uno con un trabajo:**

| script | qué hace |
| --- | --- |
| `scripts/estado-ronda.py` | imprime la fase siguiente, el progreso, las fases cerradas, los artefactos que faltan y **el comando literal siguiente** |
| `scripts/check-constancia.py` | falla si una fase `cerrado` no tiene artefacto, si el artefacto no existe en disco, si falta `verificado_con`, o si `siguiente_fase` salta una abierta |
| `scripts/check-fase.py` | ya existía (ronda 88): cada ticket `cerrado` tiene su artefacto |

## Las cinco obligaciones

1. El ledger se escribe **antes** de empezar una fase y se actualiza **al cerrarla**. Una fase sin
   entrada no está empezada.
2. `estado-ronda.py` se ejecuta **al empezar cada fase y al reanudar**.
3. `check-constancia.py` va **antes de cada commit de fase**.
4. `real_h` **se mide**, no se copia de `estimado_h`. Copiar la estimación es rellenar un hueco con un
   número, que es el defecto que esta ronda persigue en el ítem de capacidad.
5. El `sha` de la fase **se escribe después** de que el push esté verde. Un `sha` escrito antes es una
   promesa, no un registro.

## Lo que el ledger NO puede hacer

**No puede sustituir a los artefactos.** Un ledger que dice `cerrado` con un artefacto que no existe
es peor que no tener ledger, porque miente con formato de dato. Por eso `check-constancia.py`
**comprueba el disco**, no el JSON: `Path(artefacto).exists()`.

**No puede adivinar.** Si el ledger y el disco discrepan, gana el disco y el ledger se corrige. Al
revés se convierte en el campo `entra_en_la_formula` de la ronda 87: un dato publicado que no gobierna.

## Consecuencias

- El agente nuevo ejecuta **un comando** y sabe dónde está.
- `check-rules.py --solo-constancia` verifica que el ledger existe, que `tickets_declarados` coincide
  con la longitud de la lista, y que toda fase `cerrado` tiene artefacto existente y `verificado_con`.
- El ledger entra en el corpus del NCM y cuenta para `docs_count`: es un fichero versionado más.

## Verificación

`check-constancia.py` probado **a la inversa**: se borra un artefacto de una fase `cerrado` y el
script tiene que salir rojo **nombrando la fase**. Es la autoprueba de R1: un check que no sabe fallar
no comprueba nada.
