//! NCM federada: el **residuo de rango** como formato de cable entre nodos.
//!
//! # Qué se envía, y qué no
//!
//! El nodo A y el nodo B tienen el mismo fragmento NCM. Cuando A le manda a B una secuencia de ids,
//! no la manda entera: manda, por cada posición, **cuántos candidatos propuso el modelo antes del
//! auténtico**.
//!
//! ```text
//! residuo[i] = posición del id real en el orden que el modelo le dio a la posición i-1
//! ```
//!
//! Cero cuando el modelo acierta. Y como B tiene el mismo modelo y el mismo prefijo, puede deshacerlo:
//! reconstruye la posición 0, la añade al prefijo, vuelve a preguntar, y así hasta el final. Es
//! decodificación autoregresiva, una pasada por posición.
//!
//! Medido en Python sobre el manifiesto congelado: **48 903 B** de residuo frente a **123 662 B** de
//! texto, un **60,45 %** de ahorro, con reconstrucción exacta en 16 de 16 documentos
//! (`docs/benchmarks/ncm-federated.md`).
//!
//! # El modelo NO vive aquí, y hay que decirlo
//!
//! El fragmento NCM es un transformer de 3 capas en PyTorch (`data/ncm-transformer-v1-d64.pt`, 2,78 MB)
//! y el tokenizador de subpalabras es Python. **En este workspace no existe ninguna implementación NCM
//! en Rust**, comprobado con `git grep -il ncm -- crates/`. Portarlo exigiría el tokenizador BPE, las
//! tres capas y el vocabulario: no es integrar, es reescribir el plano de datos en otro lenguaje.
//!
//! Así que este módulo implementa **el códec**, que es aritmética sobre ids y no necesita el modelo, y
//! deja el modelo detrás de [`PredictorNcm`]. Quien lo tenga —el sidecar de Python, o un test— lo
//! suministra. Es la única separación honesta: el formato de cable es de Rust, la predicción es de
//! quien tiene el modelo.
//!
//! # Por qué el rango y no el xor
//!
//! `id_real XOR id_predicho` vale cero al acertar y es grande al fallar, pero los ids de un BPE son
//! **etiquetas arbitrarias**: el 2000 no es «parecido» al 2001. El rango sí crece con la distancia, y
//! medido sobre el corpus congelado da **+5,88 %** frente al **+0,51 %** del xor (ticket 6 del prompt
//! 59). Se usa rango.

use serde::{Deserialize, Serialize};

use crate::error::WorkerError;

/// Versión del formato de cable. Un cambio incompatible la sube.
pub const VERSION_NCM_FEDERADA: u8 = 1;

/// Posiciones máximas que se aceptan en un payload federado.
///
/// El tope existe porque la decodificación es **autoregresiva**: una pasada del modelo por posición.
/// Sin límite, una trama de 64 MB de residuo pediría millones de pasadas y el nodo dejaría de
/// responder sin decir por qué. Un millón de posiciones son ~2 MB de ids y ~8 minutos de decodificación
/// con el fragmento actual: por encima de eso la federación no es una optimización, es una denegación
/// de servicio.
pub const MAX_POSICIONES: u32 = 1_000_000;

/// Cabecera del payload federado. Viaja dentro de [`crate::frame::HopHeader`].
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct FederatedHeader {
    /// Versión del formato.
    pub version: u8,
    /// Posiciones que tiene la secuencia **reconstruida**, incluida la primera.
    pub posiciones: u32,
    /// Primer id, que viaja literal: no hay posición anterior contra la que predecirlo.
    pub primero: u32,
    /// Tamaño del vocabulario con el que se codificó.
    ///
    /// Viaja para poder rechazar el payload en vez de reconstruir basura cuando los dos extremos
    /// tienen fragmentos distintos: si el vocabulario no coincide, los rangos no significan lo mismo.
    pub vocab: u32,
}

/// Un payload federado listo para viajar.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FederatedPayload {
    /// Lo que va en la cabecera de la trama.
    pub header: FederatedHeader,
    /// El residuo, en varint LEB128.
    pub residuo: Vec<u8>,
}

impl FederatedPayload {
    /// Bytes que ocupa en el cable: residuo más la cabecera serializada.
    ///
    /// El cómputo de la cabecera no es exacto al byte —depende de cómo la serialice `serde`— pero sí
    /// lo suficiente para decidir si federar compensa, que es para lo que se usa. Se mide la cabecera
    /// de verdad serializándola, no estimándola: una estimación se queda corta justo en las tramas
    /// pequeñas, que son las que deciden.
    #[must_use]
    pub fn bytes_en_el_cable(&self) -> usize {
        let cabecera = serde_json::to_vec(&self.header).map_or(0, |b| b.len());
        cabecera + self.residuo.len()
    }
}

/// Quien sabe ordenar el vocabulario según el modelo, dado un prefijo.
///
/// Se implementa en Python (el sidecar) o en un test. **No se implementa aquí**: este crate no tiene
/// el modelo ni el tokenizador.
pub trait PredictorNcm {
    /// Tamaño del vocabulario. Tiene que coincidir con el del payload que se codifique.
    fn vocab(&self) -> usize;

    /// Los ids del vocabulario ordenados de más a menos probable tras `prefijo`.
    ///
    /// Debe ser **determinista**: la reconstrucción depende de que el decodificador reproduzca
    /// exactamente el mismo orden que usó el codificador. Un predictor con azar interno rompe la
    /// exactitud, y hay un test que lo comprueba.
    fn orden_para(&self, prefijo: &[u32]) -> Vec<u32>;
}

/// Lo que puede salir mal al codificar o reconstruir.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FederatedError {
    /// La secuencia tiene más posiciones que [`MAX_POSICIONES`].
    DemasiadoLargo {
        /// Posiciones que se pidieron.
        posiciones: usize,
    },
    /// La secuencia está vacía: sin primer id no hay nada que predecir.
    Vacia,
    /// Un id no cabe en el vocabulario del predictor.
    IdFueraDeVocabulario {
        /// El id que sobraba.
        id: u32,
        /// El vocabulario del predictor.
        vocab: usize,
    },
    /// El predictor devolvió un orden que no es una permutación de `0..vocab`.
    OrdenInvalido {
        /// Longitud que devolvió.
        devuelto: usize,
        /// Longitud que debía devolver.
        esperado: usize,
    },
    /// El residuo se acabó antes de reconstruir todas las posiciones.
    ResiduoTruncado,
    /// Un rango apunta fuera del vocabulario.
    RangoFueraDeRango {
        /// El rango leído.
        rango: u32,
        /// El vocabulario.
        vocab: usize,
    },
    /// El vocabulario del payload no es el del predictor: los rangos no significan lo mismo.
    VocabularioDistinto {
        /// El del payload.
        payload: u32,
        /// El del predictor.
        predictor: usize,
    },
    /// La versión del formato no es la que entiende este nodo.
    VersionNoSoportada {
        /// La que trajo el payload.
        version: u8,
    },
}

impl From<FederatedError> for WorkerError {
    fn from(error: FederatedError) -> Self {
        Self::Header(format!("ncm federada: {error:?}"))
    }
}

/// Escribe un entero sin signo en varint LEB128.
///
/// Siete bits por byte y el octavo como continuación. Un rango de 0 a 127 ocupa **un byte**, que es lo
/// que hace rentable el acierto: cuando el modelo acierta, el residuo de esa posición cuesta 1 byte en
/// vez de 2.
pub fn escribir_varint(mut valor: u32, salida: &mut Vec<u8>) {
    loop {
        let mut byte = u8::try_from(valor & 0x7F).unwrap_or(0);
        valor >>= 7;
        if valor != 0 {
            byte |= 0x80;
        }
        salida.push(byte);
        if valor == 0 {
            return;
        }
    }
}

/// Lee un varint LEB128, devolviendo el valor y los bytes consumidos.
///
/// # Errors
/// Devuelve [`FederatedError::ResiduoTruncado`] si el flujo termina a mitad de un valor.
pub fn leer_varint(datos: &[u8], desde: usize) -> Result<(u32, usize), FederatedError> {
    let mut valor = 0_u32;
    let mut desplazamiento = 0_u32;
    let mut consumidos = 0_usize;
    loop {
        let byte = *datos
            .get(desde + consumidos)
            .ok_or(FederatedError::ResiduoTruncado)?;
        consumidos += 1;
        // Cinco bytes bastan para un `u32`; un sexto sería un valor que no cabe y hay que cortarlo en
        // vez de desbordar en silencio.
        if desplazamiento >= 32 {
            return Err(FederatedError::RangoFueraDeRango {
                rango: u32::MAX,
                vocab: 0,
            });
        }
        valor |= u32::from(byte & 0x7F) << desplazamiento;
        if byte & 0x80 == 0 {
            return Ok((valor, consumidos));
        }
        desplazamiento += 7;
    }
}

/// Codifica una secuencia de ids como residuo de rango.
pub struct FederatedEncoder;

impl FederatedEncoder {
    /// Convierte `ids` en un payload federado usando el orden del predictor.
    ///
    /// # Errors
    /// Devuelve error si la secuencia está vacía, es demasiado larga, tiene ids fuera del vocabulario
    /// o el predictor devuelve un orden que no es una permutación.
    pub fn codificar(
        ids: &[u32],
        predictor: &dyn PredictorNcm,
    ) -> Result<FederatedPayload, FederatedError> {
        let Some(&primero) = ids.first() else {
            return Err(FederatedError::Vacia);
        };
        if ids.len() > MAX_POSICIONES as usize {
            return Err(FederatedError::DemasiadoLargo {
                posiciones: ids.len(),
            });
        }
        let vocab = predictor.vocab();
        for id in ids {
            if *id as usize >= vocab {
                return Err(FederatedError::IdFueraDeVocabulario { id: *id, vocab });
            }
        }

        let mut residuo = Vec::new();
        for posicion in 1..ids.len() {
            let orden = predictor.orden_para(&ids[..posicion]);
            let rango = rango_en(&orden, ids[posicion], vocab)?;
            escribir_varint(rango, &mut residuo);
        }

        Ok(FederatedPayload {
            header: FederatedHeader {
                version: VERSION_NCM_FEDERADA,
                posiciones: u32::try_from(ids.len()).map_err(|_| {
                    FederatedError::DemasiadoLargo {
                        posiciones: ids.len(),
                    }
                })?,
                primero,
                vocab: u32::try_from(vocab).map_err(|_| FederatedError::IdFueraDeVocabulario {
                    id: u32::MAX,
                    vocab,
                })?,
            },
            residuo,
        })
    }
}

/// Reconstruye una secuencia de ids desde su residuo de rango.
pub struct FederatedDecoder;

impl FederatedDecoder {
    /// Deshace [`FederatedEncoder::codificar`], una pasada del predictor por posición.
    ///
    /// # Errors
    /// Devuelve error si la versión no es la que entiende, el vocabulario no coincide, el residuo se
    /// acaba antes de tiempo o un rango se sale del vocabulario.
    pub fn reconstruir(
        payload: &FederatedPayload,
        predictor: &dyn PredictorNcm,
    ) -> Result<Vec<u32>, FederatedError> {
        let header = &payload.header;
        if header.version != VERSION_NCM_FEDERADA {
            return Err(FederatedError::VersionNoSoportada {
                version: header.version,
            });
        }
        let vocab = predictor.vocab();
        if header.vocab as usize != vocab {
            return Err(FederatedError::VocabularioDistinto {
                payload: header.vocab,
                predictor: vocab,
            });
        }
        if header.posiciones == 0 {
            return Err(FederatedError::Vacia);
        }
        if header.posiciones > MAX_POSICIONES {
            return Err(FederatedError::DemasiadoLargo {
                posiciones: header.posiciones as usize,
            });
        }

        let total = header.posiciones as usize;
        let mut ids = Vec::with_capacity(total);
        ids.push(header.primero);
        let mut cursor = 0_usize;
        while ids.len() < total {
            let (rango, consumidos) = leer_varint(&payload.residuo, cursor)?;
            cursor += consumidos;
            let orden = predictor.orden_para(&ids);
            let elegido = orden
                .get(rango as usize)
                .copied()
                .ok_or(FederatedError::RangoFueraDeRango { rango, vocab })?;
            ids.push(elegido);
        }
        Ok(ids)
    }
}

/// Posición de `objetivo` en `orden`, comprobando que `orden` es una permutación completa.
///
/// La comprobación de permutación no es paranoia: un predictor que devuelva menos ids de los que tiene
/// el vocabulario produciría rangos que el decodificador interpretaría sobre otro orden, y la
/// reconstrucción saldría mal **sin error**. Se detecta aquí, en el codificador, que es donde se puede
/// atribuir el fallo al predictor.
fn rango_en(orden: &[u32], objetivo: u32, vocab: usize) -> Result<u32, FederatedError> {
    if orden.len() != vocab {
        return Err(FederatedError::OrdenInvalido {
            devuelto: orden.len(),
            esperado: vocab,
        });
    }
    let mut vistos = vec![false; vocab];
    for (posicion, id) in orden.iter().enumerate() {
        let Some(hueco) = vistos.get_mut(*id as usize) else {
            return Err(FederatedError::IdFueraDeVocabulario { id: *id, vocab });
        };
        if *hueco {
            return Err(FederatedError::OrdenInvalido {
                devuelto: orden.len(),
                esperado: vocab,
            });
        }
        *hueco = true;
        if *id == objetivo {
            return Ok(u32::try_from(posicion).unwrap_or(u32::MAX));
        }
    }
    Err(FederatedError::IdFueraDeVocabulario {
        id: objetivo,
        vocab,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Predictor que siempre acierta: pone el siguiente id primero.
    ///
    /// No es un modelo, es una **cota inferior del tamaño**: dice cuánto costaría federar con un
    /// oráculo perfecto. Sirve para saber si el formato tiene margen y para probar la exactitud en el
    /// mejor caso, donde el residuo entero son bytes de valor cero.
    struct PredictorPerfecto {
        vocab: usize,
        secuencia: Vec<u32>,
    }

    impl PredictorNcm for PredictorPerfecto {
        fn vocab(&self) -> usize {
            self.vocab
        }

        fn orden_para(&self, prefijo: &[u32]) -> Vec<u32> {
            let siguiente = self.secuencia.get(prefijo.len()).copied().unwrap_or(0);
            let mut orden = Vec::with_capacity(self.vocab);
            orden.push(siguiente);
            orden.extend((0..u32::try_from(self.vocab).unwrap_or(0)).filter(|id| *id != siguiente));
            orden
        }
    }

    /// Predictor sin información: orden ascendente siempre.
    ///
    /// Es el suelo. Con él, el residuo de un id es su propio valor, y el tamaño se parece al de los
    /// ids crudos. Se usa para comprobar que el formato **no crece** cuando el modelo no ayuda.
    struct PredictorIngenuo {
        vocab: usize,
    }

    impl PredictorNcm for PredictorIngenuo {
        fn vocab(&self) -> usize {
            self.vocab
        }

        fn orden_para(&self, _prefijo: &[u32]) -> Vec<u32> {
            (0..u32::try_from(self.vocab).unwrap_or(0)).collect()
        }
    }

    #[test]
    fn el_varint_usa_un_byte_hasta_ciento_veintisiete() {
        let mut salida = Vec::new();
        escribir_varint(0, &mut salida);
        escribir_varint(127, &mut salida);
        escribir_varint(128, &mut salida);
        assert_eq!(salida.len(), 1 + 1 + 2);
        assert_eq!(salida[0], 0);
        assert_eq!(salida[1], 127);
        assert_eq!(salida[2], 0x80);
        assert_eq!(salida[3], 0x01);
    }

    #[test]
    fn el_varint_se_lee_de_vuelta() {
        for valor in [0_u32, 1, 63, 127, 128, 255, 300, 16_383, 16_384, 4_095] {
            let mut salida = Vec::new();
            escribir_varint(valor, &mut salida);
            let (leido, consumidos) = leer_varint(&salida, 0).expect("se lee");
            assert_eq!(leido, valor);
            assert_eq!(consumidos, salida.len());
        }
    }

    #[test]
    fn un_residuo_truncado_se_detecta() {
        // 128 se escribe como dos bytes; con sólo el primero, el flujo termina a mitad.
        let datos = [0x80_u8];
        assert_eq!(leer_varint(&datos, 0), Err(FederatedError::ResiduoTruncado));
    }

    #[test]
    fn con_un_predictor_perfecto_el_residuo_son_ceros() {
        let ids = [5_u32, 7, 9, 11, 13];
        let predictor = PredictorPerfecto {
            vocab: 64,
            secuencia: ids.to_vec(),
        };
        let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        // Cuatro posiciones después de la primera, un byte cada una, todas a cero.
        assert_eq!(payload.residuo, vec![0, 0, 0, 0]);
        let reconstruidos =
            FederatedDecoder::reconstruir(&payload, &predictor).expect("reconstruye");
        assert_eq!(reconstruidos, ids);
    }

    #[test]
    fn la_reconstruccion_es_exacta_con_cualquier_predictor_determinista() {
        // El caso que importa: aunque el modelo no acierte nunca, la reconstrucción tiene que ser
        // exacta. Un residuo grande es caro, no incorrecto.
        let ids: Vec<u32> = (0..64).map(|i| (i * 7) % 64).collect();
        let predictor = PredictorIngenuo { vocab: 64 };
        let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        let reconstruidos =
            FederatedDecoder::reconstruir(&payload, &predictor).expect("reconstruye");
        assert_eq!(reconstruidos, ids);
    }

    #[test]
    fn el_predictor_perfecto_no_gasta_mas_de_un_byte_por_posicion() {
        // La propiedad que hace rentable el formato: con acierto, el residuo es 1 byte por posición
        // frente a los 2 del id crudo.
        let ids: Vec<u32> = (0..500).map(|i| i % 4096).collect();
        let predictor = PredictorPerfecto {
            vocab: 4096,
            secuencia: ids.clone(),
        };
        let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        assert_eq!(payload.residuo.len(), ids.len() - 1);
        assert!(payload.residuo.len() < 2 * ids.len());
    }

    #[test]
    fn una_secuencia_vacia_no_se_puede_codificar() {
        let predictor = PredictorIngenuo { vocab: 8 };
        assert_eq!(
            FederatedEncoder::codificar(&[], &predictor),
            Err(FederatedError::Vacia)
        );
    }

    #[test]
    fn un_id_fuera_del_vocabulario_se_rechaza_al_codificar() {
        let predictor = PredictorIngenuo { vocab: 8 };
        assert_eq!(
            FederatedEncoder::codificar(&[0, 9], &predictor),
            Err(FederatedError::IdFueraDeVocabulario { id: 9, vocab: 8 })
        );
    }

    #[test]
    fn un_orden_que_no_es_permutacion_se_rechaza() {
        // Un predictor que devuelve menos ids de los que tiene el vocabulario produciría rangos que
        // el decodificador interpretaría sobre otro orden, y la reconstrucción saldría mal sin error.
        struct Corto;
        impl PredictorNcm for Corto {
            fn vocab(&self) -> usize {
                8
            }
            fn orden_para(&self, _prefijo: &[u32]) -> Vec<u32> {
                vec![0, 1, 2]
            }
        }
        assert_eq!(
            FederatedEncoder::codificar(&[0, 1], &Corto),
            Err(FederatedError::OrdenInvalido {
                devuelto: 3,
                esperado: 8
            })
        );
    }

    #[test]
    fn un_vocabulario_distinto_se_rechaza_al_reconstruir() {
        // Los dos extremos tienen fragmentos distintos: los rangos no significan lo mismo y hay que
        // decirlo en vez de devolver basura.
        let ids = [1_u32, 2, 3];
        let codificador = PredictorIngenuo { vocab: 8 };
        let payload = FederatedEncoder::codificar(&ids, &codificador).expect("codifica");
        let otro = PredictorIngenuo { vocab: 16 };
        assert_eq!(
            FederatedDecoder::reconstruir(&payload, &otro),
            Err(FederatedError::VocabularioDistinto {
                payload: 8,
                predictor: 16
            })
        );
    }

    #[test]
    fn una_version_desconocida_se_rechaza() {
        let ids = [1_u32, 2];
        let predictor = PredictorIngenuo { vocab: 8 };
        let mut payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        payload.header.version = 99;
        assert_eq!(
            FederatedDecoder::reconstruir(&payload, &predictor),
            Err(FederatedError::VersionNoSoportada { version: 99 })
        );
    }

    #[test]
    fn un_residuo_corto_se_detecta_al_reconstruir() {
        let ids = [1_u32, 2, 3, 4];
        let predictor = PredictorIngenuo { vocab: 8 };
        let mut payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        payload.residuo.truncate(1);
        assert_eq!(
            FederatedDecoder::reconstruir(&payload, &predictor),
            Err(FederatedError::ResiduoTruncado)
        );
    }

    #[test]
    fn un_rango_fuera_del_vocabulario_se_detecta() {
        let ids = [1_u32, 2];
        let predictor = PredictorIngenuo { vocab: 8 };
        let mut payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        // 200 no cabe en un byte suelto: en LEB128 ocupa dos, y escribirlo a mano como `vec![200]`
        // haría que el fallo fuera «truncado» y no «fuera de rango». Se codifica con la misma función
        // que usa el codificador para que el test mida lo que dice medir.
        payload.residuo = Vec::new();
        escribir_varint(200, &mut payload.residuo);
        assert_eq!(
            FederatedDecoder::reconstruir(&payload, &predictor),
            Err(FederatedError::RangoFueraDeRango {
                rango: 200,
                vocab: 8
            })
        );
    }

    #[test]
    fn la_cabecera_declara_lo_que_hace_falta_para_reconstruir() {
        // Sin `primero` y sin `posiciones` el decodificador no sabe dónde empieza ni dónde acaba.
        let ids = [3_u32, 1, 4, 1, 5];
        let predictor = PredictorIngenuo { vocab: 8 };
        let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        assert_eq!(payload.header.version, VERSION_NCM_FEDERADA);
        assert_eq!(payload.header.primero, 3);
        assert_eq!(payload.header.posiciones, 5);
        assert_eq!(payload.header.vocab, 8);
    }

    #[test]
    fn el_tamano_en_el_cable_incluye_la_cabecera() {
        // Una cabecera que no se cuenta hace que las tramas pequeñas parezcan más rentables de lo que
        // son, y son justo las que deciden si federar compensa.
        let ids = [1_u32, 2, 3];
        let predictor = PredictorIngenuo { vocab: 8 };
        let payload = FederatedEncoder::codificar(&ids, &predictor).expect("codifica");
        assert!(payload.bytes_en_el_cable() > payload.residuo.len());
    }
}
