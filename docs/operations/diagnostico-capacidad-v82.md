# Diagnóstico del eje capacidad · T44

> **Qué decide este documento.** Si el eje no manifiesta, cuál de los tres cuellos lo limita y qué
> haría falta para moverlo. Las cifras salen de `examples/ejes-ciegos-v82.json`; no hay ninguna
> escrita a mano.

## 1 · La cifra

| banco | estado | control |
| --- | ---: | --- |
| ciego 1 (80 tareas) | **0.4444** | `efecto real` |
| ciego 2 (60 tareas) | **0.5714** | el mismo, sobre el banco 1 |
| **nivel** | **`manifiesta parcial`** | |

## 2 · El cuello

**JUEZ + AGREGACION.**

El eje mide donde las dos arquitecturas **difieren**. El tejido gana 4 y pierde 5 en el banco grande. El juez de tres componentes puntua correccion, razonamiento y calibracion, pero **no distingue una respuesta correcta de una respuesta con la que las celulas estan de acuerdo**: cuando tres celulas debiles coinciden en un error, la consistencia refuerza el error.

## 3 · El dato que lo señala

En el banco 1, de las 71 tareas no discriminantes, **37 las resuelven las dos** y el resto se reparte. El tejido solo gana cuando **una** celula del pool tiene el nicho y las otras dos no arrastran la mayoria hacia su respuesta.

## 4 · Qué lo movería

Composicion por categoria en vez de voto plano: preguntar primero al `Specialist` del nicho y usar el consenso solo como desempate. Misma palanca que el cuello de cobertura.

**Coste**: 10 h de composicion + 10 h de remedicion.

No se puede prometer cuanto. Lo que si se puede decir: el techo del eje **no** es 1,0 mientras el pool tenga una sola celula con nicho, porque no hay segunda opinion informada que consultar.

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
