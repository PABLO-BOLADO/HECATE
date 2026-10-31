#!/usr/bin/env bash
#
# Reconstruye las etiquetas historicas que faltaban, con evidencia y sin inventar ninguna.
#
# # Por que existe
#
# El historial tenia 36 etiquetas y 39 secciones en el CHANGELOG. Faltaban `v0.1.0`, `v0.2.0` y
# `v0.5.1`, y publicar un rango de versiones con tres huecos hace que `git tag --list` mienta sobre
# lo que se publico.
#
# # El criterio, y por que este
#
# Se comprobo que las etiquetas existentes apuntan al commit en el que `Cargo.toml` cambia de
# version:
#
#   v0.9.0 -> 1bd7f54   (primer commit con version = "0.9.0")
#   v1.0.0 -> 041f68e   (primer commit con version = "1.0.0")
#   v3.3.0 -> 59aec3d   (primer commit con version = "3.3.0")
#
# Ese es el criterio que se aplica aqui, y no `HEAD` ni la fecha: una etiqueta sobre un commit cuyo
# `Cargo.toml` dice otra version publica algo que no es esa version, que es exactamente el fallo de
# la `v2.0.0` que `tag-release.sh` documenta.
#
# # Lo que NO se hace
#
# `v0.5.1` **no se crea**. Su seccion existe en el CHANGELOG pero la version nunca estuvo en
# `Cargo.toml`: entre `0.5.0` (`0ec0bf6`) y `0.6.0` (`f05f304`) no hay ningun commit que la declare.
# Elegir uno a ojo seria inventar el dato, y una etiqueta inventada es peor que una ausente, porque
# la ausente se ve y la inventada no.

set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

crear() {
    local etiqueta="$1" commit="$2" mensaje="$3"
    if git rev-parse --verify "refs/tags/$etiqueta" >/dev/null 2>&1; then
        echo "  $etiqueta ya existe, se deja como esta"
        return
    fi
    GIT_COMMITTER_DATE="$(git log -1 --format=%aI "$commit")" \
        git tag -a "$etiqueta" "$commit" -m "$mensaje"
    echo "  $etiqueta -> $(git rev-parse --short "$commit")"
}

echo "reconstruyendo etiquetas historicas"

# 0.1.0 es el commit inicial: no hay `Cargo.toml` todavia, asi que la version no se puede leer de
# el. Se usa el primer commit porque es la unica definicion comprobable de «la version 0.1.0».
crear v0.1.0 23460f9 "HECATE 0.1.0 — estructura inicial, reconstruida desde el commit inicial.
No hay Cargo.toml en este commit: la version 0.1.0 se define por ser el primer commit del
repositorio y asi consta en el CHANGELOG."

crear v0.2.0 7f5acd0 "HECATE 0.2.0 — arquitectura hibrida Rust+Tokio / Python+PyTorch sobre gRPC.
Primer commit cuyo Cargo.toml declara version = \"0.2.0\"."

echo
echo "v0.5.1 NO se crea: su seccion existe en el CHANGELOG pero ningun commit declara esa version"
echo "en Cargo.toml. Ver el comentario de la cabecera de este script."
