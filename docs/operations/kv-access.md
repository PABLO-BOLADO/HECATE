# Acceso al KV cache

> Ticket 11 del prompt 56. Complementa `docs/operations/logit-access.md`.

## Por qué se quería el KV cache

El ticket 26 pide comprimir el KV cache con el NCM. Para comprimirlo hay que tenerlo, y la
API HTTP de `llama-server` no lo expone. Con `transformers` sí.

## Cómo se obtiene

`python/hecate/runtime/model_access.py`, dentro de `analizar()`:

```python
salida = modelo(**codificados, output_hidden_states=True, use_cache=True)
cache = salida.past_key_values
claves = tuple(capa.keys for capa in cache.layers)
valores = tuple(capa.values for capa in cache.layers)
```

Tres banderas son obligatorias y cada una resuelve una cosa:

- `use_cache=True` — sin ella no hay `past_key_values` que leer.
- `output_hidden_states=True` — sin ella no hay estados ocultos (ticket 29).
- `torch.no_grad()` — sin ella se construye el grafo de autograd y la memoria se dispara
  sin que nadie entrene nada.

## Forma y tamaño medidos

`Qwen/Qwen2.5-0.5B`, 65 tokens de entrada:

```text
capas de KV: 24
K capa 0:    (1, 2, 65, 64)      lote, cabezas, secuencia, dim de cabeza
V capa 0:    igual
KV total:    1,60 MB  →  24,0 KB por token
```

24 capas × 2 (K y V) × 2 cabezas × 64 dimensiones × 4 bytes = 24,0 KB por token. Coincide
con la cuenta a mano, que es la única forma de saber que no se está midiendo otra cosa.

Que el KV **crezca con el contexto** se prueba explícitamente: `"dos mas dos"` da una
secuencia más corta que `"dos mas dos " * 20`, y el test comprueba que la dimensión 2 de la
capa 0 crece en consecuencia.

## Lo que esto habilita y lo que no

**Habilita** el ticket 26: hay tensores reales sobre los que medir una relación de
compresión. Y habilita el 33 (compresión de contexto), que necesita exactamente esto.

**No habilita** todavía ninguna conclusión sobre cuánto se puede comprimir sin perder
calidad. Tener el dato no es tener el resultado; el 26 mide, y puede salir que no comprime.

## Un límite que hay que decir

El KV cache que se extrae es el de **una pasada sobre un prefijo**, no el de una generación
de varios turnos. Para simular una conversación larga hay que ir concatenando pasadas o
pedir al modelo que genere. `use_cache=True` en una sola llamada no da eso, y sería fácil
creer que sí.

## Relación con `liberar()`

El KV cache son tensores derivados del modelo, no del fichero de pesos. Soltar el modelo
suelta también la caché, pero **no devuelve la memoria al sistema en `float32`** — ver la
medición en `logit-access.md`: 58 MB recuperados de 2187. Para trabajar con varias células
hace falta `bfloat16` (residual +146 MB en vez de +2129 MB) o procesos separados.

## Cómo se comprueba

```bash
.venv/Scripts/python.exe -m pytest tests/python/test_model_access.py -q -k kv
```
