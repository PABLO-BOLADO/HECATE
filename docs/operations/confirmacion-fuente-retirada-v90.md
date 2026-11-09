# La confirmación del hallazgo, con su comando (T16)

- **Ronda**: 90 · **Fase**: 1 · **Regla**: R136, R137

La salida que sigue está pegada de una ejecución real. **No está resumida**: se recorta la
columna `fuente` para que quepa, y se dice cuál se recorta.

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json \
  | .venv/Scripts/python.exe -c "import json,sys;
      d=json.load(sys.stdin);
      [print(i['clave'], i['peso'], i['rondas_de_antiguedad'], i['fuente_retirada'])
       for i in d['items'] if i['fuente_retirada']]"
```

```
calidad_del_banco          peso 0.04  antig 33  retirada True
tokens_por_tarea           peso 0.03  antig 39  retirada True
latencia_p50               peso 0.06  antig 39  retirada True
acierto_del_banco          peso 0.02  antig 18  retirada True
calibracion                peso 0.04  antig 18  retirada True
cobertura_de_categorias    peso 0.02  antig 18  retirada True
robustez_en_dificil        peso 0.04  antig 18  retirada True
TOTAL 7 ítems, peso 0.25, margen +9.73
```

## Y la cabecera que lo declara, sin que nadie la lea

```bash
sed -n '1,8p' examples/policies-ab-v39.json
```

```json
{
  "generado_por": "scripts/measure-policies-ab.py",
  "juez": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
  "nota_sobre": "notas de examples/emergence-rescored.json",
  "tiempos_y_tokens": "generacion original de v3.6.0, NO repetida",
```

Y el segundo artefacto, que nadie había mirado:

```bash
.venv/Scripts/python.exe -c "import json; d=json.load(open('examples/intelligence-scaling.json'));
print(d['juez'])"
```

```
sentence-transformers/all-MiniLM-L6-v2
```

**El mismo instrumento retirado, en un segundo fichero, alimentando cuatro ítems más.** Ese es
el hallazgo que el enunciado no traía.
