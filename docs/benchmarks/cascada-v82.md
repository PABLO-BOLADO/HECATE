# Cascada adaptativa · T49 · −55 % de tokens y −2 aciertos

> **Resultado: `fragil`.** La cascada ahorra **más de la mitad del cómputo en los dos bancos**, pero
> **pierde 2 aciertos** en el banco 2. Ahorrar cómputo perdiendo aciertos no es una mejora de
> cobertura: es cambiar una cosa por otra. El artefacto está en `examples/cascada-v82.json`.

## 1 · El ataque

| regla | qué hace |
| --- | --- |
| **A · voto plano** | consulta **siempre** tres células y elige la más repetida |
| **B · cascada** | consulta **una**; si su confianza declarada es `≥ 0,50`, se queda con ella; si no, consulta las tres y vota |

**El umbral `0,50` se declara antes de medir** y no se mueve. Los demás valores —pool, tres consultadas,
umbral de acierto `0,70`— son **los mismos de la fase 3**.

## 2 · El resultado

| banco | aciertos A → B | tokens A → B | cobertura A → B |
| --- | --- | --- | --- |
| ciego 1 (80) | **41 → 42** (`+1`) | **7 461 → 3 233** (`−57 %`) | **5,50 → 12,99** |
| ciego 2 (60) | **17 → 15** (`−2`) | **5 598 → 2 572** (`−54 %`) | **3,04 → 5,83** |

**La cascada ahorra 4 228 tokens en el banco grande y 3 026 en el pequeño**, y con ellos sube la
cobertura por unidad de cómputo a **2,4× y 1,9×** respectivamente. Contra el router:

| | tejido A | tejido B | router |
| --- | ---: | ---: | ---: |
| cobertura banco 1 | 5,50 | **12,99** | 13,07 |
| cobertura banco 2 | 3,04 | **5,83** | 5,83 |

**Con la cascada, el tejido deja de ser 2,4 veces más caro que el router y pasa a ser igual de
eficiente.** Eso es un resultado grande para el eje de cobertura.

## 3 · Por qué el desenlace es `fragil` y no `efecto real`

**Porque pierde 2 aciertos en el banco 2.** El criterio, declarado antes de mirar la cifra: el ataque
cuenta como `efecto real` solo si **baja tokens en los dos bancos sin perder aciertos en ninguno**.

| banco | ¿baja tokens? | ¿pierde aciertos? | ¿cuenta? |
| --- | --- | --- | --- |
| ciego 1 | sí (−57 %) | no (+1) | sí |
| ciego 2 | sí (−54 %) | **sí (−2)** | **no** |

Uno de dos → `fragil`. No `efecto real`, y desde luego no `artefacto`: la señal existe y va en la
dirección predicha.

## 4 · La puerta de confianza no filtró, y hay que decirlo

| banco | se queda con una | consulta las tres |
| --- | ---: | ---: |
| ciego 1 | **79** de 80 | 1 |
| ciego 2 | **60** de 60 | 0 |

**El umbral `0,50` no discriminó: la cascada se quedó con la primera célula casi siempre.** Es decir que
lo que se midió no es «una cascada que decide cuándo consultar» sino **«usar solo la mejor célula»**,
que es el router con otro nombre.

Eso cambia la lectura, y no a favor del ataque:

> **El tejido paga 4 228 tokens de más en el banco 1 para ganar 1 acierto, y 3 026 en el banco 2 para
> perder 2.** El coste de la coordinación **no está comprando aciertos**.

Un umbral más alto habría consultado más y ahorrado menos. **No se prueba con otro umbral después de ver
el resultado**: eso sería elegir el umbral que dé la cifra que conviene.

## 5 · Qué se aprende

1. **El eje de cobertura tiene un camino corto y medido**: la consulta adaptativa lleva la cobertura de
   5,50 a 12,99 sin tocar los modelos. Está a la altura del router.
2. **Y ese camino se paga con aciertos** en el banco donde el consenso sí aportaba. La coordinación
   aporta **como mucho** 2 aciertos de 60 en ese banco: poco, pero no cero.
3. **El umbral de confianza es la pieza que falta.** Una célula que declara 0,6 y se equivoca no se
   distingue hoy de una que declara 0,6 y acierta. Sin calibración por célula —no por tanda— la cascada
   no puede decidir cuándo merece la pena consultar.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-cascada-v82.py
```

Salida esperada: `41 -> 42` y `17 -> 15` aciertos, `−57 %` y `−54 %` tokens, `desenlace: fragil`.

## 7 · Lo que este documento no hace

- **No elige el umbral después de ver la cifra.** El `0,50` está en el script antes de la primera
  ejecución.
- **No llama mejora a un ahorro que cuesta aciertos.** Por eso el desenlace es `fragil`.
- **No generaliza.** Dos bancos del mismo origen; el límite está en
  [`manifestacion-v82.md`](manifestacion-v82.md) §3.
