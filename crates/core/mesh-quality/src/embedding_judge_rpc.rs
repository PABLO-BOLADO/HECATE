//! Juez por embeddings, hablado con un sidecar de Python por un protocolo binario.
//!
//! # Qué aporta sobre [`crate::reference::ReferenceEvaluator`]
//!
//! `ReferenceEvaluator` mide **Jaccard**: cuántos tokens comparte la respuesta con la referencia. Es
//! aritmética exacta y no necesita nada, pero castiga la paráfrasis —«el gato descansa» y «el felino
//! duerme» no comparten ni un token— y premia repetir palabras.
//!
//! El juez por embeddings mide **similitud semántica**: dos frases que dicen lo mismo con otras
//! palabras quedan cerca. Medido en el prompt 57 sobre el banco: `R²` **0,0372** frente a **0,0735**
//! del de referencia, y acuerdo inter-juez κ **0,8733**. No es un juez perfecto; es un juez
//! **distinto**, y el acuerdo alto dice que mide casi lo mismo por otro camino.
//!
//! # Por qué un sidecar y no una implementación en Rust
//!
//! El modelo es `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensiones, en PyTorch. Portarlo a
//! Rust exigiría `candle` o `ort` —cientos de kilobytes de dependencia y un runtime de inferencia
//! dentro del crate que hoy no tiene **ni una**—. El códec y la aritmética sí son de Rust; el modelo
//! se queda donde ya funciona.
//!
//! # Por qué el protocolo es binario
//!
//! Porque este crate tiene **cero dependencias a propósito** y no puede usar `serde_json`. El
//! protocolo está documentado en `scripts/embedding_judge_sidecar.py`: enteros de longitud en orden
//! de red, cadenas UTF-8, `f64` para las notas.
//!
//! # El criterio de seguridad, y es el que importa
//!
//! Si el sidecar no está, no arranca o se cae, esta implementación **no falla**: cae al Jaccard de
//! [`ReferenceEvaluator`] y lo cuenta. Un juez que devuelve error cuando el proceso auxiliar no está
//! convertiría un nodo sano en un nodo que no puntúa, y el enrutado por calidad dejaría de funcionar
//! por una dependencia opcional.
//!
//! # The deadline (prompt 101-bis, D1)
//!
//! "Falls" used to cover a sidecar that is absent or that dies. It did not cover one that
//! **stays alive and says nothing**: the reply was read with a blocking `read_exact` and no
//! deadline, under the client's mutex, so a mute sidecar kept every caller waiting forever. The
//! pipe I/O now lives on a thread of its own and the caller waits for the reply with a deadline
//! ([`Plazos`]). When it expires the sidecar is killed, marked [`EstadoDelSidecar::Caido`], and
//! the score falls to Jaccard, counted in [`EmbeddingJudgeClient::caidas`] and in
//! [`EmbeddingJudgeClient::plazos_vencidos`].
//!
//! The call is still **blocking** for up to the deadline. A caller on an async runtime has to
//! move it off the runtime's worker threads; `hecate-node` does so with `spawn_blocking`.

use std::io::{BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Mutex, mpsc};
use std::time::Duration;

use crate::quality::QualityEvaluator;
use crate::reference::ReferenceEvaluator;

/// Operación de cierre del protocolo.
const OP_CERRAR: u8 = 0;
/// Operación de salud: devuelve el nombre del modelo.
const OP_LISTO: u8 = 1;
/// Operación de puntuación por lote.
const OP_PUNTUAR: u8 = 2;

/// Estado de respuesta correcta.
const ESTADO_OK: u8 = 0;

/// Pares máximos por petición. Tiene que coincidir con el del sidecar.
pub const MAX_PARES_POR_PETICION: usize = 4096;

/// Environment variable with the path of the sidecar script. Wins over any search.
pub const VARIABLE_SCRIPT: &str = "HECATE_JUEZ_SCRIPT";
/// Environment variable with the interpreter that runs the sidecar. Wins over any search.
pub const VARIABLE_PYTHON: &str = "HECATE_JUEZ_PYTHON";

/// Environment variable with the deadline of one scoring exchange, in milliseconds.
pub const VARIABLE_PLAZO_MS: &str = "HECATE_JUEZ_PLAZO_MS";
/// Environment variable with the deadline of the sidecar's start-up, in milliseconds.
pub const VARIABLE_PLAZO_DE_ARRANQUE_MS: &str = "HECATE_JUEZ_PLAZO_ARRANQUE_MS";

/// Default deadline of one scoring exchange.
pub const PLAZO_POR_OMISION: Duration = Duration::from_secs(5);
/// Default deadline of the start-up: an interpreter that imports `torch` and loads the model.
pub const PLAZO_DE_ARRANQUE_POR_OMISION: Duration = Duration::from_secs(120);
/// Pairs covered by one deadline in a batch: a batch of `n` pairs gets `1 + n / 50` deadlines.
pub const PARES_POR_PLAZO: usize = 50;

/// The two deadlines of the client.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Plazos {
    /// How long one scoring exchange may take before the sidecar is declared fallen.
    pub puntuacion: Duration,
    /// How long the sidecar may take to answer its first health check.
    pub arranque: Duration,
}

impl Default for Plazos {
    fn default() -> Self {
        Self {
            puntuacion: PLAZO_POR_OMISION,
            arranque: PLAZO_DE_ARRANQUE_POR_OMISION,
        }
    }
}

impl Plazos {
    /// The deadlines of the process environment, or the defaults.
    #[must_use]
    pub fn del_entorno() -> Self {
        Self::resolver(
            std::env::var(VARIABLE_PLAZO_MS).ok().as_deref(),
            std::env::var(VARIABLE_PLAZO_DE_ARRANQUE_MS).ok().as_deref(),
        )
    }

    /// The deadlines as a function of the two raw values (R160).
    ///
    /// A value that is not a positive integer of milliseconds is **ignored**, not obeyed: a
    /// deadline of zero would turn every score into a fall, and that is not something a typo
    /// should be able to do.
    #[must_use]
    pub fn resolver(puntuacion_ms: Option<&str>, arranque_ms: Option<&str>) -> Self {
        let leer = |crudo: Option<&str>, por_omision: Duration| {
            crudo
                .and_then(|texto| texto.trim().parse::<u64>().ok())
                .filter(|milisegundos| *milisegundos > 0)
                .map_or(por_omision, Duration::from_millis)
        };
        Self {
            puntuacion: leer(puntuacion_ms, PLAZO_POR_OMISION),
            arranque: leer(arranque_ms, PLAZO_DE_ARRANQUE_POR_OMISION),
        }
    }

    /// The deadline of a batch of `pares` pairs: `puntuacion * (1 + pares / 50)`.
    #[must_use]
    pub fn de_un_lote(&self, pares: usize) -> Duration {
        let factor = u32::try_from(1 + pares / PARES_POR_PLAZO).unwrap_or(u32::MAX);
        self.puntuacion.saturating_mul(factor)
    }
}

/// Path of the sidecar script, relative to the root of a checkout or of an installation.
const SCRIPT_RELATIVO: [&str; 2] = ["scripts", "embedding_judge_sidecar.py"];

/// Where a path of the sidecar came from. Published so that an operator can tell a configured
/// judge from one that was merely found.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OrigenDeRuta {
    /// The environment variable was set.
    Entorno,
    /// Found walking up from the executable or from the working directory.
    BusquedaRelativa,
    /// Nothing was found at run time: the path baked in at compile time, which only exists on
    /// the machine that built the binary.
    Compilacion,
    /// A bare interpreter name, left for the operating system to find on `PATH`.
    Path,
}

impl OrigenDeRuta {
    /// Stable label for reports.
    #[must_use]
    pub const fn etiqueta(self) -> &'static str {
        match self {
            Self::Entorno => "entorno",
            Self::BusquedaRelativa => "busqueda_relativa",
            Self::Compilacion => "compilacion",
            Self::Path => "path",
        }
    }
}

/// The script and the interpreter the client will launch, each with its origin.
///
/// # The order of precedence, and it is the whole contract (D5)
///
/// 1. **Environment**: [`VARIABLE_SCRIPT`] and [`VARIABLE_PYTHON`]. An empty value counts as unset.
/// 2. **Relative search**, at run time: the first ancestor of the executable's directory, and
///    then of the working directory, that holds `scripts/embedding_judge_sidecar.py`. The
///    interpreter is that root's virtual environment (`.venv/Scripts/python.exe` on Windows,
///    `.venv/bin/python` elsewhere) if it exists.
/// 3. **Last resort**: the script path baked in at compile time, and a bare interpreter name on
///    `PATH`. On a machine that did not build the binary the first does not exist, the sidecar
///    does not start, and the client falls back to Jaccard **counting it** — see
///    [`EmbeddingJudgeClient::caidas`] and [`EmbeddingJudgeClient::estado`].
///
/// Before prompt 101-bis only the third step existed, and it only knew the Windows layout.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ResolucionDelSidecar {
    /// The sidecar script.
    pub script: PathBuf,
    /// Where the script path came from.
    pub origen_del_script: OrigenDeRuta,
    /// The interpreter.
    pub python: PathBuf,
    /// Where the interpreter path came from.
    pub origen_del_python: OrigenDeRuta,
}

impl ResolucionDelSidecar {
    /// Resolves with the process environment, the executable's directory and the working one.
    #[must_use]
    pub fn del_entorno() -> Self {
        let mut partidas = Vec::with_capacity(2);
        if let Some(directorio) = std::env::current_exe()
            .ok()
            .and_then(|exe| exe.parent().map(Path::to_path_buf))
        {
            partidas.push(directorio);
        }
        if let Ok(directorio) = std::env::current_dir() {
            partidas.push(directorio);
        }
        Self::resolver(
            std::env::var_os(VARIABLE_SCRIPT).map(PathBuf::from),
            std::env::var_os(VARIABLE_PYTHON).map(PathBuf::from),
            &partidas,
        )
    }

    /// The resolution as a function of its arguments (R160), so that the order can be tested
    /// without touching the environment of the process.
    #[must_use]
    pub fn resolver(
        script_del_entorno: Option<PathBuf>,
        python_del_entorno: Option<PathBuf>,
        partidas: &[PathBuf],
    ) -> Self {
        let script_del_entorno = script_del_entorno.filter(|ruta| !ruta.as_os_str().is_empty());
        let python_del_entorno = python_del_entorno.filter(|ruta| !ruta.as_os_str().is_empty());
        let relativo: PathBuf = SCRIPT_RELATIVO.iter().collect();
        let raiz_encontrada = partidas.iter().find_map(|partida| {
            partida
                .ancestors()
                .find(|candidata| candidata.join(&relativo).is_file())
                .map(Path::to_path_buf)
        });
        let raiz_de_compilacion = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");

        let (script, origen_del_script) = match (script_del_entorno, raiz_encontrada.as_ref()) {
            (Some(ruta), _) => (ruta, OrigenDeRuta::Entorno),
            (None, Some(raiz)) => (raiz.join(&relativo), OrigenDeRuta::BusquedaRelativa),
            (None, None) => (
                raiz_de_compilacion.join(&relativo),
                OrigenDeRuta::Compilacion,
            ),
        };
        let (python, origen_del_python) = python_del_entorno.map_or_else(
            || {
                let raiz = raiz_encontrada.as_ref().unwrap_or(&raiz_de_compilacion);
                let del_venv = if cfg!(windows) {
                    raiz.join(".venv").join("Scripts").join("python.exe")
                } else {
                    raiz.join(".venv").join("bin").join("python")
                };
                if del_venv.is_file() {
                    (del_venv, OrigenDeRuta::BusquedaRelativa)
                } else {
                    let nombre = if cfg!(windows) { "python" } else { "python3" };
                    (PathBuf::from(nombre), OrigenDeRuta::Path)
                }
            },
            |ruta| (ruta, OrigenDeRuta::Entorno),
        );
        Self {
            script,
            origen_del_script,
            python,
            origen_del_python,
        }
    }
}

/// Si el juez por embeddings está sirviendo o no.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EstadoDelSidecar {
    /// El proceso arrancó y respondió a la comprobación de salud.
    Disponible,
    /// No se pudo arrancar: falta el intérprete, falta el script o falló al arrancar.
    NoArranco,
    /// Arrancó, respondió, y después se cayó o devolvió algo ilegible.
    Caido,
}

impl EstadoDelSidecar {
    /// Etiqueta estable para `/health` y para los informes.
    #[must_use]
    pub const fn etiqueta(self) -> &'static str {
        match self {
            Self::Disponible => "disponible",
            Self::NoArranco => "no_arranco",
            Self::Caido => "caido",
        }
    }
}

/// Un cliente que habla con `scripts/embedding_judge_sidecar.py`.
///
/// # El contrato con el camino de la petición
///
/// Implementa [`QualityEvaluator`], así que se puede inyectar donde ya se inyecta cualquier juez.
/// Pero además expone [`Self::puntuar_con_referencia`], que es lo que **debería** usarse cuando la
/// referencia está disponible: el trait recibe `(prompt, response)` y la consigue del banco por el
/// prompt, mientras que una petición real trae la referencia en el cuerpo. Las dos rutas existen
/// porque las dos se usan.
#[derive(Debug)]
pub struct EmbeddingJudgeClient {
    /// El proceso, si está vivo. `None` cuando no arrancó o se cayó.
    proceso: Mutex<Option<Enlace>>,
    /// El juez al que se cae. También es el que puntúa cuando el prompt no trae referencia.
    reserva: ReferenceEvaluator,
    /// Puntuaciones servidas por el sidecar.
    servidas: AtomicU64,
    /// Puntuaciones que cayeron al Jaccard.
    caidas: AtomicU64,
    /// El estado, para publicarlo sin volver a intentar arrancar.
    estado: Mutex<EstadoDelSidecar>,
    /// Arranque pendiente: `(script, python)`. `None` = ya se intento o nunca se intenta.
    ///
    /// Es lo que hace posible [`Self::perezoso`]: construir el cliente sin pagar los segundos de
    /// cargar el modelo, y arrancarlo en la primera puntuacion de verdad.
    pendiente: Mutex<Option<(PathBuf, PathBuf)>>,
    /// How the paths were resolved. `None` when the caller gave them explicitly or there is no
    /// sidecar at all.
    resolucion: Option<ResolucionDelSidecar>,
    /// The deadlines of the exchanges with the sidecar.
    plazos: Plazos,
    /// Exchanges that ended because the deadline expired: the sidecar was alive and mute.
    plazos_vencidos: AtomicU64,
}

impl std::fmt::Debug for Enlace {
    fn fmt(&self, salida: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        salida.debug_struct("Enlace").finish_non_exhaustive()
    }
}

/// Why an exchange with the sidecar did not produce a reply.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Fallo {
    /// The deadline expired with the sidecar alive: it is mute.
    Plazo,
    /// The pipe broke, the process died, or the reply was not the expected one.
    Roto,
}

/// What the I/O thread sends back for each request.
type Respuesta = std::io::Result<(u8, Vec<u8>)>;

/// The process and the thread that owns its two pipes.
///
/// # Why a thread owns the pipes
///
/// A blocking read on an anonymous pipe cannot be given a deadline portably, and this crate has no
/// dependencies to do it otherwise. The thread does the blocking write and read; the caller waits
/// on a channel, which **can** time out. When it does, dropping the `Enlace` kills the child, the
/// thread's read ends at end-of-file, and the thread exits on its own.
struct Enlace {
    hijo: Child,
    peticiones: mpsc::Sender<Vec<u8>>,
    respuestas: mpsc::Receiver<Respuesta>,
}

impl Drop for Enlace {
    fn drop(&mut self) {
        // Cerrar el hijo es obligatorio: sin esto, cada reinicio deja un intérprete con el modelo
        // cargado. Se pide el cierre ordenado y, si no contesta, se mata. Matar es también lo que
        // libera al hilo de E/S si estaba bloqueado en una lectura.
        let _ = self.peticiones.send(vec![OP_CERRAR]);
        let _ = self.hijo.kill();
        let _ = self.hijo.wait();
    }
}

impl Enlace {
    /// Arranca el sidecar y comprueba que responde, dentro de `plazo_de_arranque`.
    fn arrancar(script: &Path, python: &Path, plazo_de_arranque: Duration) -> Option<Self> {
        let mut hijo = Command::new(python)
            .arg(script)
            // Un solo hilo de calculo en el sidecar, y por una razon medida.
            //
            // `torch` toma todos los nucleos por defecto. Un juez que se lleva la maquina entera
            // mientras puntua es un juez que **hace fallar a los demas**: medido en esta maquina,
            // los tests de emulacion de red de `mesh-worker-net` --que miden latencia de reloj y
            // perdida de datagramas-- pasaron de 24 s a 872 s y de 39/40 a 29/40 aciertos por
            // culpa de un sidecar cargando el modelo en paralelo. El limite no es una optimizacion:
            // es lo que permite que este crate conviva con el resto de la suite.
            //
            // Embeber pares es una operacion pequena; con un hilo sigue de sobra y deja los demas
            // libres. Quien necesite mas, que arranque varios sidecares.
            .env("OMP_NUM_THREADS", "1")
            .env("MKL_NUM_THREADS", "1")
            .env("TOKENIZERS_PARALLELISM", "false")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            // stderr heredado: los avisos del modelo («Loading weights», el aviso de HF) son útiles y
            // silenciarlos convertiría una carga lenta en un cuelgue sin explicación.
            .stderr(Stdio::inherit())
            .spawn()
            .ok()?;
        let (Some(mut entrada), Some(salida)) = (hijo.stdin.take(), hijo.stdout.take()) else {
            let _ = hijo.kill();
            let _ = hijo.wait();
            return None;
        };
        let (peticiones, bandeja) = mpsc::channel::<Vec<u8>>();
        let (contestar, respuestas) = mpsc::channel::<Respuesta>();
        let lector = std::thread::Builder::new()
            .name("hecate-juez-es".to_owned())
            .spawn(move || {
                let mut salida = BufReader::new(salida);
                while let Ok(peticion) = bandeja.recv() {
                    let resultado = entrada
                        .write_all(&peticion)
                        .and_then(|()| entrada.flush())
                        .and_then(|()| leer_respuesta(&mut salida));
                    let roto = resultado.is_err();
                    if contestar.send(resultado).is_err() || roto {
                        break;
                    }
                }
            });
        let mut enlace = Self {
            hijo,
            peticiones,
            respuestas,
        };
        // Without the I/O thread there is no way to talk to the child: dropping the link kills it.
        lector.ok()?;
        // La comprobación de salud es lo que distingue «arrancó» de «funciona»: el proceso puede
        // existir y no haber cargado nunca el modelo.
        let _modelo = enlace.salud(plazo_de_arranque).ok()?;
        Some(enlace)
    }

    /// Sends one request and waits for its reply, at most `plazo`.
    fn intercambiar(&mut self, peticion: Vec<u8>, plazo: Duration) -> Result<Vec<u8>, Fallo> {
        self.peticiones.send(peticion).map_err(|_| Fallo::Roto)?;
        match self.respuestas.recv_timeout(plazo) {
            Ok(Ok((ESTADO_OK, cuerpo))) => Ok(cuerpo),
            Ok(_) | Err(mpsc::RecvTimeoutError::Disconnected) => Err(Fallo::Roto),
            Err(mpsc::RecvTimeoutError::Timeout) => Err(Fallo::Plazo),
        }
    }

    /// Pregunta el nombre del modelo.
    fn salud(&mut self, plazo: Duration) -> Result<String, Fallo> {
        // Para `listo` el cuerpo es una cadena, no un lote: el estado es `OK` y la forma la decide la
        // operación que se pidió, que el cliente conoce.
        let cuerpo = self.intercambiar(vec![OP_LISTO], plazo)?;
        Ok(String::from_utf8_lossy(&cuerpo).into_owned())
    }

    /// Envía un lote de pares y devuelve las notas.
    fn puntuar(&mut self, pares: &[(&str, &str)], plazo: Duration) -> Result<Vec<f64>, Fallo> {
        let largo = |cuantos: usize| u32::try_from(cuantos).map_err(|_| Fallo::Roto);
        let mut peticion = Vec::with_capacity(64 + pares.len() * 32);
        peticion.push(OP_PUNTUAR);
        peticion.extend_from_slice(&largo(pares.len())?.to_be_bytes());
        for (respuesta, referencia) in pares {
            for parte in [respuesta, referencia] {
                peticion.extend_from_slice(&largo(parte.len())?.to_be_bytes());
                peticion.extend_from_slice(parte.as_bytes());
            }
        }
        let cuerpo = self.intercambiar(peticion, plazo)?;
        // El cuerpo de un lote es `n:u32` seguido de `n` f64.
        let mut cursor = Cursor::nuevo(&cuerpo);
        let cuantos = cursor
            .u32()
            .and_then(|n| usize::try_from(n).ok())
            .ok_or(Fallo::Roto)?;
        let mut notas = Vec::with_capacity(cuantos.min(MAX_PARES_POR_PETICION));
        for _ in 0..cuantos {
            notas.push(cursor.f64().ok_or(Fallo::Roto)?);
        }
        // A reply with another number of scores is not a reply to this request.
        if notas.len() == pares.len() {
            Ok(notas)
        } else {
            Err(Fallo::Roto)
        }
    }
}

/// Lee `estado:u8` y el cuerpo, que está precedido de su longitud.
///
/// Runs on the I/O thread: it blocks for as long as the sidecar stays silent, and that is why
/// nobody else is allowed to call it.
fn leer_respuesta(salida: &mut impl Read) -> Respuesta {
    let mut estado = [0_u8; 1];
    salida.read_exact(&mut estado)?;
    let mut longitud = [0_u8; 4];
    salida.read_exact(&mut longitud)?;
    let cuantos = u32::from_be_bytes(longitud) as usize;
    let mut cuerpo = vec![0_u8; cuantos];
    salida.read_exact(&mut cuerpo)?;
    Ok((estado[0], cuerpo))
}

/// Un lector sobre el cuerpo de una respuesta.
struct Cursor<'a> {
    datos: &'a [u8],
    posicion: usize,
}

impl<'a> Cursor<'a> {
    const fn nuevo(datos: &'a [u8]) -> Self {
        Self { datos, posicion: 0 }
    }

    fn u32(&mut self) -> Option<u32> {
        let fin = self.posicion + 4;
        let trozo = self.datos.get(self.posicion..fin)?;
        self.posicion = fin;
        Some(u32::from_be_bytes(trozo.try_into().ok()?))
    }

    fn f64(&mut self) -> Option<f64> {
        let fin = self.posicion + 8;
        let trozo = self.datos.get(self.posicion..fin)?;
        self.posicion = fin;
        Some(f64::from_be_bytes(trozo.try_into().ok()?))
    }
}

impl EmbeddingJudgeClient {
    /// Intenta arrancar el sidecar. Si no puede, construye uno que cae al Jaccard.
    ///
    /// # Por qué no falla
    ///
    /// Porque un nodo sano no puede dejar de puntuar por una dependencia opcional. El estado queda
    /// en [`Self::estado`] y se publica: un operador ve que está en `no_arranco` en vez de descubrir
    /// que las notas parecen de otro juez.
    #[must_use]
    pub fn nuevo() -> Self {
        let resolucion = ResolucionDelSidecar::del_entorno();
        let mut cliente = Self::con_sidecar(&resolucion.script, &resolucion.python);
        cliente.resolucion = Some(resolucion);
        cliente
    }

    /// Construye el cliente con un script y un intérprete concretos, y los plazos del entorno.
    #[must_use]
    pub fn con_sidecar(script: &Path, python: &Path) -> Self {
        Self::con_sidecar_y_plazos(script, python, Plazos::del_entorno())
    }

    /// As [`Self::con_sidecar`], with explicit deadlines.
    #[must_use]
    pub fn con_sidecar_y_plazos(script: &Path, python: &Path, plazos: Plazos) -> Self {
        let enlace = Enlace::arrancar(script, python, plazos.arranque);
        let estado = if enlace.is_some() {
            EstadoDelSidecar::Disponible
        } else {
            avisar_de_la_caida("the sidecar did not start", script, python);
            EstadoDelSidecar::NoArranco
        };
        let proceso = Mutex::new(enlace);
        Self {
            plazos,
            plazos_vencidos: AtomicU64::new(0),
            proceso,
            reserva: ReferenceEvaluator::new(),
            servidas: AtomicU64::new(0),
            caidas: AtomicU64::new(0),
            estado: Mutex::new(estado),
            pendiente: Mutex::new(None),
            resolucion: None,
        }
    }

    /// Un cliente sin sidecar: puntúa siempre con el Jaccard. Para medir la línea base.
    #[must_use]
    pub fn sin_sidecar() -> Self {
        Self {
            proceso: Mutex::new(None),
            reserva: ReferenceEvaluator::new(),
            servidas: AtomicU64::new(0),
            caidas: AtomicU64::new(0),
            estado: Mutex::new(EstadoDelSidecar::NoArranco),
            pendiente: Mutex::new(None),
            resolucion: None,
            plazos: Plazos::del_entorno(),
            plazos_vencidos: AtomicU64::new(0),
        }
    }

    /// Como [`Self::nuevo`], pero **sin arrancar el sidecar hasta la primera puntuación**.
    ///
    /// # Por qué existe este constructor, y no se usa `nuevo` en su lugar
    ///
    /// Porque arrancar el sidecar cuesta segundos: es un intérprete de Python que importa `torch` y
    /// carga un modelo de 90 MB. `IngressState::new` se construye una vez por nodo en producción
    /// —ahí el coste es correcto y hasta deseable, porque se paga al arrancar y no en la primera
    /// petición— pero **también** se construye en cada test que monta un nodo.
    ///
    /// Medido en el prompt 61 con el defecto contrario: un proceso `torch` de más compitiendo con
    /// tests que miden reloj llevó la emulación de red de 24 s a 872 s. Multiplicarlo por cada test
    /// de `hecate-node` haría la suite inusable, y el fallo aparecería en tests que no tienen nada
    /// que ver con el juez.
    ///
    /// Con este constructor, un nodo que nunca puntúa —el caso de la mayoría de los tests, que usan
    /// `score()` sobre prompts sin referencia en el banco y caen al Jaccard antes de tocar el
    /// sidecar— **no arranca ningún proceso**. Un nodo que sí puntúa paga el coste una vez.
    #[must_use]
    pub fn perezoso() -> Self {
        let resolucion = ResolucionDelSidecar::del_entorno();
        let (script, python) = (resolucion.script.clone(), resolucion.python.clone());
        Self {
            plazos: Plazos::del_entorno(),
            plazos_vencidos: AtomicU64::new(0),
            resolucion: Some(resolucion),
            proceso: Mutex::new(None),
            reserva: ReferenceEvaluator::new(),
            servidas: AtomicU64::new(0),
            caidas: AtomicU64::new(0),
            estado: Mutex::new(EstadoDelSidecar::NoArranco),
            pendiente: Mutex::new(Some((script, python))),
        }
    }

    /// Arranca el sidecar si el arranque estaba pendiente. Idempotente.
    ///
    /// # Por qué toma `&self` y no `&mut self`
    ///
    /// Porque el cliente se comparte como `Arc<dyn QualityEvaluator>` y `score(&self, ...)` no
    /// puede pedir mutabilidad. El estado mutable vive en los `Mutex`, que es la misma decisión que
    /// el resto del tipo.
    fn asegurar_arranque(&self) {
        let Some((script, python)) = self
            .pendiente
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .take()
        else {
            return;
        };
        let mut guardia = self
            .proceso
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if guardia.is_some() {
            return;
        }
        let enlace = Enlace::arrancar(&script, &python, self.plazos.arranque);
        let estado = if enlace.is_some() {
            EstadoDelSidecar::Disponible
        } else {
            avisar_de_la_caida("the sidecar did not start", &script, &python);
            EstadoDelSidecar::NoArranco
        };
        *guardia = enlace;
        drop(guardia);
        *self
            .estado
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = estado;
    }

    /// El estado actual del sidecar.
    ///
    /// Si el arranque era perezoso y aún no se había intentado, **lo intenta aquí**. Es deliberado:
    /// `estado()` es lo que consulta un operador (y lo que usan los tests para decidir si pueden
    /// medir), y devolver `NoArranco` para un cliente que nunca lo intentó sería una respuesta falsa
    /// con la misma forma que la verdadera.
    #[must_use]
    pub fn estado(&self) -> EstadoDelSidecar {
        self.asegurar_arranque();
        *self
            .estado
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    /// How the script and the interpreter were resolved, when the client resolved them itself.
    #[must_use]
    pub const fn resolucion(&self) -> Option<&ResolucionDelSidecar> {
        self.resolucion.as_ref()
    }

    /// Puntuaciones servidas por el sidecar.
    #[must_use]
    pub fn servidas(&self) -> u64 {
        self.servidas.load(Ordering::Relaxed)
    }

    /// Puntuaciones que cayeron al Jaccard.
    #[must_use]
    pub fn caidas(&self) -> u64 {
        self.caidas.load(Ordering::Relaxed)
    }

    /// Exchanges that ended because the deadline expired with the sidecar alive.
    #[must_use]
    pub fn plazos_vencidos(&self) -> u64 {
        self.plazos_vencidos.load(Ordering::Relaxed)
    }

    /// The deadlines this client applies.
    #[must_use]
    pub const fn plazos(&self) -> Plazos {
        self.plazos
    }

    /// Marks the sidecar as fallen after a failed exchange, and says why once.
    ///
    /// The caller releases the process: it is not retried on every call —starting an interpreter
    /// with `torch` costs seconds— so the node keeps serving with Jaccard until it is restarted.
    fn marcar_caido(&self, fallo: Fallo) {
        if fallo == Fallo::Plazo {
            self.plazos_vencidos.fetch_add(1, Ordering::Relaxed);
        }
        *self
            .estado
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = EstadoDelSidecar::Caido;
        let motivo = match fallo {
            Fallo::Plazo => "the sidecar did not answer within the deadline and was killed",
            Fallo::Roto => "the sidecar died or answered something unreadable",
        };
        eprintln!("hecate: embedding judge fell back to Jaccard: {motivo}");
    }

    /// Puntúa **con la referencia delante**, que es el caso en que este juez aporta algo.
    ///
    /// Si el sidecar no está, cae al Jaccard contra esa misma referencia y **lo cuenta**.
    #[must_use]
    pub fn puntuar_con_referencia(&self, referencia: &str, respuesta: &str) -> f32 {
        if respuesta.trim().is_empty() || referencia.trim().is_empty() {
            // Sin una de las dos no hay comparación posible. Se devuelve 0 sin consultar al modelo:
            // el coseno de una cadena vacía es ruido y devolverlo sería peor que el cero, que
            // significa «no hay respuesta».
            return 0.0;
        }
        self.asegurar_arranque();
        let mut guardia = self
            .proceso
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if let Some(enlace) = guardia.as_mut() {
            match enlace.puntuar(&[(respuesta, referencia)], self.plazos.puntuacion) {
                Ok(notas) => {
                    if let Some(nota) = notas.first() {
                        self.servidas.fetch_add(1, Ordering::Relaxed);
                        return nota.clamp(0.0, 1.0) as f32;
                    }
                    self.marcar_caido(Fallo::Roto);
                }
                // El sidecar estaba y dejó de contestar, o tardó más que el plazo: se marca caído
                // y se suelta el proceso, que es lo que lo mata.
                Err(fallo) => self.marcar_caido(fallo),
            }
            *guardia = None;
        }
        drop(guardia);
        self.caidas.fetch_add(1, Ordering::Relaxed);
        crate::reference::jaccard_con_referencia(referencia, respuesta)
    }

    /// Puntúa un lote. Útil para medir el banco entero sin pagar una ida y vuelta por tarea.
    #[must_use]
    pub fn puntuar_lote(&self, pares: &[(String, String)]) -> Vec<f32> {
        if pares.is_empty() {
            return Vec::new();
        }
        self.asegurar_arranque();
        let mut guardia = self
            .proceso
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if let Some(enlace) = guardia.as_mut() {
            let mut acumuladas = Vec::with_capacity(pares.len());
            for trozo in pares.chunks(MAX_PARES_POR_PETICION) {
                let crudos: Vec<(&str, &str)> = trozo
                    .iter()
                    .map(|(r, f)| (r.as_str(), f.as_str()))
                    .collect();
                let notas = match enlace.puntuar(&crudos, self.plazos.de_un_lote(crudos.len())) {
                    Ok(notas) => notas,
                    Err(fallo) => {
                        self.marcar_caido(fallo);
                        *guardia = None;
                        break;
                    }
                };
                acumuladas.extend(notas.into_iter().map(|n| n.clamp(0.0, 1.0) as f32));
            }
            if acumuladas.len() == pares.len() {
                self.servidas
                    .fetch_add(pares.len() as u64, Ordering::Relaxed);
                return acumuladas;
            }
        }
        drop(guardia);
        self.caidas.fetch_add(pares.len() as u64, Ordering::Relaxed);
        pares
            .iter()
            .map(|(respuesta, referencia)| {
                crate::reference::jaccard_con_referencia(referencia, respuesta)
            })
            .collect()
    }
}

/// Says once, on stderr, that the judge is going to score with Jaccard and why (D5).
///
/// This crate has no logging dependency on purpose, so the record is a line on stderr plus the
/// counters. Silence was the defect: a copied binary fell back to another judge and nothing said so.
fn avisar_de_la_caida(motivo: &str, script: &Path, python: &Path) {
    eprintln!(
        "hecate: embedding judge fell back to Jaccard: {motivo} (script: {}, interpreter: {}; \
         set {VARIABLE_SCRIPT} and {VARIABLE_PYTHON} to point at them)",
        script.display(),
        python.display()
    );
}

impl QualityEvaluator for EmbeddingJudgeClient {
    /// Puntúa mirando la referencia **del banco**, como hace [`ReferenceEvaluator`].
    ///
    /// # Qué pasa cuando el prompt no está en el banco
    ///
    /// Se delega en el Jaccard, igual que `ReferenceEvaluator`. El sidecar podría puntuar contra la
    /// propia respuesta —y daría 1,0 siempre—, así que no se le llama.
    fn score(&self, prompt: &str, response: &str) -> f32 {
        match ReferenceEvaluator::referencia_de(prompt) {
            Some(referencia) => self.puntuar_con_referencia(referencia, response),
            None => self.reserva.score(prompt, response),
        }
    }
}

#[cfg(test)]
mod pruebas {
    use super::*;
    use crate::benchmark_quality::TAREAS;

    /// Una respuesta **buena** del banco: la referencia misma, que cualquier juez debe puntuar alto.
    fn referencia(indice: usize) -> &'static str {
        TAREAS[indice].referencia
    }

    #[test]
    fn sin_sidecar_cae_al_jaccard_y_lo_cuenta() {
        let juez = EmbeddingJudgeClient::sin_sidecar();
        assert_eq!(juez.estado(), EstadoDelSidecar::NoArranco);
        let nota = juez.puntuar_con_referencia(referencia(0), referencia(0));
        assert!(
            (nota - 1.0).abs() < 1e-6,
            "la referencia contra si misma es 1 con Jaccard: {nota}"
        );
        assert_eq!(juez.servidas(), 0);
        assert_eq!(juez.caidas(), 1);
    }

    #[test]
    fn una_respuesta_o_una_referencia_vacia_vale_cero_sin_consultar_al_modelo() {
        let juez = EmbeddingJudgeClient::sin_sidecar();
        assert_eq!(juez.puntuar_con_referencia("algo", ""), 0.0);
        assert_eq!(juez.puntuar_con_referencia("", "algo"), 0.0);
        assert_eq!(juez.puntuar_con_referencia("   ", "   "), 0.0);
        assert_eq!(
            juez.caidas(),
            0,
            "un vacio no es una caida: no se intento puntuar"
        );
    }

    #[test]
    fn fuera_del_banco_el_trait_delega_en_la_reserva() {
        // `score` recibe el prompt, no la referencia. Fuera del banco no hay referencia que buscar,
        // y el sidecar no puede puntuar contra la propia respuesta sin dar 1,0 siempre.
        let juez = EmbeddingJudgeClient::sin_sidecar();
        let nota = juez.score("¿cuánto es 2 + 2?", "4");
        assert!((0.0..=1.0).contains(&nota));
        assert_eq!(juez.servidas(), 0);
    }

    #[test]
    fn dentro_del_banco_el_trait_busca_la_referencia() {
        let juez = EmbeddingJudgeClient::sin_sidecar();
        let tarea = &TAREAS[0];
        let nota = juez.score(tarea.prompt, tarea.referencia);
        assert!(
            nota > 0.99,
            "la referencia contra si misma tiene que puntuar casi 1: {nota}"
        );
    }

    #[test]
    fn el_lote_vacio_no_toca_el_sidecar() {
        let juez = EmbeddingJudgeClient::sin_sidecar();
        assert_eq!(juez.puntuar_lote(&[]), Vec::<f32>::new());
        assert_eq!(juez.caidas(), 0);
    }

    #[test]
    fn el_lote_sin_sidecar_puntua_todo_con_jaccard() {
        let juez = EmbeddingJudgeClient::sin_sidecar();
        let pares: Vec<(String, String)> = (0..5)
            .map(|indice| (referencia(indice).to_owned(), referencia(indice).to_owned()))
            .collect();
        let notas = juez.puntuar_lote(&pares);
        assert_eq!(notas.len(), 5);
        assert!(notas.iter().all(|nota| (*nota - 1.0).abs() < 1e-6));
        assert_eq!(juez.caidas(), 5);
    }

    #[test]
    fn el_cursor_del_protocolo_lee_lo_que_escribe_el_sidecar() {
        // El formato del cuerpo del lote lo fija `scripts/embedding_judge_sidecar.py`. Si este
        // cursor y el `struct.pack` de Python se separan, todas las notas salen mal y nada avisa:
        // el test las reconstruye byte a byte.
        let mut cuerpo = Vec::new();
        cuerpo.extend_from_slice(&2_u32.to_be_bytes());
        cuerpo.extend_from_slice(&0.5_f64.to_be_bytes());
        cuerpo.extend_from_slice(&0.25_f64.to_be_bytes());
        let mut cursor = Cursor::nuevo(&cuerpo);
        assert_eq!(cursor.u32(), Some(2));
        assert_eq!(cursor.f64(), Some(0.5));
        assert_eq!(cursor.f64(), Some(0.25));
        assert_eq!(cursor.f64(), None, "no hay mas y no se inventa un cero");
    }

    #[test]
    fn el_cursor_rechaza_un_cuerpo_truncado() {
        let cuerpo = [0_u8, 0, 0];
        let mut cursor = Cursor::nuevo(&cuerpo);
        assert_eq!(cursor.u32(), None, "tres bytes no son un u32");
    }

    /// Test de cordura: con la referencia como respuesta, los dos jueces dan 1,0.
    ///
    /// # Qué mide y qué NO
    ///
    /// Mide que el protocolo funciona de punta a punta sobre las 140 tareas del banco: 140 pares
    /// salen, 140 notas vuelven, todas en `[0, 1]`. **No** mide que el embeddings sea mejor, porque
    /// en este caso no puede serlo: la referencia contra sí misma es 1 en cualquier juez que no esté
    /// roto, y el Jaccard también llega.
    ///
    /// La comparación que sí distingue a los dos jueces está en
    /// [`la_parafrasis_que_el_jaccard_pierde_y_el_embeddings_no`].
    #[test]
    fn el_protocolo_funciona_sobre_el_banco_entero() {
        let con_sidecar = EmbeddingJudgeClient::nuevo();
        if con_sidecar.estado() != EstadoDelSidecar::Disponible {
            println!(
                "saltado: el sidecar esta en {:?} y sin el no se puede medir",
                con_sidecar.estado()
            );
            return;
        }
        let pares: Vec<(String, String)> = TAREAS
            .iter()
            .map(|tarea| (tarea.referencia.to_owned(), tarea.referencia.to_owned()))
            .collect();
        let notas = con_sidecar.puntuar_lote(&pares);
        assert_eq!(
            notas.len(),
            TAREAS.len(),
            "el lote tiene que cubrir el banco"
        );
        assert!(
            notas.iter().all(|nota| (0.0..=1.0).contains(nota)),
            "todas las notas tienen que estar en [0, 1]"
        );
        let media: f64 = notas.iter().map(|n| f64::from(*n)).sum::<f64>() / notas.len() as f64;
        println!("\nbanco: {} tareas, media {media:.4}", notas.len());
        assert!(
            media > 0.99,
            "la referencia contra si misma tiene que dar casi 1 en todo el banco: {media}"
        );
    }

    /// Donde los dos jueces **no** coinciden: la paráfrasis.
    ///
    /// # Por qué este test existe
    ///
    /// Porque el test del banco entero no distingue a los dos jueces —los dos dan 1,0— y publicar
    /// «delta 0,0000» como si fuera una comparación sería medir el caso donde la diferencia es
    /// imposible. Aquí se mide el caso donde el Jaccard falla por construcción:
    ///
    /// ```text
    /// referencia:  "el gato descansa"
    /// respuesta:   "el felino duerme"
    /// ```
    ///
    /// Cero tokens en común → Jaccard **0,0**. El embeddings mide cercanía semántica y tiene que dar
    /// bastante más. Es un caso construido, no una muestra del banco, y se dice: mide **que la
    /// diferencia existe y en qué dirección**, no cuánto vale de media.
    #[test]
    fn la_parafrasis_que_el_jaccard_pierde_y_el_embeddings_no() {
        let con_sidecar = EmbeddingJudgeClient::nuevo();
        if con_sidecar.estado() != EstadoDelSidecar::Disponible {
            println!("saltado: el sidecar no esta disponible");
            return;
        }
        let casos = [
            ("el gato descansa", "el felino duerme"),
            ("4", "cuatro"),
            ("la capital de Francia", "Paris"),
            ("suma dos y dos", "2 + 2 = 4"),
        ];
        println!("\nparafrasis: Jaccard frente a embeddings");
        println!(
            "{:<28} {:<22} {:>8} {:>10}",
            "referencia", "respuesta", "jaccard", "embedding"
        );
        let mut mejores = 0_usize;
        for (referencia, respuesta) in casos {
            let jaccard = crate::reference::jaccard_con_referencia(referencia, respuesta);
            let embedding = con_sidecar.puntuar_con_referencia(referencia, respuesta);
            println!("{referencia:<28} {respuesta:<22} {jaccard:>8.4} {embedding:>10.4}");
            if embedding > jaccard {
                mejores += 1;
            }
        }
        assert_eq!(
            mejores,
            casos.len(),
            "el embeddings tiene que ganar al Jaccard en las {} parafrasis, y gano en {mejores}",
            casos.len()
        );
    }

    /// El arranque perezoso arranca cuando se le pregunta, y solo entonces.
    ///
    /// # Que se comprueba
    ///
    /// Que `perezoso()` no deja el cliente en un estado en el que `estado()` mienta. Un cliente
    /// perezoso que nunca se arrancase devolveria `NoArranco` para siempre, y ese valor es
    /// indistinguible del de un sidecar que de verdad no arranco. `estado()` tiene que resolver la
    /// duda, no repetirla.
    ///
    /// # Por que esto importa para la suite
    ///
    /// `IngressState::new` construye el juez en cada test de `hecate-node`. Con un constructor
    /// ansioso, cada uno de esos tests arrancaria un interprete de Python con `torch`. Medido en el
    /// prompt 61: un solo proceso `torch` de mas llevo la emulacion de red de 24 s a 872 s. Con
    /// arranque perezoso, un nodo que no puntua no arranca nada.
    #[test]
    fn el_arranque_perezoso_se_resuelve_al_preguntar() {
        let juez = EmbeddingJudgeClient::perezoso();
        let estado = juez.estado();
        assert_ne!(
            estado,
            EstadoDelSidecar::Caido,
            "un cliente recien construido no puede estar caido: solo arranco o no arranco"
        );
        // La segunda pregunta no vuelve a arrancar nada: el estado ya es el definitivo.
        assert_eq!(juez.estado(), estado, "estado() tiene que ser estable");
        println!("perezoso -> {estado:?}");
    }

    /// El contrato de cuatro notas: buena, mala, parafrasis y vacia.
    ///
    /// # Que comprueba, y por que son estas cuatro y no otras
    ///
    /// El protocolo binario tiene una propiedad que un test de un solo par **no** puede ver: que las
    /// notas de una respuesta no se contaminen entre si. Un desalineamiento de un byte —el defecto que
    /// tuvo la primera version, cuando el sidecar mandaba el conteo donde la cabecera dice longitud—
    /// deja las notas en `0,0` y el primer par de un lote de uno solo pasaria igual.
    ///
    /// Los cuatro casos cubren las cuatro regiones del rango:
    ///
    /// | caso | lo que tiene que pasar |
    /// | --- | --- |
    /// | buena (la referencia tal cual) | **exactamente 1,0**, por definicion del coseno |
    /// | mala (otra cosa, sin relacion) | muy por debajo de la buena |
    /// | parafrasis (mismo sentido, otras palabras) | **no puede ser cero** |
    /// | vacia | **exactamente 0,0**, por contrato |
    ///
    /// # Las dos fronteras son exactas, y eso es del contrato, no del azar
    ///
    /// Un `assert!(0.0 < nota && nota < 1.0)` para las cuatro —que es lo que pedia el ticket— **no
    /// puede pasar**, y conviene decir por que en vez de relajar el umbral hasta que pase:
    ///
    /// - La referencia contra si misma da **1,0 exacto**: el coseno de un vector consigo mismo es 1
    ///   por definicion, no por casualidad. El cliente lo recorta a `f32` y sale `1.0`.
    /// - La respuesta vacia da **0,0 exacto**, y es una decision escrita en
    ///   `runtime/embedding_judge.py:113-119`: un embedding de cadena vacia es ruido, y devolver lo
    ///   que salga seria peor que devolver el cero que significa «no hay respuesta».
    ///
    /// Asi que lo que se exige es lo que el contrato dice: las dos intermedias estrictamente dentro,
    /// y las dos fronteras en su valor correcto. Relajar todo a `[0, 1]` habria dejado pasar el
    /// defecto que este test existe para cazar —cuatro ceros— porque `0.0` esta dentro de `[0, 1]`.
    #[test]
    fn las_cuatro_notas_son_distintas_y_ordenadas() {
        let juez = EmbeddingJudgeClient::nuevo();
        if juez.estado() != EstadoDelSidecar::Disponible {
            println!("saltado: el sidecar no esta disponible");
            return;
        }

        let referencia = "la capital de Francia es Paris";
        let casos = [
            ("buena", referencia),
            ("mala", "el elefante gris camina despacio por la sabana"),
            ("parafrasis", "Paris es la capital de Francia"),
            ("vacia", ""),
        ];

        println!("\ncuatro notas: el contrato del protocolo");
        println!("{:<12} {:>10} respuesta", "caso", "nota");
        let mut notas = Vec::new();
        for (caso, respuesta) in casos {
            let nota = juez.puntuar_con_referencia(referencia, respuesta);
            println!("{caso:<12} {nota:>10.4} {respuesta:?}");
            notas.push((caso, nota));
        }

        let nota_de = |caso: &str| {
            notas
                .iter()
                .find(|(nombre, _)| *nombre == caso)
                .map(|(_, nota)| *nota)
                .expect("el caso esta en la tabla")
        };

        // 1. Las dos fronteras, en su valor exacto.
        assert!(
            (nota_de("buena") - 1.0).abs() < 1e-6,
            "la referencia contra si misma tiene que dar 1,0 y da {}",
            nota_de("buena")
        );
        assert_eq!(
            nota_de("vacia"),
            0.0,
            "una respuesta vacia tiene que dar 0,0 por contrato (no hay respuesta), y da {}",
            nota_de("vacia")
        );

        // 2. Las dos intermedias, estrictamente dentro. Un 0,0 exacto aqui es la firma del
        //    desalineamiento de cabecera, no una nota.
        for caso in ["mala", "parafrasis"] {
            let nota = nota_de(caso);
            assert!(
                nota > 0.0 && nota < 1.0,
                "la nota de «{caso}» tiene que estar en (0, 1) y vale {nota}: un 0,0 exacto es la \
                 firma del desalineamiento de la cabecera, no una nota"
            );
        }

        // 3. Las cuatro distintas: si dos coinciden al cuarto decimal, una lectura se ha comido a la
        //    otra.
        let distintas: Vec<f32> = notas.iter().map(|(_, nota)| *nota).collect();
        for i in 0..distintas.len() {
            for j in (i + 1)..distintas.len() {
                assert!(
                    (distintas[i] - distintas[j]).abs() > 1e-4,
                    "las notas {i} y {j} coinciden ({} = {}): el lote se esta contaminando",
                    distintas[i],
                    distintas[j]
                );
            }
        }

        // 4. La buena gana a la mala. Es el unico orden que el juez promete; donde cae exactamente la
        //    parafrasis se publica, no se exige.
        assert!(
            nota_de("buena") > nota_de("mala"),
            "la respuesta correcta ({}) no puede puntuar por debajo de una que no tiene nada que \
             ver ({})",
            nota_de("buena"),
            nota_de("mala")
        );

        // 5. La parafrasis no puede ser cero: es exactamente el caso que justifica tener este juez.
        assert_ne!(
            nota_de("parafrasis"),
            0.0,
            "la parafrasis vale 0,0: el juez esta midiendo palabras, no sentido"
        );
    }
}
