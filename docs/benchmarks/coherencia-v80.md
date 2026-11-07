# Coherencia · cuánto del cómputo del pool se aprovecha

- **Fecha:** 2026-11-07
- **Tickets:** T45–T46
- **Reglas:** R80 · [ADR 0109](../adr/0109-holistic-intelligence.md)
- **Reproducir:** `python scripts/measure-holistic-intelligence.py`
- **Datos:** `examples/holistic-v80.json`, `examples/cellbus-latencia.json`

## 1 · La fórmula, y por qué es la correcta

$$\text{coherencia} = \frac{\text{cómputo utilizado}}{\text{cómputo disponible}}
= \frac{\text{tokens de las células que contribuyeron}}{\text{tokens de las células que existen}}$$

**No es una nota.** Es la fracción del pool que el sistema **usa**. Un tejido con 6 células que
consulta una tiene coherencia `1/6`, y esa cifra no la puede mejorar ningún juez: es aritmética.

**Los dos umbrales, y qué separa cada uno:**

| umbral | significado |
| ---: | --- |
| **0,3** | por debajo, el sistema **no manifiesta su suma: es un router** |
| **0,5** | a partir de aquí, **manifiesta** aprovechamiento |

Entre 0,3 y 0,5 es `manifiesta parcial`: usa más de una célula y menos de la mitad del pool.

## 2 · Las tres cifras, en orden de aparición

| configuración | células consultadas | de disponibles | **coherencia** | lectura |
| --- | ---: | ---: | ---: | --- |
| router (`ingress`) | 1 | 6 | **0,1667** | **por debajo de 0,3: es un router** |
| composición (ronda 79) | 2 | 6 | **0,3333** | entre los dos umbrales: parcial |
| consenso (capa 4 de R77) | 3 | 6 | **0,5000** | **en el umbral: manifiesta** |

**Las tres medidas están sobre el mismo pool de 6 células.** Lo único que cambia es cuántas se
consultan, que es exactamente lo que esta ronda construye.

## 3 · El hallazgo, en una línea

> **La coherencia es el único eje que manifiesta, y manifiesta por construcción, no por acierto.**

El consenso **no puede** votar con una célula: necesita al menos dos votos para que la ponderación
signifique algo, y el `CellBus` de R77 consulta tres. Subir de 0,1667 a 0,5 no es una mejora de
calidad; es que por primera vez **hay tejido que medir**.

## 4 · Lo que la coherencia **no** dice

**No dice que usar más células sea mejor.** De hecho, en esta misma ronda, consultar tres cuesta 3,19×
y resuelve 0,41× las tareas (eje de cobertura). **Coherencia alta con cobertura baja es un sistema
que gasta mucho para elegir mal.**

Y eso es exactamente lo que hay que publicar: el eje de coherencia manifiesta y los ejes de resultado
no. Un sistema que aprovecha su pool pero elige peor que un router es un sistema **con tejido y sin
criterio**, y ese es el cuello que la ronda 81 tiene que atacar.

## 5 · Cómo se mide en el binario, no solo en el arnés

`Pizarra::coherencia(&["a"])` devuelve `1/3` con tres células y `Pizarra::coherencia(&["a","b"])`
devuelve `2/3`. Los tests `la_coherencia_es_el_cociente_y_no_una_nota` y
`sin_computo_no_hay_coherencia_y_no_se_publica_cero` lo sujetan, y el segundo es el importante: **sin
denominador no se publica un cero**, se publica `None`. Un cero fingiría una medición que no se hizo.
