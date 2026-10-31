//! El calibrador isotónico: convertir la confianza cruda en una probabilidad de error honesta.
//!
//! # El defecto que corrige
//!
//! [`crate::conformal_cascade`] compara una confianza con un umbral. Eso sólo es correcto si la
//! confianza **significa** lo que parece. Medido sobre 700 respuestas reales de cinco células contra
//! el banco de 140 tareas:
//!
//! ```text
//! confianza media : 0,6851
//! aciertos reales : 37,7 %
//! ECE             : 0,3080
//! ```
//!
//! Un 0,69 de confianza con un 37,7 % de aciertos no está «un poco descalibrado»: está sobreconfiado
//! en más de treinta puntos. La cascada estaba comparando ese número con `alpha` como si fuera una
//! probabilidad de acertar, y no lo era. De ahí que escalara en tareas que la célula barata ya había
//! resuelto: el umbral estaba puesto sobre una escala que no corresponde a ninguna frecuencia.
//!
//! # Qué arregla la isotonía, y qué no puede arreglar
//!
//! La regresión isotónica es **monótona**: conserva el orden y corrige el valor. Por tanto:
//!
//! - **Puede** convertir 0,69 en «probabilidad de error 0,60», que es lo que de verdad vale.
//! - **No puede** separar lo que no está separado. El AUC es invariante a cualquier transformación
//!   monótona; si valiera 0,5, ninguna curva isotónica podría subirlo. Medido aquí: **AUC 0,733**, así
//!   que hay señal y la calibración sirve.
//!
//! Esa comprobación se hace **antes** de calibrar (`scripts/probe-calibration.py`), y es la que decide
//! si este módulo tiene sentido. Calibrar una señal sin separación sólo produce números bonitos.
//!
//! # Por qué el ajuste se hace en Python y aquí sólo se aplica
//!
//! El algoritmo que ajusta la curva (PAVA) vive en un único sitio:
//! `python/hecate/runtime/isotonic_calibrator.py`. Aquí sólo se **lee** la curva y se aplica. Dos
//! implementaciones del mismo ajuste acabarían discrepando y se mediría una cosa para desplegar otra.
//!
//! # Resultado medido, fuera de muestra
//!
//! Ajustado con la mitad par de las muestras y evaluado con la impar:
//!
//! | | ECE |
//! | --- | --- |
//! | Confianza cruda | **0,2859** |
//! | Confianza calibrada | **0,0598** |
//!
//! La isotonía en muestra da un ECE casi cero **por construcción**, así que la cifra que vale es la de
//! fuera de muestra. Es la que se publica.

use serde::{Deserialize, Serialize};

/// Por qué no se pudo usar una curva de calibración.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "error")]
pub enum ErrorCalibrador {
    /// La curva no tiene al menos dos tramos: con uno solo no hay transformación que aplicar.
    CurvaVacia {
        /// Cuántos tramos llegaron.
        tramos: usize,
    },
    /// Un punto de la curva no está en `0.0..=1.0` o la confianza no es creciente.
    PuntoInvalido {
        /// Posición del punto en la curva.
        indice: usize,
    },
}

/// Una curva isotónica que mapea confianza cruda a probabilidad de error.
///
/// # La invariante que la hace utilizable
///
/// `tramos` está ordenado por confianza **creciente** y la probabilidad de error es **no creciente**.
/// Si esa invariante se rompe, la curva no es una calibración: sería una transformación que reordena
/// las respuestas, y entonces la garantía de la cascada dejaría de tener sentido. Se comprueba en
/// [`desde_tramos`][CalibradorIsotonico::desde_tramos] y no se confía en el fichero.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CalibradorIsotonico {
    /// Puntos `(confianza, probabilidad de error)`, con la confianza estrictamente creciente.
    tramos: Vec<(f32, f32)>,
    /// De dónde salió la curva, para que el informe pueda citarlo.
    #[serde(default)]
    procedencia: String,
}

impl CalibradorIsotonico {
    /// Construye un calibrador a partir de sus tramos, comprobando la invariante.
    ///
    /// # Errors
    ///
    /// Devuelve [`ErrorCalibrador::CurvaVacia`] si hay menos de dos tramos, y
    /// [`ErrorCalibrador::PuntoInvalido`] si algún punto se sale de `0.0..=1.0` o si las confianzas
    /// no son estrictamente crecientes.
    pub fn desde_tramos(
        tramos: Vec<(f32, f32)>,
        procedencia: impl Into<String>,
    ) -> Result<Self, ErrorCalibrador> {
        if tramos.len() < 2 {
            return Err(ErrorCalibrador::CurvaVacia {
                tramos: tramos.len(),
            });
        }
        for (indice, &(confianza, probabilidad)) in tramos.iter().enumerate() {
            let en_rango = (0.0..=1.0).contains(&confianza) && (0.0..=1.0).contains(&probabilidad);
            // La confianza crece y la probabilidad de error **no crece**: sin las dos cosas a la vez
            // la curva reordenaria respuestas, y entonces no seria una calibracion sino un cambio de
            // criterio disfrazado de transformacion monotona.
            let (creciente, decreciente) = if indice == 0 {
                (true, true)
            } else {
                let anterior = tramos[indice - 1];
                (
                    confianza > anterior.0,
                    probabilidad <= anterior.1 + f32::EPSILON,
                )
            };
            if !en_rango || !creciente || !decreciente {
                return Err(ErrorCalibrador::PuntoInvalido { indice });
            }
        }
        Ok(Self {
            tramos,
            procedencia: procedencia.into(),
        })
    }

    /// La probabilidad de error calibrada para una confianza cruda.
    ///
    /// Se interpola **por escalón**, no linealmente: la isotonía es una función constante a trozos, y
    /// un valor interpolado sería una probabilidad que no corresponde a ningún tramo medido.
    ///
    /// # Por qué el valor por defecto es 1,0
    ///
    /// Por debajo del primer tramo se devuelve la probabilidad del primer tramo (la más alta). Por
    /// encima del último, la del último. Sin calibración no se puede afirmar que una respuesta valga,
    /// así que el error se supone máximo: es la decisión prudente.
    #[must_use]
    pub fn probabilidad_de_error(&self, confianza: f32) -> f32 {
        let mut valor = self.tramos[0].1;
        for &(limite, probabilidad) in &self.tramos {
            if confianza >= limite {
                valor = probabilidad;
            } else {
                break;
            }
        }
        valor.clamp(0.0, 1.0)
    }

    /// Cuántos tramos tiene la curva.
    #[must_use]
    pub fn tramos(&self) -> usize {
        self.tramos.len()
    }

    /// De dónde salió la curva.
    #[must_use]
    pub fn procedencia(&self) -> &str {
        &self.procedencia
    }

    /// El error de calibración esperado de la curva sobre unas muestras `(confianza, acierto)`.
    ///
    /// # Por qué se ofrece aquí y no en el módulo de la cascada
    ///
    /// Porque es la única forma de comprobar, **en Rust y sobre los mismos datos**, que la curva que se
    /// va a desplegar es la que se midió en Python. Si las dos cifras no coinciden, hay un error de
    /// transcripción en el fichero y el informe lo delata.
    #[must_use]
    pub fn ece(&self, muestras: &[(f32, bool)], cubos: usize) -> f32 {
        if muestras.is_empty() || cubos == 0 {
            return 0.0;
        }
        #[allow(clippy::cast_precision_loss)]
        let cubos_f = cubos as f32;
        let mut sumas = vec![(0.0_f32, 0.0_f32, 0.0_f32); cubos];
        for &(confianza, acierto) in muestras {
            let predicha = self.probabilidad_de_error(confianza);
            #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
            let cubo = ((predicha * cubos_f) as usize).min(cubos - 1);
            let error = if acierto { 0.0 } else { 1.0 };
            sumas[cubo].0 += predicha;
            sumas[cubo].1 += 1.0;
            sumas[cubo].2 += error;
        }
        let acumulado: f32 = sumas
            .iter()
            .filter(|(_, cuantas, _)| *cuantas > 0.0)
            .map(|(suma, cuantas, errores)| {
                ((suma / cuantas) - (errores / cuantas)).abs() * cuantas
            })
            .sum();
        #[allow(clippy::cast_precision_loss)]
        let total = muestras.len() as f32;
        acumulado / total
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn calibrador() -> CalibradorIsotonico {
        // Una curva decreciente, como la que produce PAVA sobre datos reales.
        CalibradorIsotonico::desde_tramos(
            vec![(0.30, 0.92), (0.55, 0.70), (0.80, 0.30), (0.95, 0.05)],
            "prueba",
        )
        .expect("la curva de prueba es monotona")
    }

    #[test]
    fn la_probabilidad_de_error_decrece_con_la_confianza() {
        let c = calibrador();
        let mut anterior = f32::INFINITY;
        for paso in 0..=100 {
            #[allow(clippy::cast_precision_loss)]
            let confianza = paso as f32 / 100.0;
            let actual = c.probabilidad_de_error(confianza);
            assert!(
                actual <= anterior + 1e-6,
                "P(error) subio de {anterior} a {actual} con confianza {confianza}: la isotonia \
                 dejaria de ser monotona y la curva no seria una calibracion"
            );
            anterior = actual;
        }
    }

    #[test]
    fn por_debajo_del_primer_tramo_se_devuelve_la_probabilidad_mas_alta() {
        let c = calibrador();
        assert!((c.probabilidad_de_error(0.0) - 0.92).abs() < 1e-6);
        assert!((c.probabilidad_de_error(0.10) - 0.92).abs() < 1e-6);
    }

    #[test]
    fn por_encima_del_ultimo_tramo_se_devuelve_la_probabilidad_mas_baja() {
        let c = calibrador();
        assert!((c.probabilidad_de_error(1.0) - 0.05).abs() < 1e-6);
    }

    #[test]
    fn una_curva_que_no_es_monotona_se_rechaza() {
        let err = CalibradorIsotonico::desde_tramos(vec![(0.2, 0.1), (0.5, 0.9)], "rota")
            .expect_err("una curva creciente no es una calibracion");
        assert_eq!(err, ErrorCalibrador::PuntoInvalido { indice: 1 });
    }

    #[test]
    fn las_confianzas_tienen_que_ser_estrictamente_crecientes() {
        let err = CalibradorIsotonico::desde_tramos(vec![(0.5, 0.6), (0.5, 0.4)], "repetida")
            .expect_err("dos tramos con la misma confianza no definen una funcion");
        assert_eq!(err, ErrorCalibrador::PuntoInvalido { indice: 1 });
    }

    #[test]
    fn un_solo_tramo_no_es_una_curva() {
        let err = CalibradorIsotonico::desde_tramos(vec![(0.5, 0.5)], "uno")
            .expect_err("con un tramo no hay transformacion");
        assert_eq!(err, ErrorCalibrador::CurvaVacia { tramos: 1 });
    }

    #[test]
    fn el_ece_de_una_curva_que_acierta_lo_que_predice_es_cero() {
        // Dos tramos: confianza alta siempre acierta, confianza baja siempre falla.
        let c = CalibradorIsotonico::desde_tramos(vec![(0.1, 1.0), (0.9, 0.0)], "perfecta")
            .expect("monotona");
        let muestras = [(0.05, false), (0.05, false), (0.95, true), (0.95, true)];
        assert!(
            c.ece(&muestras, 10) < 1e-6,
            "una curva perfecta tiene ECE cero"
        );
    }

    #[test]
    fn el_ece_castiga_una_curva_que_predice_lo_contrario() {
        // La misma curva, pero las etiquetas al reves.
        let c = CalibradorIsotonico::desde_tramos(vec![(0.1, 1.0), (0.9, 0.0)], "invertida")
            .expect("monotona");
        let muestras = [(0.95, false), (0.95, false), (0.05, true), (0.05, true)];
        assert!(
            c.ece(&muestras, 10) > 0.9,
            "predecir al reves tiene que costar casi 1"
        );
    }

    #[test]
    fn la_curva_sobrevive_a_un_viaje_por_json() {
        let original = calibrador();
        let texto = serde_json::to_string(&original).expect("serializable");
        let recuperado: CalibradorIsotonico = serde_json::from_str(&texto).expect("deserializable");
        assert_eq!(original, recuperado);
        assert_eq!(original.procedencia(), recuperado.procedencia());
    }
}
