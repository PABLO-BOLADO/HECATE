"""H1 · donde se van los tokens, medido sobre las 140 respuestas que ya estan en disco.

# Cero generaciones

El volcado `examples/calidad-banco-v94.json` guarda las **280** respuestas del contrato v94 con su
`texto`, sus `tokens` y su `latencia_ms`. Todo lo que este script mide sale de ahi: **no se genera
nada**, y por eso la fase 1 del prompt 95 cuesta 0 de las 440 generaciones declaradas.

# Las cuatro piezas (T9, T10, T11, T12)

- **T9** la tabla por categoria: tokens totales (`tokens_media x n`), su cuota y la nota por token.
- **T10** donde exactamente: preambulo, bloque de codigo, repeticion del enunciado, utiles.
- **T11** cuanta nota vive **despues de la primera frase** — re-puntuando con el juez, sin generar.
- **T12** `p50` y `p95` por categoria: la cola que el `latencia_p50` esconde (R163).

# Lo que este script NO puede medir, y lo dice

Los repartos de T10 son **proporciones sobre caracteres**, convertidas a tokens por regla de tres
con el total real de la fila. Eso es una aproximacion declarada, no un conteo de tokens: no hay
tokenizador del modelo en el entorno de la puerta. La etiqueta `metodo` de cada cifra lo dice, y una
cifra aproximada que se declara aproximada vale mas que una exacta que se inventa el metodo (R60).
"""

from __future__ import annotations

import importlib.util
import json
import re
import statistics
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VOLCADO = RAIZ / "examples" / "calidad-banco-v94.json"
BANCO = RAIZ / "examples" / "judge-tasks.json"
ANALISIS = RAIZ / "examples" / "calidad-banco-v94-analisis.json"
SALIDA_FORMATOS = RAIZ / "examples" / "formatos-v95.json"
SALIDA_COLA = RAIZ / "examples" / "latencia-cola-v95.json"
META_P50_MS = 1430.0

#: Palabras que no cuentan como repeticion del enunciado.
VACIAS = frozenset(
    [
        "a",
        "al",
        "algo",
        "como",
        "con",
        "de",
        "del",
        "el",
        "ella",
        "en",
        "es",
        "esa",
        "ese",
        "eso",
        "esta",
        "este",
        "esto",
        "ha",
        "hasta",
        "la",
        "las",
        "le",
        "lo",
        "los",
        "mas",
        "me",
        "mi",
        "no",
        "o",
        "para",
        "pero",
        "por",
        "que",
        "se",
        "si",
        "sin",
        "sobre",
        "son",
        "su",
        "sus",
        "te",
        "tu",
        "un",
        "una",
        "uno",
        "y",
        "ya",
        "the",
        "of",
        "to",
        "in",
        "is",
        "are",
        "and",
        "or",
        "for",
        "with",
        "that",
        "this",
        "be",
        "as",
        "at",
        "by",
        "it",
        "its",
    ]
)

#: Marcas de que una linea es codigo y no prosa.
MARCAS_CODIGO = ("{", "}", ";", "=", "def ", "fn ", "return", ">>>", "```", "    ")


def cargar_modulo(ruta: Path, nombre: str) -> object:
    """Carga un modulo con guiones en el nombre, que `import` no acepta."""
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def palabras(texto: str) -> list[str]:
    """Palabras significativas: minusculas, sin puntuacion, sin vacias y de 4 letras o mas."""
    return [
        p
        for p in re.findall(r"[0-9a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]+", texto.lower())
        if len(p) >= 4 and p not in VACIAS
    ]


def bloque_de_codigo(texto: str) -> tuple[str, str]:
    """Devuelve `(codigo, resto)` separando las vallas y las lineas que son codigo."""
    trozos_codigo: list[str] = []
    resto: list[str] = []
    dentro = False
    for linea in texto.splitlines():
        if linea.strip().startswith("```"):
            dentro = not dentro
            trozos_codigo.append(linea)
            continue
        if dentro or (linea.strip() and any(marca in linea for marca in MARCAS_CODIGO)):
            trozos_codigo.append(linea)
        else:
            resto.append(linea)
    return "\n".join(trozos_codigo), "\n".join(resto)


def repeticion(texto: str, enunciado: str) -> int:
    """Caracteres de la respuesta que repiten palabras del enunciado."""
    del_enunciado = set(palabras(enunciado))
    if not del_enunciado:
        return 0
    return sum(len(p) for p in palabras(texto) if p in del_enunciado)


def preambulo(texto: str, referencia: str) -> int:
    """Caracteres antes de la primera linea que se parece a una respuesta.

    Se considera respuesta la primera linea que trae un digito, una marca de codigo o la primera
    palabra significativa de la referencia. Es una definicion operativa, no una verdad: se declara
    en el artefacto.
    """
    claves = set(palabras(referencia))
    for linea in texto.splitlines():
        limpia = linea.strip()
        if not limpia:
            continue
        if any(c.isdigit() for c in limpia) or any(m in linea for m in MARCAS_CODIGO):
            return len(texto) - len(texto.split(linea, 1)[-1]) - len(linea)
        if set(palabras(limpia)) & claves:
            return len(texto) - len(texto.split(linea, 1)[-1]) - len(linea)
    return 0


def primeras_frases(texto: str, cuantas: int) -> str:
    """Las primeras `cuantas` frases del texto, cortando por `.`, `?`, `!` y salto de linea."""
    piezas = re.split(r"(?<=[.?!])\s+|\n+", texto.strip())
    return " ".join(p for p in piezas[:cuantas] if p).strip()


def percentil(valores: list[float], q: float) -> float:
    """Percentil por interpolacion lineal; con n=20 y q=0,95 no se usa el maximo a pelo."""
    ordenados = sorted(valores)
    if not ordenados:
        return 0.0
    posicion = (len(ordenados) - 1) * q
    base = int(posicion)
    resto = posicion - base
    if base + 1 < len(ordenados):
        return ordenados[base] + resto * (ordenados[base + 1] - ordenados[base])
    return ordenados[base]


def tokens_por_categoria(
    filas: list[dict], tareas: dict[str, dict], juez: object
) -> tuple[dict[str, dict], dict[str, dict]]:
    """T9 y T10: tokens por categoria y su reparto dentro de la respuesta.

    Devuelve `(tabla, acumulados)`: la tabla publicable y los acumulados crudos que T11 y T12
    necesitan para no recorrer los datos dos veces (dos recorridos son dos oportunidades de que dos
    cifras del mismo artefacto no coincidan).
    """
    por_categoria: dict[str, dict] = {}
    desglose: dict[str, dict] = {}
    for fila in filas:
        tarea = tareas[str(fila["tarea"])]
        categoria = str(tarea.get("categoria") or tarea.get("category"))
        texto = str(fila["texto"])
        tokens = float(fila["tokens"])
        caracteres = max(len(texto), 1)
        codigo, resto = bloque_de_codigo(texto)
        chars_repetidos = repeticion(resto, str(tarea.get("enunciado") or ""))
        chars_preambulo = preambulo(resto, str(tarea["referencia"]))

        acumulado = por_categoria.setdefault(
            categoria,
            {
                "n": 0,
                "tokens": 0.0,
                "notas": [],
                "latencias": [],
                "chars": 0,
                "chars_codigo": 0,
                "chars_repeticion": 0,
                "chars_preambulo": 0,
            },
        )
        acumulado["n"] += 1
        acumulado["tokens"] += tokens
        acumulado["latencias"].append(float(fila["latencia_ms"]))
        acumulado["chars"] += caracteres
        acumulado["chars_codigo"] += len(codigo)
        acumulado["chars_repeticion"] += chars_repetidos
        acumulado["chars_preambulo"] += chars_preambulo

        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=texto,
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        acumulado["notas"].append(veredicto.nota)
        desglose[str(fila["tarea"])] = {
            "categoria": categoria,
            "nota": veredicto.nota,
            "tokens": tokens,
            "chars": caracteres,
            "chars_codigo": len(codigo),
            "chars_repeticion": chars_repetidos,
            "chars_preambulo": chars_preambulo,
        }

    total_tokens = sum(v["tokens"] for v in por_categoria.values())
    tabla: dict[str, dict] = {}
    for categoria, v in sorted(por_categoria.items()):
        nota_media = statistics.fmean(v["notas"])
        chars = max(v["chars"], 1)
        tabla[categoria] = {
            "n": v["n"],
            "tokens_totales": round(v["tokens"], 1),
            "cuota_del_gasto": round(v["tokens"] / total_tokens, 4),
            "tokens_media": round(v["tokens"] / v["n"], 2),
            "nota": round(nota_media, 4),
            "nota_por_token": round(nota_media / (v["tokens"] / v["n"]), 5),
            "tokens_de_codigo": round(v["tokens"] * v["chars_codigo"] / chars, 1),
            "tokens_de_repeticion": round(v["tokens"] * v["chars_repeticion"] / chars, 1),
            "tokens_de_preambulo": round(v["tokens"] * v["chars_preambulo"] / chars, 1),
            "tokens_utiles": round(
                v["tokens"]
                * max(chars - v["chars_codigo"] - v["chars_repeticion"] - v["chars_preambulo"], 0)
                / chars,
                1,
            ),
        }
    return tabla, desglose


def nota_por_ventanas(filas: list[dict], tareas: dict[str, dict], juez: object) -> dict[str, dict]:
    """T11: cuanta nota vive despues de la primera frase. Re-puntua con el juez, no genera."""
    ventanas: dict[str, dict] = {}
    for cuantas, etiqueta in ((1, "una_frase"), (2, "dos_frases"), (0, "completa")):
        notas = []
        for fila in filas:
            tarea = tareas[str(fila["tarea"])]
            texto = str(fila["texto"])
            recortado = texto if cuantas == 0 else primeras_frases(texto, cuantas)
            veredicto = juez.puntuar_una(
                tarea=str(fila["tarea"]),
                respuesta=recortado,
                referencia=str(tarea["referencia"]),
                keywords=list(tarea["keywords"]),
            )
            notas.append(veredicto.nota)
        ventanas[etiqueta] = {"nota": round(statistics.fmean(notas), 4), "n": len(notas)}
    return ventanas


def cola_de_latencia(por_categoria: dict[str, dict]) -> dict[str, dict]:
    """T12: `p50` y `p95` por categoria. La cola que el item `latencia_p50` no cobra (R163)."""
    cola: dict[str, dict] = {}
    for categoria, v in sorted(por_categoria.items()):
        p50 = statistics.median(v["latencias"])
        p95 = percentil(v["latencias"], 0.95)
        cola[categoria] = {
            "n": len(v["latencias"]),
            "p50": round(p50, 1),
            "p95": round(p95, 1),
            "meta": META_P50_MS,
            "ratio": round(p95 / META_P50_MS, 2),
            "etiqueta": "no_cobrado_por_el_item" if p95 > META_P50_MS else "bajo_la_meta",
        }
    return cola


def main() -> int:
    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))
    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    analisis = json.loads(ANALISIS.read_text(encoding="utf-8"))

    tareas = {str(t["id"]): t for t in banco["tareas"]}
    filas = [f for f in volcado["generaciones"] if f["configuracion"] == "con_instruccion"]
    print(f"filas del brazo con_instruccion: {len(filas)}")

    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()

    tabla, _desglose = tokens_por_categoria(filas, tareas, juez)
    total_tokens = sum(v["tokens_totales"] for v in tabla.values())
    dos_caras = ("codigo", "depuracion")
    cuota_dos = sum(tabla[c]["tokens_totales"] for c in dos_caras) / total_tokens
    por_categoria = {
        categoria: {"latencias": []}  # se rellena desde el volcado en el bucle de T12
        for categoria in tabla
    }
    for fila in filas:
        tarea = tareas[str(fila["tarea"])]
        categoria = str(tarea.get("categoria") or tarea.get("category"))
        por_categoria[categoria]["latencias"].append(float(fila["latencia_ms"]))
    print(f"tokens totales: {total_tokens:.1f}  · cuota codigo+depuracion: {cuota_dos:.4f}")
    for categoria, fila in tabla.items():
        print(
            f"  {categoria:18s} n={fila['n']:3d} tok/tarea={fila['tokens_media']:7.2f} "
            f"nota={fila['nota']:.4f} nota/token={fila['nota_por_token']:.5f} "
            f"cuota={fila['cuota_del_gasto']:.4f}"
        )

    ventanas = nota_por_ventanas(filas, tareas, juez)
    despues_de_la_primera = ventanas["completa"]["nota"] - ventanas["una_frase"]["nota"]
    print(
        f"nota con una frase {ventanas['una_frase']['nota']:.4f} · dos "
        f"{ventanas['dos_frases']['nota']:.4f} · completa {ventanas['completa']['nota']:.4f} "
        f"· despues de la primera: {despues_de_la_primera:+.4f}"
    )

    cola = cola_de_latencia(por_categoria)
    for categoria, fila in cola.items():
        print(
            f"  cola {categoria:18s} p50={fila['p50']:8.1f} p95={fila['p95']:8.1f} "
            f"ratio={fila['ratio']:.2f} {fila['etiqueta']}"
        )

    # ---------------------------------------------------------------- escritura
    formatos = {
        "ronda": 95,
        "generado_por": "scripts/analiza-tokens-v95.py",
        "generaciones_gastadas": 0,
        "fuente": "examples/calidad-banco-v94.json (280 respuestas del contrato v94)",
        "metodo_de_los_repartos": (
            "proporcion sobre caracteres convertida a tokens por regla de tres con el total real "
            "de cada fila. NO es un conteo de tokens: no hay tokenizador del modelo en la puerta. "
            "Se declara aproximado (R60)."
        ),
        "definicion_de_preambulo": (
            "caracteres antes de la primera linea que trae un digito, una marca de codigo o la "
            "primera palabra significativa de la referencia"
        ),
        "total_de_tokens": round(total_tokens, 1),
        "cuota_de_codigo_y_depuracion": round(cuota_dos, 4),
        "por_categoria": tabla,
        "despues_de_la_primera_frase": {
            "una_frase": ventanas["una_frase"],
            "dos_frases": ventanas["dos_frases"],
            "completa": ventanas["completa"],
            "nota_despues_de_la_primera": round(despues_de_la_primera, 4),
            "lectura": (
                "el resto del texto es coste puro"
                if despues_de_la_primera < 0.02
                else "el resto del texto aporta nota y no es coste puro"
            ),
        },
        "cola_de_latencia": cola,
        "predicciones": {
            "P1": {
                "enunciado": "codigo + depuracion suman >= 70 % de los tokens",
                "medido": round(cuota_dos, 4),
                "criterio_de_falsacion": "< 0,60",
                "veredicto": "cumplida" if cuota_dos >= 0.70 else "falsada",
            }
        },
    }
    SALIDA_FORMATOS.write_text(
        json.dumps(formatos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    SALIDA_COLA.write_text(
        json.dumps(
            {
                "ronda": 95,
                "regla": "R163",
                "que_mide_el_item": "latencia_p50 · mide el percentil 50 y esta saturado en 1,0000",
                "que_publica_este_artefacto": "p50 y p95 por categoria, con la cola etiquetada",
                "meta_ms": META_P50_MS,
                "por_categoria": cola,
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print()
    print(f"escrito {SALIDA_FORMATOS.relative_to(RAIZ)} y {SALIDA_COLA.relative_to(RAIZ)}")
    print(
        "el analisis de la ronda 94 dice "
        f"{analisis['brazos']['con_instruccion']['tokens_media']} tok"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
