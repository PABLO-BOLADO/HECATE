//! Firma y verificación ed25519 de los anuncios de gossip.
//!
//! # Qué problema resuelve y qué problema **no** resuelve
//!
//! Hasta `v1.4.0` la única autenticación del gossip era un **token compartido**
//! (`Authorization: Bearer <token>` en `POST /v1/gossip`). Un token compartido autentica el
//! *mensaje*, no al *emisor*: cualquier nodo que lo conozca puede anunciarse como cualquier otro.
//!
//! Una firma ed25519 arregla la mitad de eso:
//!
//! * **Sí** garantiza que el anuncio salió del titular de esa clave privada y que **no fue
//!   modificado** en tránsito. Un tercero sin la clave no puede alterar `host`, `ingress_port` ni
//!   `models` sin invalidar la firma.
//! * **No** garantiza, por sí sola, que el `node_id` que aparece en el anuncio pertenezca a esa
//!   clave. `node_id` es una cadena que el emisor elige: un atacante puede firmar con su propia
//!   clave un anuncio que diga `node_id = "nodo-victima"` y la firma será válida. Decir lo
//!   contrario sería vender una propiedad que la criptografía no da.
//!
//! El emparejamiento `node_id → clave` lo resuelve [`GossipPins`] por **confianza en el primer
//! uso (TOFU)**: la primera clave que se ve para un nodo queda fijada y un anuncio posterior con
//! otra clave para el mismo `node_id` se rechaza. Eso cierra el secuestro de identidad **a partir
//! del primer contacto**, no antes: el primer anuncio de un nodo desconocido sigue siendo
//! creíble por defecto. Cerrarlo del todo exige una lista de claves permitidas o una CA, que este
//! repositorio no tiene.
//!
//! # Por qué la clave no se genera al azar en cada arranque
//!
//! Porque una clave efímera rompería justo lo que hace útil a [`GossipPins`]: si el nodo cambia de
//! clave en cada reinicio, el pin del primer contacto rechazaría a su propio dueño. La clave se
//! deriva de una semilla que el operador conserva (`HECATE_GOSSIP_SEED`, 64 caracteres hex). Sin
//! semilla el nodo simplemente **no firma**, que degrada al comportamiento de `v1.4.0` en lugar de
//! inventarse una identidad nueva cada vez que se reinicia.
//!
//! # Qué se firma exactamente
//!
//! No se firma la salida de `serde_json`. Se firma una codificación canónica propia
//! ([`GossipPayload::canonical_bytes`]) con prefijo de dominio y cada campo precedido de su
//! longitud, porque un serializador puede cambiar el orden o el formato de un campo entre
//! versiones y la firma dejaría de significar lo mismo sin que nadie lo notara.

use std::collections::BTreeMap;

use ed25519_dalek::{Signature, Signer as _, SigningKey, VerifyingKey};
use thiserror::Error;

use crate::gossip::GossipPayload;

/// Prefijo de dominio de la firma.
///
/// Impide que una firma válida en otro contexto del proyecto (o del futuro) se pueda reutilizar
/// como firma de un anuncio de gossip. Cambiarlo invalida todas las firmas anteriores: es la
/// versión del esquema de firma.
pub const SIGNING_DOMAIN: &[u8] = b"hecate-gossip-v1";

/// Longitud en hex de una clave pública ed25519 (32 bytes).
pub const PUBLIC_KEY_HEX_LEN: usize = 64;

/// Longitud en hex de una firma ed25519 (64 bytes).
pub const SIGNATURE_HEX_LEN: usize = 128;

/// Semilla de la que se deriva la clave privada.
pub const SEED_HEX_LEN: usize = 64;

/// Variable de entorno de la que se lee la semilla de firma.
pub const SEED_ENV: &str = "HECATE_GOSSIP_SEED";

/// Error de firma o de verificación de un anuncio.
#[derive(Debug, Error, Clone, PartialEq, Eq)]
pub enum GossipAuthError {
    /// El anuncio no trae firma y la política la exige.
    #[error("el anuncio de «{node}» no está firmado")]
    Unsigned {
        /// Nodo que se quedó sin firmar.
        node: String,
    },
    /// El anuncio trae firma pero no la clave con la que verificarla.
    #[error("el anuncio de «{node}» trae firma pero no clave pública")]
    MissingKey {
        /// Nodo cuyo anuncio viene a medias.
        node: String,
    },
    /// La cadena hex no tiene la longitud o los dígitos esperados.
    #[error("{field} no es hex de {expected} caracteres: {detail}")]
    BadHex {
        /// Campo afectado (`public_key` o `signature`).
        field: &'static str,
        /// Longitud esperada en caracteres.
        expected: usize,
        /// Motivo concreto del rechazo.
        detail: String,
    },
    /// La firma no corresponde al mensaje o a la clave.
    #[error("firma inválida para «{node}»: {detail}")]
    BadSignature {
        /// Nodo cuyo anuncio no verifica.
        node: String,
        /// Detalle del verificador.
        detail: String,
    },
    /// La clave pública no es un punto válido de la curva.
    #[error("clave pública inválida: {0}")]
    BadPublicKey(String),
    /// El nodo ya estaba fijado a otra clave.
    #[error(
        "«{node}» ya estaba fijado a la clave {pinned}; el anuncio trae {offered}. \
         Un nodo que cambia de clave sin cambiar de nombre es un secuestro de identidad"
    )]
    KeyChanged {
        /// Nodo cuyo emparejamiento se intenta cambiar.
        node: String,
        /// Clave fijada en el primer contacto.
        pinned: String,
        /// Clave que trae este anuncio.
        offered: String,
    },
}

/// Emisor de anuncios firmados.
///
/// Se construye a partir de una semilla que el operador conserva. No hay `Default` ni generación
/// aleatoria a propósito: ver la nota del módulo sobre claves efímeras.
#[derive(Debug, Clone)]
pub struct NodeSigner {
    key: SigningKey,
}

impl NodeSigner {
    /// Deriva el firmante de una semilla de 32 bytes.
    #[must_use]
    pub fn from_seed(seed: &[u8; 32]) -> Self {
        Self {
            key: SigningKey::from_bytes(seed),
        }
    }

    /// Deriva el firmante de una semilla en hex (64 caracteres).
    ///
    /// # Errors
    ///
    /// Devuelve [`GossipAuthError::BadHex`] si la cadena no es hex de 64 caracteres.
    pub fn from_seed_hex(seed: &str) -> Result<Self, GossipAuthError> {
        let bytes = decode_hex(seed, "seed", SEED_HEX_LEN)?;
        let mut seed = [0_u8; 32];
        seed.copy_from_slice(&bytes);
        Ok(Self::from_seed(&seed))
    }

    /// Lee la semilla de [`SEED_ENV`].
    ///
    /// Devuelve `None` tanto si la variable no existe como si existe pero no es válida; el
    /// llamador decide si eso es un error fatal o una degradación. Se devuelve el error aparte
    /// para que el arranque pueda distinguir «no configurado» de «mal configurado».
    #[must_use]
    pub fn from_env() -> (Option<Self>, Option<GossipAuthError>) {
        match std::env::var(SEED_ENV) {
            Ok(raw) if raw.trim().is_empty() => (None, None),
            Ok(raw) => match Self::from_seed_hex(raw.trim()) {
                Ok(signer) => (Some(signer), None),
                Err(error) => (None, Some(error)),
            },
            Err(std::env::VarError::NotPresent) => (None, None),
            Err(error) => (
                None,
                Some(GossipAuthError::BadHex {
                    field: "seed",
                    expected: SEED_HEX_LEN,
                    detail: error.to_string(),
                }),
            ),
        }
    }

    /// Clave pública en hex minúsculas, lista para viajar en el anuncio.
    #[must_use]
    pub fn public_key_hex(&self) -> String {
        encode_hex(self.key.verifying_key().as_bytes())
    }

    /// Firma el anuncio en el sitio: fija `public_key` y `signature`.
    ///
    /// Debe llamarse **al final**: rellenar la clave pública cambia los bytes canónicos, así que
    /// firmar antes de fijarla produciría una firma que no verifica.
    pub fn sign(&self, payload: &mut GossipPayload) {
        payload.public_key = Some(self.public_key_hex());
        let message = payload.canonical_bytes();
        payload.signature = Some(encode_hex(&self.key.sign(&message).to_bytes()));
    }
}

/// Verifica la firma de un anuncio.
///
/// # Errors
///
/// Devuelve el motivo concreto del rechazo. Un anuncio sin firma produce
/// [`GossipAuthError::Unsigned`]: la decisión de aceptarlo o no es de la política del llamador,
/// no de esta función, que sólo dice la verdad sobre lo que ha comprobado.
pub fn verify_payload(payload: &GossipPayload) -> Result<[u8; 32], GossipAuthError> {
    let node = payload.node_id.clone();
    let Some(signature_hex) = payload.signature.as_deref() else {
        return Err(GossipAuthError::Unsigned { node });
    };
    let Some(public_key_hex) = payload.public_key.as_deref() else {
        return Err(GossipAuthError::MissingKey { node });
    };
    let key_bytes = decode_hex(public_key_hex, "public_key", PUBLIC_KEY_HEX_LEN)?;
    let signature_bytes = decode_hex(signature_hex, "signature", SIGNATURE_HEX_LEN)?;

    let mut key_array = [0_u8; 32];
    key_array.copy_from_slice(&key_bytes);
    let verifying = VerifyingKey::from_bytes(&key_array)
        .map_err(|error| GossipAuthError::BadPublicKey(error.to_string()))?;

    let mut signature_array = [0_u8; 64];
    signature_array.copy_from_slice(&signature_bytes);
    let signature = Signature::from_bytes(&signature_array);

    // `verify_strict` rechaza claves públicas de orden pequeño y firmas malleables, que
    // `verify` aceptaría. En un anuncio de red no hay motivo para preferir la variante laxa.
    verifying
        .verify_strict(&payload.canonical_bytes(), &signature)
        .map_err(|error| GossipAuthError::BadSignature {
            node,
            detail: error.to_string(),
        })?;
    Ok(key_array)
}

/// Emparejamiento `node_id → clave pública` por confianza en el primer uso.
///
/// Ver la nota del módulo: sin este emparejamiento una firma válida prueba *quién firmó*, no
/// *a quién representa*. Con él, un nodo que ya se presentó no puede ser suplantado después.
#[derive(Debug, Default, Clone)]
pub struct GossipPins {
    by_node: BTreeMap<String, [u8; 32]>,
}

impl GossipPins {
    /// Crea un almacén de pines vacío.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Número de nodos fijados.
    #[must_use]
    pub fn len(&self) -> usize {
        self.by_node.len()
    }

    /// `true` si no hay ningún nodo fijado.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.by_node.is_empty()
    }

    /// Clave fijada para un nodo, en hex, si la hay.
    #[must_use]
    pub fn pinned_key(&self, node_id: &str) -> Option<String> {
        self.by_node.get(node_id).map(|key| encode_hex(key))
    }

    /// Admite una clave para un nodo, fijándola si es el primer contacto.
    ///
    /// # Errors
    ///
    /// Devuelve [`GossipAuthError::KeyChanged`] si el nodo ya tenía otra clave fijada.
    pub fn admit(&mut self, node_id: &str, key: &[u8; 32]) -> Result<(), GossipAuthError> {
        match self.by_node.get(node_id) {
            Some(pinned) if pinned != key => Err(GossipAuthError::KeyChanged {
                node: node_id.to_owned(),
                pinned: encode_hex(pinned),
                offered: encode_hex(key),
            }),
            Some(_) => Ok(()),
            None => {
                self.by_node.insert(node_id.to_owned(), *key);
                Ok(())
            }
        }
    }
}

/// Codifica bytes en hex minúsculas.
#[must_use]
pub fn encode_hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push(char::from(DIGITS[usize::from(byte >> 4)]));
        out.push(char::from(DIGITS[usize::from(byte & 0x0f)]));
    }
    out
}

/// Decodifica hex minúsculas o mayúsculas, exigiendo una longitud exacta.
///
/// Se escriben a mano en vez de añadir la caja `hex`: son quince líneas y una dependencia más
/// en un árbol que el ADR 0009 ya describía como escaso por diseño.
///
/// # Errors
///
/// Devuelve [`GossipAuthError::BadHex`] si la longitud no es la esperada o hay un dígito inválido.
pub fn decode_hex(
    text: &str,
    field: &'static str,
    expected: usize,
) -> Result<Vec<u8>, GossipAuthError> {
    if text.len() != expected {
        return Err(GossipAuthError::BadHex {
            field,
            expected,
            detail: format!("llegaron {} caracteres", text.len()),
        });
    }
    let bytes = text.as_bytes();
    let mut out = Vec::with_capacity(expected / 2);
    // Cada par de caracteres es un byte. El `chunks_exact(2)` sobra porque la longitud ya se
    // comprobó arriba, así que se indexa directamente y se evita el coste de trocear.
    for index in (0..bytes.len()).step_by(2) {
        let high = digit(bytes[index]).ok_or_else(|| GossipAuthError::BadHex {
            field,
            expected,
            detail: format!("dígito inválido {:?}", char::from(bytes[index])),
        })?;
        let low = digit(bytes[index + 1]).ok_or_else(|| GossipAuthError::BadHex {
            field,
            expected,
            detail: format!("dígito inválido {:?}", char::from(bytes[index + 1])),
        })?;
        out.push((high << 4) | low);
    }
    Ok(out)
}

const fn digit(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        b'A'..=b'F' => Some(byte - b'A' + 10),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;

    fn semilla(marca: u8) -> [u8; 32] {
        [marca; 32]
    }

    fn anuncio() -> GossipPayload {
        GossipPayload::announce("nodo-a", "10.0.0.7", 8080, 9090, vec!["ncm".to_owned()])
    }

    #[test]
    fn un_anuncio_firmado_verifica_y_devuelve_su_clave() {
        let signer = NodeSigner::from_seed(&semilla(7));
        let mut payload = anuncio();
        signer.sign(&mut payload);
        let clave = verify_payload(&payload).expect("verifica");
        assert_eq!(encode_hex(&clave), signer.public_key_hex());
    }

    #[test]
    fn cambiar_cualquier_campo_invalida_la_firma() {
        let signer = NodeSigner::from_seed(&semilla(7));
        let mut payload = anuncio();
        signer.sign(&mut payload);
        payload.ingress_port = 8081;
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::BadSignature { .. })
        ));
    }

    #[test]
    fn cambiar_models_o_skills_tambien_invalida_la_firma() {
        let signer = NodeSigner::from_seed(&semilla(7));
        let mut payload = anuncio().with_skill("ncm", "code");
        signer.sign(&mut payload);
        payload.models.push("otro".to_owned());
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::BadSignature { .. })
        ));

        let mut payload = anuncio().with_skill("ncm", "code");
        signer.sign(&mut payload);
        payload.skills.insert("ncm".to_owned(), "math".to_owned());
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::BadSignature { .. })
        ));
    }

    #[test]
    fn el_orden_de_los_modelos_forma_parte_de_lo_firmado() {
        // Sin longitudes por campo, `["ab","c"]` y `["a","bc"]` producirían los mismos bytes y
        // una firma valdría para dos anuncios distintos.
        let signer = NodeSigner::from_seed(&semilla(7));
        let mut uno = GossipPayload::announce("n", "h", 1, 2, vec!["ab".into(), "c".into()]);
        let mut otro = GossipPayload::announce("n", "h", 1, 2, vec!["a".into(), "bc".into()]);
        signer.sign(&mut uno);
        signer.sign(&mut otro);
        assert_ne!(uno.signature, otro.signature);
        assert!(verify_payload(&uno).is_ok());
        assert!(verify_payload(&otro).is_ok());
    }

    #[test]
    fn un_anuncio_sin_firma_se_rechaza_como_unsigned() {
        let payload = anuncio();
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::Unsigned { .. })
        ));
    }

    #[test]
    fn una_firma_sin_clave_publica_se_rechaza() {
        let mut payload = anuncio();
        payload.signature = Some("00".repeat(64));
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::MissingKey { .. })
        ));
    }

    #[test]
    fn una_firma_de_otra_clave_no_verifica() {
        let firmante = NodeSigner::from_seed(&semilla(1));
        let otro = NodeSigner::from_seed(&semilla(2));
        let mut payload = anuncio();
        firmante.sign(&mut payload);
        // El atacante cambia la clave pública por la suya pero conserva la firma original.
        payload.public_key = Some(otro.public_key_hex());
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::BadSignature { .. })
        ));
    }

    #[test]
    fn una_firma_manipulada_no_verifica() {
        let signer = NodeSigner::from_seed(&semilla(7));
        let mut payload = anuncio();
        signer.sign(&mut payload);
        let mut bytes = decode_hex(
            payload.signature.as_deref().unwrap(),
            "signature",
            SIGNATURE_HEX_LEN,
        )
        .unwrap();
        bytes[0] ^= 0xff;
        payload.signature = Some(encode_hex(&bytes));
        assert!(matches!(
            verify_payload(&payload),
            Err(GossipAuthError::BadSignature { .. })
        ));
    }

    #[test]
    fn el_hex_se_rechaza_con_longitud_o_digito_malos() {
        assert!(decode_hex("abc", "seed", SEED_HEX_LEN).is_err());
        assert!(decode_hex(&"zz".repeat(32), "seed", SEED_HEX_LEN).is_err());
        assert!(decode_hex(&"0g".repeat(32), "seed", SEED_HEX_LEN).is_err());
        assert!(decode_hex(&"00".repeat(32), "seed", SEED_HEX_LEN).is_ok());
    }

    #[test]
    fn el_hex_ida_y_vuelta_conserva_los_bytes() {
        let bytes: Vec<u8> = (0_u8..=255).collect();
        assert_eq!(decode_hex(&encode_hex(&bytes), "x", 512).unwrap(), bytes);
    }

    #[test]
    fn el_pin_admite_la_primera_clave_y_rechaza_un_cambio() {
        let mut pins = GossipPins::new();
        assert!(pins.is_empty());
        let a = semilla(1);
        let b = semilla(2);
        pins.admit("nodo-a", &a).expect("primer contacto");
        assert_eq!(pins.len(), 1);
        // La misma clave se vuelve a admitir sin problema.
        pins.admit("nodo-a", &a).expect("reintento");
        // Otra clave para el mismo nombre es un secuestro de identidad.
        assert!(matches!(
            pins.admit("nodo-a", &b),
            Err(GossipAuthError::KeyChanged { .. })
        ));
        // Un nodo distinto con la clave que sea entra sin problema.
        pins.admit("nodo-b", &b).expect("otro nodo");
        assert_eq!(pins.len(), 2);
        assert_eq!(pins.pinned_key("nodo-a").unwrap(), encode_hex(&a));
        assert!(pins.pinned_key("nodo-c").is_none());
    }

    #[test]
    fn la_semilla_en_hex_produce_el_mismo_firmante() {
        let hex = encode_hex(&semilla(9));
        let a = NodeSigner::from_seed(&semilla(9));
        let b = NodeSigner::from_seed_hex(&hex).expect("semilla válida");
        assert_eq!(a.public_key_hex(), b.public_key_hex());
    }
}
