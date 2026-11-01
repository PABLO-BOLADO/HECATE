# El residuo de la NCM: 37 % de acierto y +5,88 % de compresión

> Ticket 6 del prompt 59. Hipótesis **falsada**. El modelo acierta el **37,1 %** de las subpalabras
> siguientes y aun así comprimir el residuo gana sólo **+5,88 %**, no el 20 % que pedía el ticket.

## La tabla

Sobre los 16 documentos de `examples/ncm-test-manifest.txt`. Compresor: **zstd nivel 19**.
«ids» es la secuencia original en 2 bytes por token, que es el baseline correcto.

| Documento | Texto | zstd texto | ids | xor | rango | Acierto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `netem.md` | 4 568 | 2 237 | 2 066 | 2 009 | **1 723** | 39,9 % |
| `soak-test.md` | 5 531 | 2 504 | 2 383 | 2 324 | **2 223** | 40,6 % |
| `profiling.md` | 9 310 | 4 383 | 4 167 | 4 082 | **3 637** | 37,1 % |
| `decomposition.md` | 8 003 | 3 880 | 3 659 | 3 673 | **3 193** | 34,0 % |
| `volume-verdict-v39.md` | 4 877 | 2 233 | 2 149 | 2 145 | 2 290 | 37,9 % |
| `03-dual-mode-local-cluster.md` | 16 685 | 6 416 | 6 069 | 6 116 | **5 522** | 38,7 % |
| `telomerase.md` | 7 132 | 3 449 | 3 280 | 3 190 | **2 728** | 35,9 % |
| **TOTAL (16 docs)** | **123 662** | **55 028** | **51 958** | **51 694** | **48 903** | **37,1 %** |

| Variante | Bytes | Δ frente a los ids | Δ frente al texto |
| --- | ---: | ---: | ---: |
| ids en 2 bytes (baseline) | 51 958 | — | +5,6 % |
| **residuo XOR** | 51 694 | **+0,51 %** | +6,1 % |
| **residuo por rango** | **48 903** | **+5,88 %** | +11,1 % |

## Las dos cosas que este resultado dice a la vez

### 1. El modelo acierta mucho y eso no basta

**37,1 % de top-1** es un acierto alto para un modelo de este tamaño. La hipótesis era razonable: si
una de cada tres subpalabras se acierta, el residuo debería tener un tercio de ceros y comprimir
mucho mejor.

Y no ocurre. La razón es que **el acierto no es la magnitud que importa**: lo que importa es el
tamaño de los **fallos**. Cuando el modelo falla, se equivoca por mucho — el token correcto no está
entre los primeros candidatos, y el residuo vale miles. Un tercio de ceros y dos tercios de números
de catorce bits comprime casi como la secuencia original.

### 2. El codificador del residuo sí importa

El `XOR` de dos ids da **+0,51 %**; el rango da **+5,88 %**. La diferencia es de más de diez veces.

Es exactamente lo que el módulo anticipaba: los ids de un BPE son **etiquetas arbitrarias**, el token
1873 no es vecino del 1874, así que `XOR` de dos etiquetas es tan grande como la etiqueta. El rango
sí es pequeño cuando el modelo estuvo cerca aunque fallara, y eso es información que el `XOR` tira.

**Conclusión metodológica:** si se hubiera medido sólo el `XOR`, la conclusión habría sido «la idea
del residuo no sirve». La conclusión correcta es «el residuo sirve poco, y la codificación por rango
recupera casi todo lo que hay».

## El veredicto

**La hipótesis no se cumple.** El mejor resultado es **+5,88 %** frente al **20 %** pedido. El
residuo no llega ni a un tercio del umbral.

## Lo que este resultado **no** dice

- **No dice que la NCM no comprima.** El ticket 9 midió **2,717 bits/byte** con el codificador
  aritmético alimentado por la distribución del modelo, que es un **+22,2 %** sobre bz2. Lo que no
  funciona es el camino indirecto: predecir → residuo → zstd. El camino directo ya está medido y
  gana.
- **No dice que la idea sea absurda con otro modelo.** Con un acierto del 80 % y fallos pequeños
  (un modelo grande), el residuo se acercaría a cero. Con 37 % de acierto y fallos grandes, no.
- **No hay que desplegarlo.** No se integra en ningún camino; queda como medición de una idea.

## Lo que sí se aprende, y sirve para el ticket 10

El rango es el codificador correcto para un residuo sobre etiquetas arbitrarias. Se anota porque el
ticket 10 (NCM-ComprExIT para contexto) usa la misma idea con hidden states, y ahí los valores **sí**
son continuos, así que el problema del `XOR` de etiquetas no aparece.

## Reproducir

```bash
python scripts/measure-ncm-residual.py --json examples/ncm-residual.json
```

`zstd` viene con Python 3.14 (`compression.zstd`, PEP 784). Si el intérprete no lo trae, el script
cae a `zlib` y **lo dice en la cabecera**: una comparación etiquetada «zstd» que en realidad es zlib
invalidaría la cifra.
