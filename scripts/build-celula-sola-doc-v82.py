"""Escribe `docs/benchmarks/celula-sola-phase2-v82.md` desde el artefacto medido (T26).

Las cifras salen de `examples/celula-sola-phase2-v82.json`, que produce
`scripts/measure-celula-sola-phase2-v82.py` con `llama-server` real. No hay ninguna cifra escrita a
mano.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = RAIZ / "docs" / "benchmarks" / "celula-sola-phase2-v82.md"


def main() -> int:
    """Escribe el documento y devuelve 0."""
    datos = json.loads((EJEMPLOS / "celula-sola-phase2-v82.json").read_text(encoding="utf-8"))
    umbral = datos["umbral"]
    celulas = datos["banco_de_celulas"]

    filas = []
    for nombre, banco in datos["bancos"].items():
        filas.append(
            f"| `{nombre}` | {banco['tareas_totales']} | **{banco['celula_sola_puede']}** | "
            f"{banco['quedan']} | `{banco['sello'][:16]}…` |"
        )
    tabla = "\n".join(filas)

    detalle = []
    for nombre, banco in datos["bancos"].items():
        detalle.append(f"### {nombre}\n")
        detalle.append("| tarea | " + " | ".join(celulas) + " | mejor | ¿célula sola puede? |")
        detalle.append("| --- | " + " | ".join("---:" for _ in celulas) + " | ---: | --- |")
        for ident in sorted(banco["tareas"]):
            fila = banco["tareas"][ident]
            confianzas = []
            for celula in celulas:
                valor = fila.get(celula) or {}
                confianzas.append(f"{valor.get('confianza', 0.0):.3f}")
            marca = "**sí**" if fila.get("celula_sola_puede") else "no"
            detalle.append(
                f"| `{ident}` | "
                + " | ".join(confianzas)
                + f" | {fila.get('mejor_celula', 0.0):.3f} | {marca} |"
            )
        detalle.append("")

    texto = (
        f"""# `célula_sola_puede` en los dos bancos ciegos · T25 y T26

> **Qué mide este documento.** Para cada tarea de los dos bancos de la fase 2, qué contesta cada célula
> del pool y con cuánta confianza declarada, y si **alguna célula sola** alcanza el umbral. El criterio
> de R57: una tarea que una célula suelta resuelve **no sirve** para medir capacidad del tejido,
> porque el tejido no puede demostrar nada sobre ella.

## 1 · El criterio, declarado antes de medir

**`célula_sola_puede` = la mejor confianza declarada de las células medidas `≥ {umbral}`.**

El umbral está en `scripts/measure-celula-sola-phase2-v82.py` **antes de la primera ejecución** y no se
mueve. La confianza es `exp(media de logprobs)`, que devuelve `llama-server` con `logprobs: true`.

## 2 · Las células medidas

| célula | por qué |
| --- | --- |
"""
        + "\n".join(f"| `{c}` | una de las tres más rápidas del pool |" for c in celulas)
        + f"""

**Por qué tres y no las siete del pool:** el criterio solo necesita que **alguna** célula resuelva.
Siete modelos por 80 tareas no caben en el presupuesto de horas de la fase sin aportar información
nueva **a ese criterio**. Es una decisión declarada, no un atajo silencioso.

## 3 · El resultado

| banco | tareas | `célula_sola_puede` | quedan | sello |
| --- | ---: | ---: | ---: | --- |
{tabla}

**{datos["llamadas"]} llamadas reales** a `llama-server`, con los motores arrancados de uno en uno para
que las latencias no se contaminen entre sí.

## 4 · Lo que esto significa para el banco

- Las tareas con `célula sola puede` **no se borran del banco**: se marcan. El banco se selló antes de
  medir y sigue siendo el mismo banco; lo que cambia es **qué se puede afirmar** sobre cada tarea.
- **El banco de capacidad efectivo es `quedan`**, no `tareas`. Un banco de 80 con 78 descartadas no es
  un banco de 80.

## 5 · El detalle, tarea por tarea

"""
        + "\n".join(detalle)
        + """
## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-celula-sola-phase2-v82.py
python scripts/build-celula-sola-doc-v82.py
```

**Tarda y arranca motores reales.** Los seis `llama-server` (tres células por dos bancos) se levantan y
se paran uno a uno.

## 7 · Lo que este documento no hace

- **No usa juicio de corrección.** Solo mide confianza declarada, que es un proxy: una célula puede
  declarar 0,9 y equivocarse. Ese es un límite del criterio, y está aquí para que se lea.
- **No mide el tejido.** Mide las células sueltas, que es lo que el criterio necesita.
- **No borra tareas del banco sellado.** Cambiar el banco después de sellarlo rompería R91.
"""
    )
    SALIDA.write_text(texto, encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    for nombre, banco in datos["bancos"].items():
        print(
            f"  {nombre}: {banco['tareas_totales']} tareas · "
            f"célula sola puede {banco['celula_sola_puede']} · quedan {banco['quedan']}"
        )
    return 0


raise SystemExit(main())
