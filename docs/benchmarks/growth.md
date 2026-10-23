# Crecimiento: profundidad y composición

## Qué es medido y qué no

| Dato | Naturaleza | Evidencia |
| --- | --- | --- |
| Apilar una capa no olvida la tarea antigua | **medido** | 0,0 % de olvido con residual + arranque en cero + `tanh` |
| La capa nueva aporta | **medido** | 95,7 % menos error en la tarea nueva |
| El sustrato no se mueve | **medido** | comparación tensor a tensor antes y después |
| Componer supera al mejor especialista | **medido** | 1,054 frente a 1,110 |
| Que esto escale a un transformer real | **no medido** | el experimento es un MLP de 8 dimensiones |

## Los dos intentos que fallaron

Esta es la parte útil del documento. El diseño final no salió de una idea, salió de medir dos
diseños anteriores y verlos fallar:

| Diseño | Olvido medido | Por qué fallaba |
| --- | --- | --- |
| Capa apilada, sustrato congelado | **118 %** | congelar el sustrato no basta: se destruye la **composición** |
| `+` residual con capa lineal | **73 %** | una transformación lineal puede corregir, pero no **localizar** la corrección |
| `+` residual, arranque en cero, capa oculta `tanh` | **0,0 %** | la corrección puede valer cero donde no hay nada que aprender |

Que el 118 % apareciera en el primer intento es la razón de que el módulo **mida** el olvido en
lugar de declararlo: la intuición decía que congelar el sustrato era suficiente, y la medición
dijo que no.

## Cifras del diseño final

| Magnitud | Valor |
| --- | --- |
| Error en la tarea antigua, antes | 1,217 |
| Error en la tarea antigua, después | 1,217 |
| **Olvido** | **0,0 %** |
| Error en la tarea nueva, antes | 6,373 |
| Error en la tarea nueva, después | 0,276 |
| **Ganancia** | **95,7 %** |
| Épocas | 600 |
| Parámetros entrenados | 144 (sólo la capa nueva) |

Los parámetros entrenados son 144 frente a los del sustrato, que quedan congelados: crecer cuesta
una fracción de lo que costaría reentrenar.

## Composición

| Especialista | Error |
| --- | --- |
| 1 | 1,182 |
| 2 | 1,270 |
| 3 | 0,977 |
| **Compuesto** | **1,054** |
| Mejor aislado | 1,110 |

Pesos: `[0,318, 0,296, 0,386]`. El suelo de 0,05 impide que un especialista malo desaparezca y
deje de poder medirse.

## Reproducirlo

```bash
.venv/Scripts/python.exe -m pytest tests/python/test_growth_depth.py -q
```

## Lo que este benchmark no demuestra

- **Que funcione en un transformer real.** El sustrato es un MLP de 8 dimensiones con una capa
  oculta. La propiedad que se mide —crecer sin olvidar— es la misma que se busca en un modelo
  grande, pero el margen disponible depende de la capacidad del sustrato congelado.
- **Que la tarea nueva pueda ser arbitraria.** Se usa una corrección **localizada**. Dos mapeos
  contradictorios sobre las mismas entradas no los resuelve ninguna arquitectura, y este módulo
  no pretende lo contrario.
- **Que componer escale.** Con tres especialistas el compuesto gana; con treinta, el coste de
  evaluarlos todos puede superar la ganancia.
