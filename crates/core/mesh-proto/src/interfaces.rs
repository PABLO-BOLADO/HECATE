//! Interfaces de red de un nodo, con la procedencia de cada número.
//!
//! # Por qué esto es un tipo del contrato y no un `struct` local
//!
//! La Regla 34 pide que WiFi, Bluetooth, Ethernet, móvil y loopback sean **ciudadanos de primera**:
//! un nodo tiene que poder **declarar** por dónde puede hablar y con qué características, y el resto
//! del enjambre tiene que poder leerlo sin adivinar. Eso es un contrato entre nodos, así que vive
//! aquí y viaja serializado.
//!
//! # La decisión que hace honesto el tipo: [`Procedencia`]
//!
//! Un número de latencia puede venir de dos sitios muy distintos y **no valen lo mismo**:
//!
//! * **medido** en esta máquina, con un comando detrás;
//! * **modelado** con un perfil realista, porque la interfaz existe pero no hay radio que medir.
//!
//! La Regla 10 prohíbe presentar lo simulado como medido, y la Regla 15 prohíbe dar por medido lo
//! que no se midió. Sin un campo que lo declare, un perfil de Bluetooth de 50 ms y un Bluetooth
//! medido de 48 ms serían indistinguibles en el JSON, y el segundo no existe en este rig. Por eso
//! [`InterfazDelNodo`] **no puede construirse** sin decir de dónde salen sus números.
//!
//! # Lo que este tipo NO hace
//!
//! No detecta nada: describe. La detección vive en `mesh-worker-net` (T21), porque necesita
//! `GetAdaptersAddresses` en Windows y `getifaddrs` en Linux, y eso es E/S del sistema, no contrato.

use serde::{Deserialize, Serialize};

/// De dónde salen los números de una interfaz.
///
/// Es el campo que impide que un perfil modelado se lea como una medición.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Procedencia {
    /// Medido en esta máquina, con un instrumento y una fecha detrás.
    Medida,
    /// Perfil realista de la literatura o de la especificación del medio, **no medido aquí**.
    ///
    /// Se usa cuando la interfaz existe pero no se puede medir: en este rig no hay radio WiFi ni
    /// Bluetooth, así que sus números son de perfil y así se declaran (ADR 0061, Regla 10).
    Perfil,
    /// La interfaz está declarada pero no hay ni medida ni perfil: no puntúa.
    Ausente,
}

impl Procedencia {
    /// ¿Este número se puede presentar como medido?
    ///
    /// Existe para que la pregunta se conteste en un solo sitio. Un `matches!(p, Medida)` repetido
    /// por el código acaba teniendo una excepción en algún fichero.
    #[must_use]
    pub const fn es_medida(self) -> bool {
        matches!(self, Self::Medida)
    }

    /// Etiqueta estable para los documentos y para `/health`.
    #[must_use]
    pub const fn etiqueta(self) -> &'static str {
        match self {
            Self::Medida => "medida",
            Self::Perfil => "perfil",
            Self::Ausente => "ausente",
        }
    }
}

/// Las cinco clases de interfaz que la Regla 34 exige como ciudadanas.
///
/// El orden de la variante no significa prioridad; el orden de preferencia lo decide el router
/// (Regla 37), no este enumerado.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ClaseDeInterfaz {
    /// Interfaz de bucle local. Siempre existe y siempre se mide: es la línea base de latencia.
    Loopback,
    /// Ethernet o cualquier enlace cableado.
    Ethernet,
    /// WiFi (IEEE 802.11).
    Wifi,
    /// Bluetooth, incluido BLE.
    Bluetooth,
    /// Red móvil celular (4G/5G).
    Movil,
}

impl ClaseDeInterfaz {
    /// Las cinco clases, en el orden en que se publican.
    pub const TODAS: [Self; 5] = [
        Self::Loopback,
        Self::Ethernet,
        Self::Wifi,
        Self::Bluetooth,
        Self::Movil,
    ];

    /// Nombre estable para documentos y JSON.
    #[must_use]
    pub const fn nombre(self) -> &'static str {
        match self {
            Self::Loopback => "loopback",
            Self::Ethernet => "ethernet",
            Self::Wifi => "wifi",
            Self::Bluetooth => "bluetooth",
            Self::Movil => "movil",
        }
    }
}

/// Una interfaz de red de un nodo, con sus características y su procedencia.
///
/// Los cuatro números son los que la Regla 43 usa para modelar un transporte: latencia en dos
/// cuantiles, ancho de banda y energía por token. Se declaran como `f64` porque un perfil de
/// Bluetooth tiene 2 Mbps y uno de Ethernet 1 000: en enteros habría que elegir unidad y mentir en
/// uno de los dos extremos.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct InterfazDelNodo {
    /// Qué clase de enlace es.
    pub clase: ClaseDeInterfaz,
    /// Nombre que le da el sistema operativo (`"Loopback Pseudo-Interface 1"`, `"Wi-Fi"`, `"eth0"`).
    pub nombre_de_sistema: String,
    /// Ancho de banda de bajada en bytes por segundo.
    pub bytes_por_segundo: f64,
    /// Latencia mediana en milisegundos.
    pub latencia_p50_ms: f64,
    /// Latencia del percentil 95 en milisegundos.
    pub latencia_p95_ms: f64,
    /// Energía estimada por token generado, en julios.
    pub energia_por_token_j: f64,
    /// De dónde salen los números de arriba.
    pub procedencia: Procedencia,
}

impl InterfazDelNodo {
    /// Una interfaz cuyos números se midieron en esta máquina.
    #[must_use]
    pub fn medida(
        clase: ClaseDeInterfaz,
        nombre_de_sistema: impl Into<String>,
        bytes_por_segundo: f64,
        latencia_p50_ms: f64,
        latencia_p95_ms: f64,
        energia_por_token_j: f64,
    ) -> Self {
        Self {
            clase,
            nombre_de_sistema: nombre_de_sistema.into(),
            bytes_por_segundo,
            latencia_p50_ms,
            latencia_p95_ms,
            energia_por_token_j,
            procedencia: Procedencia::Medida,
        }
    }

    /// Una interfaz con los números del perfil de la Regla 43, **no medidos aquí**.
    ///
    /// El perfil se pasa entero en vez de leerlo de una tabla global para que el llamador tenga que
    /// escribir de dónde lo saca. Una tabla escondida acaba siendo una tabla que nadie actualiza.
    #[must_use]
    pub fn de_perfil(
        clase: ClaseDeInterfaz,
        nombre_de_sistema: impl Into<String>,
        perfil: &PerfilDeTransporte,
    ) -> Self {
        Self {
            clase,
            nombre_de_sistema: nombre_de_sistema.into(),
            bytes_por_segundo: perfil.bytes_por_segundo,
            latencia_p50_ms: perfil.latencia_p50_ms,
            latencia_p95_ms: perfil.latencia_p95_ms,
            energia_por_token_j: perfil.energia_por_token_j,
            procedencia: Procedencia::Perfil,
        }
    }

    /// ¿Cumple los cuatro números la forma que el contrato exige?
    ///
    /// Se valida a mano y no con un `assert` en el constructor porque un `InterfazDelNodo` puede
    /// llegar **deserializado** de otro nodo: el constructor no se ejecuta en ese camino.
    #[must_use]
    pub fn es_coherente(&self) -> bool {
        self.latencia_p50_ms.is_finite()
            && self.latencia_p95_ms.is_finite()
            && self.bytes_por_segundo.is_finite()
            && self.energia_por_token_j.is_finite()
            && self.latencia_p50_ms >= 0.0
            && self.bytes_por_segundo > 0.0
            && self.energia_por_token_j >= 0.0
            // El p95 no puede ser menor que el p50: es el mismo conjunto de muestras.
            && self.latencia_p95_ms >= self.latencia_p50_ms
    }
}

/// Perfil realista de un medio, de los que fija la Regla 43.
///
/// Los números son de la especificación del medio y de la literatura, **no de una medición en este
/// equipo**. Van aquí, y no en un JSON suelto, para que un cambio de perfil se vea en el diff y
/// obligue a decir por qué.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct PerfilDeTransporte {
    /// Identificador estable (`"wifi"`, `"bluetooth"`, `"ethernet"`, `"movil"`).
    pub nombre: &'static str,
    /// Latencia mediana del medio, en ms.
    pub latencia_p50_ms: f64,
    /// Latencia del percentil 95, en ms.
    pub latencia_p95_ms: f64,
    /// Pérdida de paquetes esperada, en tanto por uno.
    pub perdida: f64,
    /// Ancho de banda en bytes por segundo.
    pub bytes_por_segundo: f64,
    /// Energía por token, en julios.
    pub energia_por_token_j: f64,
}

/// Perfil de WiFi: 5 ms de mediana, 30 de p95, 1 % de pérdida, 100 Mbps.
pub const PERFIL_WIFI: PerfilDeTransporte = PerfilDeTransporte {
    nombre: "wifi",
    latencia_p50_ms: 5.0,
    latencia_p95_ms: 30.0,
    perdida: 0.01,
    bytes_por_segundo: 12_500_000.0,
    energia_por_token_j: 0.5,
};

/// Perfil de Bluetooth: 50 ms de mediana, 200 de p95, 5 % de pérdida, 2 Mbps.
///
/// Es el medio más lento y con más pérdida de los cuatro, y el que menos energía gasta por token.
pub const PERFIL_BLUETOOTH: PerfilDeTransporte = PerfilDeTransporte {
    nombre: "bluetooth",
    latencia_p50_ms: 50.0,
    latencia_p95_ms: 200.0,
    perdida: 0.05,
    bytes_por_segundo: 250_000.0,
    energia_por_token_j: 0.1,
};

/// Perfil de Ethernet: 0,5 ms de mediana, 2 de p95, 0,01 % de pérdida, 1 Gbps.
pub const PERFIL_ETHERNET: PerfilDeTransporte = PerfilDeTransporte {
    nombre: "ethernet",
    latencia_p50_ms: 0.5,
    latencia_p95_ms: 2.0,
    perdida: 0.0001,
    bytes_por_segundo: 125_000_000.0,
    energia_por_token_j: 1.0,
};

/// Perfil de móvil 4G: 50 ms de mediana, 150 de p95, 2 % de pérdida, 20 Mbps.
pub const PERFIL_MOVIL: PerfilDeTransporte = PerfilDeTransporte {
    nombre: "movil",
    latencia_p50_ms: 50.0,
    latencia_p95_ms: 150.0,
    perdida: 0.02,
    bytes_por_segundo: 2_500_000.0,
    energia_por_token_j: 2.0,
};

/// Lo que un nodo declara sobre sus interfaces.
///
/// No es una lista suelta: lleva el recuento por clase y la respuesta a «¿cuántas son ciudadanas de
/// primera?», que es lo que la métrica de capacidad pregunta. Calcularlo aquí evita que cada
/// herramienta lo cuente a su manera y dé un número distinto.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct InterfacesDelNodo {
    /// Las interfaces detectadas o declaradas, en cualquier orden.
    pub interfaces: Vec<InterfazDelNodo>,
}

impl InterfacesDelNodo {
    /// Construye el conjunto a partir de las interfaces.
    #[must_use]
    pub fn new(interfaces: Vec<InterfazDelNodo>) -> Self {
        Self { interfaces }
    }

    /// Las clases presentes, sin repetir y en el orden de [`ClaseDeInterfaz::TODAS`].
    #[must_use]
    pub fn clases_presentes(&self) -> Vec<ClaseDeInterfaz> {
        ClaseDeInterfaz::TODAS
            .into_iter()
            .filter(|clase| self.interfaces.iter().any(|i| i.clase == *clase))
            .collect()
    }

    /// Cuántas de las cinco clases están presentes.
    #[must_use]
    pub fn cuantas_presentes(&self) -> usize {
        self.clases_presentes().len()
    }

    /// Las que faltan. Es la lista que un documento de carencias tiene que publicar.
    #[must_use]
    pub fn clases_ausentes(&self) -> Vec<ClaseDeInterfaz> {
        ClaseDeInterfaz::TODAS
            .into_iter()
            .filter(|clase| !self.interfaces.iter().any(|i| i.clase == *clase))
            .collect()
    }

    /// La interfaz de una clase, si hay más de una: la de menor latencia p50.
    ///
    /// Menor latencia y no «la primera» porque un equipo puede tener dos adaptadores WiFi y el que
    /// interesa es el bueno. Con una sola, devuelve esa.
    #[must_use]
    pub fn por_clase(&self, clase: ClaseDeInterfaz) -> Option<&InterfazDelNodo> {
        self.interfaces
            .iter()
            .filter(|i| i.clase == clase)
            .min_by(|a, b| {
                a.latencia_p50_ms
                    .partial_cmp(&b.latencia_p50_ms)
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
    }

    /// ¿Todas las interfaces declaran números con forma válida?
    #[must_use]
    pub fn es_coherente(&self) -> bool {
        !self.interfaces.is_empty() && self.interfaces.iter().all(InterfazDelNodo::es_coherente)
    }

    /// Cuántas de las presentes tienen sus números **medidos** y no de perfil.
    ///
    /// Es la cifra que separa «tengo cinco transportes» de «tengo cinco transportes y sé cuánto
    /// tardan de verdad». Sin ella, un nodo con cuatro perfiles copiados de la literatura
    /// parecería más completo que uno con dos medidos.
    #[must_use]
    pub fn cuantas_medidas(&self) -> usize {
        self.interfaces
            .iter()
            .map(|i| i.clase)
            .collect::<std::collections::BTreeSet<_>>()
            .into_iter()
            .filter(|clase| {
                self.por_clase(*clase)
                    .is_some_and(|i| i.procedencia.es_medida())
            })
            .count()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn localhost() -> InterfazDelNodo {
        InterfazDelNodo::medida(
            ClaseDeInterfaz::Loopback,
            "lo",
            12_500_000.0,
            0.05,
            0.12,
            0.9,
        )
    }

    #[test]
    fn las_cinco_clases_se_publican_en_orden_estable() {
        // El orden lo consume la documentación y la métrica; cambiarlo sin querer movería cifras.
        let nombres: Vec<&str> = ClaseDeInterfaz::TODAS.iter().map(|c| c.nombre()).collect();
        assert_eq!(
            nombres,
            vec!["loopback", "ethernet", "wifi", "bluetooth", "movil"]
        );
    }

    #[test]
    fn una_interfaz_medida_se_puede_presentar_como_medida_y_un_perfil_no() {
        let medida = localhost();
        assert!(medida.procedencia.es_medida());
        assert_eq!(medida.procedencia.etiqueta(), "medida");

        let wifi = InterfazDelNodo::de_perfil(ClaseDeInterfaz::Wifi, "Wi-Fi", &PERFIL_WIFI);
        assert!(!wifi.procedencia.es_medida());
        assert_eq!(wifi.procedencia.etiqueta(), "perfil");
        // Y el número del perfil es el del perfil, no uno inventado por el camino.
        assert!((wifi.latencia_p50_ms - 5.0).abs() < f64::EPSILON);
    }

    #[test]
    fn un_p95_menor_que_el_p50_es_incoherente() {
        // Es el mismo conjunto de muestras: si el p95 baja del p50, alguien cruzó los campos.
        let rota = InterfazDelNodo {
            clase: ClaseDeInterfaz::Ethernet,
            nombre_de_sistema: "eth0".into(),
            bytes_por_segundo: 1.0e8,
            latencia_p50_ms: 30.0,
            latencia_p95_ms: 5.0,
            energia_por_token_j: 1.0,
            procedencia: Procedencia::Medida,
        };
        assert!(!rota.es_coherente());
    }

    #[test]
    fn una_latencia_no_finita_es_incoherente() {
        // Un NaN atraviesa cualquier comparacion sin fallar; hay que rechazarlo explicitamente.
        let rota = InterfazDelNodo {
            clase: ClaseDeInterfaz::Wifi,
            nombre_de_sistema: "wlan0".into(),
            bytes_por_segundo: 1.0e6,
            latencia_p50_ms: f64::NAN,
            latencia_p95_ms: f64::NAN,
            energia_por_token_j: 0.5,
            procedencia: Procedencia::Perfil,
        };
        assert!(!rota.es_coherente());
    }

    #[test]
    fn el_conjunto_cuenta_presentes_ausentes_y_medidas_por_separado() {
        let conjunto = InterfacesDelNodo::new(vec![
            localhost(),
            InterfazDelNodo::medida(ClaseDeInterfaz::Ethernet, "eth0", 1.0e8, 0.4, 1.8, 1.0),
            InterfazDelNodo::de_perfil(ClaseDeInterfaz::Wifi, "Wi-Fi", &PERFIL_WIFI),
        ]);

        assert_eq!(conjunto.cuantas_presentes(), 3);
        assert_eq!(
            conjunto.clases_ausentes(),
            vec![ClaseDeInterfaz::Bluetooth, ClaseDeInterfaz::Movil]
        );
        // Tres presentes, pero solo dos con números medidos: el WiFi es de perfil.
        assert_eq!(conjunto.cuantas_medidas(), 2);
        assert!(conjunto.es_coherente());
    }

    #[test]
    fn con_dos_adaptadores_de_la_misma_clase_gana_el_de_menor_latencia() {
        let conjunto = InterfacesDelNodo::new(vec![
            InterfazDelNodo::de_perfil(ClaseDeInterfaz::Wifi, "wlan-vieja", &PERFIL_WIFI),
            InterfazDelNodo::medida(ClaseDeInterfaz::Wifi, "wlan-buena", 1.0e7, 1.5, 4.0, 0.4),
        ]);
        let elegida = conjunto.por_clase(ClaseDeInterfaz::Wifi).expect("hay WiFi");
        assert_eq!(elegida.nombre_de_sistema, "wlan-buena");
    }

    #[test]
    fn un_conjunto_vacio_no_es_coherente() {
        assert!(!InterfacesDelNodo::default().es_coherente());
        assert_eq!(InterfacesDelNodo::default().cuantas_presentes(), 0);
    }

    #[test]
    fn el_json_dice_la_procedencia_y_sobrevive_el_viaje() {
        // El campo tiene que estar en el JSON: si se pierde al serializar, el receptor no puede
        // distinguir un perfil de una medición y la Regla 10 queda sin defensa.
        let conjunto = InterfacesDelNodo::new(vec![
            localhost(),
            InterfazDelNodo::de_perfil(ClaseDeInterfaz::Bluetooth, "hci0", &PERFIL_BLUETOOTH),
        ]);
        let json = serde_json::to_string(&conjunto).expect("serializa");
        assert!(json.contains("\"procedencia\":\"medida\""), "{json}");
        assert!(json.contains("\"procedencia\":\"perfil\""), "{json}");
        let vuelta: InterfacesDelNodo = serde_json::from_str(&json).expect("deserializa");
        assert_eq!(vuelta, conjunto);
        assert_eq!(vuelta.cuantas_medidas(), 1);
    }

    #[test]
    fn los_cuatro_perfiles_son_los_que_declara_la_regla_43() {
        // Si alguien cambia un perfil, este test obliga a decirlo en el diff.
        assert!((PERFIL_WIFI.latencia_p50_ms - 5.0).abs() < f64::EPSILON);
        assert!((PERFIL_WIFI.perdida - 0.01).abs() < f64::EPSILON);
        assert!((PERFIL_BLUETOOTH.perdida - 0.05).abs() < f64::EPSILON);
        assert!((PERFIL_ETHERNET.perdida - 0.0001).abs() < f64::EPSILON);
        assert!((PERFIL_MOVIL.latencia_p95_ms - 150.0).abs() < f64::EPSILON);
        // El orden de energía es el que justifica un router consciente de energía (T66).
        // Va en bloques `const` porque `clippy::assertions_on_constants` rechaza la forma suelta: la
        // comparacion se resuelve en compilacion, que es justo lo que se quiere de una tabla fija.
        const {
            assert!(PERFIL_BLUETOOTH.energia_por_token_j < PERFIL_WIFI.energia_por_token_j);
        }
        const {
            assert!(PERFIL_WIFI.energia_por_token_j < PERFIL_ETHERNET.energia_por_token_j);
        }
        const {
            assert!(PERFIL_ETHERNET.energia_por_token_j < PERFIL_MOVIL.energia_por_token_j);
        }
    }
}
