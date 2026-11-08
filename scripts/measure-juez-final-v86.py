"""R111 · El juez detecta la respuesta final: cobertura y regresiones.

# La metrica, con su suelo declarado

No basta con decir «detecta mejor». Se miden tres cosas y las tres tienen que salir bien:

1. **Cobertura**: de las respuestas donde el dato correcto esta en el texto pero NO al final
   (15 medidas), cuantas recupera el detector nuevo. Es el techo del arreglo.
2. **Regresiones**: de las respuestas donde el ultimo numero SI era el correcto (140 medidas),
   cuantas estropea el detector. Si estropea mas de las que arregla, el arreglo es un intercambio.
3. **Falsos positivos**: casos donde el detector declara correcta una respuesta que afirma un
   numero distinto del de la referencia. El arreglo ingenuo («aceptar cualquier numero») fabricaba
   uno; este no debe fabricar ninguno.

La cifra que publica R111 es `1 - (regresiones + falsos) / total`: el porcentaje de respuestas
numericas cuyo veredicto es correcto. El umbral es 80 %.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path("C:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime.task_judge_components import correccion as co  # noqa: E402

tareas, respuestas = _med.cargar()
pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
notas = {c: float(n) for c, n in pool["notas_por_celda"].items()}
mejores = sorted(notas, key=lambda c: -notas[c])
BANCOS = ("ciego-1-v82.json", "ciego-2-v82.json")

total = 0
recuperables = 0
recuperadas = 0
correctas_de_antes = 0
regresiones = 0
falsos_positivos = 0
detalle: list[dict[str, object]] = []

for nombre in BANCOS:
    banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
    for ident in banco["ids"]:
        original = tareas[ident]
        referencia = original.get("referencia")
        if referencia is None or not co.referencia_es_numero(str(referencia)):
            continue
        correcto = co.numeros_de(str(referencia))[0]
        for celda in mejores:
            if celda not in respuestas.get(ident, {}):
                continue
            texto = str(respuestas[ident][celda]["respuesta"])
            nums = co.numeros_de(texto)
            if not nums:
                continue
            total += 1
            ultimo = nums[-1]
            detectado = co.respuesta_final(texto)
            ultimo_ok = ultimo == correcto
            detectado_ok = detectado == correcto

            if ultimo_ok:
                correctas_de_antes += 1
                if not detectado_ok:
                    regresiones += 1
                    detalle.append(
                        {
                            "tarea": ident,
                            "celda": celda,
                            "tipo": "regresion",
                            "correcto": correcto,
                            "detectado": detectado,
                            "respuesta": texto[:120],
                        }
                    )
            elif correcto in nums:
                recuperables += 1
                if detectado_ok:
                    recuperadas += 1
                else:
                    detalle.append(
                        {
                            "tarea": ident,
                            "celda": celda,
                            "tipo": "no recuperada",
                            "correcto": correcto,
                            "detectado": detectado,
                            "respuesta": texto[:120],
                        }
                    )
            # Falso positivo: el detector dice que la respuesta final es la correcta, pero el texto
            # afirma otra cosa de forma explicita.
            if detectado_ok and not ultimo_ok:
                afirmados = [
                    m.group(1).replace(",", ".")
                    for m in co._AFIRMADO.finditer(co.plano_con_signos(texto))  # noqa: SLF001
                ]
                if afirmados and afirmados[-1] != correcto:
                    falsos_positivos += 1

correctas = total - regresiones - (recuperables - recuperadas) - falsos_positivos
porcentaje = correctas / total * 100 if total else 0.0

print("=" * 96)
print("R111 · DETECCION DE LA RESPUESTA FINAL")
print("=" * 96)
print(f"  respuestas con referencia numerica          {total:>5}")
print(f"  el ultimo numero ya era el correcto         {correctas_de_antes:>5}")
print(f"  el dato esta en el texto pero no al final   {recuperables:>5}")
print(
    f"  RECUPERADAS por el detector nuevo           {recuperadas:>5}"
    f"   ({recuperadas / recuperables * 100 if recuperables else 0:.1f} % del techo)"
)
print(f"  REGRESIONES (antes bien, ahora mal)         {regresiones:>5}")
print(f"  FALSOS POSITIVOS fabricados                 {falsos_positivos:>5}")
print()
print(f"  veredicto correcto: {correctas} de {total} = {porcentaje:.2f} %")
print(f"  umbral R111: 80 %  ->  {'CUMPLE' if porcentaje >= 80 else 'NO CUMPLE'}")

for d in detalle[:8]:
    print(
        f"    {d['tipo']:<16}{d['tarea']:<6}{d['celda']:<18}"
        f"correcto={d['correcto']} detectado={d['detectado']}"
    )
    print(f"      {d['respuesta']}")

artefacto = {
    "generado_por": "scripts/measure-juez-final-v86.py",
    "reglas": ["R111"],
    "fecha": "2026-11-09",
    "banco": "ciego-1-v82.json + ciego-2-v82.json (bancos sellados)",
    "respuestas_numericas": total,
    "ultimo_numero_ya_correcto": correctas_de_antes,
    "recuperables": recuperables,
    "recuperadas": recuperadas,
    "recuperacion_porcentaje": round(recuperadas / recuperables * 100, 2) if recuperables else 0.0,
    "regresiones": regresiones,
    "falsos_positivos": falsos_positivos,
    "veredicto_correcto": correctas,
    "porcentaje": round(porcentaje, 2),
    "umbral": 80.0,
    "cumple": porcentaje >= 80.0,
    "casos": detalle,
}
(EJEMPLOS / "juez-final-v86.json").write_text(
    json.dumps(artefacto, ensure_ascii=False, indent=4) + "\n", encoding="utf-8"
)
print("\nescrito examples/juez-final-v86.json")
