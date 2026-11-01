# Decisión del release — prompt 57

> Ticket 34. **No se emite tag.** Este documento da el motivo concreto, no una excusa.

## Lo que correspondía

Según el ticket 33 y la **REGLA DE VOLUMEN REALISTA**:

- Fases 0–2: **13 de 13** ✅
- Fases 3–5: **0 de 17** (se pedían ≥ 6) ❌

→ **`v3.9.0-rc1`**, no `v3.9.0`.

## Por qué no se emite

**El tooling del repositorio no puede expresar una versión con sufijo.**

`scripts/count-tests.sh` líneas 87–94:

```bash
NEXT_VERSION="$("${PY}" - <<'PYX' ... PYX )"
[[ "$NEXT_VERSION" =~ ^[0-9]+\.[0-9]+\.0$ ]] ||
    die "siguiente versión derivada no válida: '$NEXT_VERSION'"
```

La versión siguiente se deriva de la actual y **tiene que ser `X.Y.0` exacta**. Con `3.9.0-rc1` en
`Cargo.toml`, la derivación produce un valor que no casa con el patrón y **la cadena de métricas
muere**.

Las alternativas eran:

| Opción | Consecuencia |
| --- | --- |
| Poner `3.9.0` y etiquetar `v3.9.0` | **Miente sobre el alcance**: presenta como versión general 15 de 34 tickets |
| Poner `3.9.0-rc1` y parchear `count-tests.sh` | Rompe una puerta al final de la sesión, para una etiqueta |
| **No emitir tag** | La versión sigue en `3.7.0` y el trabajo está en `main` |

Se elige la tercera. **Es preferible no tener etiqueta que tener una que afirme más de lo medido.**

## Qué queda en su lugar

Todo el trabajo está en `main`, verificado (`verify.sh` 19/19) y documentado. Lo que falta es
**una etiqueta**, no el trabajo.

El estado real del repositorio:

| | |
| --- | --- |
| Versión declarada | `3.7.0` |
| Última etiqueta | `v3.7.0` (sin cambios) |
| `verify.sh` | **19/19 en verde** |
| Árbol | limpio, `HEAD == origin/main` |
| ADR nuevos | 0033, 0034, 0035 |
| Tests | 1220 Rust, 619 Python |

## La lección de proceso

El prompt 57 declaró una regla de volumen que distingue `v3.9.0` de `v3.9.0-rc1`, y **el repositorio
no tenía forma de emitir la segunda**. Es un defecto del diseño del prompt, del mismo tipo que los
que este prompt viene a corregir: una regla que se puede enunciar pero no ejecutar.

Arreglarlo no es cambiar la versión a la fuerza: es **cambiar `count-tests.sh` para que acepte
`X.Y.Z-prerelease`** y que `sync_metrics.py` propague el sufijo. Eso es trabajo de infraestructura
de releases, acotado y verificable, y es la primera tarea del próximo prompt de release.

## Lo que sí se puede firmar hoy

- El juez está arreglado: `R²` de 0,9076 a 0,0372; el loro de 140/140 a 0/140.
- El diagnóstico de los cuatro releases anteriores está revisado (ADR 0035).
- La cifra del NCM está re-medida sobre el conjunto de **14** documentos que `test` tenía entonces:
  **2,678 bits/byte, +22,9 %**. La cifra vigente es otra —**2,720 bits/byte**— porque el conjunto se
  movió después a 16; queda congelado en `examples/ncm-test-manifest.txt`.
- **Ninguna cifra publicada se ha retirado**; las tres que dejan de poder citarse como calidad están
  marcadas con su motivo.

Eso no es una release. Es el suelo firme sobre el que la próxima sí lo puede ser.
