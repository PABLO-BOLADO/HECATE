# Eje 2 · cobertura por unidad de cómputo

> **Cifra:** tejido **10,483** tareas por 1 000 tokens; router **10,898**. Razón **1,04×**.
> Nivel: **`manifiesta parcial`**.
>
> Fuente: `examples/manifestacion-v81.json` → `ejes.cobertura_coste` · R79.
> Cuello: **coste del consenso**.

## 1 · Qué mide, y con qué denominador

Tareas **resueltas** divididas por **todos** los tokens gastados:

$$\text{cobertura} = \frac{\text{tareas resueltas}}{\text{tokens de TODAS las tareas}} \times 1000$$

> **El denominador es el cómputo total, no el de las tareas resueltas.** Es la lección más cara de la
> ronda 80: dividir por el cómputo de las **resueltas** da «el tejido gana» (43,80 vs 104,08) con un
> denominador que excluye precisamente el trabajo que no rindió. El denominador se declara **en el ADR
> antes de medir** (R79).

## 2 · Las cifras

| | tejido | router |
| --- | ---: | ---: |
| tareas resueltas | **51** | **59** |
| tokens | **4 865** | **5 414** |
| tareas por 1 000 tokens | **10,483** | **10,898** |
| razón | | **1,04×** a favor del router |

## 3 · Lo que cambió respecto a la ronda 80

| | ronda 80 | ronda 81 |
| --- | ---: | ---: |
| razón router/tejido | **7,87×** | **1,04×** |

De **7,87×** a **1,04×**. El tejido pasó de cubrir una séptima parte por token a cubrir el **96 %**.

**Eso no es que el tejido haya mejorado siete veces**: es que la ronda 80 medía con el bus fuera del
camino y con un juez de una componente, y gastaba tokens en cosas que no llegaban a la respuesta. El
cambio de instrumento y el cambio de máquina van juntos, y se declaran juntos.

## 4 · El cuello, con nombre

> *«coste del consenso: consultar tres células cuesta cerca de tres veces y el tejido resuelve casi
> lo mismo»*

- El tejido resuelve **51** tareas y el router **59**.
- El tejido gasta **4 865** tokens y el router **5 414**.

El tejido gasta **menos** tokens —porque su recorte de prompt es más agresivo— y resuelve **menos**.
La razón queda casi en paridad, y el eje **no gana**.

**Lo que falta:** que las 3 células consultadas produzcan una respuesta que valga los tokens. Hoy el
consenso elige una de las tres y descarta las otras dos: se paga la consulta y no se usa el material.

## 5 · La trampa que este eje evita, y cómo

El cociente tiene dos denominadores posibles:

| denominador | tejido | router | lectura |
| --- | ---: | ---: | --- |
| tokens de las resueltas | 43,80 | 104,08 | «el tejido gana» ❌ |
| **tokens de todas** | **10,483** | **10,898** | «el router gana 1,04×» ✅ |

El primero excluye del denominador justo las tareas donde el tejido gastó y no resolvió. Elegirlo
después de ver el numerador da la respuesta contraria, y ya pasó una vez en este proyecto.

**La defensa no es acordarse: es declarar el denominador en el ADR antes de medir.** R79.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-manifestacion-v81.py
jq '.ejes.cobertura_coste' examples/manifestacion-v81.json
```
