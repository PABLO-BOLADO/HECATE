# Del tap a un adaptador: qué se mide y qué no

- **Fecha:** 2026-10-29 · **Versión:** 3.2.0
- **Código:** `python/hecate/telomerase/tap_adapter.py`
- **Tests:** `tests/python/test_tap_adapter.py` (22 casos)

## Qué se ha medido

Un tap sintético con la forma exacta que escribe `tap.rs` —26 líneas, de las cuales una está
partida a propósito y otra trae `quality_score: null`— pasado por el puente completo: filtrar por
umbral, codificar a tramas, entrenar con parada temprana.

| Magnitud | Valor |
| --- | --- |
| Líneas no vacías leídas | 26 |
| Líneas descartadas por JSON ilegible | 1 |
| Entradas interpretadas | 25 |
| Pares que pasan el umbral 0,6 | 24 |
| Pares descartados por no llegar a 2 tramas | 0 |
| Tramas usadas | 264 |
| Épocas ejecutadas | 22 (parada temprana; mejor en la 14) |
| Error de validación inicial | 0,280508 |
| Mejor error de validación | 0,025674 |
| Mejora relativa | **90,85 %** |
| Tiempo de reloj | 3,62 s |

La ejecución es determinista: el fragmento se inicializa con `seed=1103`, el LoRA con
`seed=99991` y `split_samples` no baraja a propósito. Repetirla da las mismas cifras.

## Cómo se reproduce

```python
from hecate.telomerase.tap_adapter import train_from_tap

informe = train_from_tap("tap.jsonl", "ncm-base", threshold=0.6)
print(informe.training.initial_validation, informe.training.best_validation)
```

## Qué demuestra

Que **el conducto funciona de extremo a extremo**: el texto que un nodo sirvió se convierte en
pares `(entradas, objetivo)` de la anchura que el fragmento espera, el adaptador entrena con
ellos y el error de validación baja un 90,85 % en datos que no vio. También demuestra las dos
cosas negativas que importan tanto como la positiva:

- Una línea partida del tap **no** se lleva por delante el fichero: 25 entradas sobreviven y la
  rota se cuenta aparte.
- Un `quality_score` ausente **no** cuenta como aprobado: es la respuesta honesta a un tap
  escrito con la puntuación apagada, y hace que `train_from_tap` se niegue a entrenar en vez de
  devolver un adaptador intacto con aspecto de entrenado.

## Qué **no** demuestra

1. **No es aprendizaje de preferencias.** `NcmTokenizer.text_to_frames` es un frontend de bytes:
   un byte por componente de la trama. Lo que el adaptador aprende es a predecir la trama
   siguiente del texto servido. Es una señal real, autosupervisada y verificable, y **no** es
   «aprender lo que al usuario le gustó». Confundir las dos cosas es el error que este apartado
   existe para impedir.

2. **No mide calidad de las respuestas del tap.** El 90,85 % es la mejora del adaptador sobre su
   propio error inicial, con el sustrato sintético. No dice nada sobre si las respuestas del tap
   eran buenas: el umbral de 0,6 filtra con `MockEvaluator`, que premia longitud y cobertura de
   palabras, no corrección. `docs/targets.md` §2.3 sigue abierto por eso.

3. **No produce deltas transferibles a un modelo real.** El sustrato es `NcmLayerFragment`, que
   se inicializa con una semilla y no tiene pesos preentrenados. Los deltas son correctos para
   ese fragmento y para ningún otro. Llevarlos a un modelo real exige el fragmento de ese modelo,
   que el repositorio no tiene.

4. **No valida el orden de comparación de notas.** `quality.rs` documenta que las puntuaciones
   sólo se comparan dentro del mismo prompt, y por eso el módulo ofrece dos filtros: el umbral
   absoluto que pide el ticket —un cedazo declaradamente grueso— y `preferred_pairs`, que compara
   dentro del grupo. Que el segundo respete el contrato está probado en los tests; que el primero
   sea el adecuado para un despliegue real no lo está.

## El número que falta

`frame_dim` y `d_model` tienen que coincidir y hoy coinciden **porque el fragmento se construye a
partir del tokenizador**, no porque exista una proyección entre los dos. Con un modelo real habría
que decidir qué capa produce las activaciones que el adaptador consume, y esa decisión no está
tomada. Es la misma deuda que `docs/adr/0020-ncm-decision.md` deja abierta, vista desde el otro
lado del conducto.
