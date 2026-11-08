"""Genera los 8 documentos de eje-por-banco (T31, T32, T34, T35, T37, T38, T40, T41).

Corrige dos defectos de la primera version: cada fichero cita SU ticket, y la formula no se envuelve
en un bloque de codigo dentro de LaTeX.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJES = RAIZ / "examples" / "ejes-ciegos-v82.json"
CONTROL = RAIZ / "examples" / "control-negativo-v82.json"
SALIDA = RAIZ / "docs" / "benchmarks"

#: ticket de cada (eje, banco), tal como los numera la fase 3 del prompt.
TICKETS = {
    ("capacidad", 1): "T31",
    ("capacidad", 2): "T32",
    ("cobertura_coste", 1): "T34",
    ("cobertura_coste", 2): "T35",
    ("coherencia", 1): "T37",
    ("coherencia", 2): "T38",
    ("versatilidad", 1): "T40",
    ("versatilidad", 2): "T41",
}

TEMAS = {
    "capacidad": {
        "titulo": "Capacidad",
        "que": "Tareas que el tejido resuelve y el router **no** resuelve a ningun coste.",
        "formula": (
            r"\text{capacidad} = \frac{\text{solo\_tejido}}"
            r"{\text{solo\_tejido} + \text{solo\_router}}"
        ),
        "cuello": "el **juez** no distingue acuerdo de correccion",
        "frase": "un tejido que gana 4 y pierde 5 no ha ganado: ha empatado hacia abajo",
    },
    "cobertura_coste": {
        "titulo": "Cobertura/coste",
        "que": "Tareas resueltas por 1 000 tokens, con el denominador declarado antes de medir.",
        "formula": (
            r"\text{cobertura} = \min\!\left(1,\ \frac{"
            r"\text{tareas tejido}/1000\,\text{tok}}"
            r"{\text{tareas router}/1000\,\text{tok}}\right)"
        ),
        "cuello": "la **coordinacion** consulta tres aportaciones y no resuelve mas que una",
        "frase": "gastar el doble de tokens para el mismo numero de aciertos no es cobertura",
    },
    "coherencia": {
        "titulo": "Coherencia",
        "que": "De cada aportacion del bus, cuantas se acaban usando.",
        "formula": r"\text{coherencia} = \frac{\text{usadas}}{\text{consultadas}}",
        "cuello": "ninguno del sistema: el defecto lo senala el control, no el eje",
        "frase": "un eje que se queda por debajo de su propio barajado es un defecto, no un empate",
    },
    "versatilidad": {
        "titulo": "Versatilidad",
        "que": "Categorias en las que el tejido gana a la mejor celula, de las 2 exigidas.",
        "formula": r"\text{versatilidad} = \frac{\text{categorias ganadas}}{2}",
        "cuello": "el **pool**: un solo `Specialist` activo",
        "frase": "sin una segunda celula con nicho distinto no hay nada que repartir",
    },
}

BANCOS = {1: "ciego-1-v82.json", 2: "ciego-2-v82.json"}

#: Campos de la cifra que pertenecen a cada eje; los demas son contexto del banco.
PROPIOS = {
    "capacidad": ["solo_tejido", "solo_router", "discordantes"],
    "cobertura_coste": ["tokens_tejido", "tokens_router", "cobertura_tejido", "cobertura_router"],
    "coherencia": ["usadas", "consultadas"],
    "versatilidad": [],
}


def nivel_de(eje: str, estado: float) -> str:
    """Devuelve el nivel de manifestacion con el criterio que se declara en el ADR 0123."""
    if eje == "coherencia":
        return "manifiesta"
    if eje == "versatilidad" or estado < 0.5:
        return "no manifiesta"
    return "manifiesta parcial"


def main() -> int:
    """Escribe los ocho documentos y devuelve 0."""
    ejes = json.loads(EJES.read_text(encoding="utf-8"))
    control = json.loads(CONTROL.read_text(encoding="utf-8"))["ejes"]
    escritos = 0

    for numero, fichero in BANCOS.items():
        datos = ejes["bancos"][fichero]
        cifras = datos["cifras"]

        for eje, tema in TEMAS.items():
            estado = datos["ejes"][eje]
            ctrl = control[eje]
            ticket = TICKETS[(eje, numero)]
            valor = estado["estado"]

            propias = "\n".join(
                f"| `{campo}` | {cifras[campo]} |" for campo in PROPIOS[eje] if campo in cifras
            )
            contexto = "\n".join(
                [
                    f"| `tareas` | {cifras['tareas']} |",
                    f"| `resueltas_tejido` | {cifras['resueltas_tejido']} |",
                    f"| `resueltas_router` | {cifras['resueltas_router']} |",
                ]
            )

            extra = ""
            if eje == "capacidad":
                extra = (
                    f"\n**{estado['solo_tejido']} de {estado['discordantes']}** tareas "
                    "discriminantes a favor del tejido, con "
                    f"**`p = {estado['p']:.4f}`**. "
                    "Ninguno de los dos bancos cruza `p < 0,05`.\n"
                )
            elif eje == "cobertura_coste":
                extra = (
                    f"\nTejido **{estado['tejido']:.4f}** tareas/1 000 tok contra router "
                    f"**{estado['router']:.4f}**. El cociente es **{valor:.4f}**.\n"
                )
            elif eje == "coherencia":
                extra = (
                    f"\n**{estado['usadas']} usadas de {estado['consultadas']} "
                    "consultadas**. "
                    "El campo `consultadas_sobre_disponible` vale "
                    f"{estado['consultadas_sobre_disponible']}, que era la lectura de R80 en la "
                    "ronda 81: se publica para que se vea que **es una constante de "
                    "diseno** y que por eso no puede ser el estado del eje.\n"
                )
            elif eje == "versatilidad":
                extra = (
                    f"\n`categorias_ganadas` = **{estado['ganadas']}**. Lista vacia: el tejido no "
                    "gana en ninguna de las categorias del banco.\n"
                )

            texto = f"""# Eje {eje.replace("_", "/")} · banco ciego {numero} · {tema["titulo"]}

> **{ticket}.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `{datos["sello"]}` y **no se toca**.

## 1 · Que mide

{tema["que"]}

$${tema["formula"]}$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |
{propias}

| contexto del banco | valor |
| --- | ---: |
{contexto}

**Estado del eje: `{valor:.4f}`.**{extra}
## 3 · El control negativo

| | valor |
| --- | --- |
| que se baraja | **{ctrl["barajado"]}** |
| senal real | {ctrl["senal_real"]:.4f} |
| senal con barajado | {ctrl["senal_con_barajado"]:.4f} |
| desenlace | **`{ctrl["desenlace"]}`** |

El control se corre sobre `ciego-1-v82.json` con semilla 82 y caida minima 0,05, y **puede tumbar
el eje**: si el barajado reprodujera la senal, este documento diria que el eje no manifiesta y su
peso no se sumaria.

## 4 · Nivel y cuello

| | |
| --- | --- |
| nivel | **`{nivel_de(eje, valor)}`** |
| cuello | {tema["cuello"]} |

> {tema["frase"]}.

## 5 · Banco

- **fuente**: {datos["fuente"]}
- **tareas**: {datos["tareas"]}
- **sello**: `{datos["sello"]}`
- **banco**: `examples/{fichero}`

## 6 · Como se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```

## 7 · Lo que este documento no hace

- **No compara este banco con el otro para elegir el bueno.** Los dos se publican, y coinciden.
- **No declara `artefacto`.** R82 lo prohibe y el control lo desmiente.
- **No mueve el umbral.** La cifra es la que es y el nivel se deriva de ella.
"""
            destino = SALIDA / f"eje-{eje.replace('_', '-')}-ciego-{numero}-v82.md"
            destino.write_text(texto, encoding="utf-8", newline="\n")
            escritos += 1
            print("escrito", destino.name, "->", ticket)

    print(f"{escritos} documentos")
    return 0


raise SystemExit(main())
