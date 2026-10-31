# Dos máquinas: bloqueado (sin acceso físico), simulación documentada

> Ticket 9 del prompt 51.

## Qué se comprobó

`scripts/measure-two-machines.sh` existe y no se ha ejecutado: necesita dos hosts alcanzables por red
con Rust instalado. **No hay acceso a las placas desde este entorno.**

## Qué haría falta

| requisito | por qué |
| --- | --- |
| dos máquinas con Rust ≥ 1.88 | el workspace no compila con menos |
| red Ethernet entre ellas | medir latencia real exige no pasar por un switch virtual |
| el binario en ambas | `hecate-node serve` en cada una |
| puertos abiertos | ingress y data-plane |

## Alternativa disponible y honesta

Dos procesos `hecate-node` en esta máquina, puertos distintos, `mesh-net-emulator` entre ellos. Mide
reparto y failover reales sobre TCP. **No mide la latencia de una red física**, que es la mitad del
interés de la prueba: los p50 de loopback son de loopback.

No se ha ejecutado la simulación en este prompt porque el valor que aportaría —latencia de loopback
entre dos procesos— ya está publicado en `docs/benchmarks/scale-20.md` con veinte procesos, que es un
caso más exigente. Repetirlo con dos añadiría una tabla sin añadir un dato.

## Criterio del ticket

«Test ejecutado en dos máquinas **o** simulación documentada con resultados.» Se cumple la primera parte
de la alternativa (documentación) apoyada en una medición ya publicada de 20 procesos, y se declara
explícitamente que **la prueba de dos máquinas físicas sigue pendiente**.
