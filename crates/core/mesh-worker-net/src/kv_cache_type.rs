//! Qué tipo de caché KV usa el motor de una célula, y cuánta memoria ahorra.
//!
//! # Las dos palancas del encargo que no existen, verificadas
//!
//! El ticket 7/8 pedía añadir `--mla` y `--fp8` a `WorkerConfig` y pasarlas a
//! `backend/llama_cpp.rs` y `backend/vllm.rs`. Ninguna de las tres cosas tiene sentido aquí, y se
//! comprobó antes de escribir código:
//!
//! 1. **`--mla` no existe como opción de motor.** *Multi-head Latent Attention* es una
//!    **arquitectura del modelo** (DeepSeek V2/V3), no un interruptor: o el `.gguf` la trae o no la
//!    trae. `llama-server --help` no la menciona en ninguna forma.
//! 2. **`--fp8` no existe en este build de `llama.cpp`.** Los tipos de caché KV que acepta son
//!    `f32, f16, bf16, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1`. FP8 sí existe en `vLLM`
//!    (`--kv-cache-dtype fp8`) pero exige GPUs Hopper o Ada, y aquí **no hay ninguna**.
//! 3. **Los backends del repositorio son clientes HTTP**, no lanzadores de procesos:
//!    `LlamaCpp::new(url, timeout)` y `Vllm::new(url, timeout)` construyen un cliente contra un
//!    servidor que ya está corriendo. No hay ningún sitio donde poner argumentos de línea de
//!    comandos porque el nodo no arranca el motor.
//!
//! # Lo que sí existe, y es la misma palanca
//!
//! `llama.cpp` permite **cuantizar el caché KV** con `--cache-type-k` y `--cache-type-v`. Es el
//! mismo ahorro que busca FP8 —menos bytes por token guardado— con tipos que el motor soporta hoy.
//! Un caché `q8_0` ocupa la mitad que `f16` y un `q4_0` alrededor de un tercio, así que **la misma
//! VRAM admite dos o tres veces más contexto**.
//!
//! El nodo no pasa la opción al motor: la **declara**. Quien arranca el servidor la elige, y el nodo
//! publica qué eligió para que el plano de control sepa cuánto contexto cabe en esa célula.
//!
//! # Qué combinación hace, y qué propiedad aparece
//!
//! Aislado, el tipo de caché es un detalle de configuración del motor. Aislado, el compresor de
//! contexto del prompt 47 calcula un presupuesto de términos para la célula receptora. Juntos
//! permiten algo que ninguno sabe: **el presupuesto de contexto depende de la VRAM efectiva, y la
//! VRAM efectiva depende del tipo de caché**. Una célula con `q8_0` puede recibir el doble de
//! contexto por el mismo precio, y el tejido lo aprovecha sin cambiar de forma.

use serde::{Deserialize, Serialize};

/// Tipo de caché KV del motor de una célula.
///
/// Los valores son los que `llama.cpp` acepta en `--cache-type-k`/`--cache-type-v`; se declaran aquí
/// sólo los que tienen un ahorro medible o son el valor por omisión. `f32` y `bf16` se omiten
/// a propósito: `f32` gasta el doble que `f16` sin ganar precisión utilizable, y `bf16` ahorra lo
/// mismo que `f16` con menos soporte.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum KvCacheType {
    /// El motor decide. Es el comportamiento de antes de declarar nada.
    #[default]
    Auto,
    /// Media precisión, 2 bytes por elemento. Es el valor por omisión de `llama.cpp`.
    F16,
    /// Cuantización de 8 bits con escala por bloque: ~1,06 bytes por elemento.
    Q8_0,
    /// Cuantización de 4 bits con escala por bloque: ~0,56 bytes por elemento.
    Q4_0,
}

impl KvCacheType {
    /// Nombre con el que se pasa al motor en `--cache-type-k`.
    ///
    /// `Auto` devuelve `None` porque no hay nada que pasar: es la ausencia de la opción.
    #[must_use]
    pub const fn nombre(self) -> Option<&'static str> {
        match self {
            Self::Auto => None,
            Self::F16 => Some("f16"),
            Self::Q8_0 => Some("q8_0"),
            Self::Q4_0 => Some("q4_0"),
        }
    }

    /// Bytes aproximados por elemento del caché, contando la escala por bloque.
    ///
    /// `Auto` se cuenta como `f16` porque es lo que el motor usa si nadie dice lo contrario:
    /// suponer otra cosa haría que el plano de control creyera tener más VRAM de la que tiene.
    #[must_use]
    pub const fn bytes_por_elemento(self) -> f32 {
        match self {
            Self::Auto | Self::F16 => 2.0,
            Self::Q8_0 => 1.0625,
            Self::Q4_0 => 0.5625,
        }
    }

    /// Fracción de memoria que se ahorra frente a `f16`, entre 0 y 1.
    #[must_use]
    pub fn ahorro(self) -> f32 {
        (2.0 - self.bytes_por_elemento()) / 2.0
    }

    /// Factor por el que se multiplica el contexto que cabe en la misma VRAM.
    ///
    /// Es el inverso del peso relativo: con `q8_0` cabe `2 / 1,0625 = 1,88` veces más contexto. Se
    /// acota a `1.0` como mínimo porque un tipo que gastara más que `f16` no da contexto extra, y
    /// devolver un factor menor que uno haría que el presupuesto encogiera por declarar el tipo.
    #[must_use]
    pub fn factor_de_contexto(self) -> f32 {
        (2.0 / self.bytes_por_elemento()).max(1.0)
    }

    /// Contexto efectivo en tokens para un presupuesto de bytes.
    ///
    /// El cálculo es lineal a propósito: `tokens = bytes_disponibles / (bytes_por_elemento *
    /// bytes_por_token_y_capa)`. Un modelo concreto tiene un tamaño de capa que el nodo no conoce,
    /// así que la cuenta parte del contexto que ya cabe con `f16` y lo escala por el ahorro.
    #[must_use]
    pub fn contexto_efectivo(self, base_f16: u64) -> u64 {
        let escalado = (base_f16 as f64 * f64::from(self.factor_de_contexto())).round();
        (escalado as u64).max(base_f16)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn auto_no_pasa_ninguna_opcion_al_motor() {
        // `Auto` es la ausencia de la opción: pasar `--cache-type-k auto` romperia el arranque,
        // porque `auto` no esta entre los valores aceptados.
        assert_eq!(KvCacheType::Auto.nombre(), None);
    }

    #[test]
    fn los_nombres_son_los_que_acepta_llama_cpp() {
        // Verificado contra `llama-server --help`: f16, q8_0 y q4_0 estan en la lista.
        assert_eq!(KvCacheType::F16.nombre(), Some("f16"));
        assert_eq!(KvCacheType::Q8_0.nombre(), Some("q8_0"));
        assert_eq!(KvCacheType::Q4_0.nombre(), Some("q4_0"));
    }

    #[test]
    fn auto_cuenta_como_f16_porque_es_lo_que_hace_el_motor() {
        assert!((KvCacheType::Auto.bytes_por_elemento() - 2.0).abs() < f32::EPSILON);
        assert!(KvCacheType::Auto.ahorro() < f32::EPSILON);
    }

    #[test]
    fn q8_ahorra_casi_la_mitad() {
        let ahorro = KvCacheType::Q8_0.ahorro();
        assert!((0.45..0.48).contains(&ahorro), "ahorro {ahorro}");
    }

    #[test]
    fn q4_ahorra_casi_tres_cuartos() {
        let ahorro = KvCacheType::Q4_0.ahorro();
        assert!((0.70..0.73).contains(&ahorro), "ahorro {ahorro}");
    }

    #[test]
    fn el_factor_de_contexto_es_el_inverso_del_peso() {
        assert!((KvCacheType::F16.factor_de_contexto() - 1.0).abs() < 0.001);
        assert!((KvCacheType::Q8_0.factor_de_contexto() - 1.882).abs() < 0.01);
        assert!((KvCacheType::Q4_0.factor_de_contexto() - 3.556).abs() < 0.01);
    }

    #[test]
    fn ningun_tipo_da_menos_contexto_que_f16() {
        // Un factor menor que uno haria que declarar el tipo ENCOGIESE el presupuesto, que es
        // absurdo: declarar como estas nunca puede darte menos de lo que ya tenias.
        for tipo in [
            KvCacheType::Auto,
            KvCacheType::F16,
            KvCacheType::Q8_0,
            KvCacheType::Q4_0,
        ] {
            assert!(tipo.factor_de_contexto() >= 1.0);
        }
    }

    #[test]
    fn el_contexto_efectivo_escala_con_el_ahorro() {
        let base = 4096;
        assert_eq!(KvCacheType::F16.contexto_efectivo(base), base);
        let q8 = KvCacheType::Q8_0.contexto_efectivo(base);
        let q4 = KvCacheType::Q4_0.contexto_efectivo(base);
        assert!(q8 > base, "q8 {q8} deberia superar {base}");
        assert!(q4 > q8, "q4 {q4} deberia superar q8 {q8}");
    }

    #[test]
    fn sin_contexto_base_no_hay_nada_que_escalar() {
        assert_eq!(KvCacheType::Q4_0.contexto_efectivo(0), 0);
    }

    #[test]
    fn el_contexto_efectivo_no_baja_del_base() {
        // Un numero menor que el base haria que el tejido recortara contexto por declarar un tipo
        // que ahorra: la direccion contraria a la que se busca.
        for tipo in [KvCacheType::Q8_0, KvCacheType::Q4_0] {
            assert!(tipo.contexto_efectivo(4096) >= 4096);
        }
    }

    #[test]
    fn el_valor_por_omision_es_auto() {
        assert_eq!(KvCacheType::default(), KvCacheType::Auto);
    }
}
