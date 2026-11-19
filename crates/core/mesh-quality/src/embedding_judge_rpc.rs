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

use std::io::{BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::thread::JoinHandle;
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

/// Plazo máximo de una lectura del sidecar, en segundos.
///
/// # El defecto que cierra
///
/// `read_exact` sobre la tubería **sin plazo** espera para siempre. Un sidecar que acepta la
/// conexión y no contesta —un modelo cargando, un `import` colgado, un proceso parado con el
/// depurador— retiene el `Mutex` del proceso, y con él el hilo de Tokio que llamó al juez. El nodo
/// deja de contestar, `/health` incluido, porque `/health` corre en el mismo runtime.
///
/// Medido: el sidecar sano tarda **entre 8 y 60 ms** por lote de un par sobre esta máquina. Un
/// plazo de 30 s es trescientas veces la mediana y sigue cortando un cuelgue antes de que el
/// cliente HTTP se rinda por su cuenta.
pub const PLAZO_LECTURA_S: u64 = 30;

/// Plazo por omisión de una lectura.
#[must_use]
pub const fn plazo_por_omision() -> Duration {
    Duration::from_secs(PLAZO_LECTURA_S)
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
}

impl std::fmt::Debug for Enlace {
    fn fmt(&self, salida: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        salida.debug_struct("Enlace").finish_non_exhaustive()
    }
}

/// El proceso y sus dos extremos.
struct Enlace {
    hijo: Child,
    entrada: std::process::ChildStdin,
    /// Las tramas que el hilo lector ya leyó, o el error que lo terminó.
    ///
    /// La lectura **no** la hace quien llama: la hace un hilo propio que la deposita aquí. Así el
    /// plazo se aplica con `recv_timeout`, que es aritmética de reloj y no una opción de socket
    /// que `std` no expone en Windows. Cuando el plazo vence, quien llama **suelta el enlace**, y
    /// soltarlo mata al hijo y cierra la tubería: el hilo lector despierta con un error y termina.
    tramas: Receiver<std::io::Result<(u8, Vec<u8>)>>,
    /// El hilo lector, para esperarlo al soltar. `None` si no llegó a arrancar.
    lector: Option<JoinHandle<()>>,
    /// Cuánto se espera una trama antes de declarar el sidecar caído.
    plazo: Duration,
}

impl Drop for Enlace {
    fn drop(&mut self) {
        // Cerrar el hijo es obligatorio: sin esto, cada reinicio deja un intérprete con el modelo
        // cargado. Se pide el cierre ordenado y, si no contesta, se mata.
        let _ = self.entrada.write_all(&[OP_CERRAR]);
        let _ = self.entrada.flush();
        let _ = self.hijo.kill();
        let _ = self.hijo.wait();
        // Matar al hijo cierra su extremo de la tubería, así que el hilo lector despierta con
        // `UnexpectedEof` y termina. Se le espera para no dejar el hilo colgando del proceso.
        if let Some(lector) = self.lector.take() {
            let _ = lector.join();
        }
    }
}

impl Enlace {
    /// Arranca el sidecar y comprueba que responde, con el plazo por omisión.
    fn arrancar(script: &Path, python: &Path) -> Option<Self> {
        Self::arrancar_con_plazo(script, python, plazo_por_omision())
    }

    /// Arranca el sidecar con un plazo concreto.
    fn arrancar_con_plazo(script: &Path, python: &Path, plazo: Duration) -> Option<Self> {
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
        let entrada = hijo.stdin.take()?;
        let salida = BufReader::new(hijo.stdout.take()?);
        let (emisor, receptor) = std::sync::mpsc::channel();
        // El hilo lector no sabe nada del plazo: solo lee tramas y las deja. El plazo lo pone quien
        // espera, que es el unico que puede decidir que hacer cuando vence.
        let lector = std::thread::Builder::new()
            .name("juez-lector".to_owned())
            .spawn(move || leer_tramas(salida, &emisor))
            .ok()?;
        let mut enlace = Self {
            hijo,
            entrada,
            tramas: receptor,
            lector: Some(lector),
            plazo,
        };
        // La comprobación de salud es lo que distingue «arrancó» de «funciona»: el proceso puede
        // existir y no haber cargado nunca el modelo.
        let _modelo = enlace.salud()?;
        Some(enlace)
    }

    /// Pregunta el nombre del modelo. Devuelve `None` si la respuesta no es la esperada.
    fn salud(&mut self) -> Option<String> {
        self.entrada.write_all(&[OP_LISTO]).ok()?;
        self.entrada.flush().ok()?;
        let (estado, cuerpo) = self.leer_respuesta().ok()?;
        if estado != ESTADO_OK {
            return None;
        }
        // Para `listo` el cuerpo es una cadena, no un lote: el estado es `OK` y la forma la decide la
        // operación que se pidió, que el cliente conoce.
        Some(String::from_utf8_lossy(&cuerpo).into_owned())
    }

    /// Envía un lote de pares y devuelve las notas.
    fn puntuar(&mut self, pares: &[(&str, &str)]) -> Option<Vec<f64>> {
        let mut peticion = Vec::with_capacity(64 + pares.len() * 32);
        peticion.push(OP_PUNTUAR);
        peticion.extend_from_slice(&u32::try_from(pares.len()).ok()?.to_be_bytes());
        for (respuesta, referencia) in pares {
            for parte in [respuesta, referencia] {
                peticion.extend_from_slice(&u32::try_from(parte.len()).ok()?.to_be_bytes());
                peticion.extend_from_slice(parte.as_bytes());
            }
        }
        self.entrada.write_all(&peticion).ok()?;
        self.entrada.flush().ok()?;

        let (estado, cuerpo) = self.leer_respuesta().ok()?;
        if estado != ESTADO_OK {
            return None;
        }
        // El cuerpo de un lote es `n:u32` seguido de `n` f64.
        let mut cursor = Cursor::nuevo(&cuerpo);
        let cuantos = usize::try_from(cursor.u32()?).ok()?;
        let mut notas = Vec::with_capacity(cuantos);
        for _ in 0..cuantos {
            notas.push(cursor.f64()?);
        }
        Some(notas)
    }

    /// Lee `estado:u8` y el cuerpo, que está precedido de su longitud, **con plazo**.
    ///
    /// # El plazo es la diferencia entre un nodo lento y un nodo muerto
    ///
    /// Sin plazo, un sidecar que acepta la conexión y no contesta deja este `recv_timeout`
    /// esperando el equivalente de un `read_exact` eterno, y quien llama retiene el `Mutex` del
    /// proceso mientras tanto. Con plazo, al vencer se devuelve `TimedOut`, la llamada cae al
    /// Jaccard **contando la caída** y el candado se suelta.
    fn leer_respuesta(&mut self) -> std::io::Result<(u8, Vec<u8>)> {
        match self.tramas.recv_timeout(self.plazo) {
            Ok(trama) => trama,
            Err(RecvTimeoutError::Timeout) => Err(std::io::Error::new(
                std::io::ErrorKind::TimedOut,
                format!(
                    "el sidecar no contesto en {} s: se marca caido (R198)",
                    self.plazo.as_secs()
                ),
            )),
            Err(RecvTimeoutError::Disconnected) => Err(std::io::Error::new(
                std::io::ErrorKind::BrokenPipe,
                "el hilo lector del sidecar termino",
            )),
        }
    }
}

/// Lee tramas del sidecar y las deja en el canal hasta que la tubería se cierra.
///
/// El formato lo fija el protocolo: `estado:u8`, `longitud:u32` de orden de red y el cuerpo.
/// Un error se manda **una vez** y el hilo termina: reintentar sobre una tubería rota solo produce
/// errores repetidos.
fn leer_tramas(
    mut salida: BufReader<std::process::ChildStdout>,
    emisor: &std::sync::mpsc::Sender<std::io::Result<(u8, Vec<u8>)>>,
) {
    loop {
        let mut estado = [0_u8; 1];
        if let Err(error) = salida.read_exact(&mut estado) {
            let _ = emisor.send(Err(error));
            return;
        }
        let mut longitud = [0_u8; 4];
        if let Err(error) = salida.read_exact(&mut longitud) {
            let _ = emisor.send(Err(error));
            return;
        }
        let cuantos = u32::from_be_bytes(longitud) as usize;
        let mut cuerpo = vec![0_u8; cuantos];
        if let Err(error) = salida.read_exact(&mut cuerpo) {
            let _ = emisor.send(Err(error));
            return;
        }
        if emisor.send(Ok((estado[0], cuerpo))).is_err() {
            // Nadie escucha: el cliente se solto. Se termina sin ruido.
            return;
        }
    }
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

/// Where the sidecar script lives, relative to the root of a HECATE tree.
const SIDECAR_SCRIPT: [&str; 2] = ["scripts", "embedding_judge_sidecar.py"];

/// The first of `candidates` that holds the sidecar script.
///
/// It is a function of the list so that the order of the search can be tested without moving
/// the binary around.
fn first_root_with_the_sidecar(candidates: &[PathBuf]) -> Option<PathBuf> {
    candidates
        .iter()
        .find(|root| {
            root.join(SIDECAR_SCRIPT[0])
                .join(SIDECAR_SCRIPT[1])
                .is_file()
        })
        .cloned()
}

/// The root of the tree the sidecar is looked for in, decided **when the node runs**.
///
/// # The defect it closes
///
/// The root was the directory the binary had been **compiled** in
/// (`env!("CARGO_MANIFEST_DIR")`). A binary cross-compiled on one machine and copied to another
/// —which is how a node reaches a board— looked for the script at a path of the build machine,
/// did not find it, and scored with the Jaccard fallback. `/health` says which judge is scoring,
/// but nothing made the right one be found.
///
/// # The order
///
/// 1. next to the executable and up to four directories above it: a binary shipped beside its
///    `scripts/`, or run from `target/release` inside a checkout;
/// 2. the working directory: a node started from the root of a checkout;
/// 3. the directory it was compiled in, as before: a developer's machine.
///
/// The first that holds the script wins. If none does, the compile-time root is returned and
/// the caller finds no file there, which is the fallback to Jaccard that `/health` reports.
fn raiz_del_arbol() -> PathBuf {
    let compiled = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(executable) = std::env::current_exe() {
        candidates.extend(executable.ancestors().skip(1).take(5).map(PathBuf::from));
    }
    if let Ok(working) = std::env::current_dir() {
        candidates.push(working);
    }
    candidates.push(compiled.clone());
    first_root_with_the_sidecar(&candidates).unwrap_or(compiled)
}

/// Las rutas del sidecar, resueltas en **tiempo de ejecucion** y por plataforma.
///
/// # Ronda 101, ADR 0260
///
/// El defecto: la ruta se fijaba en **compilacion** con `env!("CARGO_MANIFEST_DIR")` y el
/// interprete era siempre `.venv/Scripts/python.exe`. En un nodo Linux — la Jetson, que es la que
/// desbloquea `nodos_fisicos` — ese fichero no existe (allí es `.venv/bin/python`), asi que el
/// sidecar no arranca y el juez cae al Jaccard **sin decirlo**: las notas parecen del juez bueno y
/// son de la reserva.
///
/// La resolucion pasa a ser, por orden:
/// 1. `HECATE_JUDGE_PYTHON` y `HECATE_JUDGE_SIDECAR`, si estan puestas: un despliegue real no
///    deberia depender de donde se compilo.
/// 2. el venv del arbol, con la ruta de **esta** plataforma.
/// 3. `python` del `PATH`.
///
/// Y hay **una** copia de este criterio, no tres: tres copias del mismo criterio divergen a la
/// primera correccion.
fn rutas_del_sidecar() -> (PathBuf, PathBuf) {
    let raiz = raiz_del_arbol();
    let script = std::env::var_os("HECATE_JUDGE_SIDECAR").map_or_else(
        || raiz.join("scripts").join("embedding_judge_sidecar.py"),
        PathBuf::from,
    );
    if let Some(elegido) = std::env::var_os("HECATE_JUDGE_PYTHON") {
        return (script, PathBuf::from(elegido));
    }
    let venv = if cfg!(windows) {
        raiz.join(".venv").join("Scripts").join("python.exe")
    } else {
        raiz.join(".venv").join("bin").join("python")
    };
    let python = if venv.is_file() {
        venv
    } else {
        PathBuf::from("python")
    };
    (script, python)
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
        let (script, python) = rutas_del_sidecar();
        Self::con_sidecar(&script, &python)
    }

    /// Construye el cliente con un script y un intérprete concretos.
    #[must_use]
    pub fn con_sidecar(script: &Path, python: &Path) -> Self {
        Self::con_sidecar_y_plazo(script, python, plazo_por_omision())
    }

    /// Construye el cliente con un script, un intérprete y **un plazo de lectura**.
    ///
    /// El plazo viaja como argumento y no como constante de compilación porque el test del cuelgue
    /// necesita uno corto: esperar 30 s por caso haría del test una prueba de paciencia y no del
    /// defecto. El camino de producción usa [`plazo_por_omision`].
    #[must_use]
    pub fn con_sidecar_y_plazo(script: &Path, python: &Path, plazo: Duration) -> Self {
        let (proceso, estado) = match Enlace::arrancar_con_plazo(script, python, plazo) {
            Some(enlace) => (Mutex::new(Some(enlace)), EstadoDelSidecar::Disponible),
            None => (Mutex::new(None), EstadoDelSidecar::NoArranco),
        };
        Self {
            proceso,
            reserva: ReferenceEvaluator::new(),
            servidas: AtomicU64::new(0),
            caidas: AtomicU64::new(0),
            estado: Mutex::new(estado),
            pendiente: Mutex::new(None),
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
        let (script, python) = rutas_del_sidecar();
        Self {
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
        let (enlace, estado) = match Enlace::arrancar(&script, &python) {
            Some(enlace) => (Some(enlace), EstadoDelSidecar::Disponible),
            None => (None, EstadoDelSidecar::NoArranco),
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
            if let Some(nota) = enlace
                .puntuar(&[(respuesta, referencia)])
                .and_then(|mut notas| notas.pop())
            {
                self.servidas.fetch_add(1, Ordering::Relaxed);
                return nota.clamp(0.0, 1.0) as f32;
            }
            // El sidecar estaba y dejó de contestar: se marca caído y se suelta el proceso. No se
            // reintenta en cada llamada —arrancar un intérprete con torch cuesta segundos— así que
            // el nodo sigue sirviendo con el Jaccard hasta que alguien lo reinicie.
            *self
                .estado
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner) = EstadoDelSidecar::Caido;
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
                let Some(notas) = enlace.puntuar(&crudos) else {
                    *self
                        .estado
                        .lock()
                        .unwrap_or_else(std::sync::PoisonError::into_inner) =
                        EstadoDelSidecar::Caido;
                    *guardia = None;
                    break;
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

    /// The state of the sidecar **without starting it**, and the two counters.
    ///
    /// [`Self::estado`] starts a lazy sidecar on purpose; this must not, because `/health` calls
    /// it and a health check that loads a model would turn every probe into seconds of work. A
    /// client whose start is still pending reports `sin_intentar`, which is the truth.
    fn informe(&self) -> Option<crate::quality::InformeDelJuez> {
        let pendiente = self
            .pendiente
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .is_some();
        let estado = if pendiente {
            "sin_intentar"
        } else {
            self.estado
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .etiqueta()
        };
        Some(crate::quality::InformeDelJuez {
            juez: "embeddings",
            estado,
            servidas: self.servidas(),
            caidas: self.caidas(),
        })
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

    #[test]
    fn the_sidecar_is_looked_for_where_the_node_runs_and_the_first_root_wins() {
        let base = std::env::temp_dir().join(format!("hecate-raiz-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        let (empty, shipped, checkout) =
            (base.join("empty"), base.join("shipped"), base.join("src"));
        for root in [&shipped, &checkout] {
            let scripts = root.join(SIDECAR_SCRIPT[0]);
            std::fs::create_dir_all(&scripts).expect("directory");
            std::fs::write(scripts.join(SIDECAR_SCRIPT[1]), "# sidecar").expect("script");
        }
        std::fs::create_dir_all(&empty).expect("directory");

        assert_eq!(
            first_root_with_the_sidecar(&[empty.clone(), shipped.clone(), checkout.clone()]),
            Some(shipped.clone()),
            "a root without the script is skipped, and the first with it wins"
        );
        assert_eq!(
            first_root_with_the_sidecar(&[checkout.clone(), shipped]),
            Some(checkout)
        );
        assert_eq!(first_root_with_the_sidecar(&[empty]), None);
        // In this checkout the search finds the real script, whatever directory the test runs in.
        let found = raiz_del_arbol();
        assert!(
            found
                .join(SIDECAR_SCRIPT[0])
                .join(SIDECAR_SCRIPT[1])
                .is_file(),
            "{}",
            found.display()
        );
        let _ = std::fs::remove_dir_all(&base);
    }

    /// El intérprete del proyecto, por la **misma** resolución que el camino de producción.
    ///
    /// Delegar aquí y no repetir el criterio es deliberado: antes había tres copias del mismo
    /// bloque y las tres codificaban `Scripts/python.exe`, que no existe en Linux. El test habría
    /// seguido pasando en Windows mientras el camino real fallaba en la Jetson.
    fn interprete() -> PathBuf {
        rutas_del_sidecar().1
    }

    /// El sidecar que contesta la salud y después se calla.
    fn sidecar_mudo() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../..")
            .join("scripts")
            .join("sidecar_mudo_para_el_test.py")
    }

    /// El plazo del test, corto a propósito: el defecto no se mide con paciencia.
    const PLAZO_DEL_TEST: Duration = Duration::from_secs(2);

    #[test]
    fn un_sidecar_mudo_no_cuelga_el_juez_y_cae_al_jaccard() {
        // El defecto que cierra (R198, T25 y T26): `read_exact` sin plazo sobre un sidecar que
        // acepta y no contesta. Antes del plazo, esta llamada **no volvía**: se quedaba dentro del
        // `Mutex` del proceso y con ella el hilo que llamó. El test no podía ni fallar, porque
        // fallar exige volver.
        //
        // Por eso el test mide dos cosas distintas y las dos importan:
        //
        // 1. **vuelve**, y vuelve dentro del plazo;
        // 2. vuelve por la puerta buena: Jaccard, la caída contada y el estado en `caido`.
        let juez = EmbeddingJudgeClient::con_sidecar_y_plazo(
            &sidecar_mudo(),
            &interprete(),
            PLAZO_DEL_TEST,
        );
        assert_eq!(
            juez.estado(),
            EstadoDelSidecar::Disponible,
            "el sidecar mudo tiene que arrancar y contestar la salud: si no, el test mide el \
             arranque y no el cuelgue"
        );

        let inicio = std::time::Instant::now();
        let nota = juez.puntuar_con_referencia(referencia(0), referencia(0));
        let tardado = inicio.elapsed();

        assert!(
            tardado >= PLAZO_DEL_TEST,
            "la puntuacion volvio en {tardado:?} con un plazo de {PLAZO_DEL_TEST:?}: volvio antes \
             del plazo, asi que la desbloqueo otra cosa --un fin de tuberia, un error de escritura-- \
             y el plazo no se ejercito. Un test que pasa por otra puerta no prueba el plazo"
        );
        assert!(
            tardado < PLAZO_DEL_TEST * 3,
            "la puntuacion tardo {tardado:?} con un plazo de {PLAZO_DEL_TEST:?}: el plazo no corta \
             el cuelgue"
        );
        assert!(
            (nota - 1.0).abs() < 1e-6,
            "con el sidecar mudo la nota tiene que ser la del Jaccard (1,0 contra la referencia \
             misma) y es {nota}"
        );
        assert_eq!(juez.caidas(), 1, "la caida se cuenta, no se esconde");
        assert_eq!(juez.servidas(), 0, "el sidecar mudo no sirvio ninguna nota");
        assert_eq!(
            juez.estado(),
            EstadoDelSidecar::Caido,
            "el sidecar que no contesta se marca caido"
        );
    }

    #[test]
    fn el_plazo_no_corta_un_sidecar_sano() {
        // El control del test anterior: si el plazo fuese tan corto que corta al sidecar bueno, el
        // test del cuelgue pasaria por el motivo equivocado y el producto fallaria en produccion.
        // Un plazo de 30 s contra una mediana de 8 a 60 ms es trescientas veces el margen.
        let raiz = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../..")
            .join("scripts")
            .join("embedding_judge_sidecar.py");
        let juez =
            EmbeddingJudgeClient::con_sidecar_y_plazo(&raiz, &interprete(), plazo_por_omision());
        if juez.estado() != EstadoDelSidecar::Disponible {
            // Sin `torch` no hay sidecar que probar, y el test lo dice en vez de fingir un verde.
            eprintln!("  . sin sidecar disponible: no se prueba el plazo contra un juez sano");
            return;
        }
        let nota = juez.puntuar_con_referencia(referencia(0), referencia(0));
        assert_eq!(juez.servidas(), 1, "un sidecar sano sirve la nota");
        assert_eq!(juez.caidas(), 0, "un sidecar sano no cae");
        assert!(
            nota > 0.9,
            "la referencia contra si misma tiene que valer casi 1: {nota}"
        );
    }
}
