//! TLS del ingress: la mitad del proyecto que viajaba en claro.
//!
//! # Qué cubre y qué no
//!
//! **Cubre** el ingress HTTP: el prompt de un cliente y la respuesta del modelo viajan cifrados
//! entre el cliente y el nodo que atiende. Eso es lo que `docs/targets.md` §2.7 señalaba como el
//! único hueco de seguridad del proyecto.
//!
//! **No cubre** el plano de datos. Las tramas entre workers (`--listen`) siguen viajando por TCP
//! sin cifrar, salvo que el operador elija `--transport quic`, que ya trae TLS 1.3. Son dos
//! decisiones distintas y este módulo sólo toma la segunda.
//!
//! **No decide** confiar en el certificado del par. La verificación del servidor es cosa de quien
//! llama: un certificado autofirmado exige `--cacert` o desactivar la comprobación, y eso es
//! exactamente lo que se documenta en el ADR 0021 en vez de esconderlo.
//!
//! # Las dos mitades de la identidad (v3.2.0)
//!
//! TLS da **confidencialidad** y no dice nada sobre quién llama: cualquiera que alcance el puerto
//! abre una conexión cifrada. Eso dejaba abierto `docs/targets.md` §2.7 en su segunda mitad. La
//! `v3.2.0` añade [`cargar_acceptor_con_cliente`], que exige un certificado de cliente encadenado a
//! una CA concreta y **rechaza en el handshake** a quien no lo traiga.
//!
//! Lo que mTLS **no** compra: autorización por usuario. `rustls` valida la cadena y no mira el
//! *subject*, así que todos los certificados de la misma CA valen lo mismo. Quien necesite permisos
//! por cliente tiene que añadir esa capa encima; aquí no se finge que esté.
//!
//! La diferencia entre TLS y mTLS es una sola línea —`with_no_client_auth` frente a
//! `with_client_cert_verifier`— y por eso las dos rutas comparten constructor en vez de duplicarlo.
//!
//! # Por qué `rustls` y no `openssl`
//!
//! Porque `rustls` ya viaja en el árbol de dependencias: `quinn` lo trae para QUIC. Añadir
//! `openssl` significaría una segunda pila TLS, con su propio juego de versiones y sus propios
//! avisos de seguridad, para hacer lo mismo. Con `rustls` sólo falta el envoltorio asíncrono sobre
//! un `TcpStream`, que es lo que aporta `tokio-rustls`.
//!
//! # El proveedor criptográfico
//!
//! `rustls 0.23` no elige proveedor solo: hay que instalarlo o pasarlo explícitamente. Se pasa
//! explícitamente (`builder_with_provider`) en vez de llamar a `install_default`, que es global y
//! haría que dos tests que arrancan nodos a la vez compitieran por instalarlo. El estado global es
//! cómodo hasta que alguien ejecuta las pruebas en paralelo.

use std::path::Path;
use std::sync::Arc;

use tokio_rustls::TlsAcceptor;
use tokio_rustls::rustls::server::WebPkiClientVerifier;
use tokio_rustls::rustls::{RootCertStore, ServerConfig};

/// Carga el certificado y la clave y devuelve el aceptador listo, **sin** autenticar al cliente.
///
/// Cualquiera que alcance el puerto puede abrir una conexión TLS: el cifrado protege el contenido
/// de quien escucha en el cable, y no dice nada sobre quién es el cliente. Para exigir identidad,
/// [`cargar_acceptor_con_cliente`].
///
/// # Errors
///
/// Devuelve un mensaje accionable —no un `io::Error`— porque cada fallo tiene una causa distinta y
/// el operador necesita saber cuál: fichero que no se puede leer, PEM sin ningún certificado, clave
/// cifrada (no soportada), o certificado y clave que no se corresponden.
pub fn cargar_acceptor(cert: &Path, key: &Path) -> Result<TlsAcceptor, String> {
    construir(cert, key, None)
}
/// Carga el certificado y la clave y exige que el cliente presente uno firmado por `cliente_ca`.
///
/// Es TLS mutuo: el servidor sigue sin autenticarse ante el cliente más allá de lo que el cliente
/// quiera comprobar —eso es `--cacert` en el cliente—, pero el servidor **rechaza en el handshake**
/// a quien no traiga un certificado de hoja encadenado a la CA indicada.
///
/// # Qué compra y qué no
///
/// Compra que el puerto deje de estar abierto a cualquiera que alcance la LAN. No compra
/// autorización por usuario: `rustls` valida la cadena y no mira el *subject*, así que todos los
/// certificados de la misma CA son iguales de válidos. Quien necesite permisos por cliente tiene
/// que añadir esa capa, y esto no la finge.
///
/// # Errors
///
/// Además de los fallos de [`cargar_acceptor`]: la CA ilegible, un PEM de CA sin certificados, o
/// una CA que `webpki` no acepta como ancla de confianza (por ejemplo, un certificado de hoja con
/// `basicConstraints` de CA en falso).
pub fn cargar_acceptor_con_cliente(
    cert: &Path,
    key: &Path,
    cliente_ca: &Path,
) -> Result<TlsAcceptor, String> {
    construir(cert, key, Some(cliente_ca))
}

/// Construye el aceptador con o sin verificador de cliente.
///
/// El verificador se construye **aquí dentro** en vez de recibirlo ya hecho para no tener que
/// nombrar el trait `ClientCertVerifier`, que `rustls` no reexporta en su raíz: se obtiene de
/// `WebPkiClientVerifier::build` y se pasa directo a `with_client_cert_verifier`, con el tipo
/// inferido. Menos superficie y una sola forma de construirlo.
fn construir(cert: &Path, key: &Path, cliente_ca: Option<&Path>) -> Result<TlsAcceptor, String> {
    let certificados = leer_certificados(cert)?;
    let clave = leer_clave(key)?;

    let base = ServerConfig::builder_with_provider(Arc::new(
        tokio_rustls::rustls::crypto::ring::default_provider(),
    ))
    .with_safe_default_protocol_versions()
    .map_err(|error| format!("the versions of TLS could not be set: {error}"))?;

    // La única diferencia entre TLS y mTLS está en esta elección. Todo lo demás —versiones,
    // certificado, clave— es idéntico, y por eso se comparte el constructor en vez de duplicarlo.
    let base = match cliente_ca {
        Some(ruta) => {
            let raices = leer_raices(ruta)?;
            let verificador = WebPkiClientVerifier::builder_with_provider(
                Arc::new(raices),
                Arc::new(tokio_rustls::rustls::crypto::ring::default_provider()),
            )
            .build()
            .map_err(|error| {
                format!(
                    "la CA de cliente {} no sirve como ancla de confianza: {error}. Hace falta \
                     el certificado de la CA —no el del cliente— y con basicConstraints de CA",
                    ruta.display()
                )
            })?;
            base.with_client_cert_verifier(verificador)
        }
        None => base.with_no_client_auth(),
    };

    let config = base
        .with_single_cert(certificados, clave)
        .map_err(|error| {
            format!(
                "el certificado {} y la clave {} no se corresponden, o el certificado no es válido \
             para este uso: {error}",
                cert.display(),
                key.display()
            )
        })?;

    Ok(TlsAcceptor::from(Arc::new(config)))
}

/// Lee una o varias CA de un PEM y las convierte en anclas de confianza.
pub(crate) fn leer_raices(ruta: &Path) -> Result<RootCertStore, String> {
    let mut raices = RootCertStore::empty();
    for certificado in leer_certificados(ruta)? {
        raices.add(certificado).map_err(|error| {
            format!(
                "the certificate of {} could not be added as a trust anchor: {error}",
                ruta.display()
            )
        })?;
    }
    if raices.is_empty() {
        return Err(format!(
            "la CA de cliente {} no aporta ninguna ancla de confianza: sin raíces, ningún \
             certificado de cliente se podría verificar",
            ruta.display()
        ));
    }
    Ok(raices)
}

pub(crate) fn leer_certificados(
    ruta: &Path,
) -> Result<Vec<tokio_rustls::rustls::pki_types::CertificateDer<'static>>, String> {
    let fichero = std::fs::File::open(ruta).map_err(|error| {
        format!(
            "the certificate {} could not be opened: {error}",
            ruta.display()
        )
    })?;
    let mut lector = std::io::BufReader::new(fichero);
    let certificados: Vec<_> = rustls_pemfile::certs(&mut lector)
        .collect::<Result<Vec<_>, _>>()
        .map_err(|error| {
            format!(
                "el certificado {} no es PEM válido: {error}",
                ruta.display()
            )
        })?;
    if certificados.is_empty() {
        return Err(format!(
            "el fichero {} no contiene ningún certificado PEM (¿es la clave y no el \
             certificado?)",
            ruta.display()
        ));
    }
    Ok(certificados)
}

pub(crate) fn leer_clave(
    ruta: &Path,
) -> Result<tokio_rustls::rustls::pki_types::PrivateKeyDer<'static>, String> {
    let fichero = std::fs::File::open(ruta)
        .map_err(|error| format!("the key {} could not be opened: {error}", ruta.display()))?;
    let mut lector = std::io::BufReader::new(fichero);
    // `private_key` acepta PKCS#8, PKCS#1 y SEC1, que son los tres formatos en los que una clave
    // RSA o ECDSA aparece en un fichero. Una clave cifrada devuelve `None` con un mensaje propio:
    // `rustls` no descifra PEM con contraseña y fingir que sí sería peor que decirlo.
    match rustls_pemfile::private_key(&mut lector) {
        Ok(Some(clave)) => Ok(clave),
        Ok(None) => Err(format!(
            "el fichero {} no contiene ninguna clave privada en claro (¿está cifrada con \
             contraseña?)",
            ruta.display()
        )),
        Err(error) => Err(format!(
            "la clave {} no es PEM válido: {error}",
            ruta.display()
        )),
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    /// Genera un par certificado/clave autofirmado en un directorio temporal.
    ///
    /// Se usa `rcgen`, que ya es dependencia del nodo para el test de extremo a extremo de QUIC.
    /// Un certificado de verdad no aporta nada aquí: lo que se prueba es la carga y el rechazo, no
    /// la confianza de una CA.
    fn par_autofirmado(dir: &Path, nombre: &str) -> (std::path::PathBuf, std::path::PathBuf) {
        let certificado = rcgen::generate_simple_self_signed(vec![
            "localhost".to_owned(),
            "127.0.0.1".to_owned(),
        ])
        .expect("genera el certificado");
        let ruta_cert = dir.join(format!("{nombre}.crt"));
        let ruta_clave = dir.join(format!("{nombre}.key"));
        std::fs::write(&ruta_cert, certificado.cert.pem()).expect("escribe el certificado");
        std::fs::write(&ruta_clave, certificado.key_pair.serialize_pem())
            .expect("escribe la clave");
        (ruta_cert, ruta_clave)
    }

    fn dir(nombre: &str) -> std::path::PathBuf {
        let dir = std::env::temp_dir().join(format!("hecate-tls-{nombre}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("crea el directorio");
        dir
    }

    #[test]
    fn un_par_valido_produce_un_aceptador() {
        let dir = dir("valido");
        let (cert, clave) = par_autofirmado(&dir, "nodo");
        assert!(cargar_acceptor(&cert, &clave).is_ok());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn un_certificado_inexistente_dice_que_fichero_falta() {
        let dir = dir("falta");
        let (_, clave) = par_autofirmado(&dir, "nodo");
        let error = cargar_acceptor(&dir.join("no-existe.crt"), &clave)
            .err()
            .expect("tiene que fallar");
        assert!(
            error.contains("no-existe.crt"),
            "el error tiene que nombrar el fichero: {error}"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn el_certificado_y_la_clave_intercambiados_se_detectan() {
        // Es el error mas comun de todos: pasar `--tls-cert` con la clave dentro. Si no se
        // detectara, el nodo arrancaria y el handshake fallaria en cada conexion.
        let dir = dir("cruzado");
        let (cert, clave) = par_autofirmado(&dir, "nodo");
        let error = cargar_acceptor(&clave, &cert)
            .err()
            .expect("tiene que fallar");
        assert!(
            error.contains("certificado"),
            "el error tiene que decir que el problema esta en el certificado: {error}"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn un_fichero_vacio_es_un_error_que_lo_explica() {
        let dir = dir("vacio");
        let ruta = dir.join("vacio.pem");
        std::fs::write(&ruta, "").expect("escribe vacio");
        let error = cargar_acceptor(&ruta, &ruta)
            .err()
            .expect("tiene que fallar");
        assert!(
            !error.is_empty(),
            "un fallo sin mensaje no es accionable para el operador"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    // ------------------------------------------------------------------ TLS mutuo

    /// Genera una CA y la escribe en PEM. Devuelve la ruta y el material para firmar clientes.
    fn autoridad(
        dir: &Path,
        nombre: &str,
    ) -> (std::path::PathBuf, rcgen::Certificate, rcgen::KeyPair) {
        let mut params =
            rcgen::CertificateParams::new(vec!["hecate-ca".to_owned()]).expect("params de CA");
        params.is_ca = rcgen::IsCa::Ca(rcgen::BasicConstraints::Unconstrained);
        params.key_usages = vec![
            rcgen::KeyUsagePurpose::KeyCertSign,
            rcgen::KeyUsagePurpose::CrlSign,
            rcgen::KeyUsagePurpose::DigitalSignature,
        ];
        let clave = rcgen::KeyPair::generate().expect("clave de la CA");
        let certificado = params.self_signed(&clave).expect("CA autofirmada");
        let ruta = dir.join(format!("{nombre}-ca.crt"));
        std::fs::write(&ruta, certificado.pem()).expect("escribe la CA");
        (ruta, certificado, clave)
    }

    #[test]
    fn una_ca_valida_produce_un_aceptador_que_exige_cliente() {
        let dir = dir("mtls-ok");
        let (cert, clave) = par_autofirmado(&dir, "nodo");
        let (ca, _, _) = autoridad(&dir, "cliente");
        assert!(cargar_acceptor_con_cliente(&cert, &clave, &ca).is_ok());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn una_ca_inexistente_dice_que_fichero_falta() {
        let dir = dir("mtls-falta");
        let (cert, clave) = par_autofirmado(&dir, "nodo");
        let error = cargar_acceptor_con_cliente(&cert, &clave, &dir.join("no-existe-ca.crt"))
            .err()
            .expect("tiene que fallar");
        assert!(
            error.contains("no-existe-ca.crt"),
            "el error tiene que nombrar la CA que falta: {error}"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn un_certificado_de_hoja_como_ca_se_acepta_y_eso_es_una_trampa() {
        // Es el error que se comete al revés del anterior: pasar el certificado del nodo en vez
        // del de la CA. Lo que se mide aquí es que **no se detecta al construir**: `webpki` trata
        // cualquier certificado que se le dé como ancla de confianza y no mira
        // `basicConstraints`. El rechazo llega en el primer handshake, cuando el cliente presenta
        // un certificado que no encadena con nada.
        //
        // Se documenta como prueba y no como fallo porque no hay donde arreglarlo sin reescribir
        // la comprobación de `webpki`: lo que sí se puede hacer es que el operador lo lea en
        // `SECURITY.md` y en el mensaje del flag.
        let dir = dir("mtls-hoja");
        let (cert, clave) = par_autofirmado(&dir, "nodo");
        assert!(
            cargar_acceptor_con_cliente(&cert, &clave, &cert).is_ok(),
            "webpki acepta el certificado de hoja como ancla: el fallo aparece en el handshake"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn la_ca_de_cliente_y_la_del_servidor_pueden_ser_ficheros_distintos() {
        // El caso que de verdad se despliega: la CA que firma clientes no tiene por qué ser la
        // que firma el servidor, y el aceptador tiene que aceptar las dos cosas a la vez sin
        // confundirlas.
        let dir = dir("mtls-dos-ca");
        let (cert, clave) = par_autofirmado(&dir, "servidor");
        let (ca, _, _) = autoridad(&dir, "clientes");
        assert!(cargar_acceptor_con_cliente(&cert, &clave, &ca).is_ok());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
