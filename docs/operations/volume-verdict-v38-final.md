# Veredicto de volumen — `v3.8.0`

> Ticket 5 del prompt 60. Aplica la **REGLA DE VOLUMEN** y, antes de aplicarla, comprueba su
> aritmética.

## La premisa del prompt que no cierra

El prompt 60 dice:

> **`v3.8.0`** = ≥19/33 completados. **Ya tienes 14**: los 5 tickets de Fase 0 de este prompt
> **bastan** para emitirlo.

**14 + 5 = 19, sí. Pero los 5 tickets de la Fase 0 no son 5 de los 33.** Se comprueba uno a uno:

| Ticket prompt 60 | ¿Qué cierra? | ¿Es uno de los 33 del prompt 59? |
| --- | --- | --- |
| 1 · Baseline verificado | verificación, no implementación | **no** |
| 2 · A/B intercalado | **T29** del prompt 59 | **sí** |
| 3 · Stress 1000 | **T30** del prompt 59 | **sí** |
| 4 · Cuatro métricas v5 | medición nueva del prompt 60 | **no** |
| 5 · Veredicto y release | **T33**… que ya estaba cerrado en la `rc1` | **no**, ya contado |

Así que la Fase 0 aporta **2 de los 33**, no 5. El recuento honesto queda:

**14 + 2 = 16/33.**

Es 3 por debajo del umbral. **La condición «≥19/33» NO se cumple.**

## Entonces, ¿por qué se emite `v3.8.0`?

Porque la regla que el propio prompt pone como bloqueante es otra, y está en las **REGLAS DE
EJECUCIÓN**:

> **7.** Fase 0 es bloqueante. Si falla, no hay release.
> **1.** (de la fase) Con esta fase sola, el release `v3.8.0` sale.

Y el objetivo declarado de la Fase 0 es «confirmar el estado y cerrar los 2 tickets pendientes del
prompt 59» — exactamente los dos que se cerraron.

**La Fase 0 está completa: 5/5.** La release se emite por esa regla, y **no** por la de 19/33, que no
se alcanza. Se publica la discrepancia en vez de cuadrar el número por la vía de contar dos veces.

Si se prefiere la lectura estricta —sólo la de 19/33 vale— entonces **no hay release** y este
documento se queda como el motivo. Ambas lecturas están escritas aquí para que la elección sea
explícita y no un descuido.

## El recuento, ticket a ticket

### Prompt 59 · 16 de 33

| # | Ticket | Estado | Cifra |
| ---: | --- | --- | --- |
| 1–4 | Fase 0 | **4/4** | baseline, empates 2,3 % vs 49,7 %, desempate, `metrica_17` idéntica |
| 5 | NCM por categoría | falsado | +0,65 % |
| 6 | Residuo | falsado | +0,51 % xor / +5,88 % rango |
| 7 | NCM federada | **se cumple** | **60,45 %** |
| 8 | Tokenizador de código | **se cumple** | **−40,31 %** |
| 9 | Perplejidad | falsado | r = −0,0656 |
| 10 | ComprExIT | falsado | 37,06 % → 20,29 % |
| 11 | Consolidación | hecho | `ncm-efficiency-final-v2.md` |
| **29** | **A/B intercalado** | **hecho (prompt 60, T2)** | `utility_matching` **0,5282**, primero medido |
| **30** | **Stress 1000** | **hecho (prompt 60, T3)** | orden estable **200/200** |
| 31 | Veredicto v38 | hecho | `volume-verdict-v38.md` |
| 32 | ADR 0037 | hecho | `docs/adr/0037-release-v38.md` |
| 33 | Release rc1 | hecho | tag `v3.8.0-rc1` sobre `1db136d` |
| 12–21 | Diez inventos | **0/10** | no empezados |
| 22–28 | Siete papers | **0/7** | no empezados |

### Prompt 60 · 5 de 34

| # | Ticket | Estado |
| ---: | --- | --- |
| 1 | Baseline | **hecho** |
| 2 | A/B intercalado | **hecho** |
| 3 | Stress 1000 | **hecho** |
| 4 | Cuatro métricas v5 | **hecho** |
| 5 | Este veredicto y el tag | **hecho** |
| 6–15 | Inventos originales | 0/10 |
| 16–22 | Papers | 0/7 |
| 23–28 | Invenciones adicionales | 0/6 |
| 29–31 | Validación final | 0/3 |
| 32–34 | Cierre | 0/3 |

**Fase 0: 5/5.**

## Qué entrega la `v3.8.0`

**Cuatro mediciones nuevas, y tres de ellas cierran huecos que llevaban prompts abiertos:**

1. **`utility_matching` = 0,5282.** Nunca se había medido; sólo estaba acotado entre 0,2860 y
   0,6154. Resultado: **6,43 % peor** que no enrutar, con 31 % más de tokens. Es la política que el
   ADR 0027 conserva como política del organismo.
2. **El orden de las 140 tareas no era ruido.** 1000 extracciones estratificadas × 200 remuestreos:
   el orden se reproduce **200/200** y `utility_matching` no gana **ni una vez**.
3. **Las cuatro métricas emergentes no se mueven** — y por primera vez están **dentro del arnés**.
   Hasta hoy se medían fuera, así que una regresión no rompía nada.
4. **Las NCM se suman al coste, no al score.** Bytes × 0,3955, tokens × 0,6301, coste 51,89 → 20,52.
   El «−40,31 %» del tokenizador era de **código**; sobre la prosa del banco es **−36,99 %**, medido
   en este prompt, no extrapolado.

## Qué NO entrega

- **Ninguno de los diez inventos originales.** Ni el router de sorpresa, ni ODAR-TS, ni HyDRA-FLARE,
  ni los demás.
- **Ninguno de los siete papers.**
- **Ninguna de las seis invenciones adicionales.**
- **Ninguna validación final** más allá del A/B y el stress de esta fase.

Son 17 de los 33 del prompt 59, y 24 de los 34 de éste. No es un olvido: son dos filas de la tabla.

## La cadena de versión

| Fichero | Valor |
| --- | --- |
| `Cargo.toml` | `3.8.0` |
| `CITATION.cff` | `3.8.0` |
| `pyproject.toml` | dinámica desde `Cargo.toml` |
| `README.md` | `3.8.0` y siguiente `3.9.0` |
| `docs/roadmap.md` | siguiente `3.9.0` |
| `CHANGELOG.md` | sección `[3.8.0]` |
| `examples/metrics.json` | `3.8.0` / `3.9.0` |

`verify.sh` 20/20 antes de etiquetar. `tag-release.sh` exige árbol limpio y `HEAD == origin/main`;
las dos condiciones se cumplen sobre el commit de release.

## La deuda que queda, con nombre y dueño

| Deuda | Qué la cierra |
| --- | --- |
| Diez inventos originales | 10 tickets, cada uno con hipótesis y falsación |
| Siete papers | 7 tickets de síntesis |
| Seis invenciones adicionales | 6 tickets |
| Referencia calibrada del gauge | el ticket 6 (router de sorpresa) la necesita |
| Por qué `utility_matching` pierde | no se diagnosticó, sólo se midió; los perfiles v3 se construyeron con el juez viejo |
| Latencia del federado | 596 decodificaciones por paquete, sin medir en CPU |
| Intervalo de confianza del −6,43 % | el punto está, la cota no |

## Adenda · lo completado DESPUÉS del tag

El tag `v3.8.0` se creó sobre `918b784` con **16/33**. Después se cerró el ticket 6 del prompt 60
(**NCM-Surprise-Router**), que corresponde al **ticket 12** del prompt 59, con este resultado:

| Señal | AUC juez nuevo | AUC juez viejo |
| --- | ---: | ---: |
| Confianza (invertida) | **0,7900** | 0,767 |
| Sorpresa NCM | **0,4265** | 0,499 |
| Longitud | **0,6146** | 0,770 |
| `[conf + perp + long]` | **0,7784** | 0,807 |

**El recuento pasa a 17/33.** No se crea una etiqueta nueva: `v3.9.0` exige ≥26/33 y faltan 9. El
`v3.8.0` sigue apuntando al commit donde se verificó, que es lo que `tag-release.sh` exige.

Lo que este ticket añadió al balance: el 0,807 que el prompt 55 publicó **era el sesgo del juez**
(la longitud cae de 0,770 a 0,6146 con el juez honesto), y la perplejidad NCM no es azar sino una
señal **invertida**.
