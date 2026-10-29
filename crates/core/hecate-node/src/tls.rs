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
//! **No decide** confiar en el certificado del par. La verificación del cliente es cosa de quien
//! llama: un certificado autofirmado exige `--cacert` o desactivar la comprobación, y eso es
//! exactamente lo que se documenta en el ADR 0021 en vez de esconderlo.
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
use tokio_rustls::rustls::ServerConfig;

/// Carga el certificado y la clave y devuelve el aceptador listo.
///
/// # Errors
///
/// Devuelve un mensaje accionable —no un `io::Error`— porque cada fallo tiene una causa distinta y
/// el operador necesita saber cuál: fichero que no se puede leer, PEM sin ningún certificado, clave
/// cifrada (no soportada), o certificado y clave que no se corresponden.
pub fn cargar_acceptor(cert: &Path, key: &Path) -> Result<TlsAcceptor, String> {
    let certificados = leer_certificados(cert)?;
    let clave = leer_clave(key)?;

    let config = ServerConfig::builder_with_provider(Arc::new(
        tokio_rustls::rustls::crypto::ring::default_provider(),
    ))
    .with_safe_default_protocol_versions()
    .map_err(|error| format!("no se pudo fijar las versiones de TLS: {error}"))?
    .with_no_client_auth()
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

fn leer_certificados(
    ruta: &Path,
) -> Result<Vec<tokio_rustls::rustls::pki_types::CertificateDer<'static>>, String> {
    let fichero = std::fs::File::open(ruta).map_err(|error| {
        format!(
            "no se pudo abrir el certificado {}: {error}",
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

fn leer_clave(
    ruta: &Path,
) -> Result<tokio_rustls::rustls::pki_types::PrivateKeyDer<'static>, String> {
    let fichero = std::fs::File::open(ruta)
        .map_err(|error| format!("no se pudo abrir la clave {}: {error}", ruta.display()))?;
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
}
