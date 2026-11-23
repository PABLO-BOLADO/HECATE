//! Reintentar una tarea en otra célula cuando la elegida deja de responder.
//!
//! # El problema, y el que **no** resuelve
//!
//! Hay dos formas de que una célula no atienda una tarea, y sólo una se puede arreglar aquí:
//!
//! | | Qué es | ¿Se arregla con código? |
//! | --- | --- | --- |
//! | **cae** | el proceso murió, el par no contesta, se pasó del plazo | **sí**: reintentar en otra |
//! | **no existe** | la capacidad se retiró del tejido | **no**: hay que añadir células |
//!
//! Medido en `docs/audit/redundancy-coverage.md`: **cinco de las seis células del banco son
//! esenciales** — resuelven al menos una tarea que ninguna otra resuelve. Eso significa que este
//! módulo **no puede** subir la redundancia a 6/6: las siete tareas que sólo resuelve `llama-3.2-3b`
//! seguirán sin repuesto cuando esa célula no esté, y ninguna política las recupera porque la
//! respuesta no existe en el tejido.
//!
//! Lo que sí consigue es que **una caída temporal no se convierta en un fallo de servicio**. Es una
//! diferencia real y modesta, y se declara como tal en vez de anunciarla como redundancia completa.
//!
//! # Por qué reutiliza la política y no la reimplementa
//!
//! `encontrar_alternativa` **quita** las células descartadas y vuelve a llamar a
//! [`repartir_con_politica`]. No hay una segunda regla de reparto: hay la misma, mirando un tejido más
//! pequeño. Escribir aquí un criterio propio habría creado la séptima pieza de routing que el encargo
//! prohíbe, y además dos formas de elegir que acabarían discrepando.

use std::collections::BTreeSet;

use mesh_router::expert_profile::CelulaPerfilada;
use mesh_router::{Eleccion, PoliticaDeReparto, Requisitos, UtilityConfig, repartir_con_politica};

/// Cuántos fallos consecutivos hacen falta para declarar una célula caída.
///
/// # Por qué tres y no uno
///
/// Un fallo aislado es lo normal en una red: un paquete perdido, un par reiniciando. Declarar la
/// célula caída al primer fallo la retiraría del tejido por un parpadeo y el organismo se quedaría sin
/// sus mejores células a la primera racha. Con tres, un fallo aislado se reintenta y una caída real se
/// detecta en tres peticiones, que es lo que cuesta no tenerla.
pub const FALLOS_PARA_CAIDA: u32 = 3;

/// Por qué no se encontró alternativa.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SinAlternativa {
    /// Todas las células que cumplían los requisitos estaban descartadas.
    TodasDescartadas {
        /// Cuántas se descartaron.
        cuantas: usize,
    },
    /// Ninguna célula del tejido cumple los requisitos, esté descartada o no.
    NadieCumple,
}

/// Lleva la cuenta de qué células han dejado de responder y encuentra sustituta.
///
/// # Qué guarda y qué no
///
/// Guarda **fallos consecutivos por célula**. Un éxito los pone a cero: una célula que vuelve no
/// arrastra el historial de cuando se cayó, porque si no, un parche de red de hace una hora seguiría
/// penalizándola.
#[derive(Debug, Clone, Default)]
pub struct CellFailover {
    fallos: std::collections::BTreeMap<String, u32>,
}

impl CellFailover {
    /// Un registro vacío: ninguna célula ha fallado.
    #[must_use]
    pub fn nuevo() -> Self {
        Self::default()
    }

    /// Anota un fallo y devuelve cuántos lleva seguidos.
    pub fn registrar_fallo(&mut self, celula: &str) -> u32 {
        let cuenta = self.fallos.entry(celula.to_owned()).or_insert(0);
        *cuenta = cuenta.saturating_add(1);
        *cuenta
    }

    /// Anota un éxito: la célula vuelve a estar sana.
    pub fn registrar_exito(&mut self, celula: &str) {
        self.fallos.remove(celula);
    }

    /// Gives a cell that is down one more chance: it is asked again, and one more failure
    /// puts it down again.
    ///
    /// # Why it exists
    ///
    /// A cell that was down came back only "the first time it answers", and a cell that is
    /// down is not asked: in a tissue of two nodes, the one that was stopped and started
    /// again was never asked again (seen with two real nodes, report 23.13). Whoever learns
    /// that the cell is alive again — it answers its health — calls this. Its failures are
    /// not forgotten: it is left one failure short of down, so a cell that is alive and
    /// still does not answer costs one question and not three.
    ///
    /// Returns whether the cell was down.
    pub fn otra_oportunidad(&mut self, celula: &str) -> bool {
        match self.fallos.get_mut(celula) {
            Some(fallos) if *fallos >= FALLOS_PARA_CAIDA => {
                *fallos = FALLOS_PARA_CAIDA - 1;
                true
            }
            _ => false,
        }
    }

    /// `true` si la célula ha superado el umbral de fallos consecutivos.
    #[must_use]
    pub fn caida(&self, celula: &str) -> bool {
        self.fallos
            .get(celula)
            .is_some_and(|fallos| *fallos >= FALLOS_PARA_CAIDA)
    }

    /// Las células declaradas caídas, en orden.
    #[must_use]
    pub fn caidas(&self) -> BTreeSet<String> {
        self.fallos
            .iter()
            .filter(|(_, fallos)| **fallos >= FALLOS_PARA_CAIDA)
            .map(|(celula, _)| celula.clone())
            .collect()
    }

    /// La siguiente célula que puede atender la tarea, sin contar las descartadas ni las caídas.
    ///
    /// # Qué devuelve
    ///
    /// La elección de la **misma** política de reparto sobre el tejido sin las descartadas ni las
    /// caídas. Si no queda nadie que cumpla, [`SinAlternativa`] dice cuál de las dos cosas pasó, que
    /// son problemas distintos: «todas las que cumplían están descartadas» es un fallo de esta tarea,
    /// y «nadie cumple» es un fallo del tejido entero.
    ///
    /// # Errors
    ///
    /// Ver [`SinAlternativa`].
    pub fn encontrar_alternativa(
        &self,
        requisitos: &Requisitos,
        celulas: &[CelulaPerfilada],
        descartadas: &BTreeSet<String>,
        margen: f32,
        config: &UtilityConfig,
        politica: PoliticaDeReparto,
    ) -> Result<Eleccion, SinAlternativa> {
        let vivas: Vec<CelulaPerfilada> = celulas
            .iter()
            .filter(|celula| !descartadas.contains(&celula.experto_id))
            .filter(|celula| !self.caida(&celula.experto_id))
            .cloned()
            .collect();
        if let Some(eleccion) = repartir_con_politica(requisitos, &vivas, margen, config, politica)
        {
            return Ok(eleccion);
        }
        // Se distingue el motivo: si **con todas** habría habido elección, el problema es que se
        // descartaron demasiadas; si no, es que el tejido no tiene a nadie capaz.
        if repartir_con_politica(requisitos, celulas, margen, config, politica).is_some() {
            Err(SinAlternativa::TodasDescartadas {
                cuantas: descartadas.len(),
            })
        } else {
            Err(SinAlternativa::NadieCumple)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use mesh_router::{Dimension, ExpertProfile};

    /// Célula con las cuatro dimensiones al mismo valor y un coste por latencia.
    fn celula(id: &str, valor: f32, latencia: f64) -> CelulaPerfilada {
        CelulaPerfilada::nueva(
            id,
            id,
            ExpertProfile::nuevo(valor, valor, valor, valor).con_recursos(latencia, 0.0),
        )
    }

    fn requisitos() -> Requisitos {
        Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)])
    }

    #[test]
    fn una_celula_no_se_declara_caida_hasta_el_tercer_fallo() {
        let mut failover = CellFailover::nuevo();
        assert_eq!(failover.registrar_fallo("a"), 1);
        assert!(
            !failover.caida("a"),
            "un fallo aislado es normal en una red"
        );
        assert_eq!(failover.registrar_fallo("a"), 2);
        assert!(!failover.caida("a"));
        assert_eq!(failover.registrar_fallo("a"), 3);
        assert!(failover.caida("a"), "tres seguidos ya no son un parpadeo");
    }

    #[test]
    fn a_cell_that_is_down_and_alive_again_gets_one_more_chance_and_no_more() {
        let mut failover = CellFailover::nuevo();
        assert!(!failover.otra_oportunidad("a"), "a cell that is not down");
        for _ in 0..5 {
            failover.registrar_fallo("a");
        }
        assert!(failover.caida("a"));
        assert!(failover.otra_oportunidad("a"));
        assert!(!failover.caida("a"), "NEVER ASKED AGAIN: it is still down");
        // Alive and still not answering: one question, and it is down again.
        failover.registrar_fallo("a");
        assert!(failover.caida("a"));
        // Alive and answering: it is a cell like the others again.
        assert!(failover.otra_oportunidad("a"));
        failover.registrar_exito("a");
        failover.registrar_fallo("a");
        assert!(!failover.caida("a"));
    }

    #[test]
    fn un_exito_borra_el_historial_de_fallos() {
        let mut failover = CellFailover::nuevo();
        failover.registrar_fallo("a");
        failover.registrar_fallo("a");
        failover.registrar_exito("a");
        assert!(!failover.caida("a"));
        // Y vuelve a hacer falta empezar de cero, no basta un fallo para declararla caída.
        assert_eq!(failover.registrar_fallo("a"), 1);
        assert!(!failover.caida("a"));
    }

    #[test]
    fn sin_caidas_la_alternativa_es_la_que_elige_la_politica() {
        let celulas = vec![celula("barata", 0.50, 100.0), celula("cara", 0.90, 900.0)];
        let failover = CellFailover::nuevo();
        let eleccion = failover
            .encontrar_alternativa(
                &requisitos(),
                &celulas,
                &BTreeSet::new(),
                0.0,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            )
            .expect("hay dos que cumplen");
        assert!(["barata", "cara"].contains(&eleccion.experto_id()));
    }

    #[test]
    fn una_celula_caida_no_se_elige_aunque_sea_la_mejor() {
        let celulas = vec![celula("barata", 0.50, 100.0), celula("cara", 0.90, 900.0)];
        let mut failover = CellFailover::nuevo();
        for _ in 0..FALLOS_PARA_CAIDA {
            failover.registrar_fallo("cara");
        }
        let eleccion = failover
            .encontrar_alternativa(
                &requisitos(),
                &celulas,
                &BTreeSet::new(),
                0.0,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            )
            .expect("la barata sigue viva");
        assert_eq!(
            eleccion.experto_id(),
            "barata",
            "una célula caída no puede seguir siendo la elegida"
        );
    }

    #[test]
    fn se_distingue_todas_descartadas_de_nadie_cumple() {
        let celulas = vec![celula("unica", 0.90, 100.0)];
        let failover = CellFailover::nuevo();

        let mut descartadas = BTreeSet::new();
        descartadas.insert("unica".to_owned());
        assert_eq!(
            failover.encontrar_alternativa(
                &requisitos(),
                &celulas,
                &descartadas,
                0.0,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ),
            Err(SinAlternativa::TodasDescartadas { cuantas: 1 }),
            "con la única célula descartada, el problema es el descarte"
        );

        let ninguna = vec![celula("mala", 0.10, 100.0)];
        assert_eq!(
            failover.encontrar_alternativa(
                &requisitos(),
                &ninguna,
                &BTreeSet::new(),
                0.0,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ),
            Err(SinAlternativa::NadieCumple),
            "si nadie cumple, el problema es el tejido"
        );
    }

    #[test]
    fn caidas_lista_las_que_superaron_el_umbral() {
        let mut failover = CellFailover::nuevo();
        for _ in 0..FALLOS_PARA_CAIDA {
            failover.registrar_fallo("a");
        }
        failover.registrar_fallo("b");
        let caidas = failover.caidas();
        assert_eq!(caidas.len(), 1);
        assert!(caidas.contains("a"));
    }
}
