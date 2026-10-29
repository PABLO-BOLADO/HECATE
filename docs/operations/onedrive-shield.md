# El puntero `.git` y OneDrive

- **Fecha:** 2026-10-29
- **Versión:** 3.1.1
- **Script:** [`scripts/fix-git-dir.ps1`](../../scripts/fix-git-dir.ps1)
- **Pruebas:** [`scripts/fix-git-dir.tests.ps1`](../../scripts/fix-git-dir.tests.ps1)

## 1. Por qué el repositorio no está donde parece

El árbol de trabajo vive en `C:\Users\josep\OneDrive\Escritorio\HECATE`, dentro de OneDrive, porque
se quiere tener copia en la nube **y** en GitHub a la vez. El repositorio de git **no** vive ahí:

```
C:\Users\josep\OneDrive\Escritorio\HECATE\     <- árbol de trabajo (OneDrive)
C:\Users\josep\Projects\hecate-git\            <- repositorio real (fuera de OneDrive)
```

El enlace entre los dos es un **fichero** llamado `.git` de 42 bytes con una sola línea:

```
gitdir: C:/Users/josep/Projects/hecate-git
```

No es una configuración exótica: es el mismo mecanismo que usan los *submodules* y los *worktrees*.
Existe justo para esto — que el directorio con los objetos pueda estar donde OneDrive no lo toque.

## 2. El fallo que ocurrió, y qué se midió

OneDrive sustituyó ese fichero por un **directorio vacío** tres veces en una sola sesión. `git`
empezó a responder `fatal: not a git repository` y parecía que se había perdido todo. **No se perdió
nada**: los objetos estaban intactos en `Projects\hecate-git` y lo único roto era el puntero.

### Lo que `attrib +r +h +s` hace y lo que no

El blindaje por atributos se probó antes de documentarlo, en un directorio temporal y no en el
repositorio real:

| Operación sobre un `.git` con `+r +h +s` | Resultado |
| --- | --- |
| Sobrescribir el contenido | **Bloqueada** — `UnauthorizedAccessException` |
| **Borrar el fichero** | **Permitida** |

Conclusión, y hay que decirla porque el nombre «blindaje» invita a creer otra cosa: **el atributo de
sólo lectura no impide el borrado en NTFS**. Participa en la escritura, no en la eliminación.
OneDrive reemplaza borrando y creando, así que:

- **Reduce** el riesgo de corrupción en sitio (un editor o una herramienta truncando el fichero).
- **No elimina** el riesgo de reemplazo, que es el que se observó.

Lo que de verdad hace recuperable el fallo es otra cosa: el repositorio real está fuera de OneDrive,
y recrear el puntero cuesta un comando. Eso es lo que hay implementado.

## 3. Qué hay puesto

1. **Atributos `R + H + S`** en el fichero `.git`. Barato, inofensivo, y corta la corrupción en
   sitio.
2. **`scripts/fix-git-dir.ps1`**: detecta el directorio espurio, lo elimina y recrea el puntero con
   los atributos. Idempotente. Con `-Check` sólo mira y devuelve código de salida — es lo que usa
   `verify.sh` y la verificación de release.
3. **Comprobación en `scripts/verify.sh`**, en el preflight y antes de compilar: si el puntero está
   roto, la verificación se detiene con el comando exacto que hay que ejecutar. Un fallo que se
   diagnostica en dos segundos no cuesta una tarde.
4. **`GIT_DIR` / `GIT_WORK_TREE`** como escape para trabajar aunque el puntero esté roto:

   ```powershell
   $env:GIT_DIR='C:/Users/josep/Projects/hecate-git'
   $env:GIT_WORK_TREE='C:/Users/josep/OneDrive/Escritorio/HECATE'
   git status
   ```

   Esta es la protección **real**: con esas dos variables, git ni mira el fichero `.git`. Se usó
   durante toda la sesión en la que OneDrive lo rompió tres veces, y ningún commit se perdió.

### El límite de seguridad del script

`fix-git-dir.ps1` **se niega a borrar** un `.git` que sea un directorio y contenga `HEAD` y
`objects`. Eso no es el fallo de OneDrive: es un clon normal, y borrarlo sí perdería trabajo. Está
en el código y tiene su prueba.

## 4. Uso

```powershell
# Reparar (idempotente: si ya está bien, no hace nada)
pwsh -File scripts/fix-git-dir.ps1

# Sólo comprobar; sale con código distinto de cero si está roto
pwsh -File scripts/fix-git-dir.ps1 -Check
if ($LASTEXITCODE -ne 0) { 'el puntero .git esta roto' }

# Otro árbol u otro repositorio
pwsh -File scripts/fix-git-dir.ps1 -RepoPath C:\otro\arbol -GitDir D:/repos/x
```

## 5. Pruebas

```powershell
pwsh -File scripts/fix-git-dir.tests.ps1
```

Seis escenarios, catorce comprobaciones: directorio vacío reparado, **repositorio real no tocado**,
puntero con destino equivocado corregido, `-Check` fallando sobre roto **sin reparar**, `-Check`
pasando sobre sano, e idempotencia.

Está escrito como arnés autónomo y no con Pester a propósito: en esta máquina convive **Pester 3.4**
(el que trae Windows) con Pester 5 en otros equipos, y su sintaxis no es compatible. Un test que sólo
corre en una de las dos versiones se rompe al cambiar de máquina.

## 6. Lo que este documento no promete

- **No promete que OneDrive deje de tocar el fichero.** Se midió que puede borrarlo aunque esté en
  sólo lectura. Lo que promete es que el fallo se detecta y se repara en dos segundos.
- **No propone sacar el proyecto de OneDrive.** El árbol se queda donde está, porque la copia en la
  nube es parte del requisito y el mecanismo de puntero existe precisamente para que las dos cosas
  convivan.
- **No cubre el escenario de dos sesiones a la vez.** Compartir un índice entre dos checkouts del
  mismo repositorio hace que `git add` de una sesión pueda arrastrar ficheros de la otra. Para
  trabajar en paralelo, cada sesión debe usar su propio `clone` o `worktree` y hacer `git add` con
  rutas explícitas. Ver [`sync-workflow.md`](sync-workflow.md).
