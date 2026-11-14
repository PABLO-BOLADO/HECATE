# El techo de la ronda 96, recalculado (R147)

- **Ronda:** 96 · fase 5 · **Generado por:** `scripts/hardware-v96.py`
- **Reglas:** R147 (el techo se recalcula cada ronda que mueve un margen), R123, R171
- **Artefacto hermano:** `examples/dos-condiciones-v96.json`

## 1 · La resta, ejecutada

| que | valor |
| --- | ---: |
| capacidad vigente | **69.27** |
| techo (`100 - capacidad`) | **30.73** |
| margen bruto (suma de los 25 items) | **30.7335** |
| coincide por construccion | **True** |
| margen alcanzable | **20.4002** |

## 2 · Lo que no es cobrable, y por que

| item | puntos | motivo |
| --- | ---: | --- |
| `cobertura_coste` | 4.0 | no cobrable |
| `coherencia` | 3.0 | no cobrable |
| `nodos_fisicos` | 3.3333 | no cobrable |

`nodos_fisicos` **si es cobrable con dinero** (360 USD, decision del titular): va en esta tabla
porque no lo cobra el software, no porque no se pueda cobrar. Es la distincion que hace que la
condicion de compra y la del release no sean la misma (R171).

## 3 · ¿Sube el techo?

| ronda | techo |
| --- | ---: |
| 95 | 30.73 |
| **96** | **30.73** |
| delta | **+0.0** |

**no se mueve: la capacidad no se movio, asi que el techo tampoco, y **no hay deuda nueva**.** La capacidad abre y cierra la ronda en 69.27 porque la fase 2 midio cinco estrategias
de agregacion y ninguna supero al router (R164): no hay nada que cablear, y un techo que no baja es
un techo que no se ha cobrado.

## 4 · Como se regenera

```bash
.venv/Scripts/python.exe scripts/hardware-v96.py
```
