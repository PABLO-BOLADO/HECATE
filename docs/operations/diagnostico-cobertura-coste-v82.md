# Diagnóstico del eje cobertura/coste · T44

> **Qué decide este documento.** Si el eje no manifiesta, cuál de los tres cuellos lo limita y qué
> haría falta para moverlo. Las cifras salen de `examples/ejes-ciegos-v82.json`; no hay ninguna
> escrita a mano.

## 1 · La cifra

| banco | estado | control |
| --- | ---: | --- |
| ciego 1 (80 tareas) | **0.4205** | `efecto real` |
| ciego 2 (60 tareas) | **0.5207** | el mismo, sobre el banco 1 |
| **nivel** | **`no manifiesta`** | |

## 2 · El cuello

**COORDINACION.**

El tejido consulta **tres** celulas por tarea y el router consulta **una**. Si las tres contestan mas o menos lo mismo, el tejido paga el triple de tokens para el mismo numero de aciertos. El eje lo dice sin ambiguedad: 5,4952 tareas por 1000 tokens contra 13,0678 del router.

## 3 · El dato que lo señala

El tejido gasta **7461 tokens** donde el router gasta **3214** para resolver **41** contra **42** tareas. Un 132 % mas de computo para un acierto menos.

## 4 · Qué lo movería

Consulta adaptativa: preguntar a una celula, y solo consultar la segunda si la primera declara confianza por debajo del umbral. Es una cascada, y el proyecto ya tiene la maquinaria (ADR 0019).

**Coste**: 8 h de cascada + 6 h de remedicion.

Bajar el coste sin bajar los aciertos es la unica forma de mover este eje. Consultar menos cuando sobra es mas facil que acertar mas.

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
