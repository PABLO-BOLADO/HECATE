# ADR 0012 · Gossip firmado con ed25519, y por qué no se firma con HMAC

- **Estado:** aceptado
- **Fecha:** 2026-10-28
- **Fase:** 9 del roadmap (`v1.5.0`)
- **Relacionado:** [ADR 0009](0009-transport-decision.md) (la otra decisión de dependencias)

## Contexto

Hasta `v1.4.0`, `POST /v1/gossip` se protegía con **un token compartido** en
`Authorization: Bearer <token>`. Eso resuelve una parte del problema y deja la otra:

| Propiedad | Token compartido | Firma por nodo |
| --- | --- | --- |
| Un tercero sin credencial no puede anunciarse | sí | sí |
| Un nodo con credencial no puede **suplantar** a otro | **no** | sí |
| Se puede auditar quién anunció qué | **no** | sí |
| Rotar la credencial de un nodo sin tocar los demás | **no** | sí |

En un enjambre, la segunda fila es la que importa: cualquier nodo del clúster conoce el token, así
que cualquiera puede anunciarse como cualquier otro y recibir el tráfico ajeno. El propio
`STATUS.md` lo tenía anotado como hueco de seguridad.

## Opciones consideradas

| Opción | Coste | Por qué se descarta o se elige |
| --- | --- | --- |
| **A · HMAC-SHA256 con secreto compartido** | 2 cajas (`hmac`, `sha2`) | se descarta: **no añade lo que falta**. Con un secreto compartido, cualquier titular puede verificar y por tanto **falsificar**. El problema es de identidad, no de integridad |
| **B · Firma ed25519 con `ed25519-dalek`** | **25 cajas medidas** (ver abajo) | **se elige**: cada nodo tiene su clave, verificar no permite firmar, y el mensaje se puede reenviar entre nodos sin compartir secreto |
| **C · mTLS con certificados** | `rustls` + CA + rotación | se descarta para esta fase: resuelve lo mismo que B y añade una PKI que este repositorio no tiene; el coste es mayor y el beneficio, idéntico |
| **D · No hacer nada y documentarlo** | ninguno | se descarta: es un hueco de seguridad con exploit trivial en la LAN, no una limitación de rendimiento |

## Coste real medido (no estimado)

El ADR 0009 critica justificadamente que el coste de `quinn` era «estimación del ecosistema, no
medida aquí». Este ADR no repite ese error: las cifras salen de `cargo fetch` sobre el árbol real.

| Métrica | Antes | Después | Δ |
| --- | --- | --- | --- |
| Cajas en `Cargo.lock` | 178 | 203 | **+25** |
| Cajas declaradas en `[workspace.dependencies]` | 8 | 10 | +2 |
| Cajas con código nativo propio | 0 | 1 (`getrandom`) | +1 |

Las 25 son: `ed25519-dalek`, `ed25519`, `signature`, `curve25519-dalek`,
`curve25519-dalek-derive`, `fiat-crypto`, `sha2`, `digest`, `block-buffer`, `crypto-common`,
`generic-array`, `typenum`, `subtle`, `zeroize`, `cpufeatures`, `getrandom`, `rand_core`,
`der`, `spki`, `pkcs8`, `const-oid`, `base64ct`, `rustc_version`, `semver`, `version_check`.

`getrandom` y `rand_core` ya estaban en el árbol por otras rutas, pero el conflicto de versiones
obliga a contarlas.

## Decisión

**Se firma con ed25519 y se verifica con `verify_strict`.** Las reglas concretas:

1. **Lo que se firma no es la salida de `serde_json`.** Se firma una codificación canónica propia
   con prefijo de dominio (`hecate-gossip-v1`) y cada campo precedido de su longitud en `u32`
   big-endian. Un serializador puede cambiar el orden o el formato entre versiones y la firma
   pasaría a significar otra cosa sin que nadie lo notara.
2. **La clave pública entra en los bytes firmados.** Si quedara fuera, un atacante podría
   sustituirla y volver a firmar sobre el mismo mensaje.
3. **La firma no se exige por defecto.** `--require-signed-gossip` la exige; sin la bandera, una
   flota anterior a `v1.5.0` sigue funcionando. Lo que **nunca** se acepta es una firma presente
   y rota: dar por autenticado lo que no lo está es peor que no pedir nada.
4. **El emparejamiento `node_id → clave` es TOFU.** Una firma válida prueba *quién firmó*, no *a
   quién representa*: `node_id` es una cadena que el emisor elige. El primer contacto fija la
   clave y un cambio posterior para el mismo nombre se rechaza.
5. **La clave no se genera al azar en cada arranque.** Una clave efímera rompería el pin del
   primer contacto. Se deriva de una semilla que el operador conserva: `HECATE_GOSSIP_SEED` o
   `--gossip-seed-file`.

## Consecuencias

- **Mejora:** un nodo con el token ya no puede suplantar a otro. El anuncio no se puede alterar en
  tránsito. El coste está medido, no estimado.
- **Empeora:** +25 cajas. Un `ed25519-dalek` con `default-features = false` evita `pkcs8`/`der`/`spki`
  sólo parcialmente: vienen por la caja `ed25519` que `ed25519-dalek` usa para el tipo de firma.
- **Queda abierto:** el **primer** anuncio de un nodo desconocido sigue siendo creíble por defecto.
  Cerrarlo exige una lista de claves permitidas (o una CA), que este repositorio no tiene. El hueco
  está declarado en el docstring de `mesh_discovery::signing`, en `STATUS.md` §4.1 y en el
  `CHANGELOG`.
- **Reabrir esta decisión** tiene sentido si aparece una PKI: entonces el punto 4 deja de hacer
  falta y TOFU se sustituye por verificación de cadena.
