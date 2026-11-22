//! Bus de células: las cinco capas de comunicación entre células (R77).
//!
//! # El problema que resuelve
//!
//! Hasta la ronda 79, el «tejido» era un conmutador: `ingress` elegía un par con
//! `calidad_ajustada_de` y le reenviaba la petición entera. Cinco pasos, ninguna segunda consulta,
//! ninguna comparación, ninguna revisión. **Un *job queue* no puede superar a su mejor destino,
//! porque nunca usa dos a la vez.**
//!
//! Este módulo implementa lo que el [ADR 0108] llama la pieza central: cinco capas por las que las
//! células **se ven** antes de que se elija una respuesta.
//!
//! | capa | tipo | objetivo |
//! | --- | --- | ---: |
//! | 1 · state sync | [`EstadoCelula`] | <20 ms |
//! | 2 · hypothesis broadcast | [`Hipotesis`] | <5 ms |
//! | 3 · shared KV | [`ContextoCompartido`] | <50 ms |
//! | 4 · consensus loop | [`Voto`] | <100 ms |
//! | 5 · self-correction | [`PeticionRevision`] | <200 ms |
//!
//! # Por qué no añade un transporte
//!
//! El bus viaja por el [`crate::transport`] que ya existe, así que funciona igual por TCP, UDP,
//! QUIC, WiFi, Bluetooth o móvil. Si exigiera UDP, los nodos por Bluetooth quedarían fuera del
//! tejido; y añadir RPC al contrato Protobuf obligaría a regenerar stubs en dos lenguajes para algo
//! que ya cabe en una trama.
//!
//! # Las cuatro invariantes
//!
//! 1. **El estado es idempotente y lleva marca.** Perder una actualización no pierde información: la
//!    siguiente la sustituye. Por eso el estado puede ir sin confirmación y el voto no.
//! 2. **El consenso se pondera por confianza, no por mayoría simple.** Con seis células donde una es
//!    mucho mejor, la mayoría la ahogaría (*LLM-Blender*, arXiv:2306.02561).
//! 3. **La revisión se pide con una pregunta derivada.** Una instrucción vaga no reduce alucinación;
//!    una pregunta concreta sí (*Chain-of-Verification*, arXiv:2309.11495).
//! 4. **Ninguna capa bloquea más allá de su presupuesto.** Si se agota, se responde con lo que haya y
//!    se declara `consenso_incompleto`. Un tejido que se cuelga esperando es peor que un router.
//!
//! [ADR 0108]: https://github.com/PABLO-BOLADO/HECATE/blob/main/docs/adr/0108-cell-communication.md

use serde::{Deserialize, Serialize};

/// Objetivo de latencia de la capa 1, en milisegundos.
pub const OBJETIVO_ESTADO_MS: f64 = 20.0;
/// Objetivo de latencia de la capa 2, en milisegundos.
pub const OBJETIVO_HIPOTESIS_MS: f64 = 5.0;
/// Objetivo de latencia de la capa 3, en milisegundos.
pub const OBJETIVO_KV_MS: f64 = 50.0;
/// Objetivo de latencia de la capa 4, en milisegundos.
pub const OBJETIVO_CONSENSO_MS: f64 = 100.0;
/// Objetivo de latencia de la capa 5, en milisegundos.
pub const OBJETIVO_REVISION_MS: f64 = 200.0;

/// Confianza por omisión de una célula que no ha declarado la suya.
///
/// No es `0,0`: una célula sin histórico **no es mala**, es **desconocida**. Puntuar con cero la
/// descartaría del consenso antes de que pudiera demostrar nada, que es el defecto que
/// `calidad_ajustada_de` evita en `ingress`.
pub const CONFIANZA_DESCONOCIDA: f64 = 0.5;

// ---------------------------------------------------------------- capa 1 · state sync

/// Estado vivo de una célula: la capa 1 del bus.
///
/// Es **idempotente**: se sustituye entero. `marca_ms` permite descartar un estado viejo que llegue
/// después de uno nuevo por caminos distintos.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct EstadoCelula {
    /// Identificador de la célula.
    pub celula: String,
    /// Confianza declarada en su propia respuesta, en `[0, 1]`.
    pub confianza: f64,
    /// Tokens gastados en la tarea en curso.
    pub tokens: u32,
    /// Hipótesis que está explorando, si alguna.
    pub hipotesis: Option<String>,
    /// Marca de tiempo monótona en milisegundos.
    pub marca_ms: u64,
}

impl EstadoCelula {
    /// Construye un estado con la confianza acotada a `[0, 1]`.
    ///
    /// La acotación no es cosmética: un modelo que devuelve `confianza = 1.3` rompería la media
    /// ponderada del consenso y elegiría siempre. Se acota en la frontera, no en el consumidor.
    #[must_use]
    pub fn nuevo(celula: impl Into<String>, confianza: f64, tokens: u32, marca_ms: u64) -> Self {
        Self {
            celula: celula.into(),
            confianza: confianza.clamp(0.0, 1.0),
            tokens,
            hipotesis: None,
            marca_ms,
        }
    }

    /// Añade la hipótesis que la célula está explorando (capa 2 en su forma mínima).
    #[must_use]
    pub fn con_hipotesis(mut self, hipotesis: impl Into<String>) -> Self {
        self.hipotesis = Some(hipotesis.into());
        self
    }
}

// ---------------------------------------------------------------- capa 2 · hypothesis broadcast

/// Anuncio de una célula sobre lo que explora y con cuánta confianza.
///
/// Es un mensaje de decenas de bytes: si costara más de 5 ms, el mensaje estaría mal diseñado, no el
/// transporte. La pizarra acumula estas pistas para que ninguna célula repita la exploración de otra.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Hipotesis {
    /// Célula que la publica.
    pub celula: String,
    /// Qué camino explora, en una frase corta.
    pub explora: String,
    /// Confianza declarada en ese camino, en `[0, 1]`.
    pub confianza: f64,
}

// ---------------------------------------------------------------- capa 3 · shared KV

/// Contexto compartido ya calculado, para no repetir el *prefill*.
///
/// Lleva la **huella** del texto de origen: un contexto sin huella no se puede cachear sin riesgo de
/// servir el de otra tarea, y ese error no produce excepción, produce respuestas que hablan de otro
/// enunciado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ContextoCompartido {
    /// Célula que lo calculó.
    pub origen: String,
    /// Huella del texto de origen (FNV-1a de 64 bits, la misma del resto del crate).
    pub huella: u64,
    /// Bytes del contexto ya comprimido.
    pub bytes: Vec<u8>,
}

impl ContextoCompartido {
    /// Tamaño del contexto en bytes.
    #[must_use]
    pub fn len(&self) -> usize {
        self.bytes.len()
    }

    /// `true` si el contexto no lleva nada.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.bytes.is_empty()
    }
}

/// Huella FNV-1a de 64 bits de un texto.
///
/// Es la misma función que usa `mesh-scheduler` para `route_session`: dos huellas distintas para el
/// mismo texto en el mismo repositorio serían un fallo silencioso esperando a ocurrir.
#[must_use]
pub fn huella_de(texto: &str) -> u64 {
    const BASE: u64 = 0xcbf2_9ce4_8422_2325;
    const PRIMO: u64 = 0x0000_0100_0000_01b3;
    let mut h = BASE;
    for byte in texto.as_bytes() {
        h ^= u64::from(*byte);
        h = h.wrapping_mul(PRIMO);
    }
    h
}

// ---------------------------------------------------------------- capa 4 · consensus loop

/// Voto de una célula sobre una opción del consenso.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Voto {
    /// Célula que vota.
    pub celula: String,
    /// Índice de la opción que apoya.
    pub opcion: usize,
    /// Confianza del voto, en `[0, 1]`.
    pub confianza: f64,
}

/// Resultado del consenso ponderado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResultadoConsenso {
    /// Opción elegida.
    pub opcion: usize,
    /// Suma de confianzas a favor.
    pub peso: f64,
    /// Confianzas a favor, por célula, para poder auditar la decisión.
    pub a_favor: Vec<String>,
    /// `true` si se agotó el presupuesto antes de que votaran todas.
    pub incompleto: bool,
}

/// Consenso **ponderado por confianza**, no por mayoría simple.
///
/// # Por qué no mayoría simple
///
/// Con seis células donde una es mucho mejor, cuatro mediocres de acuerdo ahogan a la buena. Ponderar
/// por confianza es lo que hace *LLM-Blender* con su ranking por pares (arXiv:2306.02561), y es lo
/// que la biología hace con la fuerza sináptica.
///
/// # Empates
///
/// Un empate se rompe por el **índice menor**, que es determinista y auditable. Lo que **no** se hace
/// es desempatar por orden de llegada: eso convertiría la latencia en el criterio de verdad.
///
/// # Devolución
///
/// `None` solo si no hay votos. Un solo voto es un consenso válido, y su `a_favor` lo delata.
#[must_use]
pub fn consensuar(votos: &[Voto], incompleto: bool) -> Option<ResultadoConsenso> {
    if votos.is_empty() {
        return None;
    }
    let mut acumulado: Vec<(f64, Vec<String>)> = Vec::new();
    for voto in votos {
        let confianza = voto.confianza.clamp(0.0, 1.0);
        if acumulado.len() <= voto.opcion {
            acumulado.resize(voto.opcion + 1, (0.0, Vec::new()));
        }
        let (peso, a_favor) = &mut acumulado[voto.opcion];
        *peso += confianza;
        a_favor.push(voto.celula.clone());
    }
    let (opcion, (peso, a_favor)) = acumulado.into_iter().enumerate().fold(
        None::<(usize, (f64, Vec<String>))>,
        |mejor, (i, par)| match mejor {
            None => Some((i, par)),
            Some((_, (peso_mejor, _))) if par.0 > peso_mejor + f64::EPSILON => Some((i, par)),
            otro => otro,
        },
    )?;
    Some(ResultadoConsenso {
        opcion,
        peso,
        a_favor,
        incompleto,
    })
}

// ---------------------------------------------------------------- capa 5 · self-correction

/// Petición de revisión de una célula a otra.
///
/// `pregunta` **no** es «revísalo». Es una pregunta derivada cuya respuesta se puede comprobar, que
/// es lo que *Chain-of-Verification* (arXiv:2309.11495) demuestra que reduce alucinación.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PeticionRevision {
    /// Célula que pide la revisión.
    pub solicitante: String,
    /// Célula que revisa.
    pub revisor: String,
    /// Pregunta derivada de la respuesta original.
    pub pregunta: String,
    /// Respuesta que se somete a revisión.
    pub respuesta: String,
}

/// Veredicto de una revisión.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Veredicto {
    /// `true` si el revisor confirma la respuesta.
    pub confirma: bool,
    /// Motivo, en una frase. Vacío solo si confirma.
    pub motivo: String,
    /// Confianza del veredicto, en `[0, 1]`.
    pub confianza: f64,
}

/// Mensaje del bus: la unión de las cinco capas.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub enum MensajeBus {
    /// Capa 1.
    Estado(EstadoCelula),
    /// Capa 2.
    Hipotesis(Hipotesis),
    /// Capa 3.
    Contexto(ContextoCompartido),
    /// Capa 4.
    Voto(Voto),
    /// Capa 5.
    Revision(PeticionRevision),
}

impl MensajeBus {
    /// Nombre de la capa, para las trazas y para el artefacto de medición.
    #[must_use]
    pub fn capa(&self) -> &'static str {
        match self {
            Self::Estado(_) => "estado",
            Self::Hipotesis(_) => "hipotesis",
            Self::Contexto(_) => "contexto",
            Self::Voto(_) => "voto",
            Self::Revision(_) => "revision",
        }
    }

    /// Objetivo de latencia de la capa del mensaje, en milisegundos.
    #[must_use]
    pub fn objetivo_ms(&self) -> f64 {
        match self {
            Self::Estado(_) => OBJETIVO_ESTADO_MS,
            Self::Hipotesis(_) => OBJETIVO_HIPOTESIS_MS,
            Self::Contexto(_) => OBJETIVO_KV_MS,
            Self::Voto(_) => OBJETIVO_CONSENSO_MS,
            Self::Revision(_) => OBJETIVO_REVISION_MS,
        }
    }
}

// ---------------------------------------------------------------- la pizarra

/// Pizarra (*blackboard*): el estado compartido que ninguna célula posee sola.
///
/// Es la estructura de Hayes-Roth (1985) llevada a un solo proceso: fuentes de conocimiento que se
/// activan por el estado de la pizarra. Aquí la «activación» es la consulta del consenso.
#[derive(Debug, Default, Clone)]
pub struct Pizarra {
    estados: Vec<EstadoCelula>,
    hipotesis: Vec<Hipotesis>,
}

/// The hypotheses a board keeps: the last ones announced.
pub const MAX_HIPOTESIS: usize = 256;

impl Pizarra {
    /// Pizarra vacía.
    #[must_use]
    pub fn nueva() -> Self {
        Self::default()
    }

    /// Publica un estado. **Sustituye** el de la misma célula si `marca_ms` no es anterior.
    ///
    /// Devuelve `true` si el estado entró. Un estado viejo se descarta en silencio **a propósito**:
    /// no es un error, es el precio de que la difusión no tenga confirmación.
    pub fn publicar_estado(&mut self, estado: EstadoCelula) -> bool {
        if let Some(previo) = self.estados.iter_mut().find(|e| e.celula == estado.celula) {
            if estado.marca_ms < previo.marca_ms {
                return false;
            }
            *previo = estado;
            return true;
        }
        self.estados.push(estado);
        true
    }

    /// Publica una hipótesis.
    pub fn publicar_hipotesis(&mut self, hipotesis: Hipotesis) {
        // The board keeps the last hypotheses, not every one a node ever announced: one was
        // kept for every request for the life of the node, and each board a peer sent was
        // searched against all of them under the lock a request takes.
        if self.hipotesis.len() >= MAX_HIPOTESIS {
            let surplus = self.hipotesis.len() + 1 - MAX_HIPOTESIS;
            self.hipotesis.drain(..surplus);
        }
        self.hipotesis.push(hipotesis);
    }

    /// The state of every cell on the board, as it was last published: what a node hands to
    /// its peers so that the board is one over the tissue and not one a process.
    #[must_use]
    pub fn estados(&self) -> &[EstadoCelula] {
        &self.estados
    }

    /// Células que han publicado estado, en orden de llegada.
    #[must_use]
    pub fn celulas(&self) -> Vec<&str> {
        self.estados.iter().map(|e| e.celula.as_str()).collect()
    }

    /// Número de células con estado vivo.
    #[must_use]
    pub fn cuantas(&self) -> usize {
        self.estados.len()
    }

    /// Hipótesis publicadas.
    #[must_use]
    pub fn hipotesis(&self) -> &[Hipotesis] {
        &self.hipotesis
    }

    /// Cómputo **disponible**: suma de tokens de todas las células presentes.
    #[must_use]
    pub fn computo_disponible(&self) -> u64 {
        self.estados.iter().map(|e| u64::from(e.tokens)).sum()
    }

    /// Cómputo **utilizado**: solo el de las células que contribuyeron.
    ///
    /// Es el numerador de la coherencia de R80. Si las tres células gastaron 20 tokens y solo una
    /// contribuyó, el utilizado son 20 y el disponible 60: coherencia `1/3`.
    #[must_use]
    pub fn computo_utilizado(&self, contribuyentes: &[&str]) -> u64 {
        self.estados
            .iter()
            .filter(|e| contribuyentes.contains(&e.celula.as_str()))
            .map(|e| u64::from(e.tokens))
            .sum()
    }

    /// Coherencia de R80: `utilizado / disponible`, en `[0, 1]`.
    ///
    /// Devuelve `None` si no hay cómputo disponible: sin denominador no hay cifra, y devolver `0,0`
    /// sería publicar una medición que no se ha hecho.
    #[must_use]
    pub fn coherencia(&self, contribuyentes: &[&str]) -> Option<f64> {
        let disponible = self.computo_disponible();
        if disponible == 0 {
            return None;
        }
        #[allow(clippy::cast_precision_loss)]
        let utilizado = self.computo_utilizado(contribuyentes) as f64;
        #[allow(clippy::cast_precision_loss)]
        let total = disponible as f64;
        Some(utilizado / total)
    }

    /// Votos que el consenso necesita: los de las células con estado vivo.
    ///
    /// # Por qué no todos los del pool
    ///
    /// Porque una célula sin estado no ha respondido: votar por ella sería inventar su voto. Este es
    /// el punto donde el bus se distingue de un `gather` sobre una lista fija.
    #[must_use]
    pub fn regimen(&self) -> usize {
        self.estados.len().max(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn estado(celula: &str, confianza: f64, tokens: u32, marca: u64) -> EstadoCelula {
        EstadoCelula::nuevo(celula, confianza, tokens, marca)
    }

    // ------------------------------------------------------------ capa 1

    #[test]
    fn la_confianza_se_acota_en_la_frontera() {
        assert!((estado("a", 1.7, 10, 1).confianza - 1.0).abs() < f64::EPSILON);
        assert!(estado("a", -3.0, 10, 1).confianza.abs() < f64::EPSILON);
    }

    #[test]
    fn un_estado_viejo_no_pisa_uno_nuevo() {
        let mut pizarra = Pizarra::nueva();
        assert!(pizarra.publicar_estado(estado("a", 0.9, 20, 100)));
        assert!(
            !pizarra.publicar_estado(estado("a", 0.1, 20, 50)),
            "el viejo no entra"
        );
        assert!((pizarra.estados[0].confianza - 0.9).abs() < f64::EPSILON);
    }

    #[test]
    fn el_estado_es_idempotente_con_la_misma_marca() {
        let mut pizarra = Pizarra::nueva();
        assert!(pizarra.publicar_estado(estado("a", 0.4, 10, 7)));
        assert!(
            pizarra.publicar_estado(estado("a", 0.6, 10, 7)),
            "misma marca, entra"
        );
        assert!((pizarra.estados[0].confianza - 0.6).abs() < f64::EPSILON);
        assert_eq!(pizarra.cuantas(), 1, "sigue habiendo una sola celula");
    }

    // ------------------------------------------------------------ capa 2

    #[test]
    fn la_pizarra_acumula_hipotesis_sin_perder_ninguna() {
        let mut pizarra = Pizarra::nueva();
        pizarra.publicar_hipotesis(Hipotesis {
            celula: "a".into(),
            explora: "por pasos".into(),
            confianza: 0.6,
        });
        pizarra.publicar_hipotesis(Hipotesis {
            celula: "b".into(),
            explora: "por analogia".into(),
            confianza: 0.4,
        });
        assert_eq!(pizarra.hipotesis().len(), 2);
    }

    // ------------------------------------------------------------ capa 3

    #[test]
    fn la_huella_distingue_textos_y_es_estable() {
        assert_eq!(huella_de("hola"), huella_de("hola"));
        assert_ne!(huella_de("hola"), huella_de("hola "));
        assert_ne!(huella_de(""), huella_de("a"));
    }

    #[test]
    fn el_contexto_declara_su_tamano() {
        let vacio = ContextoCompartido {
            origen: "a".into(),
            huella: 1,
            bytes: Vec::new(),
        };
        assert!(vacio.is_empty());
        assert_eq!(vacio.len(), 0);
    }

    // ------------------------------------------------------------ capa 4

    #[test]
    fn el_consenso_pondera_por_confianza_y_no_por_mayoria() {
        // Tres votos mediocres contra uno bueno: gana el bueno.
        let votos = vec![
            Voto {
                celula: "m1".into(),
                opcion: 0,
                confianza: 0.2,
            },
            Voto {
                celula: "m2".into(),
                opcion: 0,
                confianza: 0.2,
            },
            Voto {
                celula: "m3".into(),
                opcion: 0,
                confianza: 0.2,
            },
            Voto {
                celula: "buena".into(),
                opcion: 1,
                confianza: 0.95,
            },
        ];
        let resultado = consensuar(&votos, false).expect("hay votos");
        assert_eq!(resultado.opcion, 1, "la confianza manda sobre el recuento");
        assert!(resultado.a_favor.contains(&"buena".to_string()));
    }

    #[test]
    fn un_empate_se_rompe_por_indice_menor_y_no_por_llegada() {
        let votos = vec![
            Voto {
                celula: "z".into(),
                opcion: 1,
                confianza: 0.5,
            },
            Voto {
                celula: "a".into(),
                opcion: 0,
                confianza: 0.5,
            },
        ];
        let resultado = consensuar(&votos, false).expect("hay votos");
        assert_eq!(resultado.opcion, 0, "determinista: indice menor");
    }

    #[test]
    fn sin_votos_no_hay_consenso_y_no_se_inventa() {
        assert!(consensuar(&[], false).is_none());
    }

    #[test]
    fn un_solo_voto_es_consenso_y_lo_delata() {
        let votos = [Voto {
            celula: "a".into(),
            opcion: 3,
            confianza: 0.1,
        }];
        let resultado = consensuar(&votos, false).expect("hay votos");
        assert_eq!(resultado.a_favor.len(), 1, "un solo votante es visible");
    }

    #[test]
    fn el_presupuesto_agotado_se_declara_incompleto() {
        let votos = [Voto {
            celula: "a".into(),
            opcion: 0,
            confianza: 0.5,
        }];
        assert!(consensuar(&votos, true).expect("hay votos").incompleto);
    }

    // ------------------------------------------------------------ capa 5

    #[test]
    fn un_veredicto_que_rechaza_trae_motivo() {
        let veredicto = Veredicto {
            confirma: false,
            motivo: "el segundo paso no usa el resultado del primero".into(),
            confianza: 0.8,
        };
        assert!(!veredicto.confirma);
        assert!(
            !veredicto.motivo.is_empty(),
            "un rechazo sin motivo no se puede auditar: el motivo es el contrato"
        );
    }

    // ------------------------------------------------------------ R80 · coherencia

    #[test]
    fn la_coherencia_es_el_cociente_y_no_una_nota() {
        let mut pizarra = Pizarra::nueva();
        pizarra.publicar_estado(estado("a", 0.5, 20, 1));
        pizarra.publicar_estado(estado("b", 0.5, 20, 1));
        pizarra.publicar_estado(estado("c", 0.5, 20, 1));
        let coherencia = pizarra.coherencia(&["a"]).expect("hay computo");
        assert!((coherencia - 1.0 / 3.0).abs() < 1e-12, "una de tres = 1/3");
        let todas = pizarra.coherencia(&["a", "b", "c"]).expect("hay computo");
        assert!((todas - 1.0).abs() < 1e-12, "las tres = 1");
    }

    #[test]
    fn sin_computo_no_hay_coherencia_y_no_se_publica_cero() {
        let pizarra = Pizarra::nueva();
        assert!(
            pizarra.coherencia(&["a"]).is_none(),
            "sin denominador no hay cifra"
        );
    }

    #[test]
    fn el_regimen_es_una_celula_como_minimo() {
        let pizarra = Pizarra::nueva();
        assert_eq!(pizarra.regimen(), 1, "sin estado, regimen uno y se declara");
    }

    // ------------------------------------------------------------ el mensaje

    #[test]
    fn cada_mensaje_declara_su_capa_y_su_objetivo() {
        let mensajes = [
            MensajeBus::Estado(estado("a", 0.5, 1, 1)),
            MensajeBus::Hipotesis(Hipotesis {
                celula: "a".into(),
                explora: "x".into(),
                confianza: 0.5,
            }),
            MensajeBus::Contexto(ContextoCompartido {
                origen: "a".into(),
                huella: 1,
                bytes: vec![1, 2, 3],
            }),
            MensajeBus::Voto(Voto {
                celula: "a".into(),
                opcion: 0,
                confianza: 0.5,
            }),
            MensajeBus::Revision(PeticionRevision {
                solicitante: "a".into(),
                revisor: "b".into(),
                pregunta: "cuanto es 2+2".into(),
                respuesta: "5".into(),
            }),
        ];
        let capas: Vec<&str> = mensajes.iter().map(MensajeBus::capa).collect();
        assert_eq!(
            capas,
            ["estado", "hipotesis", "contexto", "voto", "revision"]
        );
        assert!(
            mensajes.iter().all(|m| m.objetivo_ms() > 0.0),
            "toda capa tiene objetivo"
        );
    }

    #[test]
    fn los_objetivos_son_los_del_adr_y_no_se_mueven_solos() {
        assert!((OBJETIVO_ESTADO_MS - 20.0).abs() < f64::EPSILON);
        assert!((OBJETIVO_HIPOTESIS_MS - 5.0).abs() < f64::EPSILON);
        assert!((OBJETIVO_KV_MS - 50.0).abs() < f64::EPSILON);
        assert!((OBJETIVO_CONSENSO_MS - 100.0).abs() < f64::EPSILON);
        assert!((OBJETIVO_REVISION_MS - 200.0).abs() < f64::EPSILON);
    }
}
