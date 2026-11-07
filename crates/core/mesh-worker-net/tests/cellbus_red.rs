//! El bus con varias células: latencia real de las cinco capas (R77).
//!
//! # Qué mide este test, y qué no
//!
//! Mide el **piso del instrumento**: las cinco capas ejecutándose en el mismo proceso, sin red. Ese
//! es el número que se compara con los objetivos del [ADR 0108], porque si una capa no cabe en su
//! presupuesto aquí, no cabe en ningún sitio.
//!
//! **No mide** la latencia entre dos máquinas: eso exige hardware que este equipo no tiene (R10), y
//! por eso el artefacto declara `entorno: "mismo proceso, sin red"` en vez de fingir una LAN.
//!
//! # Cómo se emite el artefacto
//!
//! Con `HECATE_EMIT_CELLBUS=1`, el test escribe `examples/cellbus-latencia.json` con la mediana, el
//! mínimo, el máximo y el rango de cada capa. Es el mismo patrón que `HECATE_EMIT_TASKS`: el
//! artefacto se regenera con un comando y **no** ensucia el árbol en cada ejecución.
//!
//! [ADR 0108]: https://github.com/PABLO-BOLADO/HECATE/blob/main/docs/adr/0108-cell-communication.md

use std::time::Instant;

use mesh_worker_net::cellbus::{
    EstadoCelula, Hipotesis, MensajeBus, OBJETIVO_CONSENSO_MS, OBJETIVO_ESTADO_MS,
    OBJETIVO_HIPOTESIS_MS, OBJETIVO_KV_MS, OBJETIVO_REVISION_MS, PeticionRevision, Pizarra, Voto,
    consensuar, huella_de,
};

/// Repeticiones por capa. Cinco no bastan: la primera paga el arranque del asignador.
const REPETICIONES: usize = 200;
/// Calentamientos descartados antes de medir.
const CALENTAMIENTO: usize = 20;

/// Estadística de una capa.
///
/// Se publica en **microsegundos** y no en milisegundos por un motivo que la ronda 79 enseño a la
/// fuerza (ADR 0097): una cifra que se redondea a `0.0003 ms` no dice nada y un rango del 900 % la
/// desmiente. En microsegundos, con la resolucion declarada al lado, la cifra se puede leer.
#[derive(Debug, Clone)]
struct Capa {
    nombre: &'static str,
    objetivo_ms: f64,
    mediana_us: f64,
    min_us: f64,
    max_us: f64,
    desviacion_us: f64,
}

impl Capa {
    /// Rango relativo en porcentaje: `(max - min) / mediana * 100`.
    fn rango_pct(&self) -> f64 {
        if self.mediana_us <= f64::EPSILON {
            return 0.0;
        }
        (self.max_us - self.min_us) / self.mediana_us * 100.0
    }

    /// Diferencia minima detectable, en microsegundos.
    ///
    /// Es `2 * desviacion / sqrt(n)`, el error estandar del doble de la media muestral. Con eso se
    /// sabe si una mejora es distinguible de cero, que es lo que ADR 0097 exige antes de prometer
    /// una mejora de latencia.
    fn delta_minima_us(&self) -> f64 {
        if self.mediana_us <= f64::EPSILON {
            return 0.0;
        }
        // `REPETICIONES` es una constante pequena: la raiz cabe en f64 sin perdida relevante.
        #[allow(clippy::cast_precision_loss)]
        let n = REPETICIONES as f64;
        2.0 * self.desviacion_us / n.sqrt()
    }

    /// Milisegundos de la mediana, para comparar con el objetivo del ADR.
    fn mediana_ms(&self) -> f64 {
        self.mediana_us / 1000.0
    }

    /// `true` si la mediana cabe en el objetivo.
    fn cumple(&self) -> bool {
        self.mediana_ms() <= self.objetivo_ms
    }
}

/// Mide una operacion `REPETICIONES` veces y devuelve su estadistica en microsegundos.
fn medir(nombre: &'static str, objetivo_ms: f64, mut operacion: impl FnMut()) -> Capa {
    for _ in 0..CALENTAMIENTO {
        operacion();
    }
    let mut muestras = Vec::with_capacity(REPETICIONES);
    for _ in 0..REPETICIONES {
        let antes = Instant::now();
        operacion();
        muestras.push(antes.elapsed().as_secs_f64() * 1_000_000.0);
    }
    muestras.sort_by(f64::total_cmp);
    let mediana = muestras[muestras.len() / 2];
    #[allow(clippy::cast_precision_loss)]
    let media = muestras.iter().sum::<f64>() / muestras.len() as f64;
    let varianza = muestras
        .iter()
        .map(|x| (x - media) * (x - media))
        .sum::<f64>()
        / muestras.len().saturating_sub(1).max(1) as f64;
    Capa {
        nombre,
        objetivo_ms,
        mediana_us: mediana,
        min_us: muestras[0],
        max_us: *muestras.last().expect("no vacio"),
        desviacion_us: varianza.sqrt(),
    }
}

/// Las cinco capas, con el objetivo de cada una y su operación.
///
/// Cada operación es el **ciclo completo de la capa**: construir el mensaje, serializarlo como viajaría
/// por la trama, volver a parsearlo y aplicarlo a la pizarra. Medir solo la escritura en memoria medía
/// el coste de un `Vec::push`, no el de una capa.
fn medir_las_cinco() -> Vec<Capa> {
    let mut pizarra = Pizarra::nueva();

    // Capa 1: estado — serializar, parsear y publicar.
    let mut marca = 0_u64;
    let capa_estado = medir("state_sync", OBJETIVO_ESTADO_MS, || {
        marca += 1;
        let mensaje = MensajeBus::Estado(EstadoCelula::nuevo("celula-a", 0.7, 20, marca));
        let json = serde_json::to_string(&mensaje).expect("serializa");
        let vuelta: MensajeBus = serde_json::from_str(&json).expect("parsea");
        if let MensajeBus::Estado(estado) = vuelta {
            pizarra.publicar_estado(estado);
        }
    });

    // Capa 2: hipótesis — el mensaje más barato del bus.
    let mut cuenta = 0_usize;
    let capa_hipotesis = medir("hypothesis_broadcast", OBJETIVO_HIPOTESIS_MS, || {
        cuenta += 1;
        if cuenta.is_multiple_of(50) {
            pizarra = Pizarra::nueva();
        }
        let mensaje = MensajeBus::Hipotesis(Hipotesis {
            celula: "celula-a".into(),
            explora: "por pasos".into(),
            confianza: 0.6,
        });
        let json = serde_json::to_string(&mensaje).expect("serializa");
        let vuelta: MensajeBus = serde_json::from_str(&json).expect("parsea");
        if let MensajeBus::Hipotesis(hipotesis) = vuelta {
            pizarra.publicar_hipotesis(hipotesis);
        }
    });

    // Capa 3: contexto compartido de 1 KiB — el que más bytes mueve.
    let contexto = vec![0_u8; 1024];
    let capa_kv = medir("shared_kv", OBJETIVO_KV_MS, || {
        let mensaje = MensajeBus::Contexto(mesh_worker_net::cellbus::ContextoCompartido {
            origen: "celula-a".into(),
            huella: huella_de("contexto de prueba"),
            bytes: contexto.clone(),
        });
        let json = serde_json::to_string(&mensaje).expect("serializa");
        let vuelta: MensajeBus = serde_json::from_str(&json).expect("parsea");
        std::hint::black_box(&vuelta);
    });

    // Capa 4: consenso de tres células, con su serialización.
    let votos = vec![
        Voto {
            celula: "a".into(),
            opcion: 0,
            confianza: 0.55,
        },
        Voto {
            celula: "b".into(),
            opcion: 0,
            confianza: 0.60,
        },
        Voto {
            celula: "c".into(),
            opcion: 1,
            confianza: 0.40,
        },
    ];
    let capa_consenso = medir("consensus_loop", OBJETIVO_CONSENSO_MS, || {
        let json = serde_json::to_string(&votos).expect("serializa");
        let recibidos: Vec<Voto> = serde_json::from_str(&json).expect("parsea");
        let resultado = consensuar(&recibidos, false);
        std::hint::black_box(&resultado);
    });

    // Capa 5: revisión — la que más paga, porque lleva dos textos.
    let capa_revision = medir("self_correction", OBJETIVO_REVISION_MS, || {
        let peticion = MensajeBus::Revision(PeticionRevision {
            solicitante: "celula-a".into(),
            revisor: "celula-b".into(),
            pregunta: "el segundo paso usa el resultado del primero?".into(),
            respuesta: "42".into(),
        });
        let json = serde_json::to_string(&peticion).expect("serializa");
        let vuelta: MensajeBus = serde_json::from_str(&json).expect("parsea");
        std::hint::black_box(&vuelta);
    });

    vec![
        capa_estado,
        capa_hipotesis,
        capa_kv,
        capa_consenso,
        capa_revision,
    ]
}

#[test]
fn las_cinco_capas_caben_en_su_presupuesto_en_el_mismo_proceso() {
    let capas = medir_las_cinco();

    for capa in &capas {
        println!(
            "  {:<22} mediana {:>9.3} us   Δmin {:>7.3} us   rango {:>8.2} %   objetivo {:>6.1} ms   {}",
            capa.nombre,
            capa.mediana_us,
            capa.delta_minima_us(),
            capa.rango_pct(),
            capa.objetivo_ms,
            if capa.cumple() { "cumple" } else { "NO CUMPLE" }
        );
    }

    let cumplen = capas.iter().filter(|c| c.cumple()).count();
    println!("  {cumplen} de 5 capas cumplen su objetivo");

    // R77 pide que >= 3 de 5 cumplan. Se exige aqui para que un cambio que rompa una capa basica
    // ponga rojo el test antes de que llegue a la puerta.
    assert!(
        cumplen >= 3,
        "solo {cumplen} de 5 capas cumplen su objetivo: el bus no sirve al tejido"
    );

    // El estado y el consenso son las dos capas sin las que no hay tejido: esas dos son
    // obligatorias, no "3 de 5".
    let estado = capas
        .iter()
        .find(|c| c.nombre == "state_sync")
        .expect("existe");
    let consenso = capas
        .iter()
        .find(|c| c.nombre == "consensus_loop")
        .expect("existe");
    assert!(estado.cumple(), "sin state sync no hay pizarra");
    assert!(
        consenso.cumple(),
        "sin consenso el tejido vuelve a ser un router"
    );

    if std::env::var("HECATE_EMIT_CELLBUS").as_deref() == Ok("1") {
        emitir(&capas);
    }
}

/// Escribe el artefacto de latencia con la forma que lee `measure-holistic-intelligence.py`.
fn emitir(capas: &[Capa]) {
    let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .and_then(std::path::Path::parent)
        .and_then(std::path::Path::parent)
        .expect("raiz del repo");
    let destino = raiz.join("examples").join("cellbus-latencia.json");
    let filas: Vec<String> = capas
        .iter()
        .map(|c| {
            format!(
                concat!(
                    "    {{\n",
                    "      \"capa\": \"{}\",\n",
                    "      \"mediana_us\": {:.3},\n",
                    "      \"delta_minima_us\": {:.3},\n",
                    "      \"min_us\": {:.3},\n",
                    "      \"max_us\": {:.3},\n",
                    "      \"rango_pct\": {:.2},\n",
                    "      \"objetivo_ms\": {:.1},\n",
                    "      \"cumple\": {}\n",
                    "    }}"
                ),
                c.nombre,
                c.mediana_us,
                c.delta_minima_us(),
                c.min_us,
                c.max_us,
                c.rango_pct(),
                c.objetivo_ms,
                c.cumple()
            )
        })
        .collect();
    let documento = format!(
        concat!(
            "{{\n",
            "  \"entorno\": \"mismo proceso, sin red\",\n",
            "  \"repeticiones\": {},\n",
            "  \"calentamiento_descartado\": {},\n",
            "  \"capas\": [\n{}\n  ]\n",
            "}}\n"
        ),
        REPETICIONES,
        CALENTAMIENTO,
        filas.join(",\n")
    );
    std::fs::write(&destino, documento).expect("escribe el artefacto");
    println!("  artefacto -> {}", destino.display());
}

#[test]
fn el_consenso_obliga_a_consultar_mas_de_una_celula() {
    // R80: si el tejido tiene N células y solo consulta una, la coherencia es 1/N. El consenso,
    // por construcción, exige >= 2 votos para que la ponderación signifique algo.
    let votos = vec![
        Voto {
            celula: "a".into(),
            opcion: 0,
            confianza: 0.6,
        },
        Voto {
            celula: "b".into(),
            opcion: 0,
            confianza: 0.5,
        },
    ];
    let resultado = consensuar(&votos, false).expect("hay votos");
    assert_eq!(
        resultado.a_favor.len(),
        2,
        "el consenso tiene que reflejar dos consultas, no una"
    );
}

#[test]
fn la_pizarra_cuenta_el_computo_de_las_tres_capas_que_contribuyen() {
    let mut pizarra = Pizarra::nueva();
    for (indice, celula) in ["a", "b", "c"].iter().enumerate() {
        #[allow(clippy::cast_possible_truncation)]
        let marca = indice as u64;
        pizarra.publicar_estado(EstadoCelula::nuevo(*celula, 0.5, 20, marca));
    }
    // Se usa una de tres: coherencia 1/3, que es exactamente el numero que el baseline predijo.
    let una = pizarra.coherencia(&["a"]).expect("hay computo");
    assert!((una - 1.0 / 3.0).abs() < 1e-12);
    // Si el consenso consulta a dos: 2/3, por encima del umbral 0,3 de R80.
    let dos = pizarra.coherencia(&["a", "b"]).expect("hay computo");
    assert!(dos > 0.3, "dos de tres ya manifiesta aprovechamiento");
}
