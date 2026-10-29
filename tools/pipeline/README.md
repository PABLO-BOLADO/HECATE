# Pipeline VCS <-> Escritorio <-> OneDrive

Documentacion de por que este repositorio de codigo vive dentro de OneDrive,
como se mantiene sano y que hacer cuando algo va mal.

---

## 1. El problema de partida (medido el 2026-10-28)

El Escritorio de Windows **es** una carpeta de OneDrive
(`C:\Users\josep\OneDrive\Escritorio`). Eso significa que cada cambio de
fichero en un repositorio pasa primero por el cliente de sincronizacion.

Con los 4 repos (AUTO_TARDEO, HECATE, MESH_SILOS, SANTANDER_VERTICAL) dentro,
la situacion era:

| Metrica | Valor inicial |
| --- | --- |
| Ficheros en la raiz de OneDrive | 353.621 |
| Volumen logico | 277,13 GB |
| Artefactos de build (regenerables) | 316.529 ficheros / 90,99 GB |
| Cola de subida pendiente | 3,98 GB / 2.374 ficheros (ETA 2h20m) |
| Subidas fallidas | 17.188 ficheros / 3,2 GB |
| Working tree de AUTO_TARDEO en la nube | 94,8 % (26.392 de 27.837) |
| Objetos de `.git` de AUTO_TARDEO en la nube | 256 de 277 |

### Por que fallaba el push

Los `.pack` / `.idx` de Git estaban como *placeholders* (solo en la nube).
Git no puede hacer `mmap` sobre un fichero que no esta en disco, asi que:

```
fatal: mmap failed: Invalid argument
remote: fatal: early EOF
error: remote unpack failed: index-pack failed
```

No era un problema de red ni de corrupcion: `git fsck` pasaba. Era Git
operando sobre ficheros que no existian localmente.

### Por que habia "conflictos"

**No habia conflictos de OneDrive.** No existe ni un solo fichero
`"nombre" (PC's conflicted copy ...)` en toda la nube. Los conflictos eran:

1. **De Git**: AUTO_TARDEO con 15 commits sin pushear, HECATE con 7 ficheros
   modificados sin commitear, MESH_SILOS con 8 ramas (2 por delante).
2. **Mecanicos**: al saturarse la cola de subida, la nube conservaba la version
   antigua del fichero. Al reconectar, OneDrive aplica *ultimo escritor gana*
   y **sobrescribe el working tree**. Git ve esa sobrescritura como
   modificaciones o borrados espurios, y ahi aparecen los conflictos de merge.

Es decir: **el conflicto no era de merge, era la nube pisando el codigo**.

---

## 2. Estado actual (despues de la intervencion)

| Metrica | Antes | Ahora |
| --- | --- | --- |
| Ficheros en `OneDrive\Escritorio` | 353.621 | **40.576** |
| Volumen logico del Escritorio | 277,13 GB | **3,31 GB** |
| Cola de subida (`BytesToUpload`) | 3.980.418.891 | **0** |
| Ficheros en cola (`FilesToUpload`) | 2.374 | **0** |
| Subidas fallidas | 17.188 | **0** |
| `git status` (AUTO_TARDEO) | 347-941 ms | **42 ms** |
| `git status` (HECATE) | 941 ms | **47 ms** |
| Objetos de `.git` en la nube | 256/277 (AUTO_TARDEO) | **0 en los 4** |

Ademas:

- Los 15 commits de AUTO_TARDEO estan subidos a GitHub (`306370b..12e4623`).
- `git fsck --full` pasa limpio en los 4 repos.
- Los 4 repos estan sincronizados con su remoto (`## main...origin/main`).

---

## 3. Las tres reglas que sostienen esto

### Regla 1 - `.git` SIEMPRE en local, nunca en la nube

Git necesita `mmap` sobre sus packs. Un pack en la nube rompe el push de forma
inexplicable. Por eso el `.git` de cada repo se marca con `attrib +P` (siempre
disponible) y `-U` (no "solo en linea").

```powershell
attrib +P -U "C:\Users\josep\OneDrive\Escritorio\<REPO>\.git" /S /D
```

Esto NO es lo mismo que "el repo esta en la nube": el codigo y el historial
siguen en OneDrive y en GitHub. Solo los ficheros binarios del pack se
materializan en local. Es la excepcion tecnica que hace posible todo lo demas.

### Regla 2 - **NUNCA** usar junctions dentro de OneDrive

> **Esto se intento y se deshizo. Debe quedar escrito para no repetirlo.**

`.gitignore` protege a Git, **no a OneDrive**. OneDrive sincroniza `target/`,
`node_modules/` y `.venv/` igual, y eso satura su cola global. La tentacion es
moverlos fuera con una junction (o `mklink /J`). **No funciona y rompe OneDrive.**

#### Por que una junction rompe la sincronizacion

Cuando una carpeta sincronizada se sustituye por una junction, OneDrive conserva
en su base de datos los registros de los ficheros que habia ahi. Al intentar
reconciliarlos no puede crear el *placeholder* porque el destino esta fuera de la
raiz de sincronizacion, y **reintenta en bucle indefinidamente**:

```
WinboxConvertToPlaceholder -> UnexpectedFailure
PlaceholderHelpers::UpdateInSyncStateAndIdentity   (x3.024 en un solo log)
```

Sintomas medidos el 2026-10-28:

| Sintoma | Valor observado |
| --- | --- |
| CPU de `OneDrive.exe` | 93-120 % de un nucleo, sostenido |
| E/S de disco | 0 lecturas, 0 escrituras |
| `scanState` | `1` con `drivesScanRequested = 1` y `fullScanCount = 0` |
| Registros huerfanos en la nube | 131.689 (`125.450` `.o`, `1.704` `.rmeta`) |
| Subidas nuevas | **0** (`UploadBatch` = 0 desde el reinicio) |

Consecuencia real: **OneDrive dejaba de subir cualquier fichero nuevo**, incluidos
documentos del usuario. No es lentitud: es un bloqueo.

Ademas, una junction rompe `git` de forma sutil: `git status` puede seguir
funcionando mientras el arbol real esta en otro sitio, y una restauracion de
OneDrive puede dejar el repositorio apuntando a datos ya movidos.

#### Que hacer en su lugar

Si algun dia hace falta sacar los artefactos de OneDrive, la unica via segura es
**mover el repositorio completo fuera de OneDrive** (por ejemplo a
`C:\Users\josep\Projects\`), no enlazar carpetas sueltas dentro. Un `git clone`
desde GitHub lo hace sin riesgo, porque el remoto es la fuente de verdad.

Mientras los repos vivan dentro de OneDrive, los artefactos **deben quedarse
tambien dentro**. Se acepta el coste de indexacion a cambio de que la nube
funcione.

#### Como detectar y deshacer una junction

```powershell
# Detectar: cualquier carpeta de OneDrive con atributo ReparsePoint y destino
$root = 'C:\Users\josep\OneDrive'
Get-ChildItem $root -Recurse -Force -Directory -ErrorAction SilentlyContinue |
  Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint -and $_.Target } |
  Select-Object FullName, Target

# Deshacer: parar OneDrive, quitar el enlace (NO borra datos) y devolver los datos
Stop-Process -Name OneDrive -Force
cmd /c 'rmdir "RUTA\DE\LA\JUNCTION"'          # solo elimina el enlace
Move-Item 'DESTINO' 'RUTA\DE\LA\JUNCTION'     # mismo volumen = renombrado
```

### Regla 3 - Defender no escanea los repos

Defender interceptaba cada escritura con `WdFilter`. Se han excluido las cuatro
carpetas de repo.

```powershell
Add-MpPreference -ExclusionPath "C:\Users\josep\OneDrive\Escritorio\<REPO>"
```

Esto es rendimiento puro: no afecta a la sincronizacion ni al estado de la nube.

---

## 4. El script de pipeline

`Pipeline-Git.ps1` (esta carpeta, `HECATE/tools/pipeline/`) centraliza el
diagnostico y la reparacion.

```powershell
# Diagnostica, repara y deja el repo listo para operar contra la red
.\Pipeline-Git.ps1 -Repo HECATE -Action doctor

# Solo el estado, sin tocar nada
.\Pipeline-Git.ps1 -Repo MESH_SILOS -Action status
```

Que hace `doctor`:

1. Fija `.git` en local (`attrib +P -U`).
2. Hidrata los objetos de `.git` que quedaran en la nube.
3. Ejecuta `git fsck --full` y avisa si el repo esta corrupto.
4. Aplica `core.untrackedCache`, `core.commitGraph`, `gc.auto=256`,
   `feature.manyFiles`.
5. Muestra el estado de la cola global de OneDrive.

> `core.fsmonitor` esta desactivado a proposito: el watcher nativo de Windows
> falla en esta maquina con `error: cannot spawn windows`.

---

## 5. Cuando algo va mal

### El push falla con `mmap failed` o `early EOF`

Es el sintoma clasico de packs en la nube. Ejecuta:

```powershell
.\Pipeline-Git.ps1 -Repo <REPO> -Action doctor
```

Si persiste, hidrata el pack a mano (fuerza la descarga):

```powershell
attrib +P -U "C:\Users\josep\OneDrive\Escritorio\<REPO>\.git\*" /S /D
```

### OneDrive va lento y la cola no baja

Comprueba la cola:

```powershell
.\Pipeline-Git.ps1 -Repo <REPO> -Action status
```

Si `FilesToUpload` es alto, mira que no haya reaparecido una carpeta de
artefactos sin junction (un `npm install` recrea `node_modules` real si la
junction no existe).

Reiniciar OneDrive fuerza una reindexacion completa y suele vaciar la cola:

```powershell
Stop-Process -Name OneDrive -Force
Start-Process "$env:LOCALAPPDATA\Microsoft\OneDrive\OneDrive.exe" -ArgumentList '/background'
```

### OneDrive consume CPU al 100 % con el disco a cero

Casi siempre es una junction (ver Regla 2). Comprueba primero si hay alguna:

```powershell
$root = 'C:\Users\josep\OneDrive'
Get-ChildItem $root -Recurse -Force -Directory -ErrorAction SilentlyContinue |
  Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint -and $_.Target } |
  Select-Object FullName, Target
```

Si aparece alguna, quitela y devuelva los datos (procedimiento en la Regla 2).
Despues reinicia OneDrive para reconstruir su cache:

```powershell
Stop-Process -Name OneDrive -Force
Start-Process "$env:LOCALAPPDATA\Microsoft\OneDrive\OneDrive.exe" -ArgumentList '/reset'
```

Como confirmar que el bucle se ha cortado: en los `.odl` de
`%LOCALAPPDATA%\Microsoft\OneDrive\logs\Personal` no debe aparecer ni una sola vez
`Winbox placeholder operation failed`.

### Un artefacto aparece como junction sin haberla creado tu

Alguien (o un script viejo) la recreo. El script `Move-ArtifactOutOfOneDrive.ps1`
que llego a existir en esta carpeta se elimino por esta razon: creaba junctions y
dejaba OneDrive en bucle. No lo restaures.

---

## 6. Que NO se ha tocado

- Los repos siguen en `OneDrive\Escritorio`. El codigo **y los artefactos** siguen
  en la nube, porque el usuario exige tenerlo todo respaldado.
- No se ha borrado ni un solo fichero de datos personales.
- Los 4 repos siguen apuntando a sus remotos SSH de GitHub.
- La cuenta de OneDrive (Microsoft 365 Personal) sigue igual.

Se intento sacar los artefactos a `C:\Users\josep\Projects\` con junctions y
**se revirtio por completo**: OneDrive dejaba de subir cualquier fichero nuevo.
Los 349.240 ficheros volvieron a su sitio. Ver Regla 2.

---

## 7. Idea de fondo

**El codigo no necesita OneDrive: GitHub ya es el backup.**

OneDrive aporta una copia mas, pero a cambio de la diferencia entre tener
`git status` a 42 ms y a 941 ms, y entre poder pushear o no. Si algun dia
migrar los repos fuera de OneDrive (por ejemplo a `C:\Users\josep\Projects\`)
ganaria aun mas, porque se eliminarian las junctions y el cliente de
sincronizacion dejaria de interceptar el arbol de trabajo.

Ese cambio se puede hacer con `git clone` desde GitHub, sin riesgo, porque
tras esta intervencion los 4 repos estan íntegros y sincronizados.
