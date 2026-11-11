# ADR 0193 · Una palanca medida y no cableada es deuda con precio publicado (R150)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 92 (fase 0)
- **Reglas:** R150, R8, R151, R135, R124
- **Relacionado:** [0190](0190-retired-instruments-charged.md) (la palanca que no se cobró),
  [0192](0192-one-generation-contract.md) (el contrato que la cabla),
  [0187](0187-curve-and-ceiling.md) (la curva que la mide)

## Contexto

La ronda 91 midió una palanca de **+4,115 puntos netos** —cuatro variantes de formato sobre 140 tareas,
`examples/verbosidad-v91.json`— y **no la cobró**. La decisión fue correcta: **R8** dice que un ticket
cuenta si cambia la respuesta del binario, y esas 140 respuestas se generaron con
`measure-emergence.py`, que es el arnés.

El problema no es la decisión. Es que **no existía ningún sitio donde esa deuda estuviera listada**.
Para encontrarla había que leer el ADR 0187 (la curva), el ADR 0190 (por qué no se cobró) y el
`techo-v91.md` (cuánto vale). Tres documentos para un número que es **el margen más barato del
proyecto**: 7,47 puntos de margen en **una línea de código**.

Lo dijo el propio `techo-v91.md` §4 y no lo leyó nadie a tiempo:

| bloque | margen | se paga con |
|---|---:|---|
| la palanca del formato corto | **7,47** | **una línea en `ingress.rs`** |

Una deuda que solo vive en la prosa de tres documentos se descubre por casualidad. Y una deuda que no
se descubre se paga tarde o no se paga.

## La decisión

> **Toda palanca medida y no cableada se declara en `examples/palancas-v92.json` con su precio, su
> artefacto y el fichero exacto donde falta el cableado. Una deuda se publica; no se cobra.**

El esquema, obligatorio por palanca:

| campo | qué es | obligatorio |
|---|---|:---:|
| `id` | nombre estable | sí |
| `que` | qué palanca es, en una frase | sí |
| `estado` | `medida_no_cableada` · `cableada` · `falsada` | sí |
| `puntos` | lo que aportaría **a la capacidad**, con su signo | sí |
| `margen_bruto` | el techo si los ítems llegaran a 1,0000 (**no** es lo que se cobra) | cuando difiera |
| `artefacto_que_la_mide` | el JSON que la mide | sí |
| `archivo_donde_falta_el_cableado` | la ruta concreta | mientras no esté cableada |
| `test_que_lo_demuestra` | la ruta del test de extremo a extremo | **vacío mientras no exista** |
| `items_que_mueve` | los ítems de la fórmula afectados | sí |
| `por_que_no_se_cobro` | la razón y la regla que la impide | sí |

Tres consecuencias operativas:

1. **`puntos` y `margen_bruto` son conceptos distintos y no se mezclan** (R123). En la palanca de esta
   ronda: `puntos` **4,115** (el neto medido, con el coste en calidad restado) y `margen_bruto`
   **7,4705** (el techo de `latencia_p50` + `tokens_por_tarea`). Publicar 7,47 como si fuera a cobrarse
   sería la lectura halagadora.
2. **Una palanca con `puntos > 0,50` y `test_que_lo_demuestra` vacío se publica en el tablero por
   delante de cualquier ítem** (R135): es el margen más barato y el que más tarda en descubrirse.
3. **R8 sigue vigente y sin excepciones.** La deuda se publica, no se cobra. El estado pasa a
   `cableada` **el día que el binario la ejecute y un test lo demuestre** (R151), no el día que se
   escriba el código.

### Lo que **no** es una palanca

El fichero tiene una sección `no_son_palancas` con su razón, porque la tentación es meter ahí todo lo
que falta:

- **`V90-4` (banco compuesto, 3,89 puntos)**: no está **medida**, está **declarada** —244 generaciones
  que no se ejecutaron—. Es una deuda de presupuesto (R124), y una deuda de presupuesto no lleva
  `puntos` porque no hay medición detrás.
- **`V91-1` (`calidad_del_banco`)**: es una fuente retirada que se sigue leyendo, no una palanca.
- **La antigüedad de `throughput`**: es una fuente vieja (R137), no una palanca.

## Consecuencias

- `examples/palancas-v92.json` existe desde la fase 0, **antes** de cablear nada, con una palanca y
  tres `no_son_palancas`.
- `check-rules.py --solo-palanca-cableada` (paso 129): falla si una palanca con `puntos > 0,50` lleva
  **más de una ronda** en `medida_no_cableada`, nombrando el archivo donde falta el cableado.
- El tablero (T73) ordena **primero las palancas no cableadas**, después los ítems por
  `margen × antigüedad` (R135).
- La ronda 92 cierra esta deuda concreta: T74 mueve la palanca a `cableada` con su test.

## Condición de reapertura

Se reabre si una palanca lleva dos rondas en `medida_no_cableada` porque **cablearla exige hardware**
(entonces pasa a ser un ítem bloqueado por R10/R41, con su precio igual de escrito) o si el coste de
cablearla resulta mayor que su margen — en cuyo caso el veredicto es `falsada` con la tabla delante y
la palanca sale del fichero.

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-palanca-cableada
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/palancas-v92.json'));print([p['id'] for p in d['palancas']])"
```
