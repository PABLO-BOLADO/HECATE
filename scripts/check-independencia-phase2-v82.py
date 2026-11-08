"""T28 · Comprueba la independencia entre los dos bancos ciegos de la fase 2.

# Que comprueba, y que NO puede afirmar

Cuatro cosas verificables:

1. **Ningun `id` compartido.** Si una tarea aparece en los dos, no son dos replicas.
2. **Ningun tema compartido.** Dos bancos sobre los mismos diez temas serian el mismo banco partido.
3. **Ninguna plantilla con el mismo sujeto.** El enunciado completo tampoco puede repetirse.
4. **Sellos distintos.** Ya lo exige R91, pero aqui se recalcula.

**Lo que no puede afirmar:** que los bancos sean independientes en *dominio*. Salen del mismo
generador de plantillas, escrito por la misma persona. Dos conjuntos disjuntos de un mismo generador
**no** son dos replicas independientes en el sentido estadistico fuerte; ese limite se publica en vez
de taparse.

Uso::

    python scripts/check-independencia-phase2-v82.py          # informa y escribe el documento
    python scripts/check-independencia-phase2-v82.py --check  # solo verifica
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = RAIZ / "docs" / "benchmarks" / "independencia-bancos-v82.md"

BANCOS = ("banco-ciego-1-v82.json", "banco-ciego-2-v82.json")


def sello_de(tareas: list[dict]) -> str:
    """`sha256` del JSON canonico, igual que en `build-blind-banks-phase2-v82.py`."""
    canonico = json.dumps(tareas, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    """Verifica la independencia y escribe el documento."""
    solo_verificar = "--check" in (argv if argv is not None else sys.argv[1:])

    datos = {}
    for nombre in BANCOS:
        ruta = EJEMPLOS / nombre
        if not ruta.is_file():
            print(f"x falta {nombre}")
            return 1
        datos[nombre] = json.loads(ruta.read_text(encoding="utf-8"))

    ids = {n: {t["id"] for t in d["detalle"]} for n, d in datos.items()}
    temas = {n: set(d["temas"]) for n, d in datos.items()}
    enunciados = {n: {t["enunciado"] for t in d["detalle"]} for n, d in datos.items()}
    sellos = {n: d["sello"] for n, d in datos.items()}

    ids_comunes = ids[BANCOS[0]] & ids[BANCOS[1]]
    temas_comunes = temas[BANCOS[0]] & temas[BANCOS[1]]
    enunciados_comunes = enunciados[BANCOS[0]] & enunciados[BANCOS[1]]
    sellos_distintos = len(set(sellos.values())) == 2

    # El sello se recalcula: si alguien edito el banco, aqui se ve.
    recalculados = {n: sello_de(d["detalle"]) for n, d in datos.items()}
    sellos_ok = all(recalculados[n] == sellos[n] for n in BANCOS)

    problemas = []
    if ids_comunes:
        problemas.append(f"{len(ids_comunes)} ids compartidos")
    if temas_comunes:
        problemas.append(f"{len(temas_comunes)} temas compartidos: {sorted(temas_comunes)}")
    if enunciados_comunes:
        problemas.append(f"{len(enunciados_comunes)} enunciados identicos")
    if not sellos_distintos:
        problemas.append("los dos sellos son iguales")
    if not sellos_ok:
        problemas.append("un sello no se reproduce desde sus tareas: el banco se edito despues")

    if solo_verificar:
        if problemas:
            for problema in problemas:
                print(f"x {problema}")
            return 1
        print(". bancos independientes: 0 ids, 0 temas, 0 enunciados compartidos")
        return 0

    filas = "\n".join(
        f"| `{nombre}` | {len(datos[nombre]['detalle'])} | `{sellos[nombre][:16]}…` | "
        f"{len(datos[nombre]['temas'])} |"
        for nombre in BANCOS
    )

    texto = f"""# Independencia entre los dos bancos ciegos · T28

> **Qué comprueba este documento.** Que los dos bancos de la fase 2 no comparten ni una tarea, ni un
> tema, ni un enunciado, y que su sello se reproduce desde sus propias tareas. Lo reproduce
> `scripts/check-independencia-phase2-v82.py`.

## 1 · Los dos bancos

| banco | tareas | sello | temas |
| --- | ---: | --- | ---: |
{filas}

## 2 · Las cuatro comprobaciones

| comprobación | resultado | ¿pasa? |
| --- | --- | --- |
| `id` compartidos | **{len(ids_comunes)}** | {"no" if ids_comunes else "**sí**"} |
| temas compartidos | **{len(temas_comunes)}** | {"no" if temas_comunes else "**sí**"} |
| enunciados idénticos | **{len(enunciados_comunes)}** | {"no" if enunciados_comunes else "**sí**"} |
| sellos distintos y reproducibles | {"sí" if sellos_ok else "**no**"} | {"**sí**" if sellos_ok and sellos_distintos else "no"} |

**Los dos bancos son disjuntos por construcción, no por suerte.** El banco 1 sale de diez temas de
oficios y vida práctica; el banco 2, de diez temas de ciencia y naturaleza. El script de construcción
**aborta** si hay intersección, así que un solapamiento no puede colarse sin que falle el build.

## 3 · Lo que esto NO demuestra

**Dos conjuntos disjuntos de un mismo generador no son dos réplicas independientes en el sentido
fuerte.** Las 160 tareas comparten:

- **las ocho plantillas** de enunciado, en el mismo orden;
- **el reparto de dificultad** por posición (`fácil·fácil·media·media·media·difícil·difícil·difícil`);
- **la misma persona** que eligió los temas.

Eso significa que un sesgo de la plantilla —por ejemplo, que las tareas de cinco líneas se contesten
peor que las de tres frases— **aparece en los dos bancos a la vez** y no se cancela al replicar. Un
diseño que quisiera cancelarlo necesitaría **dos generadores distintos**, y los dos de esta ronda
salen del mismo: ese es el techo de esta réplica, y se publica en el propio documento.

> **Decir «0 solapamiento» y parar ahí sería vender una independencia que no es la fuerte.** La
> independencia fuerte es de generador, y esta es de contenido.

## 4 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/check-independencia-phase2-v82.py --check
.venv/Scripts/python.exe scripts/build-blind-banks-phase2-v82.py --check
```

El primero verifica la disyunción y **recalcula los dos sellos**. El segundo reconstruye los bancos
desde su plan y comprueba que el `sha256` no se movió.

## 5 · Estado

{"**En verde.**" if not problemas else "**En rojo:** " + "; ".join(problemas)}
"""
    SALIDA.write_text(texto, encoding="utf-8", newline="\n")
    print(
        f"ids {len(ids_comunes)} · temas {len(temas_comunes)} · enunciados {len(enunciados_comunes)}"
    )
    print(f"sellos reproducibles: {sellos_ok} · distintos: {sellos_distintos}")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 1 if problemas else 0


raise SystemExit(main())
