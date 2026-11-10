# El router, re-medido: el denominador publicado no reproducía (v90 · T53)

> **Artefacto de T53.** El eje `cobertura_coste` no se mide contra el aire: se divide por el **router**
> —una sola célula— sobre el mismo banco. Este documento re-mide ese denominador y publica que **el
> valor que la fórmula estaba leyendo no reproducía**.

## 1 · El hallazgo

| | valor |
| --- | ---: |
| publicado en `eje-cobertura-v86.json` | **13,0678** |
| re-medido de `emergence-raw-v2.json` | **13,3790** |
| resueltas / tokens del router | 43 / 3 214 |
| **¿reproduce?** | **no** |

La diferencia es de **0,3112 (2,4 %)**. El `13,0678` viene de `eje-cobertura-v82.json`; la ronda 86 lo
copió sin re-medirlo, y su propio estado (`0,441031`) se calculó con él.

## 2 · Y lo que es peor: el valor correcto ya estaba escrito

`examples/ejes-ciegos-v87.json` —de la ronda **87**— lleva:

```
"tokens_router": 3214,
"cobertura_router": 13.378967019290604
```

Es exactamente el valor que se re-mide aquí. Es decir: **el número que reproducía llevaba tres rondas
en el repositorio**, en un artefacto que se marcó `superado_por` el de la ronda 86 porque sólo el 86
llevaba el recableado de R113. Al marcar el v87 como superado se perdió también su denominador, que
era el bueno.

Es una instancia nueva de la familia que el baseline de esta ronda llama **«trabajo medido que no
llega al número»** (N1, N2): el trabajo estaba hecho y la cifra publicada no lo reflejaba.

## 3 · Por qué se usa el que reproduce, y por qué eso **baja** la cifra

| denominador | estado con `k = 2` |
| --- | ---: |
| 13,0678 (el que no reproducía) | 0,6874 |
| **13,3790 (el que reproduce)** | **0,6714** |
| diferencia | **−0,0160** |

Usar el denominador que reproduce **empeora** el resultado del ítem. Eso es lo que lo hace defendible:
no se eligió el denominador que sube la cifra, se eligió el que sale de los datos.

La ronda 80 dejó escrita la regla: *un cociente con el denominador elegido después de ver el numerador
da la respuesta contraria*. Aquí el denominador **no** se elige por conveniencia —reproducirlo o no es
una propiedad aritmética, no una preferencia—, y el efecto es el contrario del conveniente.

## 4 · Lo que cambia y lo que no

| | |
| --- | --- |
| cambia | el denominador: de 13,0678 a **13,3790** |
| **no cambia** | el numerador, el juez, el banco, el sello, el tamaño... y la fórmula |
| efecto | el estado baja 0,016 respecto a lo que habría dado con el denominador viejo |

El numerador y el denominador **no se mueven a la vez**: el primero lo movió R113 en la ronda 86 y el
segundo se corrige aquí por reproducibilidad. Quedan declarados por separado para que la cifra se pueda
auditar.

## 5 · El router no depende del tamaño de la consulta, y es lo que lo hace apto

El router consulta **una** célula, la primera del orden. Por eso su valor **no cambia** al pasar de
`k = 3` a `k = 2`: es un punto fijo contra el que se compara.

Si el denominador dependiera de `k`, mover `k` movería las dos partes del cociente y el eje no diría
cuál de las dos movió la cifra. Es la razón por la que el artefacto lo publica como campo aparte.

## 6 · Lo que este documento no afirma

- **No afirma** que 13,3790 sea exactamente lo que la ronda 82 quería medir. Es lo que sale del
  volcado con el orden publicado y el juez actual.
- **No re-mide el router con el juez nuevo** (`puntuar_tanda`). Sería un cambio de instrumento y esta
  fase no lo pide (R138).
- **No afirma** que el v87 fuera mejor artefacto que el v86. El v86 era el único con el recableado de
  R113; lo que faltaba era **traer el denominador bueno al artefacto que se lee**, y eso es lo que
  hace `eje-cobertura-v90.json`.

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py
```

El bloque `el_denominador` del artefacto lleva los dos valores, el recuento del que sale y el efecto
de haber usado el que no reproducía.
