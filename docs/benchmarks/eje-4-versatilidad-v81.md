# Eje 4 · versatilidad · 0 categorías de 2

> **Cifra:** **0** categorías ganadas de las **2** exigidas. El tejido **no supera** a la mejor célula
> en ninguna de las dos. Nivel: **`no manifiesta`**.
>
> Fuente: `examples/manifestacion-v81.json` → `ejes.versatilidad` · R81.
> Cuello: **el pool tiene dos `Specialist` y el tejido no los aprovecha**.

## 1 · Qué mide

Cuántas **categorías** gana el tejido a la mejor célula de cada categoría. R81 exige **2** para
declarar `manifiesta`, y exige que sea **victoria, no empate**.

## 2 · La tabla completa, las siete categorías

| categoría | tejido | mejor célula | Δ | ¿gana? |
| --- | ---: | ---: | ---: | --- |
| matemáticas | 0,6916 | **0,7788** | −0,0872 | no |
| código | 0,6364 | **0,7346** | −0,0982 | no |
| conocimiento | 0,6050 | **0,6280** | −0,0230 | no |
| creatividad | 0,3508 | **0,3579** | −0,0071 | no |
| razonamiento | 0,5314 | **0,5650** | −0,0336 | no |
| depuración | **0,6298** | 0,6109 | **+0,0189** | **sí** |
| uso de herramientas | 0,5881 | **0,6488** | −0,0607 | no |

**Gana 1 de 7.** Y la que gana —depuración— **no es una de las dos exigidas**.

## 3 · Las dos exigidas, y las dos que gana

R81 exige ganar **categorías y formatos**, con el 50 % como umbral: **2 de 4** no es `manifiesta`.
Aquí la cifra es **0 de 2 exigidas**.

Que gane depuración por 0,0189 **no la salva**:

- Es una victoria por **menos de 0,02**, el mismo umbral que R71 exige para que una diferencia cuente.
- No está entre las exigidas.
- Las seis restantes las pierde, dos de ellas por **más de 0,08**.

## 4 · El patrón, que es el cuello

El tejido pierde **siempre por el mismo motivo**: consulta tres células y elige **la más votada**, no
la más idónea. La mejor célula de cada categoría es la idónea; el consenso no la encuentra.

| | qué hace | resultado |
| --- | --- | --- |
| router | elige la célula con mejor perfil **para esta tarea** | gana 6 de 7 |
| tejido | consulta 3 y elige **por acuerdo** | gana 1 de 7 |

**Agregar por voto no sustituye a enrutar por idoneidad.** Ese es el hallazgo, y es el mismo que
aparece en el eje 1 y en la coherencia: los tres ejes señalan la **agregación**.

## 5 · El cuello, con nombre

> *«el pool tiene dos `Specialist` y el tejido no los aprovecha: consulta tres células y agrega por
> acuerdo, descartando la respuesta de la célula que domina la categoría»*

El pool **ya está bien**: `llama-3.2-3b` domina matemáticas y código, `qwen2.5-3b` domina
conocimiento ([`pool-actual-v81.md`](pool-actual-v81.md)). El problema no es tener especialistas: es
**no preguntarle al especialista**.

## 6 · Lo que este eje no puede declarar

**Nada.** `no manifiesta`, y es el único de los cuatro ejes que lo es sin matices. Eso no cierra la
línea: R82 lo prohíbe explícitamente. Significa que **el cuello está identificado y el plan está
escrito** — composición por categoría en lugar de voto plano.

## 7 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-manifestacion-v81.py
jq '.ejes.versatilidad' examples/manifestacion-v81.json
```
