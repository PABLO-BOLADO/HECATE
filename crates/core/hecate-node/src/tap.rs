//! El tap de conocimiento: el registro de lo que los pares contestaron.
//!
//! # Qué es un tap, y qué no es
//!
//! La declaración inicial del proyecto pedía que la IA mayor hiciera un *tap* a las pequeñas y
//! **se llevara algo**. Hasta la `v3.1.0` no había nada: `--skill-top-k` lanzaba varios
//! especialistas y se quedaba con uno, cancelando el resto, y el juez ordenaba candidatos sin
//! conservar la decisión. En los dos casos, lo que se aprendió al preguntar se tiraba a la
//! basura en cuanto se respondía a la petición.
//!
//! Este módulo es el suelo de esa carencia y hay que decir con precisión hasta dónde llega:
//!
//! * **Sí** conserva el resultado de cada consulta a un par: el prompt, la respuesta, la nota del
//!   juez, quién contestó y cuándo. Eso es un conjunto de datos que sobrevive al proceso.
//! * **Sí** lo publica por `GET /v1/tap/export` para que se pueda consumir desde fuera.
//! * **No** mueve pesos. Un tap de pesos es la telomerasa, y lo hace por promedio (FedAvg), no
//!   por consulta.
//! * **No** entrena nada por sí solo. Deja el material; el entrenamiento es otro paso y no está
//!   en este repositorio.
//!
//! Llamarlo «el tap» sin esas cuatro líneas sería repetir el error que la auditoría señaló: el
//! nombre prometiendo una arquitectura que el código no ejecuta.
//!
//! # Por qué JSONL y no una base de datos
//!
//! Porque el consumidor es un script de entrenamiento, no el camino de la petición. JSONL se
//! añade por líneas sin reescribir el fichero, sobrevive a un corte de corriente con la última
//! línea a medias (y esa línea se descarta al leer), y se puede partir con `split`. Una base de
//! datos añadiría una dependencia, un esquema que migrar y un modo de fallo nuevo en el arranque.
//!
//! # Por qué fallar al escribir no rompe la petición
//!
//! El tap es observación, no servicio. Si el disco se llena, el cliente tiene que seguir
//! recibiendo su respuesta: se cuenta la pérdida, se avisa por `warn` **una vez por entrada
//! perdida** y se sigue. Lo contrario —tumbar el ingress porque un fichero auxiliar no se puede
//! escribir— convertiría un instrumento en un punto único de fallo.

use std::io::Write as _;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};

/// Ruta del endpoint que publica el registro.
pub const TAP_EXPORT_PATH: &str = "/v1/tap/export";

/// Una consulta a un par, tal como quedó.
///
/// `source_node` es quien **contestó** y `routed_node` quien **preguntó**. El nombre del campo
/// puede leerse al revés; se elige este porque el consumidor del conjunto de datos quiere saber de
/// quién es la respuesta, y ese es el dato que se agrupa.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct TapEntry {
    /// Marca de tiempo UTC en RFC 3339 con milisegundos. Ver [`formatear_rfc3339`].
    pub timestamp: String,
    /// Lo que se preguntó.
    pub prompt: String,
    /// Lo que contestó el par. Vacío si el par contestó algo sin `text`.
    pub response: String,
    /// La nota del juez para esta respuesta. `None` cuando no había nada que puntuar.
    pub quality_score: Option<f32>,
    /// El par que produjo la respuesta.
    pub source_node: String,
    /// El nodo que enrutó, es decir, este.
    pub routed_node: String,
}

/// El registro, abierto en modo de añadido.
///
/// Se comparte con `Arc` y se escribe bajo un candado: dos peticiones concurrentes no pueden
/// intercalar media línea. La lectura del endpoint no toma ese candado porque abre el fichero
/// aparte: no necesita coherencia con la escritura, dado que una línea a medias se descarta y una
/// entrada que llegue un milisegundo después no cambia nada para quien exporta.
///
/// # Por qué `std::fs` y no `tokio::fs`
///
/// El espacio de trabajo no habilita la característica `fs` de Tokio, y añadirla recompilaría el
/// árbol entero por un fichero de registro. La escritura es un `write_all` de una línea sobre un
/// descriptor ya abierto —una copia en memoria y una llamada al sistema—, no una espera de disco
/// larga; bloquear el ejecutor ese tiempo no se distingue del ruido. La **lectura**, que sí puede
/// ser grande, se hace en `spawn_blocking` para no bloquear el reactor.
///
/// Si algún día el tap pasa a escribir megas por segundo, esto es lo primero que hay que cambiar, y
/// el sitio está señalado aquí para que no haya que buscarlo.
#[derive(Debug)]
pub struct TapLog {
    path: PathBuf,
    escritas: AtomicU64,
    perdidas: AtomicU64,
    fichero: std::sync::Mutex<std::fs::File>,
}

impl TapLog {
    /// Abre (o crea) el fichero de registro en modo de añadido.
    ///
    /// No se trunca nunca: un registro que se borra al arrancar no sirve para entrenar, y quien
    /// quiera empezar de cero borra el fichero.
    ///
    /// # Errors
    /// Devuelve el error de E/S del `open`. Es el único momento en que un fallo se propaga: si no
    /// se puede abrir el registro, el operador tiene que saberlo al arrancar y no descubrirlo
    /// cuando la primera petición ya no se guardó.
    pub fn open(path: impl AsRef<Path>) -> std::io::Result<Self> {
        let path = path.as_ref().to_path_buf();
        if let Some(parent) = path.parent().filter(|p| !p.as_os_str().is_empty()) {
            std::fs::create_dir_all(parent)?;
        }
        let fichero = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&path)?;
        Ok(Self {
            path,
            escritas: AtomicU64::new(0),
            perdidas: AtomicU64::new(0),
            fichero: std::sync::Mutex::new(fichero),
        })
    }

    /// Dónde se está escribiendo. Para `/health` y para el log de arranque.
    #[must_use]
    pub fn path(&self) -> &Path {
        &self.path
    }

    /// Entradas escritas con éxito desde que arrancó el proceso.
    #[must_use]
    pub fn escritas(&self) -> u64 {
        self.escritas.load(Ordering::Relaxed)
    }

    /// Entradas que no se pudieron escribir. Distinto de cero es un aviso para el operador: el
    /// conjunto de datos tiene agujeros que no se pueden reconstruir después.
    #[must_use]
    pub fn perdidas(&self) -> u64 {
        self.perdidas.load(Ordering::Relaxed)
    }

    /// Añade una entrada. Nunca devuelve error: ver la nota del módulo.
    pub fn record(&self, entry: &TapEntry) {
        let Ok(mut linea) = serde_json::to_string(entry) else {
            self.perdidas.fetch_add(1, Ordering::Relaxed);
            tracing::warn!("la entrada del tap the answer could not be serialized: se descarta");
            return;
        };
        linea.push('\n');
        let mut fichero = self
            .fichero
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if let Err(error) = fichero.write_all(linea.as_bytes()) {
            self.perdidas.fetch_add(1, Ordering::Relaxed);
            tracing::warn!(%error, "no se pudo escribir en el tap: la entrada se pierde");
            return;
        }
        if let Err(error) = fichero.flush() {
            // Un `flush` fallido no pierde la línea: la deja en el buffer del sistema operativo.
            // Se cuenta como pérdida porque el contrato es que sobreviva al proceso, y sin el
            // `flush` no se puede afirmar.
            self.perdidas.fetch_add(1, Ordering::Relaxed);
            tracing::warn!(%error, "no se pudo vaciar el tap: la entrada puede no sobrevivir");
            return;
        }
        self.escritas.fetch_add(1, Ordering::Relaxed);
    }

    /// Lee el registro y devuelve como mucho las `limit` entradas **más recientes**.
    ///
    /// Se devuelven las últimas y no las primeras porque el consumidor natural es un bucle de
    /// entrenamiento que quiere lo que acaba de pasar. `limit == 0` significa «todas».
    ///
    /// Las líneas que no son JSON válido se **saltan**, no rompen la lectura: la última línea de un
    /// fichero cortado por un corte de corriente está a medias, y negarse a exportar por eso sería
    /// perder también las buenas.
    ///
    /// # Errors
    /// Devuelve el error de E/S de la lectura. Un fichero que no existe no es un error: devuelve
    /// una lista vacía, porque un registro vacío y uno que aún no se ha creado se leen igual.
    pub async fn export(&self, limit: usize) -> std::io::Result<Vec<TapEntry>> {
        // El `PathBuf` se mueve al cierre para que la tarea bloqueante sea `'static`. El candado de
        // escritura no se toma: leer un fichero que otro descriptor está añadiendo devuelve las
        // líneas completas que ya se escribieron.
        let ruta = self.path.clone();
        match tokio::task::spawn_blocking(move || leer_entradas(&ruta, limit)).await {
            Ok(resultado) => resultado,
            Err(error) => Err(std::io::Error::other(format!(
                "la lectura del tap se canceló: {error}"
            ))),
        }
    }
}

/// Lee y filtra el registro. Vive fuera del `impl` para poder moverse a `spawn_blocking`.
fn leer_entradas(ruta: &Path, limit: usize) -> std::io::Result<Vec<TapEntry>> {
    let texto = match std::fs::read_to_string(ruta) {
        Ok(texto) => texto,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(Vec::new()),
        Err(error) => return Err(error),
    };
    let mut entradas: Vec<TapEntry> = texto
        .lines()
        .filter(|linea| !linea.trim().is_empty())
        .filter_map(|linea| serde_json::from_str::<TapEntry>(linea).ok())
        .collect();
    if limit > 0 && entradas.len() > limit {
        entradas.drain(..entradas.len() - limit);
    }
    Ok(entradas)
}

/// Milisegundos desde la época de una marca de tiempo del sistema.
///
/// Un reloj anterior a 1970 devuelve `0` en vez de entrar en pánico. Es lo que haría un sistema
/// con la hora mal puesta, y un registro con una marca de tiempo imposible es menos útil que uno
/// con `1970-01-01`, pero ninguno de los dos justifica tumbar el ingress.
#[must_use]
pub fn ahora_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| u64::try_from(d.as_millis()).unwrap_or(u64::MAX))
}

/// Formatea milisegundos desde la época como RFC 3339 UTC (`1970-01-01T00:00:00.000Z`).
///
/// Se escribe aquí en vez de añadir una dependencia de fechas por una razón de tamaño: el crate
/// del nodo es el que se compila en cada `pre-push`, y `chrono` con sus zonas horarias entra por
/// una función de veinte líneas. La conversión de días a año/mes/día es la de Howard Hinnant
/// (`civil_from_days`), que es exacta para todo el rango de `u64` que cabe aquí.
#[must_use]
pub fn formatear_rfc3339(ms: u64) -> String {
    let segundos = ms / 1000;
    let milisegundos = ms % 1000;
    let dias = i64::try_from(segundos / 86_400).unwrap_or(i64::MAX);
    let resto = segundos % 86_400;
    let (hora, minuto, segundo) = (resto / 3600, (resto % 3600) / 60, resto % 60);

    // `civil_from_days`: de días desde 1970-01-01 a (año, mes, día) en el calendario gregoriano.
    let z = dias + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097; // día dentro de la era, [0, 146096]
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365; // [0, 399]
    let ano = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100); // [0, 365]
    let mp = (5 * doy + 2) / 153; // [0, 11], con el año empezando en marzo
    let dia = doy - (153 * mp + 2) / 5 + 1; // [1, 31]
    let mes = if mp < 10 { mp + 3 } else { mp - 9 }; // [1, 12]
    let ano = if mes <= 2 { ano + 1 } else { ano };

    format!("{ano:04}-{mes:02}-{dia:02}T{hora:02}:{minuto:02}:{segundo:02}.{milisegundos:03}Z")
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn entrada(prompt: &str, respuesta: &str) -> TapEntry {
        TapEntry {
            timestamp: formatear_rfc3339(1_793_258_814_302),
            prompt: prompt.to_owned(),
            response: respuesta.to_owned(),
            quality_score: Some(0.85),
            source_node: "nodo-b".to_owned(),
            routed_node: "nodo-a".to_owned(),
        }
    }

    #[tokio::test]
    async fn el_registro_guarda_lineas_y_las_devuelve_en_orden() {
        let dir = std::env::temp_dir().join(format!("hecate-tap-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let tap = TapLog::open(dir.join("tap.jsonl")).expect("abre");
        for i in 0..10 {
            tap.record(&entrada(&format!("pregunta {i}"), "respuesta"));
        }
        assert_eq!(tap.escritas(), 10);
        assert_eq!(tap.perdidas(), 0);

        let todas = tap.export(0).await.expect("lee");
        assert_eq!(todas.len(), 10, "diez escrituras son diez lineas");
        assert_eq!(todas[0].prompt, "pregunta 0");
        assert_eq!(todas[9].prompt, "pregunta 9");

        // `limit` devuelve las MAS RECIENTES: es lo que quiere un bucle de entrenamiento.
        let cinco = tap.export(5).await.expect("lee");
        assert_eq!(cinco.len(), 5);
        assert_eq!(cinco[0].prompt, "pregunta 5");
        assert_eq!(cinco[4].prompt, "pregunta 9");

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[tokio::test]
    async fn una_linea_a_medias_no_impide_exportar_las_buenas() {
        let dir = std::env::temp_dir().join(format!("hecate-tap-corto-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let ruta = dir.join("tap.jsonl");
        let tap = TapLog::open(&ruta).expect("abre");
        tap.record(&entrada("uno", "a"));
        tap.record(&entrada("dos", "b"));
        // Se simula el corte de corriente: media linea al final.
        let mut fichero = std::fs::OpenOptions::new()
            .append(true)
            .open(&ruta)
            .expect("abre para escribir");
        fichero
            .write_all(b"{\"timestamp\":\"2026-10-29T00:00:00.000Z\",\"prompt\":\"tre")
            .expect("escribe la linea partida");
        fichero.flush().expect("vacia");

        let entradas = tap.export(0).await.expect("lee");
        assert_eq!(
            entradas.len(),
            2,
            "la linea partida se descarta y las dos buenas se conservan"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[tokio::test]
    async fn un_registro_que_no_existe_se_lee_como_vacio() {
        let dir = std::env::temp_dir().join(format!("hecate-tap-vacio-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let tap = TapLog::open(dir.join("tap.jsonl")).expect("abre");
        let entradas = tap.export(10).await.expect("lee");
        assert_eq!(entradas.len(), 0, "un registro vacio no tiene entradas");
        assert_eq!(tap.escritas(), 0);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[tokio::test]
    async fn el_registro_sobrevive_a_reabrirlo() {
        // Es la propiedad que lo hace util: el conjunto de datos no vive en memoria.
        let dir = std::env::temp_dir().join(format!("hecate-tap-reabre-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let ruta = dir.join("tap.jsonl");
        {
            let tap = TapLog::open(&ruta).expect("abre");
            tap.record(&entrada("antes", "a"));
        }
        {
            let tap = TapLog::open(&ruta).expect("reabre");
            assert_eq!(tap.export(0).await.expect("lee").len(), 1);
            tap.record(&entrada("despues", "b"));
            assert_eq!(
                tap.export(0).await.expect("lee").len(),
                2,
                "reabrir anade, no trunca"
            );
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn la_marca_de_tiempo_es_rfc3339_y_coincide_con_la_epoca() {
        assert_eq!(formatear_rfc3339(0), "1970-01-01T00:00:00.000Z");
        assert_eq!(formatear_rfc3339(1_000), "1970-01-01T00:00:01.000Z");
        assert_eq!(formatear_rfc3339(86_400_000), "1970-01-02T00:00:00.000Z");
        assert_eq!(
            formatear_rfc3339(1_793_258_814_302),
            "2026-10-29T07:26:54.302Z"
        );
        // Un 29 de febrero solo existe en año bisiesto: si la conversion de dias fallara, el
        // error apareceria aqui antes que en un registro real.
        assert_eq!(
            formatear_rfc3339(951_782_400_000),
            "2000-02-29T00:00:00.000Z"
        );
        // Y el cambio de siglo no es bisiesto: 1900 y 2100 no lo son, 2000 si.
        assert_eq!(
            formatear_rfc3339(4_107_542_400_000),
            "2100-03-01T00:00:00.000Z"
        );
    }

    #[test]
    fn ahora_ms_avanza() {
        let primero = ahora_ms();
        assert!(
            primero > 1_700_000_000_000,
            "el reloj no esta en 2023 o despues"
        );
        assert!(primero < 4_000_000_000_000, "el reloj se fue muy lejos");
    }
}
