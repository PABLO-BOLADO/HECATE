# Las fuentes de la capacidad: 25 ítems, cuáles son viejos y cuáles están retirados (v90 · T59)

> **Artefacto de T59.** `scripts/compute-capacity.py` declara, para cada uno de los 25 ítems, en qué
> ronda se midió, con qué instrumento y si ese instrumento está retirado. Este documento publica la
> tabla y el efecto de la antigüedad sobre la cifra.

## 1 · La antigüedad, por ítem

`antigüedad = RONDA_ACTUAL − ronda_de_medicion`, y `stale` cuando supera **3** rondas
(`ANTIGUEDAD_STALE`). La antigüedad se **calcula**, no se escribe (R137).

| ronda de medición | ítems | antigüedad en la ronda 90 | `stale` |
| ---: | ---: | ---: | :---: |
| 90 | 4 | 0 | no |
| 87 | 4 | 3 | no |
| 86 | 2 | 4 | **sí** |
| 79 | 1 | 11 | **sí** |
| 78 | 1 | 12 | **sí** |
| 57 | 3 | 33 | **sí** |
| 51 | 2 | 39 | **sí** |
| otros | 8 | — | según |

**Los cuatro de la ronda 90** son `tests_en_verde`, `supervivencia_al_fallo`, `cobertura_coste` y
`falsaciones_con_artefacto`: los tres primeros se re-midieron en esta ronda (fases 0, 4 y 5) y el
cuarto lo actualiza `audit-tickets.py` en cada pasada.

## 2 · Los siete ítems con instrumento retirado

| ítem | peso | instrumento | por qué está retirado |
| --- | ---: | --- | --- |
| `calidad_del_banco` | 0,04 | juez de 1 componente (coseno) | R84/R96: el vigente tiene 3 componentes |
| `tokens_por_tarea` | 0,03 | `policies-ab-v39.json` | mismo juez retirado |
| `latencia_p50` | 0,06 | `policies-ab-v39.json` | ídem, y la latencia de ese fichero no tiene rango (R139) |
| los cuatro de `intelligence-scaling.json` | 0,12 | juez de embeddings | mismo juez retirado |

**Peso total: 0,25**, no 0,13. El enunciado contaba tres (los de `policies-ab-v39.json`); al auditar
apareció un **segundo** artefacto con el mismo juez y cuatro ítems más. Es el hallazgo H4 del
baseline y esta fase lo confirma sobre el código, no sobre el documento.

## 3 · Qué significa «retirado» aquí, y qué no

Un ítem marcado `retirada` **sigue contribuyendo** a la cifra. No es un descuido:

- **R121** sólo retira el peso cuando el **desenlace del eje** lo retira (`entra_en_la_formula:
  false`), y eso pasa con `coherencia`, no con estos siete.
- **R136** exige que ningún ítem con fuente retirada sostenga peso **sin un ADR que lo declare**, y
  ese ADR existe (0174).
- **R138** exige que re-medir con otro instrumento declare los dos y separe `delta_del_instrumento`
  de `delta_del_sistema`. La fase 2 lo hizo: **−0,038** de instrumento, **0,0** de sistema.

Es decir: la cifra actual **incluye** 0,25 de peso medido con instrumentos que ya no se usan. Eso está
declarado, tiene ADR, y el coste de corregirlo está medido (§4).

## 4 · El coste de corregirlo, con su cifra

| ítem | estado que lee | estado con el instrumento vigente | Δ capacidad |
| --- | ---: | ---: | ---: |
| `calidad_del_banco` | 0,5645 | **0,5265** | **−0,154** |
| `tokens_por_tarea` | 0,743 | 0,4921 (pool de 2, fase 3) | −0,075 |
| `latencia_p50` | 0,500 | 0,1472 (fase 3, R139) | **−2,118** |

Los tres juntos costarían **−2,35 puntos**, y **ninguno de los tres se ha cobrado**. La fórmula sigue
leyendo `examples/policies-ab-v39.json`, que no se ha tocado en toda la ronda: `latencia_p50` sigue en
**0,500**, `tokens_por_tarea` en **0,743** y `calidad_del_banco` en **0,565**. Decir que los dos
primeros «ya se cobraron en la fase 3» era falso, y una lectura del código lo desmiente en una línea
(`python scripts/compute-capacity.py` imprime esos tres valores).

Lo que se decidió en la fase 3 fue **no cobrarlos**, no cobrarlos: adoptar `latencia_p50` y
`tokens_por_tarea` exige declarar el cambio de instrumento sin reabrir el ADR 0097 (R14), y adoptar
`calidad_del_banco` cuesta **−0,154** y rompe la comparabilidad a mitad de ronda
(`capacidad-item-por-item-v90.md` §3). Los tres quedan como **`V90-1`**, con su precio escrito.

**No es un hueco rellenado: es una deuda con su número.**

## 5 · Lo que esta fase NO hace

- **No re-mide** los siete ítems retirados. Dos ya se re-midieron (fases 2 y 3) y los cuatro de
  `intelligence-scaling.json` exigirían volver a correr el escalado de inteligencia, que son
  generaciones fuera del presupuesto.
- **No recablea** `calidad_del_banco`.
- **No sube la cifra** por haber retirado ítems: el peso no se redistribuye (R121).

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-antiguedad-fuente    # R137
.venv/Scripts/python.exe scripts/check-rules.py --solo-fuente-vigente       # R136
.venv/Scripts/python.exe scripts/compute-capacity.py                        # la tabla
```

La antigüedad no se escribe en ningún sitio: se calcula desde `RONDA_ACTUAL` y `PROCEDENCIA`.
