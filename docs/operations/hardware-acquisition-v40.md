# Adquisición de hardware para la `v4` · **~$360** y qué desbloquea cada pieza

> Tickets 21–23 del prompt 67. No es un plan de compra: es la cuenta de **qué se puede medir con cada
> pieza y qué no**, para que la decisión de gastar se pueda tomar con números.

## 1 · La lista

| pieza | coste | qué desbloquea | qué NO desbloquea |
| --- | ---: | --- | --- |
| **Jetson Orin Nano Super** (8 GB, ARM64, 67 TOPS) | ~$249 | ARM64 real, célula con GPU, perfil medido | el rol de *first responder* barato |
| **Radxa Cubie A7Z** (8 GB, Allwinner A733, ARM64) | ~$60 | ARM64 barato, rol de *ingress* siempre encendido | inferencia: RAM justa |
| fuente, cables, adaptadores, microSD | ~$50 | — | — |
| **total** | **~$360** | **vía C completa** (≥2 placas con `uname -a`) | — |

## 2 · Por qué estas dos y no otras

- **Jetson Orin Nano Super** es el ARM64 con GPU más barato que existe y tiene soporte de NVIDIA
  (JetPack). Es la única pieza que permite preguntar «¿la célula con GPU gana a la de CPU en este
  banco?», que es una pregunta del organismo, no de infraestructura.
- **Radxa Cubie A7Z** es el ARM64 más barato con 8 GB. No sirve para inferir con un modelo de 3B, y
  **eso es exactamente lo que hace falta**: una célula que sólo pueda hacer *ingress* prueba que el
  tejido tolera nodos desiguales, que es la tesis del ADR 0004.
- **Ninguna de las dos es un clúster.** Dos placas no son heterogeneidad de centro de datos, y los
  papers de `18-heterogeneous-2024-2025.md` que piden GPUs dispares siguen bloqueados con ellas.

## 3 · Qué se puede probar **sin** cada pieza

| sin | se puede | no se puede |
| --- | --- | --- |
| sin nada | vía A completa, vía B con dos procesos locales | ninguna vía C |
| sólo Jetson | ARM64 + GPU real, perfil de una célula | tolerar un nodo desigual |
| sólo Radxa | ARM64 + *ingress* real | inferencia con modelo |
| las dos | **vía C**: dos placas con `uname -a` | heterogeneidad de centro de datos |

## 4 · El orden que menos dinero arriesga

1. **Ruta 1 de la vía C** (cross-compile): 20 minutos, $0. Dice si el workspace compila para ARM64.
   Estado: **bloqueado en `ring`**, ver [`hardware-blocked-v40.md`](hardware-blocked-v40.md).
2. **Dos procesos locales** (vía B): ~1 sesión, $0. Dice si el paralelismo aporta algo antes de pagar
   por dos máquinas.
3. **Radxa** ($60): la pieza más barata que da un `uname -a` de ARM64 real.
4. **Jetson** ($249): sólo después de (3), y sólo si la pregunta «GPU vs CPU en esta célula» sigue
   abierta.

Gastar los $360 antes de (1) y (2) sería pagar por responder una pregunta que no se ha formulado.

## 5 · Lo que este documento NO hace

- **No ha comprado nada.** No hay placa, no hay `uname -a`, y la vía C no se cumple por ello.
- **No incluye precios verificados.** Los importes son de catálogo y cambian con el tiempo y el país;
  se citan como orden de magnitud, no como presupuesto.
- **No promete que la vía C se cumpla con las dos placas.** Se cumple con **dos `uname -a` distintos**,
  que es más fácil de lo que suena pero sigue requiriendo las dos.
