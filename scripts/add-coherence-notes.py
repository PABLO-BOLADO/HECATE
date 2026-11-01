#!/usr/bin/env python3
"""Anade la nota de coherencia a los documentos que citan cifras superadas por el ADR 0035.

# Que problema resuelve

Los documentos de los releases v3.6.0 a v3.9.0 citan cifras que el juez nuevo ha invalidado:

- **cobertura +17 tareas** -> el juez nuevo da **+3** (`emergence-four-metrics-v4.md`)
- **margen +0,1240** -> el margen real es **+0,0509** (`policy-confidence-intervals-v2.md`)
- **celula debil `smollm2-135m`** -> con el juez nuevo **ninguna celula es debil**
- **NCM 2,666 bits/byte** -> sobre el manifiesto congelado son **2,720**

Sin un pase de coherencia, un lector nuevo encuentra dos verdades distintas segun el fichero y elige
la primera que lee. **No se borra la cifra vieja**: se marca como superada, que es lo que se hizo
con los pesos `0,55*longitud + 0,45*cobertura` del ADR 0033.

# Como decide

El script es idempotente. Para cada `.md` de `docs/`:

1. Si ya tiene la marca `> **Nota de coherencia (v3.9.0)**`, no se toca (ya esta hecho, o se hizo a
   mano con mejor criterio).
2. Si cita alguna de las cifras superadas, se inserta la nota justo despues del primer encabezado
   `# `, listando **solo las cifras que ese fichero cita de verdad**.

Uso:
    python scripts/add-coherence-notes.py            # informe, no escribe
    python scripts/add-coherence-notes.py --apply    # escribe
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MARCA = "> **Nota de coherencia (v3.9.0)**"

EXCLUIDOS: dict[str, str] = {
    "docs/adr/0033-judge-length-bias.md": "es la medicion del sesgo, no una victima de el",
    "docs/adr/0034-judge-choice.md": "es el ADR que elige el juez nuevo",
    "docs/adr/0035-diagnosis-revised.md": "es el ADR que revisa el diagnostico",
    "docs/adr/0036-organization-state.md": (
        "es el ADR que recoge el estado y explica la deriva; una nota que le diga que sus cifras "
        "estan superadas seria la misma frase que ya contiene"
    ),
    "docs/adr/README.md": "es el indice; una nota dentro de una tabla no se lee",
    "docs/benchmarks/emergence-four-metrics-v4.md": "publica la cifra corregida (+3)",
    "docs/benchmarks/emergence-four-metrics-v5.md": (
        "recalcula las cuatro metricas con el juez nuevo y las mete en el arnes; sus cifras "
        "son las vigentes, no las superadas"
    ),
    "docs/benchmarks/inventions-ab-v38.md": (
        "publica el margen corregido (+0,0509) y la primera medicion de utility_matching; la "
        "nota le pediria que avisara de lo que el propio documento mide"
    ),
    "docs/benchmarks/ncm-surprise-router.md": (
        "re-mide las tres senales con el juez nuevo y publica las cifras vigentes; las del juez "
        "viejo aparecen solo como comparacion"
    ),
    "docs/benchmarks/stress-1000.md": (
        "mide la estabilidad del orden con el juez nuevo y no republica ninguna cifra superada"
    ),
    "docs/operations/prompt60-baseline.md": (
        "es el baseline del prompt 60: documenta el estado, no publica cifras nuevas que puedan "
        "quedar superadas"
    ),
    "docs/benchmarks/policy-confidence-intervals-v2.md": "publica el margen corregido (+0,0509)",
    "docs/benchmarks/fallback-final-v2.md": "publica el margen real del fallback",
    "docs/benchmarks/fallback-final-v3.md": (
        "re-mide el fallback con los dos jueces y publica las cifras ya corregidas (-6,0 % y "
        "-1,6 %); la nota le pediria que avisara de lo que el propio documento viene a decir"
    ),
    "docs/benchmarks/fallback-con-referencia.md": (
        "publica el +49,9 % medido con el juez nuevo, que no esta superado por nada"
    ),
    "docs/benchmarks/judge-length-bias.md": "es la medicion que origino la correccion",
    "docs/operations/prompt57-baseline.md": "documenta el movimiento del corpus, ya con avisos",
    "docs/operations/volume-verdict-v39.md": "cita las cifras corregidas, no las viejas",
    "docs/operations/real-progress.md": (
        "es el documento que publica el progreso real (37,6 %) y que corrige las tres premisas "
        "falsas: el margen de +0,0509 y la ausencia de celula debil. Cita el +0,1240 y el "
        "`smollm2-135m` solo para decir que estan superados; ponerle la nota seria pedirle que "
        "avisara de lo que el propio documento viene a corregir"
    ),
    "docs/vision.md": (
        "publica la tabla de la ontologia ya corregida: dice que la celula debil **si aporta** "
        "(gana 5 tareas de 140) y que la redundancia es 5 de 6, que son las cifras vigentes. El "
        "patron se dispara por la frase «celula debil» y no por una cifra superada: la nota le "
        "pediria que avisara de lo que el propio documento viene a afirmar"
    ),
}
"""Documentos que **publican** la corrección y por tanto no deben advertir de ella.

Ponerle a `emergence-four-metrics-v4.md` una nota que diga «tus cifras están superadas, ver
`emergence-four-metrics-v4.md`» sería autorreferente y absurdo. Se excluyen con el motivo escrito
para que la lista no parezca un descuido.
"""

# Cada entrada: (patron que detecta la cifra en el texto, linea que se anade a la nota).
# Los patrones son deliberadamente estrechos: buscar "+17" a secas marcaria cualquier numero.
CIFRAS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"17 tareas|cobertura[^\n]{0,40}\+17|\+17 \(12,1"),
        (
            "- la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son "
            "**+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`."
        ),
    ),
    (
        re.compile(r"0,1240"),
        (
            "- el **margen de +0,1240** sobre la constante. El margen real es "
            "**+0,0509**, porque la constante correcta es `qwen2.5-3b` y no "
            "`llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`."
        ),
    ),
    (
        re.compile(r"c[ée]lula d[ée]bil"),
        (
            "- la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo "
            "**ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la "
            "peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`."
        ),
    ),
    (
        re.compile(r"2,666 bits"),
        (
            "- el **NCM de 2,666 bits/byte**. Sobre el manifiesto congelado son "
            "**2,720 bits/byte** (+22,2 % sobre bz2); ver "
            "`docs/benchmarks/ncm-entropy.md`."
        ),
    ),
)


def nota_para(texto: str, ruta: str) -> str | None:
    """Construye la nota para un documento, o `None` si no la necesita."""
    if ruta in EXCLUIDOS or MARCA in texto:
        return None
    aplicables = [linea for patron, linea in CIFRAS if patron.search(texto)]
    if not aplicables:
        return None
    # Cada línea lleva el prefijo `> `: sin él, la lista rompe el blockquote y la nota se renderiza
    # como texto suelto encima del documento, que es peor que no ponerla.
    cuerpo = "\n".join(f"> {linea}" for linea in aplicables)
    return (
        f"{MARCA}\n"
        "> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la\n"
        "> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de\n"
        "> 140 tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva tal como se\n"
        "> publicó** —no se borra— pero está superada en:\n"
        ">\n"
        f"{cuerpo}\n"
        f">\n> `{ruta}`\n"
    )


def insertar(texto: str, nota: str) -> str:
    """Inserta la nota después del primer encabezado `# `, o al principio si no hay."""
    coincidencia = re.search(r"^# .*$", texto, flags=re.MULTILINE)
    if coincidencia is None:
        return nota + "\n" + texto
    corte = coincidencia.end()
    return texto[:corte] + "\n\n" + nota + texto[corte:]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="escribe los cambios")
    argumentos = parser.parse_args()

    tocados: list[str] = []
    for ruta in sorted((RAIZ / "docs").rglob("*.md")):
        relativa = str(ruta.relative_to(RAIZ)).replace("\\", "/")
        texto = ruta.read_text(encoding="utf-8")
        nota = nota_para(texto, relativa)
        if nota is None:
            continue
        tocados.append(relativa)
        print(f"{'aplicado' if argumentos.apply else 'pendiente'}: {relativa}")
        if argumentos.apply:
            ruta.write_text(insertar(texto, nota), encoding="utf-8")

    print(f"\n{len(tocados)} documento(s)")
    if not argumentos.apply and tocados:
        print("nada escrito; vuelve a ejecutar con --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
