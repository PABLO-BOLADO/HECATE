//! La salud de una célula: qué puede servir **ahora**, no qué sabe hacer.
//!
//! # El hueco que llena
//!
//! El [`crate::ExpertProfile`] del ticket 2 describe lo que una célula sabe hacer, medido una vez. El
//! [`crate::conformal_cascade`] del ticket 6 decide si su respuesta es fiable. **Ninguno de los dos
//! sabe si la célula está en condiciones de atender**: un nodo con la CPU al 95 %, la VRAM llena o el
//! disipador a 94 °C sigue teniendo el mismo perfil y la misma confianza típica, y sin embargo es una
//! mala elección ahora mismo.
//!
//! # La premisa del encargo, y qué tiene de discutible
//!
//! El ticket 9 pedía «multiply ODAR `mu` by `health_score`». Aplicado tal cual, **confunde dos
//! cosas**:
//!
//! * la **calidad** es lo buena que es la respuesta;
//! * la **salud** es la probabilidad de poder entregarla.
//!
//! Un nodo al 50 % de CPU libre produce respuestas **igual de buenas** que al 0 %; lo que cambia es
//! que tarda más y arriesga no terminar. Multiplicar la calidad por la salud diciendo «sus respuestas
//! valen la mitad» es falso: valen lo mismo, **si llegan**.
//!
//! Lo que sí es correcto es multiplicar por la **probabilidad de servir**, porque la calidad
//! *esperada* de una célula es su calidad por la probabilidad de entregarla:
//!
//! ```text
//! E[calidad] = calidad x P(servir esta peticion sin degradarse)
//! ```
//!
//! Por eso [`CellHealth::factor_de_calidad`] **no** es un índice de salud cualquiera: es la
//! probabilidad declarada de servir, y se documenta como tal. [`CellHealth::factor_de_latencia`]
//! aplica el mismo dato al coste, que es donde la salud tiene su efecto más directo.
//!
//! # Lo que este módulo NO hace
//!
//! **No mide.** Es un registro de medidas, igual que `ExpertProfile`: quien lo rellena es
//! [`CellHealth::desde_host_metrics`] con lo que ya muestrea `mesh_profiler`, o el operador. Un módulo
//! de salud que midiera por su cuenta tendría su propio muestreo, su propio intervalo y su propia
//! deriva, y dos medidas de lo mismo acaban discrepando.

use serde::{Deserialize, Serialize};

pub use mesh_profiler::HostMetrics;

/// Temperatura a partir de la cual la célula empieza a degradarse.
///
/// 85 °C es donde casi todos los SoC y GPU modernos empiezan a bajar frecuencias para no pasar de
/// ~95 °C. No es un umbral de avería: es el de **pérdida de rendimiento**, que es lo que aquí importa.
pub const TEMPERATURA_DEGRADACION_C: f32 = 85.0;

/// Temperatura a partir de la cual la célula se considera no fiable.
///
/// Por encima de 95 °C el *throttling* es severo o el equipo se apaga. Un nodo así no debe recibir
/// trabajo nuevo: no es que rinda menos, es que puede no terminar.
pub const TEMPERATURA_CRITICA_C: f32 = 95.0;

/// Suelo del factor de calidad: una célula al borde **nunca** llega a cero.
///
/// Cero significaría «no la elijas jamás», y con dos células igual de degradadas el router se quedaría
/// sin ninguna. Un suelo de 0,05 la deja como último recurso y mantiene el orden entre células.
pub const SUELO_DEL_FACTOR: f32 = 0.05;

/// La salud instantánea de una célula.
///
/// Los campos opcionales son los que **no siempre se pueden medir**: en una máquina sin GPU no hay
/// VRAM, y en muchos equipos no hay sensor de temperatura accesible. `None` significa «no se mide» y
/// **no penaliza**, porque castigar por un sensor ausente convertiría un portátil sin termómetro en
/// una célula de segunda clase.
#[derive(Debug, Clone, Copy, PartialEq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellHealth {
    /// Carga de CPU del sistema en `[0, 1]`.
    pub cpu_load: f32,
    /// Memoria libre del sistema como fracción de la total, en `[0, 1]`.
    pub ram_free_pct: f32,
    /// VRAM libre como fracción de la total, en `[0, 1]`. `None` si no hay GPU o no se mide.
    pub vram_free_pct: Option<f32>,
    /// Temperatura del componente más caliente en °C. `None` si no hay sensor accesible.
    pub temperature_c: Option<f32>,
    /// Segundos desde que arrancó la célula.
    ///
    /// No entra en [`Self::health_score`] a propósito: un nodo recién arrancado **no está enfermo**,
    /// está frío de caché. Usar la edad como penalización haría que un nodo recién reiniciado
    /// perdiera tráfico justo cuando está más libre. Se publica porque el lavado de caché sí interesa
    /// al compresor de contexto, que decide en otro sitio.
    pub uptime_s: u64,
}

impl CellHealth {
    /// Construye una salud con los cinco datos.
    #[must_use]
    pub const fn nuevo(
        cpu_load: f32,
        ram_free_pct: f32,
        vram_free_pct: Option<f32>,
        temperature_c: Option<f32>,
        uptime_s: u64,
    ) -> Self {
        Self {
            cpu_load,
            ram_free_pct,
            vram_free_pct,
            temperature_c,
            uptime_s,
        }
    }

    /// Una célula perfectamente sana, para los valores por omisión y los tests.
    #[must_use]
    pub const fn sana() -> Self {
        Self {
            cpu_load: 0.0,
            ram_free_pct: 1.0,
            vram_free_pct: Some(1.0),
            temperature_c: Some(45.0),
            uptime_s: 0,
        }
    }

    /// Traduce lo que ya muestrea `mesh_profiler` a una salud de célula.
    ///
    /// **La temperatura y la VRAM quedan en `None`**: `HostMetrics` no las trae, y rellenarlas aquí
    /// con un valor inventado sería exactamente el defecto que el prompt 47 persigue. Quien tenga el
    /// sensor las pone con [`Self::con_sensores`].
    #[must_use]
    pub fn desde_host_metrics(metrics: &HostMetrics, uptime_s: u64) -> Self {
        Self {
            cpu_load: metrics.cpu_utilization.clamp(0.0, 1.0) as f32,
            ram_free_pct: (1.0 - metrics.memory_utilization).clamp(0.0, 1.0) as f32,
            vram_free_pct: None,
            temperature_c: None,
            uptime_s,
        }
    }

    /// Añade los sensores que `HostMetrics` no trae.
    #[must_use]
    pub const fn con_sensores(
        mut self,
        vram_free_pct: Option<f32>,
        temperature_c: Option<f32>,
    ) -> Self {
        self.vram_free_pct = vram_free_pct;
        self.temperature_c = temperature_c;
        self
    }

    /// Cuánto margen le queda por CPU: `1 - carga`.
    #[must_use]
    pub fn margen_de_cpu(&self) -> f32 {
        (1.0 - self.cpu_load).clamp(0.0, 1.0)
    }

    /// Cuánto margen le queda por temperatura, o `1.0` si no hay sensor.
    ///
    /// Es lineal entre [`TEMPERATURA_DEGRADACION_C`] (margen 1) y [`TEMPERATURA_CRITICA_C`]
    /// (margen 0). Por debajo de la primera el margen es 1 y no se premia bajar más: un nodo a 40 °C
    /// no es mejor que uno a 60 °C para efectos de elegir.
    #[must_use]
    pub fn margen_de_temperatura(&self) -> f32 {
        let Some(temperatura) = self.temperature_c else {
            return 1.0;
        };
        if temperatura <= TEMPERATURA_DEGRADACION_C {
            return 1.0;
        }
        let exceso = temperatura - TEMPERATURA_DEGRADACION_C;
        let rango = TEMPERATURA_CRITICA_C - TEMPERATURA_DEGRADACION_C;
        (1.0 - exceso / rango).clamp(0.0, 1.0)
    }

    /// La probabilidad declarada de servir una petición sin degradarse, en `[0, 1]`.
    ///
    /// Es el **mínimo** de los márgenes, no la media. La razón es que la salud no es un promedio de
    /// recursos: una célula con CPU de sobra y la VRAM al 100 % **no puede** servir un modelo que no
    /// cabe, por mucha CPU libre que tenga. El mínimo es el recurso que manda, y promediar escondería
    /// justo el que va a fallar.
    ///
    /// **Es una probabilidad, no una puntuación.** Se usa como `P(servir)` para multiplicar la
    /// calidad esperada; ver [`Self::factor_de_calidad`].
    #[must_use]
    pub fn health_score(&self) -> f32 {
        let mut score = self.margen_de_cpu().min(self.ram_free_pct.clamp(0.0, 1.0));
        if let Some(vram) = self.vram_free_pct {
            score = score.min(vram.clamp(0.0, 1.0));
        }
        score = score.min(self.margen_de_temperatura());
        score.clamp(0.0, 1.0)
    }

    /// Factor por el que se multiplica la calidad esperada de la célula.
    ///
    /// Es [`Self::health_score`] **con suelo**: una célula al borde nunca llega a cero, porque con dos
    /// células igual de degradadas el router se quedaría sin ninguna que elegir. El suelo es
    /// [`SUELO_DEL_FACTOR`] y se declara para que el orden entre células se conserve.
    #[must_use]
    pub fn factor_de_calidad(&self) -> f32 {
        self.health_score().max(SUELO_DEL_FACTOR)
    }

    /// Factor por el que se multiplica la latencia esperada.
    ///
    /// Es el **inverso** del score: una célula al 50 % de salud tarda el doble, no la mitad. Se acota a
    /// `[1, 20]` porque una latencia 20 veces mayor ya es «no la elijas» y un factor mayor sólo
    /// produciría infinitos.
    #[must_use]
    pub fn factor_de_latencia(&self) -> f32 {
        let score = self.health_score().max(SUELO_DEL_FACTOR);
        (1.0 / score).clamp(1.0, 20.0)
    }

    /// `true` si la célula no debe recibir trabajo nuevo.
    ///
    /// El criterio es la temperatura crítica o un score por debajo del suelo útil. **No** incluye un
    /// uptime bajo: un nodo recién arrancado está frío, no enfermo.
    #[must_use]
    pub fn critica(&self) -> bool {
        self.temperature_c
            .is_some_and(|t| t >= TEMPERATURA_CRITICA_C)
            || self.health_score() < SUELO_DEL_FACTOR * 2.0
    }

    /// Por qué la célula está degradada, si lo está. Sirve para el informe de `/health`.
    #[must_use]
    pub fn motivo(&self) -> Option<&'static str> {
        if self
            .temperature_c
            .is_some_and(|t| t >= TEMPERATURA_CRITICA_C)
        {
            return Some("temperatura critica: la celula puede no terminar");
        }
        if self.cpu_load >= 0.90 {
            return Some("cpu saturada");
        }
        if self.ram_free_pct <= 0.10 {
            return Some("memoria casi agotada");
        }
        if self.vram_free_pct.is_some_and(|v| v <= 0.10) {
            return Some("vram casi agotada");
        }
        if self.margen_de_temperatura() < 0.5 {
            return Some("throttling termico");
        }
        None
    }
}

#[cfg(test)]
mod tests;
