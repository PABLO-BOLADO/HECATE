# Cierre de la fase 4 · el instrumento del juez, y la etiqueta que no se pone sola

> Ronda 88. Ocho tickets: hoja ciega, ingestor, protocolo, la etiqueta humana, κ, la consecuencia
> para R38 y el acta.
>
> **Siete cerrados con artefacto. Uno declarado: la etiqueta humana, que la pone una persona.**

## Los ocho tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T43** · la hoja ciega | `cerrado` | [`juez-hoja-ciega-v88.json`](../../examples/juez-hoja-ciega-v88.json) | 1,0 | 1,5 | +50 % |
| **T44** · el ingestor con κ | `cerrado` | [`auditar-juez.py`](../../scripts/auditar-juez.py) | 1,0 | 1,5 | +50 % |
| **T45** · el protocolo escrito | `cerrado` | [`auditoria-juez-v88.md`](auditoria-juez-v88.md) | 0,5 | 0,5 | 0 % |
| **T46** · la etiqueta humana | `propuesta_con_ADR` | [`0156-human-label.md`](../adr/0156-human-label.md) | 0,25 | 0 | — |
| **T47** · calcular κ y decidir | `propuesta_con_ADR` | [`auditoria-juez-v88.md`](auditoria-juez-v88.md) | 0,25 | 0 | — |
| **T48** · lo que κ significa para R38 | `cerrado` | [`auditoria-juez-v88.md`](auditoria-juez-v88.md) | 0,5 | 0,5 | 0 % |
| **T49** · conservar el original | `cerrado` | [`juez-auditoria-v87.json`](../../examples/juez-auditoria-v87.json) | 0,25 | 0,25 | 0 % |
| **T50** · consolidar | `cerrado` | [`auditoria-juez-v88.md`](auditoria-juez-v88.md) | 0,5 | 0,5 | 0 % |

**Total: 4,25 h estimadas, 4,75 reales (+12 %).** T46 y T47 no son desvío: son el hueco declarado.

## T46 · por qué no se cierra

`R125` es explícita: **la etiqueta humana no la pone el sistema.** Un agente que se etiquetara a sí
mismo a ciegas produciría un κ que no mide nada — mediría la correlación del juez consigo mismo.

El repo entrega **el instrumento completo**:

- `examples/juez-hoja-ciega-v88.json` — 21 respuestas, 7 categorías, 3 cada una, semilla `88`, y
  **ninguna columna del juez**. Verificado: `--verificar` dice «ninguna lleva la nota del juez».
- `examples/juez-etiquetas-v88.json` — la plantilla con 21 filas y `etiqueta: ""`.
- `scripts/auditar-juez.py` — el ingestor. **Se niega a calcular nada** si falta una etiqueta:

```
INCOMPLETA: 21 de 21 sin etiqueta
  la etiqueta la pone una persona (R125). No se autorrellena.
```

### Los cinco campos del ADR 0156

| campo | contenido |
| --- | --- |
| (a) por qué | el juez decide capacidad y nunca se auditó contra una persona; κ < 0,40 lo descalifica |
| (b) solución | hoja ciega + plantilla + ingestor ya construidos; falta que una persona rellene 21 filas |
| (c) coste | **S**, 15 min de una persona |
| (d) condición de desbloqueo | que el titular rellene `examples/juez-etiquetas-v88.json` |
| (e) ticket siguiente | T47 (calcular κ) y, si κ < 0,40, reabrir la cifra de capacidad en la ronda 89 |

## T44 · la aritmética del ingestor, probada

κ sola no basta: `κ = (p_o − p_e) / (1 − p_e)`, y con 21 respuestas y tres clases `p_e` sale alto
por azar. El artefacto publica **los tres números**.

Probado con tres matrices de control — no con etiquetas del juez, que sería la etiqueta poniéndola
el sistema:

| matriz | `p_o` | `p_e` | κ | esperado |
| --- | ---: | ---: | ---: | --- |
| acuerdo alto | 0,8095 | 0,3651 | **0,7000** | entre 0 y 1 |
| diagonal perfecta | 1,0000 | 0,3333 | **1,0000** | exactamente 1 |
| sin acuerdo | 0,0000 | 0,3333 | **−0,5000** | ≤ 0 |

## T43 · el defecto que apareció construyendo la hoja

La primera hoja salió con **15 respuestas y 5 categorías**, no 21 y 7. El motivo: el volcado
`emergence-raw.json` tiene **100 tareas** de 140, y las 40 que faltan son justo `Depuracion` y
`UsoHerramientas` enteras.

Se midieron **6 tareas × 6 células = 36 generaciones** en un volcado aparte
(`hoja-ciega-extra-v88.json`) y la hoja lee **los dos**. No se rellenaron las dos categorías con
tareas de otras: la hoja necesita **3 por categoría**, no 20.

## T48 · lo que esto significa para la cifra de capacidad

**Toda cifra de capacidad de esta ronda es indicativa.** El juez que la produce no ha pasado una
auditoría humana externa. Se dice en el ADR 0159 y en cada artefacto que la use.

No es una novedad que esta ronda introduzca: es una condición que existía y no estaba escrita.

## T49 · el documento fechado no se reescribe

`juez-auditoria-v87.json` **queda intacto**. Cuando existan las etiquetas, la ronda añadirá
`juez-auditoria-v88.json` **al lado** y marcará el viejo `superado_por`. Reescribirlo borraría lo
que se sabía entonces.
