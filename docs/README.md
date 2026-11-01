# Índice de la documentación

> Este fichero **no existía**. El ticket 2 del prompt 63 pedía «añadir la visión a `docs/README.md`»
> y esa ruta no estaba en el repositorio, así que el índice se crea aquí en vez de enlazar a un
> documento que no hay. La premisa era falsa; la necesidad de un índice, no.
>
> La puerta del paso 20 de `verify.sh` exige una lista cerrada de documentos
> (`REQUIRED_DOCS`). Esta página es la otra mitad: la de los que no son obligatorios pero se
> buscan, con una frase que diga **para qué se lee cada uno**.

## Empezar por aquí

| documento | para qué |
| --- | --- |
| [`vision.md`](vision.md) | qué es esto, qué no es, y hacia dónde. **Léelo primero.** |
| [`operations/real-progress.md`](operations/real-progress.md) | cuánto está hecho de verdad, con fuente por fila |
| [`roadmap.md`](roadmap.md) | qué versión trae qué, y qué se desvió de lo planeado |
| [`targets.md`](targets.md) | dónde está el proyecto y qué falta para cerrar cada hueco |
| [`verify.md`](verify.md) | los 22 pasos y qué comprueba cada uno |

## Cómo funciona

| documento | para qué |
| --- | --- |
| [`architecture.md`](architecture.md) | planos, crates y contrato |
| [`swarm-routing.md`](swarm-routing.md) | cómo se elige nodo y cómo se mide |
| [`routing.md`](routing.md) | la política de reparto y sus límites |
| [`redundancy.md`](redundancy.md) | mapa de redundancia y failover |
| [`growth-protocol.md`](growth-protocol.md) | cuándo y cómo crece el tejido |
| [`telomerase.md`](telomerase.md) | fusión de adaptadores sin mover datos |
| [`ncm.md`](ncm.md) | la NCM, cerrada como compresor de bytes |

## Portabilidad y despliegue

| documento | para qué |
| --- | --- |
| [`hardware-agnosticism.md`](hardware-agnosticism.md) | qué se mide del silicio y qué se clasifica |
| [`portability.md`](portability.md) | estado por perfil de máquina |
| [`portability-matrix.md`](portability-matrix.md) | la matriz y el error del predictor |
| [`hosting.md`](hosting.md) | cómo se sirve esto |
| [`scm.md`](scm.md) | convenciones de repositorio y etiquetas |

## Histórico y evidencia

| documento | para qué |
| --- | --- |
| [`adr/README.md`](adr/README.md) | las 38 decisiones de arquitectura, indexadas |
| [`benchmarks/`](benchmarks/) | cada cifra con su método y su procedencia |
| [`release-1.0.0.md`](release-1.0.0.md) | el balance de la primera release estable |
| [`operations/`](operations/) | veredictos fechados y líneas base |

## Regla

Un documento que publica una cifra **declara de dónde sale**. La puerta
`scripts/check-release-gate.py` falla si una cifra en bits/byte no cita
`examples/ncm-test-manifest.txt`, y el paso 21 de `verify.sh` la ejecuta. Un documento nuevo que
entre en `docs/` hereda esa obligación sin que nadie tenga que recordarlo.
