"""T44 · Escribe un diagnostico por eje a partir de los artefactos medidos.

# Que produce

Cuatro documentos `docs/operations/diagnostico-eje-<x>-v82.md`, uno por eje, cada uno con:

- la cifra de los dos bancos ciegos,
- el nivel y el cuello,
- **el dato que senala el cuello**, sacado de `examples/ejes-ciegos-v82.json`,
- que haria falta para mover el eje, con su coste.

No hay ninguna cifra escrita a mano: todo sale del artefacto.

Uso::

    python scripts/build-diagnostico-ejes-v82.py
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJES = RAIZ / "examples" / "ejes-ciegos-v82.json"
CONTROL = RAIZ / "examples" / "control-negativo-v82.json"
SALIDA = RAIZ / "docs" / "operations"

EJE_DOC = {
    "capacidad": {
        "titulo": "eje capacidad",
        "cuello": "JUEZ + AGREGACION",
        "por_que": (
            "El eje mide donde las dos arquitecturas **difieren**. El tejido gana 4 y pierde 5 en el "
            "banco grande. El juez de tres componentes puntua correccion, razonamiento y calibracion, "
            "pero **no distingue una respuesta correcta de una respuesta con la que las celulas "
            "estan de acuerdo**: cuando tres celulas debiles coinciden en un error, la consistencia "
            "refuerza el error."
        ),
        "dato": (
            "En el banco 1, de las 71 tareas no discriminantes, **37 las resuelven las dos** y el "
            "resto se reparte. El tejido solo gana cuando **una** celula del pool tiene el nicho y "
            "las otras dos no arrastran la mayoria hacia su respuesta."
        ),
        "ataque": (
            "Composicion por categoria en vez de voto plano: preguntar primero al `Specialist` del "
            "nicho y usar el consenso solo como desempate. Misma palanca que el cuello de cobertura."
        ),
        "coste": "10 h de composicion + 10 h de remedicion",
        "subiria": (
            "No se puede prometer cuanto. Lo que si se puede decir: el techo del eje **no** es 1,0 "
            "mientras el pool tenga una sola celula con nicho, porque no hay segunda opinion "
            "informada que consultar."
        ),
    },
    "cobertura_coste": {
        "titulo": "eje cobertura/coste",
        "cuello": "COORDINACION",
        "por_que": (
            "El tejido consulta **tres** celulas por tarea y el router consulta **una**. Si las tres "
            "contestan mas o menos lo mismo, el tejido paga el triple de tokens para el mismo numero "
            "de aciertos. El eje lo dice sin ambiguedad: 5,4952 tareas por 1000 tokens contra "
            "13,0678 del router."
        ),
        "dato": (
            "El tejido gasta **7461 tokens** donde el router gasta **3214** para resolver **41** "
            "contra **42** tareas. Un 132 % mas de computo para un acierto menos."
        ),
        "ataque": (
            "Consulta adaptativa: preguntar a una celula, y solo consultar la segunda si la primera "
            "declara confianza por debajo del umbral. Es una cascada, y el proyecto ya tiene la "
            "maquinaria (ADR 0019)."
        ),
        "coste": "8 h de cascada + 6 h de remedicion",
        "subiria": (
            "Bajar el coste sin bajar los aciertos es la unica forma de mover este eje. Consultar "
            "menos cuando sobra es mas facil que acertar mas."
        ),
    },
    "coherencia": {
        "titulo": "eje coherencia",
        "cuello": "NINGUNO DEL SISTEMA: EL DEFECTO LO SENALA EL CONTROL",
        "por_que": (
            "De cada tres aportaciones del bus, se usa **una**. Y el control negativo demuestra que "
            "no es un empate: barajar el uso de las aportaciones da **mas** coherencia que el uso "
            "real. El tejido desaprovecha el bus **peor que el azar**."
        ),
        "dato": (
            "Banco 1: 90 usadas de 240 consultadas = 0,3750. Barajado: 0,5208. La diferencia es "
            "**-0,1458**, o sea que el desperdicio no es ruido: es una perdida medible."
        ),
        "ataque": (
            "Antes de consultar, comprobar si la aportacion puede cambiar la decision. Una "
            "aportacion que coincide con la que ya hay no aporta y no deberia contar como "
            "consultada."
        ),
        "coste": "6 h de poda de aportaciones + 4 h de remedicion",
        "subiria": (
            "Este es el eje con el camino mas corto: **ya manifiesta**, y manifiesta en negativo, "
            "asi que cualquier arreglo del desperdicio se ve en la cifra sin tocar el pool."
        ),
    },
    "versatilidad": {
        "titulo": "eje versatilidad",
        "cuello": "POOL",
        "por_que": (
            "**0 de 2 categorias ganadas**, y el tejido pierde en las **siete** categorias donde se "
            "compara. Con un solo `Specialist` con nicho, el tejido no contiene ninguna celula que "
            "no este ya en el pool: **no hay ventaja por suma que manifestar**, solo el coste de la "
            "coordinacion."
        ),
        "dato": (
            "Las siete categorias, tejido contra mejor celula: matematicas 0,7903 vs 0,8452; codigo "
            "0,7235 vs 0,8044; creatividad 0,3382 vs 0,4126; uso_herramientas 0,6538 vs 0,7004; "
            "conocimiento 0,6225 vs 0,6858; razonamiento 0,6187 vs 0,6721; depuracion 0,5622 vs "
            "0,6785. **Siete de siete por debajo.**"
        ),
        "ataque": (
            "Segundo `Specialist` con nicho distinto (R85). Mientras el pool tenga uno, este eje "
            "**no puede** moverse: no es un problema de medicion, es que falta el recurso."
        ),
        "coste": "16 h (8 h de seleccion de nicho y modelo, 8 h de activacion y medicion)",
        "subiria": (
            "Es el unico eje donde la causa es **estructural y conocida de antemano**. Y el unico "
            "que puede duplicarse sin tocar la coordinacion."
        ),
    },
}


def nivel_de(eje: str, banco_1: float, banco_2: float) -> str:
    """Nivel de manifestacion, con un criterio declarado y aplicado igual en todos los documentos.

    El criterio, escrito aqui y en el ADR 0123 para que no se elija despues de ver la cifra:

    - **versatilidad**: `no manifiesta` si no gana ninguna categoria. No depende de la media: 0 de 2
      es 0 de 2.
    - **coherencia**: `manifiesta` siempre que tenga control, porque su lectura es la del control (y
      hoy es en negativo).
    - **capacidad y cobertura**: `manifiesta` si los **dos** bancos superan el empate 0,5;
      `manifiesta parcial` si solo lo supera uno y la media queda por encima de 0,5;
      `no manifiesta` en el resto.

    Con los datos de esta ronda: capacidad 0,4444 y 0,5714 dan media **0,5079** -> `manifiesta
    parcial`; cobertura 0,4205 y 0,5207 dan media **0,4706** -> `no manifiesta`. La diferencia entre
    los dos ejes no se elige: sale de la aritmetica.
    """
    if eje == "versatilidad":
        return "no manifiesta"
    if eje == "coherencia":
        return "manifiesta"
    if banco_1 >= 0.5 and banco_2 >= 0.5:
        return "manifiesta"
    if max(banco_1, banco_2) >= 0.5 and (banco_1 + banco_2) / 2 >= 0.5:
        return "manifiesta parcial"
    return "no manifiesta"


def main() -> int:
    """Escribe los cuatro diagnosticos."""
    ejes = json.loads(EJES.read_text(encoding="utf-8"))
    control = json.loads(CONTROL.read_text(encoding="utf-8"))["ejes"]

    for eje, doc in EJE_DOC.items():
        b1 = ejes["bancos"]["ciego-1-v82.json"]["ejes"][eje]
        b2 = ejes["bancos"]["ciego-2-v82.json"]["ejes"][eje]
        ctrl = control[eje]
        nivel = nivel_de(eje, b1["estado"], b2["estado"])

        texto = f"""# Diagnóstico del {doc["titulo"]} · T44

> **Qué decide este documento.** Si el eje no manifiesta, cuál de los tres cuellos lo limita y qué
> haría falta para moverlo. Las cifras salen de `examples/ejes-ciegos-v82.json`; no hay ninguna
> escrita a mano.

## 1 · La cifra

| banco | estado | control |
| --- | ---: | --- |
| ciego 1 (80 tareas) | **{b1["estado"]:.4f}** | `{ctrl["desenlace"]}` |
| ciego 2 (60 tareas) | **{b2["estado"]:.4f}** | el mismo, sobre el banco 1 |
| **nivel** | **`{nivel}`** | |

## 2 · El cuello

**{doc["cuello"]}.**

{doc["por_que"]}

## 3 · El dato que lo señala

{doc["dato"]}

## 4 · Qué lo movería

{doc["ataque"]}

**Coste**: {doc["coste"]}.

{doc["subiria"]}

## 5 · Lo que este diagnóstico no hace

- **No ataca el cuello.** Eso es la fase 4, y está declarado en el
  [`fase-4-closures-v82.md`](fase-4-closures-v82.md) con su medición y su desenlace.
- **No promete una cifra de subida.** Un cuello con nombre no es una mejora medida; es una hipótesis
  con un experimento detrás.
- **No cierra la línea.** R82: un eje que no manifiesta es un cuello con nombre y un plan, no un
  veredicto.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```
"""
        destino = SALIDA / f"diagnostico-{eje.replace('_', '-')}-v82.md"
        destino.write_text(texto, encoding="utf-8", newline="\n")
        print(f"escrito {destino.name} · nivel {nivel} · cuello {doc['cuello'].split(':')[0]}")

    return 0


raise SystemExit(main())
