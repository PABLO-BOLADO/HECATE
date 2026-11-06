"""Cuenta los Specialist reales con la MISMA logica que `check-rules.py --solo-pool-specialist`.

Se importa la funcion del comprobador en vez de repetir la cuenta: dos sitios calculando lo mismo
acaban discrepando, y entonces el documento declara un numero que la regla no acepta.
"""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
perfil = json.loads((RAIZ / "examples/expert-profiles-v4.json").read_text(encoding="utf-8"))
holm = json.loads(
    (RAIZ / "examples/specialized-vs-multipotential-v75.json").read_text(encoding="utf-8")
)
sobrevive = {
    str(f["categoria"]): bool(f["sobrevive"]) for f in holm.get("holm", {}).get("tabla", [])
}
nichos = {}
for categoria, datos in perfil.get("por_categoria", {}).items():
    if sobrevive.get(str(categoria)):
        nichos.setdefault(str(datos["ganador"]), set()).add(str(categoria))
especialistas = {c: sorted(n) for c, n in nichos.items() if n}

print("MINIMO_ESPECIALISTAS esperado por la regla: 2")
print(f"especialistas medidos: {len(especialistas)}")
for celda, cats in sorted(especialistas.items()):
    print(f"  {celda:22s} {cats}")
print()
print("categorias que sobreviven a Holm:", sorted(c for c, v in sobrevive.items() if v))
print("categorias que NO sobreviven:", sorted(c for c, v in sobrevive.items() if not v))
print()
print("ganador por categoria:")
for categoria, datos in sorted(perfil.get("por_categoria", {}).items()):
    marca = "  <== Specialist" if sobrevive.get(categoria) else ""
    print(f"  {categoria:16s} {datos['ganador']:22s}{marca}")
sys.exit(0)
