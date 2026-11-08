# Diagnóstico del eje versatilidad · T44

> **Qué decide este documento.** Si el eje no manifiesta, cuál de los tres cuellos lo limita y qué
> haría falta para moverlo. Las cifras salen de `examples/ejes-ciegos-v82.json`; no hay ninguna
> escrita a mano.

## 1 · La cifra

| banco | estado | control |
| --- | ---: | --- |
| ciego 1 (80 tareas) | **0.0000** | `fragil` |
| ciego 2 (60 tareas) | **0.0000** | el mismo, sobre el banco 1 |
| **nivel** | **`no manifiesta`** | |

## 2 · El cuello

**POOL.**

**0 de 2 categorias ganadas**, y el tejido pierde en las **siete** categorias donde se compara. Con un solo `Specialist` con nicho, el tejido no contiene ninguna celula que no este ya en el pool: **no hay ventaja por suma que manifestar**, solo el coste de la coordinacion.

## 3 · El dato que lo señala

Las siete categorias, tejido contra mejor celula: matematicas 0,7903 vs 0,8452; codigo 0,7235 vs 0,8044; creatividad 0,3382 vs 0,4126; uso_herramientas 0,6538 vs 0,7004; conocimiento 0,6225 vs 0,6858; razonamiento 0,6187 vs 0,6721; depuracion 0,5622 vs 0,6785. **Siete de siete por debajo.**

## 4 · Qué lo movería

Segundo `Specialist` con nicho distinto (R85). Mientras el pool tenga uno, este eje **no puede** moverse: no es un problema de medicion, es que falta el recurso.

**Coste**: 16 h (8 h de seleccion de nicho y modelo, 8 h de activacion y medicion).

Es el unico eje donde la causa es **estructural y conocida de antemano**. Y el unico que puede duplicarse sin tocar la coordinacion.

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
