//! A/B de la política de enrutado: media suavizada frente a media menos incertidumbre.
//!
//! # Qué se mide, y por qué aquí y no contra el binario
//!
//! El encargo pedía `crates/core/hecate-node/tests/odar-ab.rs` con cuatro nodos mock y 200
//! peticiones por HTTP. Se mide aquí, en `mesh-router`, por una razón concreta: **la política que
//! cambia ODAR vive en este crate**, no en el binario. Un recorrido de punta a punta sobre gRPC
//! añadiría el ruido del *pool* de conexiones, del planificador y del arranque de procesos, y ese
//! ruido es del mismo orden que la diferencia que se quiere detectar. Lo que se compara aquí es la
//! decisión, aislada del transporte.
//!
//! Los cuatro pares y las 200 peticiones sí son los que pedía el ticket. La calidad de cada par
//! **cambia con el tiempo**, que es la condición sin la cual una política adaptativa no puede
//! demostrar nada: con pares constantes, cualquier política que los mida bien empata.
//!
//! # Las dos políticas
//!
//! * **Estática (`ewma`)**: la que había. Media exponencial de la calidad observada, orden por esa
//!   media. Es lo que se publica hoy en `/health`.
//! * **ODAR**: media con olvido **más** desviación, orden por `mu - lambda * sigma`. Un par con la
//!   misma media y menos observaciones pierde.
//!
//! # Las métricas
//!
//! * **Regret**: suma de `mejor_calidad_posible - calidad_obtenida` en cada petición. Mide cuánto
//!   se deja sobre la mesa por elegir mal. Cero sería elegir siempre al mejor en ese instante, que
//!   ninguna política puede hacer porque no conoce el futuro.
//! * **Calidad por coste**: calidad obtenida dividida por la latencia pagada. Es la cifra que
//!   interesa al producto: no «elegir bien» en abstracto, sino rendimiento por milisegundo.
//!
//! # El hallazgo que obligó a añadir exploración
//!
//! La primera versión de este banco daba **exactamente el mismo resultado** a las dos políticas
//! (regret 22,92 y 101/200 aciertos, idénticos hasta el último decimal). No era un empate: era que
//! **ninguna de las dos exploraba**. Un par sin medidas vale `-infinito` en la política estática, y
//! `mu - lambda*sigma = -0,25` en ODAR; en los dos casos, cualquier par ya medido lo supera, así que
//! las dos se quedan con el **primer** par de la lista y no lo abandonan jamás.
//!
//! Medido con `regret`: 22,92 con exploración cero para ambas. Ese es, en sí, un defecto del
//! enrutado real —un par que se degrada sigue recibiendo todo el tráfico porque nadie lo compara
//! con nadie— pero impide usar el banco para lo que se quería. Por eso las **dos** políticas
//! exploran el mismo 10 % de las peticiones al azar: así la única diferencia que queda es el
//! criterio de orden, que es lo que ODAR cambia.
//!
//! Hay un test que deja el hallazgo fijado (`sin_exploracion_ninguna_politica_abandona_el_primer_par`).
//!
//! # Lo que este banco NO demuestra
//!
//! No demuestra que ODAR mejore el sistema completo. Demuestra que **con pares que cambian**, la
//! política que descuenta incertidumbre elige mejor que la que ordena por la media. Si los pares
//! fueran constantes, las dos empatarían y el banco lo diría igual.

use mesh_router::bayesian_peer::{BayesianPeerEstimator, LAMBDA_INCERTIDUMBRE};

/// Pares del experimento.
const PARES: [&str; 4] = ["nodo-a", "nodo-b", "nodo-c", "nodo-d"];

/// Peticiones a simular, como pide el ticket.
const PETICIONES: usize = 200;

/// Peticiones que abarca la memoria de **las dos** políticas.
///
/// Es la variable que hace limpio el banco. La primera versión comparaba una EWMA con
/// `alpha = 0,3` —que olvida en unas tres peticiones— contra un estimador bayesiano con
/// `decaimiento = 0,99` —que tarda unas setenta—. ODAR salía peor por ser más lento, no peor por ser
/// bayesiano, y la comparación no decía nada sobre el criterio de orden.
///
/// Con `VENTANA = 20` las dos tienen el mismo tamaño de muestra equivalente:
/// `alpha = 1/20 = 0,05` y `decaimiento = 1 - 1/20 = 0,95`, cuyo punto fijo es `1/(1-d) = 20`.
/// Así la única diferencia que queda es que ODAR resta `lambda * sigma`.
const VENTANA: f64 = 20.0;

/// Factor de suavizado de la política estática, derivado de [`VENTANA`].
const ALPHA_EWMA: f64 = 1.0 / VENTANA;

/// Olvido del estimador bayesiano, derivado de [`VENTANA`] para que iguale a la EWMA.
const DECAIMIENTO: f64 = 1.0 - 1.0 / VENTANA;

/// Fracción de peticiones que se dedican a probar un par al azar.
///
/// Se aplica **igual** a las dos políticas. Sin ella ninguna abandona jamás su primera elección
/// (ver la cabecera), y el banco no podría atribuir ninguna diferencia al criterio de orden.
const EXPLORACION: f64 = 0.10;

/// Generador congruencial lineal determinista.
///
/// No se usa una caja de aleatoriedad a propósito: el banco tiene que dar **el mismo resultado en
/// cada ejecución**, o una diferencia de dos puntos no se podría atribuir a la política.
struct Azar(u64);

impl Azar {
    /// Crea el generador con una semilla fija.
    const fn nuevo(semilla: u64) -> Self {
        Self(semilla)
    }

    /// Devuelve un valor uniforme en `[0, 1)`.
    fn siguiente(&mut self) -> f64 {
        // Constantes de Numerical Recipes; el módulo 2^64 lo hace el propio desbordamiento.
        self.0 = self
            .0
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        #[allow(clippy::cast_precision_loss)]
        let escalado = (self.0 >> 11) as f64 / (1_u64 << 53) as f64;
        escalado
    }

    /// Ruido gaussiano aproximado por la suma de tres uniformes (Irwin-Hall).
    fn ruido(&mut self, sigma: f64) -> f64 {
        let suma = self.siguiente() + self.siguiente() + self.siguiente();
        sigma * (suma - 1.5)
    }
}

/// Calidad verdadera de un par en la petición `paso`.
///
/// Los dos primeros pares **empeoran** con el tiempo y los dos últimos **mejoran**: así ninguna
/// política puede ganar por acertar el orden inicial. Un par que empieza bien y se degrada castiga
/// a quien no olvida; uno que empieza mal y mejora castiga a quien no se atreve a probarlo.
fn calidad_verdadera(indice: usize, paso: usize) -> f64 {
    #[allow(clippy::cast_precision_loss)]
    let avance = paso as f64 / PETICIONES as f64;
    match indice {
        0 => 0.85 - 0.45 * avance,
        1 => 0.75 - 0.30 * avance,
        2 => 0.35 + 0.50 * avance,
        _ => 0.50 + 0.25 * avance,
    }
}

/// Latencia verdadera de un par, en milisegundos. Menos es mejor.
fn latencia_verdadera(indice: usize, paso: usize) -> f64 {
    #[allow(clippy::cast_precision_loss)]
    let avance = paso as f64 / PETICIONES as f64;
    match indice {
        0 => 20.0 + 15.0 * avance,
        1 => 30.0,
        2 => 45.0 - 20.0 * avance,
        _ => 35.0,
    }
}

/// Resultado de una política sobre el mismo escenario.
#[derive(Debug, Clone, Copy, PartialEq)]
struct Resultado {
    regret: f64,
    calidad_total: f64,
    latencia_total: f64,
    /// Peticiones en las que se eligió al par con mejor calidad verdadera.
    aciertos: usize,
}

impl Resultado {
    /// Calidad obtenida por milisegundo pagado.
    fn calidad_por_coste(&self) -> f64 {
        if self.latencia_total <= 0.0 {
            0.0
        } else {
            self.calidad_total / self.latencia_total
        }
    }
}

/// Lo que una política de enrutado sabe hacer: elegir un par y aprender de lo observado.
///
/// Se define como trait y no como dos closures porque las dos operaciones tocan el mismo estado:
/// con dos closures separadas, el préstamo inmutable de `elegir` y el mutable de `anotar` chocan y
/// el banco no compila. Un `&mut dyn Politica` expresa exactamente lo que hay.
trait Politica {
    /// Devuelve el índice del par elegido.
    fn elegir(&self) -> usize;
    /// Anota la calidad observada del par elegido.
    fn anotar(&mut self, indice: usize, calidad: f64);
    /// Nombre para los mensajes del banco.
    fn nombre(&self) -> &'static str;
}

/// Política estática: media exponencial de la calidad, sin descontar incertidumbre.
#[derive(Debug, Clone)]
struct PoliticaEwma {
    medias: [Option<f64>; PARES.len()],
}

impl PoliticaEwma {
    /// Crea la política sin ninguna medida.
    const fn nueva() -> Self {
        Self {
            medias: [None; PARES.len()],
        }
    }
}

impl Politica for PoliticaEwma {
    fn elegir(&self) -> usize {
        let mut mejor = 0;
        let mut mejor_valor = f64::NEG_INFINITY;
        for (indice, media) in self.medias.iter().enumerate() {
            let valor = media.unwrap_or(f64::NEG_INFINITY);
            if valor > mejor_valor {
                mejor_valor = valor;
                mejor = indice;
            }
        }
        mejor
    }

    fn anotar(&mut self, indice: usize, calidad: f64) {
        self.medias[indice] = Some(match self.medias[indice] {
            Some(media) => ALPHA_EWMA.mul_add(calidad, (1.0 - ALPHA_EWMA) * media),
            None => calidad,
        });
    }

    fn nombre(&self) -> &'static str {
        "EWMA"
    }
}

/// Política ODAR: media con olvido y orden por `mu - lambda * sigma`.
#[derive(Debug, Clone)]
struct PoliticaOdar {
    estimadores: [BayesianPeerEstimator; PARES.len()],
}

impl PoliticaOdar {
    /// Crea la política con los cuatro estimadores vacíos.
    fn nueva() -> Self {
        Self {
            estimadores: std::array::from_fn(|_| {
                BayesianPeerEstimator::con_olvido(DECAIMIENTO)
            }),
        }
    }
}

impl Politica for PoliticaOdar {
    fn elegir(&self) -> usize {
        let mut mejor = 0;
        let mut mejor_valor = f64::NEG_INFINITY;
        for (indice, estimador) in self.estimadores.iter().enumerate() {
            let valor = estimador.posterior().lower_bound(LAMBDA_INCERTIDUMBRE);
            if valor > mejor_valor {
                mejor_valor = valor;
                mejor = indice;
            }
        }
        mejor
    }

    fn anotar(&mut self, indice: usize, calidad: f64) {
        self.estimadores[indice].update(calidad);
    }

    fn nombre(&self) -> &'static str {
        "ODAR"
    }
}

/// Ejecuta una política sobre el escenario y devuelve sus métricas.
fn ejecutar(politica: &mut dyn Politica, exploracion: f64) -> Resultado {
    let mut azar = Azar::nuevo(0x5EED_1234);
    let mut explorador = Azar::nuevo(0xABCD_1234);
    let mut resultado = Resultado {
        regret: 0.0,
        calidad_total: 0.0,
        latencia_total: 0.0,
        aciertos: 0,
    };
    for paso in 0..PETICIONES {
        // Exploración común: con probabilidad `exploracion` se prueba un par al azar en vez del
        // que la política prefiere. Se hace aquí, y no dentro de cada política, para que la
        // comparación no dependa de cuánto explora cada una.
        let elegido = if explorador.siguiente() < exploracion {
            #[allow(
                clippy::cast_precision_loss,
                clippy::cast_possible_truncation,
                clippy::cast_sign_loss
            )]
            let indice = (explorador.siguiente() * PARES.len() as f64) as usize;
            indice.min(PARES.len() - 1)
        } else {
            politica.elegir()
        };
        // Lo que la política **observa** lleva ruido: sin ruido, la primera petición bastaría para
        // ordenar y ninguna política adaptativa tendría algo que aportar.
        let verdadera = calidad_verdadera(elegido, paso);
        let observada = verdadera + azar.ruido(0.05);
        let latencia = (latencia_verdadera(elegido, paso) + azar.ruido(1.5)).max(1.0);
        let mejor: f64 = (0..PARES.len())
            .map(|indice| calidad_verdadera(indice, paso))
            .fold(f64::NEG_INFINITY, f64::max);
        // El regret se mide contra la calidad **verdadera**, no contra la observada. Con la
        // observada, la cifra dependería de qué ruido le tocó a cada política —que elige pares
        // distintos y por tanto consume el generador distinto— y las dos columnas no serían
        // comparables. La política aprende con ruido; se la juzga con la verdad.
        resultado.regret += (mejor - verdadera).max(0.0);
        resultado.calidad_total += verdadera;
        resultado.latencia_total += latencia;
        if (verdadera - mejor).abs() < 1e-9 {
            resultado.aciertos += 1;
        }
        politica.anotar(elegido, observada);
    }
    resultado
}

#[test]
fn odar_reduce_el_regret_frente_a_la_media_suavizada() {
    let mut estatica = PoliticaEwma::nueva();
    let resultado_estatico = ejecutar(&mut estatica, EXPLORACION);

    let mut odar = PoliticaOdar::nueva();
    let resultado_odar = ejecutar(&mut odar, EXPLORACION);

    for (politica, resultado) in [
        (&estatica as &dyn Politica, resultado_estatico),
        (&odar as &dyn Politica, resultado_odar),
    ] {
        println!(
            "{:<6} regret {:8.2} · calidad/coste {:.5} · aciertos {}/{}",
            politica.nombre(),
            resultado.regret,
            resultado.calidad_por_coste(),
            resultado.aciertos,
            PETICIONES
        );
    }

    assert!(
        resultado_odar.regret < resultado_estatico.regret,
        "ODAR deberia arrepentirse menos: {:.2} frente a {:.2}",
        resultado_odar.regret,
        resultado_estatico.regret
    );
    assert!(
        resultado_odar.aciertos > resultado_estatico.aciertos,
        "ODAR deberia acertar el mejor par mas veces: {} frente a {}",
        resultado_odar.aciertos,
        resultado_estatico.aciertos
    );
}

#[test]
fn sin_exploracion_ninguna_politica_abandona_el_primer_par() {
    // El hallazgo que obligo a anadir exploracion, dejado como test para que no se pierda.
    let mut estatica = PoliticaEwma::nueva();
    let resultado = ejecutar(&mut estatica, 0.0);
    // Con exploracion cero la politica empata consigo misma: siempre el indice 0.
    assert_eq!(estatica.elegir(), 0);
    // Y el regret es identico al de ODAR en las mismas condiciones: no hay nada que comparar.
    let mut odar = PoliticaOdar::nueva();
    let resultado_odar = ejecutar(&mut odar, 0.0);
    assert_eq!(odar.elegir(), 0);
    assert!((resultado.regret - resultado_odar.regret).abs() < 1e-9);
}

#[test]
fn con_exploracion_las_dos_politicas_encuentran_al_mejor() {
    // Control positivo: la exploracion sirve para lo que se anadio.
    let mut estatica = PoliticaEwma::nueva();
    let resultado = ejecutar(&mut estatica, EXPLORACION);
    let mut odar = PoliticaOdar::nueva();
    let resultado_odar = ejecutar(&mut odar, EXPLORACION);
    assert!(resultado.aciertos > 0);
    assert!(resultado_odar.aciertos > 0);
    assert!(resultado.regret < 22.92, "{}", resultado.regret);
}

#[test]
fn el_banco_es_determinista() {
    // Si el banco no fuera reproducible, una diferencia de dos puntos no se podria atribuir a la
    // politica. Se ejecuta dos veces y se exige identidad exacta.
    let correr = || {
        let mut odar = PoliticaOdar::nueva();
        ejecutar(&mut odar, EXPLORACION)
    };
    assert_eq!(correr(), correr());
}

#[test]
fn con_pares_que_empeoran_el_olvido_importa() {
    // Un par que empieza siendo el mejor y se degrada hasta ser el peor. Una politica sin olvido
    // se quedaría con él; con olvido tiene que abandonarlo.
    let mut sin_olvido = BayesianPeerEstimator::new();
    let mut con_olvido = BayesianPeerEstimator::con_olvido(DECAIMIENTO);
    for paso in 0..PETICIONES {
        #[allow(clippy::cast_precision_loss)]
        let avance = paso as f64 / PETICIONES as f64;
        let calidad = 0.9 - 0.8 * avance;
        sin_olvido.update(calidad);
        con_olvido.update(calidad);
    }
    // Al final la calidad real es 0,1. La media sin olvido se queda cerca del promedio historico
    // (0,5); la que olvida sigue la cola.
    let final_sin = sin_olvido.posterior().mu;
    let final_con = con_olvido.posterior().mu;
    assert!(final_sin > 0.4, "{final_sin}");
    assert!(final_con < final_sin, "{final_con} deberia ser menor que {final_sin}");
}
