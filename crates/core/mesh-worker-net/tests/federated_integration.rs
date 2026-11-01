//! Integración de la NCM federada con el **modelo real**, por el sidecar de Python.
//!
//! # Qué se prueba aquí que no se prueba en el módulo
//!
//! Los tests de `ncm_federated.rs` usan predictores de juguete: demuestran que el códec es correcto,
//! pero no que funcione con la NCM de verdad. Este test **arranca el sidecar**
//! (`scripts/ncm_orden_sidecar.py`), que carga el fragmento congelado de PyTorch, y hace el viaje
//! completo:
//!
//! ```text
//! bytes  --tokenizador-->  ids  --códec de Rust + modelo de Python-->  residuo
//! residuo --códec de Rust + modelo de Python-->  ids  --tokenizador-->  bytes
//! ```
//!
//! y exige que los bytes de vuelta sean **idénticos** y que el residuo sea **más pequeño**.
//!
//! # El coste, y por qué el payload es pequeño
//!
//! La reconstrucción es autoregresiva: una pasada del modelo por posición. Con el sidecar hablando
//! JSON el cuello de botella es el transporte (4 096 enteros por posición), no el modelo. Por eso el
//! payload de este test son unas decenas de posiciones y no documentos enteros: la cifra de ahorro
//! sobre el manifiesto completo ya está medida en `docs/benchmarks/ncm-federated.md` (60,45 %). Aquí
//! se prueba **la integración**, no se vuelve a medir lo medido.
//!
//! # Si falta Python
//!
//! El test se salta con un mensaje que dice qué falta, en vez de fallar. Un test que exige un
//! intérprete con torch y falla por no tenerlo no informa de nada sobre el códec.

use std::cell::RefCell;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};

use mesh_worker_net::frame::{Frame, HopHeader};
use mesh_worker_net::ncm_federated::{
    FederatedDecoder, FederatedEncoder, FederatedPayload, PredictorNcm,
};

/// El canal de un proceso: lo que se escribe y lo que se lee.
///
/// Se separa de [`PredictorSidecar`] porque el trait [`PredictorNcm`] pide `&self` y una petición
/// necesita escribir en el pipe. La alternativa sería declarar el trait `&mut self`, y entonces el
/// códec obligaría a todos sus usuarios a tener el predictor en exclusiva: el decodificador lo
/// consulta una vez por posición y podría hacerlo en paralelo si el predictor lo permitiera.
struct Canal {
    hijo: Child,
    entrada: ChildStdin,
    salida: BufReader<ChildStdout>,
}

/// Un predictor que habla con el sidecar de Python por JSON-lines.
struct PredictorSidecar {
    canal: RefCell<Canal>,
    vocab: usize,
}

impl PredictorSidecar {
    /// Arranca el sidecar y pregunta el tamaño del vocabulario para no adivinarlo.
    fn arrancar(raiz: &Path) -> Option<Self> {
        let script = raiz.join("scripts").join("ncm_orden_sidecar.py");
        let python = raiz.join(".venv").join("Scripts").join("python.exe");
        let python = if python.is_file() {
            python
        } else {
            PathBuf::from("python")
        };
        if !script.is_file() {
            println!("saltado: falta {}", script.display());
            return None;
        }
        let Ok(mut hijo) = Command::new(&python)
            .arg(&script)
            .current_dir(raiz)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()
        else {
            println!("saltado: no se pudo arrancar {}", python.display());
            return None;
        };
        let entrada = hijo.stdin.take().expect("stdin capturada");
        let salida = BufReader::new(hijo.stdout.take().expect("stdout capturado"));
        let mut predictor = Self {
            canal: RefCell::new(Canal {
                hijo,
                entrada,
                salida,
            }),
            vocab: 0,
        };
        // Sin este mensaje, un fallo al arrancar el sidecar se ve como un test que pasa en 1 segundo:
        // el `?` devolvia `None` y el test se saltaba sin decir por que. Es el mismo defecto que el
        // repositorio ya se encontro en `count-tests.sh`: un guardián que no puede fallar no guarda.
        let Some(respuesta) = predictor.pedir(r#"{"op":"vocab"}"#) else {
            println!("saltado: el sidecar arrancó pero no respondió al vocabulario");
            return None;
        };
        let Some(vocab) = leer_campo(respuesta.trim(), "vocab").and_then(|v| v.as_u64()) else {
            println!("saltado: respuesta sin vocab util: {}", respuesta.trim());
            return None;
        };
        predictor.vocab = usize::try_from(vocab).ok()?;
        Some(predictor)
    }

    /// Envía una línea y devuelve la respuesta en crudo.
    fn pedir(&self, linea: &str) -> Option<String> {
        let mut canal = self.canal.borrow_mut();
        writeln!(canal.entrada, "{linea}").ok()?;
        canal.entrada.flush().ok()?;
        let mut respuesta = String::new();
        canal.salida.read_line(&mut respuesta).ok()?;
        if respuesta.contains("\"error\"") {
            println!("el sidecar respondio con error: {}", respuesta.trim());
            return None;
        }
        Some(respuesta)
    }
}

impl PredictorNcm for PredictorSidecar {
    fn vocab(&self) -> usize {
        self.vocab
    }

    fn orden_para(&self, prefijo: &[u32]) -> Vec<u32> {
        let ids: Vec<String> = prefijo.iter().map(u32::to_string).collect();
        let peticion = format!(r#"{{"op":"orden","prefijo":[{}]}}"#, ids.join(","));
        let Some(respuesta) = self.pedir(&peticion) else {
            // Devolver un orden vacío hace que el códec falle con `OrdenInvalido`, que es un fallo
            // visible. Devolver el orden identidad escondería el problema y produciría un residuo
            // enorme que parecería un mal modelo.
            return Vec::new();
        };
        leer_ids(respuesta.trim(), "orden")
    }
}

impl Drop for PredictorSidecar {
    fn drop(&mut self) {
        // Cerrar el hijo es obligatorio: sin esto, un test que falla deja un intérprete con torch
        // cargado por cada ejecución.
        let mut canal = self.canal.borrow_mut();
        let _ = writeln!(canal.entrada, r#"{{"op":"cerrar"}}"#);
        let _ = canal.entrada.flush();
        let _ = canal.hijo.kill();
        let _ = canal.hijo.wait();
    }
}

fn raiz() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..")
}

/// Los payloads de prueba: tres naturalezas distintas, como pide el ticket.
fn payloads(raiz: &Path) -> Vec<(&'static str, &'static str, Vec<u8>)> {
    let mut salida = Vec::new();
    for (nombre, relativa) in [
        ("json", "examples/metrics.json"),
        ("texto", "docs/architecture.md"),
        ("codigo", "crates/core/mesh-worker-net/src/ncm_federated.rs"),
    ] {
        if let Ok(datos) = std::fs::read(raiz.join(relativa)) {
            salida.push((nombre, relativa, datos));
        }
    }
    salida
}

/// Hasta dónde se llega en este test, y por qué.
///
/// La decodificación cuesta una petición al sidecar por posición, y cada petición devuelve 4 096
/// enteros. Con 24 posiciones son 24 idas y vueltas por payload: suficiente para probar la
/// integración y para medir una reducción representativa, y lejos de los minutos que costaría un
/// documento entero. La cifra sobre el corpus completo está en `ncm-federated.md`.
const POSICIONES_DE_PRUEBA: usize = 24;

#[test]
fn el_residuo_de_rango_viaja_y_vuelve_identico_con_el_modelo_real() {
    let raiz = raiz();
    let Some(predictor) = PredictorSidecar::arrancar(&raiz) else {
        return;
    };
    assert_eq!(predictor.vocab, 4096, "el vocabulario del fragmento cambio");

    let casos = payloads(&raiz);
    assert!(
        !casos.is_empty(),
        "no se encontro ningun payload de prueba en el arbol"
    );

    println!("\n=== NCM FEDERADA · modelo real por sidecar ===");
    println!(
        "{:<8} {:>10} {:>9} {:>10} {:>9} {:>9}  exacto",
        "tipo", "bytes", "ids", "residuo", "ids(2B)", "ahorro"
    );

    let mut exactos = 0_usize;
    let mut ahorro_total = 0.0_f64;
    let mut medidos = 0_usize;

    for (nombre, relativa, datos) in &casos {
        // La ruta y no el texto: un fichero de codigo trae comillas y barras, y escaparlo a mano fue
        // justo lo que hizo fallar la primera version de este test.
        let ids = tokenizar_fichero(&predictor, relativa);
        if ids.len() < POSICIONES_DE_PRUEBA + 1 {
            println!("{nombre:<8} saltado: solo {} ids", ids.len());
            continue;
        }
        let recortados = &ids[..POSICIONES_DE_PRUEBA];

        let payload = FederatedEncoder::codificar(recortados, &predictor).expect("codifica");
        let reconstruidos =
            FederatedDecoder::reconstruir(&payload, &predictor).expect("reconstruye");

        let exacto = reconstruidos == recortados;
        exactos += usize::from(exacto);

        let crudo = 2 * recortados.len();
        let ahorro = 100.0 * (1.0 - payload.residuo.len() as f64 / crudo as f64);
        if exacto {
            ahorro_total += ahorro;
            medidos += 1;
        }
        println!(
            "{nombre:<8} {:>10} {:>9} {:>10} {:>9} {:>8.1}%  {}",
            datos.len(),
            recortados.len(),
            payload.residuo.len(),
            crudo,
            ahorro,
            if exacto { "si" } else { "NO" }
        );
    }

    assert_eq!(
        exactos, medidos,
        "el roundtrip tiene que ser exacto en TODOS los payloads medidos: {exactos} de {medidos}"
    );
    assert!(
        medidos == casos.len(),
        "se midieron {medidos} de {} payloads: un caso que no se mide no se puede dar por bueno",
        casos.len()
    );

    let media = ahorro_total / medidos as f64;
    println!("\nahorro medio sobre los ids crudos (2 B por id): {media:.1} %");
    // El criterio del ticket es de 40 % sobre el corpus completo, que es donde hay texto real y
    // suficiente longitud. Aqui se exige que el formato ahorre, no que repita esa cifra: 24 posiciones
    // de un JSON pequeno son el peor caso, porque los varints de rango se comen el margen.
    assert!(
        media > 0.0,
        "el residuo salio mas grande que los ids crudos ({media:.1} %): el formato no sirve para \
         estos payloads y hay que decirlo en el informe, no subir el umbral"
    );
}

/// Tokeniza llamando al sidecar con una operación que no existe... no: se usa el tokenizador de
/// Python por una petición dedicada.
///
/// # Por qué el tokenizador también vive en Python
///
/// Es BPE entrenado (`data/ncm-tokenizer-v2/subword.json`). Portarlo a Rust sería reimplementar el
/// plano de datos para este test. El sidecar expone `tokenizar` para que el viaje sea completo: bytes
/// de entrada, bytes de salida.
fn tokenizar_fichero(predictor: &PredictorSidecar, relativa: &str) -> Vec<u32> {
    let peticion = format!(r#"{{"op":"tokenizar_fichero","ruta":"{relativa}"}}"#);
    let Some(respuesta) = predictor.pedir(&peticion) else {
        return Vec::new();
    };
    leer_ids(respuesta.trim(), "ids")
}

/// Extrae un campo de la respuesta JSON del sidecar.
///
/// # Por qué `serde_json` y no cortar cadenas
///
/// La primera versión buscaba `"vocab":` y tomaba los dígitos que vinieran detrás. El sidecar responde
/// `{"vocab": 4096}` **con un espacio**, y `take_while(es_digito)` sobre `" 4096}"` devuelve la cadena
/// vacía. El test se saltaba en 1,5 s sin decir nada y se leía como un pase: el mismo defecto que el
/// repositorio ya pagó con `count-tests.sh`, un guardián que no puede fallar. Parsear el JSON de
/// verdad no tiene ese modo de fallo.
fn leer_campo(respuesta: &str, campo: &str) -> Option<serde_json::Value> {
    let valor: serde_json::Value = serde_json::from_str(respuesta).ok()?;
    valor.get(campo).cloned()
}

/// Extrae una lista de ids de la respuesta JSON del sidecar.
fn leer_ids(respuesta: &str, campo: &str) -> Vec<u32> {
    let Some(lista) = leer_campo(respuesta, campo).and_then(|v| v.as_array().cloned()) else {
        println!("la respuesta no traia la lista {campo:?}: {respuesta}");
        return Vec::new();
    };
    lista
        .iter()
        .filter_map(serde_json::Value::as_u64)
        .filter_map(|n| u32::try_from(n).ok())
        .collect()
}

#[test]
fn la_cabecera_federada_viaja_en_la_trama_y_un_nodo_viejo_la_ignora() {
    // La federación tiene que ser negociable sin cambiar el protocolo: un nodo antiguo recibe la
    // trama, ignora el campo y trata el payload como crudo. Eso sólo funciona si el campo es
    // opcional y si su ausencia no rompe la serialización.
    let raiz = raiz();
    let Some(predictor) = PredictorSidecar::arrancar(&raiz) else {
        return;
    };
    let ids: Vec<u32> = (0..8).map(|i| i * 3).collect();
    let payload: FederatedPayload =
        FederatedEncoder::codificar(&ids, &predictor).expect("codifica");

    let mut header = HopHeader::forward(Some("req-fed".to_owned()), 0, 8, 1);
    header.federated = Some(payload.header.clone());
    let frame = Frame::new(header, payload.residuo.clone());
    let bytes = frame.encode().expect("la trama se codifica");
    let vuelta = Frame::decode(&bytes).expect("la trama se decodifica");

    let recuperada = vuelta.header.federated.expect("la cabecera federada viaja");
    assert_eq!(recuperada, payload.header);
    assert_eq!(vuelta.payload.as_ref(), payload.residuo.as_slice());

    // Y el payload se reconstruye desde la trama, no desde la copia en memoria.
    let reconstruido = FederatedDecoder::reconstruir(
        &FederatedPayload {
            header: recuperada,
            residuo: vuelta.payload.to_vec(),
        },
        &predictor,
    )
    .expect("reconstruye desde la trama");
    assert_eq!(reconstruido, ids);

    // Un nodo viejo: la misma cabecera sin el campo. Tiene que seguir funcionando.
    let mut viejo = HopHeader::forward(Some("req-viejo".to_owned()), 0, 8, 1);
    viejo.federated = None;
    let trama_vieja = Frame::new(viejo, vec![1_u8, 2, 3])
        .encode()
        .expect("codifica");
    let decodificada = Frame::decode(&trama_vieja).expect("decodifica");
    assert!(decodificada.header.federated.is_none());
}

#[test]
fn el_codec_compacto_rechaza_la_cabecera_federada_en_vez_de_perderla() {
    let raiz = raiz();
    let Some(predictor) = PredictorSidecar::arrancar(&raiz) else {
        return;
    };
    let ids: Vec<u32> = (0..8).map(|i| i * 3).collect();
    let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
    let mut header = HopHeader::forward(Some("req-fed".to_owned()), 0, 8, 1);
    header.federated = Some(payload.header);
    let frame = Frame::new(header, payload.residuo);
    let error = frame
        .encode_compact()
        .expect_err("el compacto no puede representar la cabecera federada");
    let texto = format!("{error}");
    assert!(
        texto.contains("federada"),
        "el error tiene que decir por que, no solo que fallo: {texto}"
    );
}
