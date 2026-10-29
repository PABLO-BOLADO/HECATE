# Cómo conviven OneDrive y GitHub

- **Fecha:** 2026-10-29
- **Versión:** 3.1.1
- **Relacionado:** [`onedrive-shield.md`](onedrive-shield.md) · [`scripts/fix-git-dir.ps1`](../../scripts/fix-git-dir.ps1)

## 1. Las tres piezas

| Pieza | Ruta | Para qué |
| --- | --- | --- |
| Árbol de trabajo | `C:\Users\josep\OneDrive\Escritorio\HECATE` | Editar. OneDrive lo copia a la nube. |
| Repositorio real | `C:\Users\josep\Projects\hecate-git` | Objetos, historia, ramas. **Fuera** de OneDrive. |
| Remoto | `github.com:PABLO-BOLADO/HECATE.git` | Copia publicada. |

El enlace entre la primera y la segunda es el fichero `.git` de 42 bytes:

```
gitdir: C:/Users/josep/Projects/hecate-git
```

**Las dos copias son requisito, no accidente.** El árbol está en OneDrive porque se quiere respaldo
en la nube; el repositorio está fuera porque OneDrive sincronizando un `.git` real acaba en objetos
corruptos e índices bloqueados. El mecanismo de puntero existe exactamente para que las dos cosas
convivan: el software (OneDrive) ve ficheros normales y git ve su repositorio donde quiere.

Consecuencia que hay que tener presente: **el árbol de OneDrive es desechable**. Si se pierde, se
recupera con `git clone` desde el repositorio real o desde GitHub. Lo que no se puede perder es
`Projects\hecate-git`.

## 2. El ciclo normal

```powershell
cd 'C:\Users\josep\OneDrive\Escritorio\HECATE'

git status                      # ¿qué ha cambiado?
git add <rutas explícitas>      # ver §4: nunca `git add -A`
git commit -F "$env:TEMP\msg.txt"
git push origin main
```

`git push` ejecuta el hook `pre-push`, que corre `scripts/verify.sh` sobre los planos que el push
toca. Si la verificación falla, el push se aborta. No hay CI en la nube: el hook **es** el CI.

### Verificar que OneDrive no ha roto nada

```powershell
pwsh -File scripts/fix-git-dir.ps1 -Check      # código 0 = puntero sano
git status                                      # no debe decir «not a git repository»
git rev-parse HEAD                              # debe devolver un hash
```

Las tres las ejecuta también `scripts/verify.sh` en su preflight, así que un `push` normal ya cubre
la comprobación. La cuarta, que compara lo local con lo publicado:

```powershell
git fetch origin --quiet
git rev-parse HEAD; git rev-parse origin/main   # tienen que coincidir tras un push
```

## 3. Si `.git` se rompe

El síntoma es `fatal: not a git repository (or any of the parent directories)` y suele venir de que
OneDrive sustituyó el puntero por un directorio vacío. **No se ha perdido nada.**

```powershell
# 1. Reparar
pwsh -File scripts/fix-git-dir.ps1

# 2. Comprobar
git rev-parse HEAD
```

Y si por lo que sea el script no está disponible o no se puede ejecutar:

```powershell
# A mano: quitar el directorio espurio y recrear el puntero
cmd /c "rmdir /s /q .git"
Set-Content -Path '.git' -Value 'gitdir: C:/Users/josep/Projects/hecate-git' -Encoding ascii -NoNewline
cmd /c "attrib +r +h +s .git"
```

### El atajo que funciona aunque el puntero esté roto

```powershell
$env:GIT_DIR='C:/Users/josep/Projects/hecate-git'
$env:GIT_WORK_TREE='C:/Users/josep/OneDrive/Escritorio/HECATE'
git status
```

Con esas dos variables, git **ni mira** el fichero `.git`. Es la protección real: se usó durante
toda la sesión en la que OneDrive rompió el puntero tres veces, y ningún commit se perdió.

### Si el repositorio real no está

```powershell
git clone https://github.com/PABLO-BOLADO/HECATE.git 'C:\Users\josep\Projects\hecate-git'
```

Se pierde lo que no estuviera publicado, que es lo mismo que se pierde en cualquier otro escenario.
Por eso el ciclo de §2 termina en `push`.

## 4. Dos sesiones a la vez: el problema del índice compartido

Este árbol y `Projects\hecate-git` comparten **un solo índice**. Si dos sesiones hacen `git add` en
momentos distintos, la segunda publica también lo que la primera dejó preparado. Ocurrió: un commit
afirmaba que un fichero no viajaba, y viajaba.

Reglas:

1. **`git add` con rutas explícitas**, nunca `git add -A` ni `git add .`.
2. Comprobar qué va a entrar antes de confirmar:

   ```powershell
   git diff --cached --name-only
   ```

3. Si hay ficheros ajenos preparados, no se quitan con `git reset` (eso se los quita a la otra
   sesión): se confirman con la tuya y se asume, o se apartan:

   ```powershell
   git stash push -m 'otra-sesion' -- <rutas ajenas>
   git commit ...
   git stash pop 'stash@{0}'        # con comillas: PowerShell se come las llaves
   ```

4. Para trabajo largo en paralelo, cada sesión debería usar su propio clon (`git clone` del
   repositorio real a otra ruta) o un `git worktree`. Es la única forma de tener índices separados.

## 5. Lo que este documento no hace

- **No saca el proyecto de OneDrive.** El árbol se queda donde está.
- **No promete que OneDrive deje de tocar el puntero.** Se midió que el atributo de sólo lectura no
  impide borrar; lo que hay es detección y reparación en dos segundos. Ver
  [`onedrive-shield.md`](onedrive-shield.md) §2.
- **No resuelve el índice compartido.** Lo documenta y da la disciplina; la solución de verdad es un
  clon por sesión.
