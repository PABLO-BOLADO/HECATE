# La topología del tejido: quién es irremplazable

> Ticket 10 del prompt 47. Implementación: `crates/core/mesh-orchestrator/src/tissue_topology.rs`
> (20 tests) y su publicación en `GET /health` (3 tests de integración).
>
> El registro sabe **qué células existen**. El catálogo sabe **qué modelos** sirve cada una. El perfil
> sabe **cómo de buena** es. Ninguno sabía si el tejido **sobrevive a la muerte de una célula**, y esa
> es la pregunta que un organismo tiene que poder contestar antes de que se caiga algo.

## 1. La premisa del encargo que no se puede cumplir: las aristas

El ticket pedía un campo `edges` «actualizado desde `GossipPayload`». **El anuncio no lleva vecinos**,
y se comprobó en el propio tipo:

```text
GossipPayload { node_id, host, ingress_port, worker_port, models, skills, public_key, signature }
```

No hay campo de vecinos. Y **no se puede inferir**: recibir un anuncio prueba que el emisor *pudo
alcanzarnos a nosotros*, no que nosotros podamos alcanzarle a él ni que él conozca a un tercero.

Inferir la arista inversa a partir de la recepción produciría un mapa del tejido que no corresponde a
la red, y el primer failover elegiría por un camino que no existe. Es exactamente el tipo de suposición
que este prompt persigue.

Por eso:

- `desde_anuncios` construye **células y cobertura**, que sí se deducen sin inventar nada;
- las aristas se **declaran** con `declarar_arista`, que es lo que hace el plano de control cuando
  conoce la tabla de reenvío.

Una topología sin aristas declaradas sigue sirviendo para lo que importa: saber quién es irremplazable.

## 2. Un DTO propio, no el tipo del anuncio

`TissueTopology` **no importa `GossipPayload`**. `mesh-orchestrator` no depende de `mesh-discovery`, y
esa dirección es la correcta: el orquestador decide el reparto y el descubrimiento transporta anuncios,
sin que ninguno tenga que conocer el formato del otro.

`AnuncioDeCelula` es el DTO que cruza la frontera. Quien tenga el anuncio lo traduce con
`desde_partes`. Si mañana el contrato de gossip añade un campo, el módulo que decide quién es
irremplazable no se entera.

## 3. Las tres decisiones que no son obvias

### 3.1 Una célula sin ingress no cuenta como cobertura

Prometer redundancia con un nodo que no recibe peticiones es **peor que no tenerla**, porque el tejido
creería estar cubierto. Un nodo sin `ingress_port` está en el tejido para el reparto de capas, pero no
cubre una skill de cara al cliente.

### 3.2 Una célula sin skills declaradas cubre **todo**

Es lo que dice el anuncio cuando la skill de algún modelo falta: «propósito general». Tratarla como
«no cubre nada» dejaría al tejido sin cobertura por un nodo que funciona.

### 3.3 Un anuncio nuevo **reemplaza**, no suma

Conservar la unión de lo viejo y lo nuevo dejaría **skills fantasma** cubiertas por una célula que ya
no las sirve, y el tejido creería tener un respaldo que no existe.

## 4. Criticidad: la pregunta que importa

```rust
critical_cells()  // células cuya muerte deja alguna skill sin nadie
```

**Se calcula quitando cada célula y mirando si alguna skill se queda sola**, no contando cuántas
células cubren cada skill. La diferencia importa en un caso concreto: una célula que es la única que
cubre **dos** skills distintas es un punto único de fallo por partida doble, y el conteo por skill
puede perderlo si se implementa mal.

Y hay un segundo criterio que el ticket no pedía y es real: **una célula es crítica también si es el
único camino a otra que atiende**. Aunque la otra tenga respaldo de skill, si sólo se llega a ella por
una célula, esa célula es un punto único de fallo de red. Sólo se aplica cuando hay aristas declaradas,
porque sin ellas no hay caminos que analizar.

### `redundancia_real_de`

Devuelve `false` si el nodo anuncia skills redundantes **entre sí**: cubrir dos skills él solo no es
redundancia, es el mismo punto único de fallo dos veces.

## 5. La integración con la cascada, que es la propiedad emergente

```rust
politica_para(skill) -> Escalar | AceptarPrimera | SinCobertura
```

| Células que cubren la skill | Política | Por qué |
| --- | --- | --- |
| 0 | `SinCobertura` | no hay servicio que dar |
| 1 | `AceptarPrimera` | **no hay a dónde escalar** |
| ≥ 2 | `Escalar` | la cascada del ticket 6 puede subir |

**Cuando una célula no tiene respaldo, escalar deja de tener sentido.** La cascada conformal escala a
la siguiente célula cuando la barata no está segura; si sólo hay una, no hay siguiente, y escalar sería
intentar elegir una célula que no existe.

La política correcta es **aceptar la primera**: degrada la calidad y mantiene el servicio. Negar el
único servicio disponible porque su confianza no llega al umbral es peor que darlo con la calidad que
haya.

Aislada, la cascada escalaría hacia una célula inexistente. Aislada, la topología sabe que falta el
respaldo y no sabe qué hacer con la confianza. **Juntas eligen la política que corresponde al estado
real del tejido**, y eso es lo que ninguna de las dos puede hacer sola.

## 6. Lo que se publica en `/health`

```json
"tissue": {
  "cells": 4,
  "reachable": 3,
  "skills_covered": 2,
  "skills_uncovered": 0,
  "critical_cells": ["c"],
  "edges": 0
}
```

`critical_cells` es la cifra que un operador mira para saber si puede dormir. `edges: 0` en un tejido
real significa que **nadie ha declarado la tabla de reenvío**, y es un aviso, no un error.

## 7. Lo que estos números no dicen

1. **Las aristas no están pobladas.** El campo existe y está vacío hasta que alguien llame a
   `declarar_arista`, y hoy nadie lo hace. El análisis de criticidad por red está implementado y
   **probado con aristas sintéticas**, pero sin datos reales.
2. **La cobertura viene de skills declaradas a mano.** Si un operador no declara la skill de un par,
   ese par cubre *todo* por omisión, y el tejido creerá tener más redundancia de la que tiene. Es el
   precio de que «sin declarar» signifique «propósito general».
3. **La topología se construye al vuelo en cada `/health`.** Con muchos pares eso es reconstruir el
   mapa en cada consulta. Con tres nodos es gratis; con trescientos habría que cachearlo e invalidarlo
   cuando cambie el registro.
4. **La topología de este nodo es su vista, no la verdad.** Dos nodos pueden tener mapas distintos si
   el gossip llega a uno y al otro no. El tejido no tiene una topología canónica, y no hay mecanismo
   de consenso para tenerla.

## 8. Lo que este ticket deja abierto

- **Nadie declara las aristas.** El campo está y se prueba, pero el plano de control no lo rellena
  porque la tabla de reenvío del `RoutingTable` es por capa y no por nodo: convertirla en aristas exige
  un mapeo que no existe.
- **La topología no se cachea.** Se reconstruye en cada `/health`.
- **No hay poda por antigüedad.** Un par que dejó de anunciarse hace una hora sigue en el registro
  hasta que algo lo retire, y con él su cobertura falsa.
- **La política de cascada se calcula pero no se aplica.** `politica_para` existe y se prueba;
  conectarla al flujo de `dispatch` para que la cascada cambie de comportamiento exige tocar el camino
  de la petición, que es un cambio que merece su propio ticket con sus propias mediciones.
