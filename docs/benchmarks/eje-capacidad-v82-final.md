# El eje capacidad después de los dos ataques · T50

> **Resultado: el eje no sube.** Los dos ataques de la fase 4 se midieron y ninguno mueve la cifra en
> la dirección buena. Este documento publica **la cifra final** y por qué dos intentos razonables
> fallaron.

## 1 · La cifra, antes y después

| | capacidad banco 1 | capacidad banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **fase 3 · referencia** | 0,4444 (4 / 5) | 0,5714 (8 / 6) | — |
| **ataque 1 · composición por nicho** | *1,0000* → **inválida** | 0,5714 | **`artefacto`** |
| **ataque 2 · cascada adaptativa** | 0,5000 | 0,6154 | `fragil` (por coste) |

El `1,0000` del ataque 1 **no es una cifra de capacidad**: la regla elegía la misma célula que el
router, y por eso nunca perdía. Se publica tachado en lugar de omitido, porque omitirlo sería esconder
el intento.

## 2 · Los dos ataques, uno por uno

### Ataque 1 · composición por nicho — `artefacto`

| banco | A voto plano | B nicho | delta |
| --- | ---: | ---: | ---: |
| ciego 1 | 0,4444 (4 / 5) | *1,0000* (1 / 0) | +0,5556 **inválido** |
| ciego 2 | 0,5714 (8 / 6) | 0,5714 (8 / 6) | 0,0000 |

**`solo_router = 0` con `solo_tejido > 0` es la firma del oráculo.** Aquí no había oráculo, había
**identidad**: el `Specialist` de `codigo` y `matematicas` es `llama-3.2-3b`, que es también la célula
de mejor nota global y por tanto **la que el router elige**. Componer por nicho en esas dos categorías
—40 de las 80 tareas— es copiar al router.

Detalle en [`composicion-nicho-v82.md`](composicion-nicho-v82.md).

### Ataque 2 · cascada adaptativa — `fragil`

| banco | aciertos | tokens | cobertura |
| --- | --- | --- | --- |
| ciego 1 | 41 → **42** | 7 461 → **3 233** | 5,50 → **12,99** |
| ciego 2 | 17 → **15** | 5 598 → **2 572** | 3,04 → **5,83** |

**El ahorro es real y grande; el coste en aciertos también.** Detalle en [`cascada-v82.md`](cascada-v82.md).

## 3 · Lo que la cifra final dice, sin adornos

**El eje de capacidad sigue en `manifiesta parcial`** con la media de los dos bancos en **0,5079**:

$$\frac{0{,}4444 + 0{,}5714}{2} = 0{,}5079$$

Y **la cascada deja el eje en 0,5000 y 0,6154**, media **0,5577**, que es *peor* que la referencia en
términos de evidencia porque **el banco 2 sin consenso pierde 2 aciertos** y el banco 1 solo gana 1.

**Ningún ataque sube de nivel el eje.** Los dos se declaran con su medición, que es lo que R51 admite
para un ticket que no consigue su hipótesis: **`falsado`, con cifra**.

## 4 · Por qué fallaron los dos, en una frase

> **La coordinación no compone porque el pool no está especializado.** Componer por nicho exige un
> nicho que no sea el global —no lo hay—; y ahorrar consultas exige saber cuándo una célula acierta
> —no se sabe, porque la confianza declarada no distingue acertar de no acertar.

**Los dos fallos apuntan al mismo sitio: falta un `Specialist` con un nicho propio y falta calibración
por célula.** Eso es la ronda 83, con nombre y precio.

## 5 · Lo que sí se ganó

No todo es negativo, y decir lo contrario sería tan deshonesto como inflar el resultado:

| hallazgo | cifra |
| --- | --- |
| la cobertura por unidad de cómputo puede llegar a la del router | **12,99 contra 13,07** y **5,83 contra 5,83** |
| el coste de la coordinación, medido | **4 228 y 3 026 tokens** para **+1 y −2** aciertos |
| el pool no tiene un nicho que no sea el global | 2 `Specialist`, los dos en la mejor célula |
| la confianza declarada no filtra | **79 de 80** y **60 de 60** pasan el umbral de 0,50 |

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py        # la referencia
.venv/Scripts/python.exe scripts/measure-composicion-v82.py # el ataque 1
.venv/Scripts/python.exe scripts/measure-cascada-v82.py     # el ataque 2
```

## 7 · Lo que este documento no hace

- **No reintenta con otro umbral.** Elegir el umbral después de ver la cifra es el fraude que R46
  persigue.
- **No declara `artefacto` el eje.** El eje manifiesta: lo que no manifiesta es la mejora.
- **No cierra la línea.** R82.
