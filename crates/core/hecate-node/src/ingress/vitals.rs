//! What a cell says of its own health and of the tissue's: the health of each cell, the
//! topology, the quality the registry is given, and the metrics of this node and of its peers.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed.

use super::{
    BTreeMap, Endpoint, INGRESS_PORT_KEY, IngressState, METRICS_PATH, MUESTRAS_DE_LATENCIA,
    PEER_METRICS_TIMEOUT, PoliticaDeOrden, futures_join_all, get, warn,
};

impl IngressState {
    /// Publica la salud medida de esta célula.
    ///
    /// La llama el bucle del guardián del host, que es quien ya muestrea el sistema. Sin llamarla
    /// nunca, `/health` publica [`mesh_orchestrator::CellHealth::sana`], que es el estado de una
    /// célula recién arrancada: no se inventa una degradación que nadie ha medido.
    pub fn publicar_salud(&self, salud: mesh_orchestrator::CellHealth) {
        if let Ok(mut actual) = self.cell_health.lock() {
            *actual = salud;
        }
    }

    /// La salud que se está publicando. Para `/health` y para el informe.
    #[must_use]
    pub fn salud_de_celula(&self) -> mesh_orchestrator::CellHealth {
        *self
            .cell_health
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    /// Construye la topología del tejido con lo que este nodo sabe de sus pares.
    ///
    /// # Qué se puede y qué no
    ///
    /// Se construyen **células y cobertura**: el registro dice qué nodos existen y `peer_skills` qué
    /// skill declaró cada uno. Eso basta para saber quién es irremplazable y qué skills tienen
    /// respaldo.
    ///
    /// **No se construyen aristas.** El anuncio de gossip no lleva vecinos, y recibir uno prueba que
    /// el emisor pudo alcanzarnos, no que nosotros podamos alcanzarle. Inferir la arista inversa
    /// produciría un mapa del tejido que no corresponde a la red; ver
    /// [`mesh_orchestrator::tissue_topology`].
    #[must_use]
    pub fn topologia_del_tejido(&self) -> mesh_orchestrator::TissueTopology {
        let por_par = self
            .peer_skills
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        let por_modelo = self
            .skills
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();

        let mut anuncios: Vec<mesh_orchestrator::AnuncioDeCelula> = Vec::new();
        let nodos = self.registry.snapshot().unwrap_or_default();
        for nodo in nodos.iter().filter(|nodo| nodo.node_id != self.node_id) {
            let mut declaradas = BTreeMap::new();
            // Un par anunciado sin skill propia hereda la del modelo, igual que hace el handle del
            // router: si aquí se usara otro criterio, `/health` diría una cobertura y el router
            // usaría otra.
            for modelo in &nodo.local_models {
                if let Some(skill) = por_par
                    .get(&nodo.node_id)
                    .or_else(|| por_modelo.get(modelo))
                {
                    declaradas.insert(modelo.clone(), skill.as_str().to_owned());
                }
            }
            let alcance = nodo
                .capacities
                .get(INGRESS_PORT_KEY)
                .copied()
                .filter(|puerto| *puerto > 0.0)
                .map_or(0, |puerto| puerto as u16);
            anuncios.push(mesh_orchestrator::AnuncioDeCelula::desde_partes(
                &nodo.node_id,
                nodo.local_models.clone(),
                declaradas,
                alcance,
            ));
        }

        // La propia célula también cuenta para la cobertura: un tejido de un solo nodo tiene que poder
        // decir que sus skills no tienen respaldo, que es justo la información que hace falta.
        let mut propias = BTreeMap::new();
        for (modelo, skill) in &por_modelo {
            propias.insert(modelo.clone(), skill.as_str().to_owned());
        }
        anuncios.push(mesh_orchestrator::AnuncioDeCelula::desde_partes(
            self.node_id(),
            vec![self.model().to_owned()],
            propias,
            1,
        ));

        mesh_orchestrator::TissueTopology::desde_anuncios(&anuncios)
    }

    /// Calidad ajustada de un par **corregida por la salud de esta célula**.
    ///
    /// # Qué multiplica y qué no, y por qué
    ///
    /// Multiplica la calidad por `P(servir)`, que es lo que
    /// [`mesh_orchestrator::CellHealth::health_score`] declara ser: la probabilidad de atender sin
    /// degradarse. **No** multiplica por un índice de «lo bien que está el nodo», porque un nodo
    /// caliente da respuestas igual de buenas *si llegan*.
    ///
    /// # Por qué sólo corrige lo local
    ///
    /// Los pares remotos publican su propia salud y el enrutado entre nodos la recibe por gossip,
    /// que es un cambio de contrato. Corregir aquí la calidad de un par remoto con la salud **de
    /// este** nodo sería restar mérito al vecino por culpa propia, que es peor que no corregir nada.
    #[must_use]
    pub fn calidad_ajustada_por_salud(&self, peer: &str) -> Option<f64> {
        self.reliability
            .calidad_ajustada_de(peer)
            .map(|calidad| calidad * f64::from(self.salud_de_celula().factor_de_calidad()))
    }

    /// Calidad de un par **filtrada por el umbral conformal**, si la cascada está configurada.
    ///
    /// # Por qué esto es la activación y no un módulo más
    ///
    /// `CascadaConformal`, `CascadaCalibrada` y `CascadaClopperPearson` existen desde la `v3.6.2`
    /// y **nunca entraron en el camino de la petición**: `docs/benchmarks/conformal-cascade.md:219`
    /// lo dice con todas las letras («No está conectado al camino de datos»). Este método es la
    /// conexión. Con `cascade_conformal = None` el comportamiento es exactamente el de antes; con
    /// `Some(alpha)` un par cuya calidad no supera el umbral calibrado **no entra en el registro**,
    /// y el router escala al siguiente. Eso es el *deferral* del paper, aplicado donde HECATE puede
    /// aplicarlo.
    ///
    /// # La salvaguarda que el paper no necesita y este repositorio sí
    ///
    /// Si el umbral deja **cero** células aceptables, el filtro **no se aplica**. Un conjunto de
    /// predicción vacío es un resultado legítimo en el paper —significa «no sé»—, pero aquí
    /// significa un enjambre sin a quién escalar, y eso no es prudencia: es una caída. Se detectó
    /// midiendo: con cuatro células de calidad parecida y `alpha = 0,30` el umbral las descartaba a
    /// todas, porque las calidades **relativas** se concentran alrededor de 1,0 y el cuantil cae por
    /// encima. El test `el_filtro_conformal_no_vacia_el_enjambre` lo fija.
    ///
    /// # Qué NO hace
    ///
    /// No cambia el orden dentro de los aceptados: ordenar sigue siendo trabajo de
    /// `calidad_ajustada_por_salud`. El conformal **filtra**, no ordena. Mezclar las dos cosas haría
    /// imposible saber cuál de las dos movió una métrica, que es el defecto que este repositorio ya
    /// documentó en el ticket 5 del prompt 62.
    #[must_use]
    pub fn calidad_para_el_registro(&self, peer: &str) -> Option<f64> {
        // La política de orden se aplica **antes** del filtro: son dos decisiones distintas y el
        // orden en que se toman no es indiferente. Filtrar con una cifra y ordenar con otra sería
        // el defecto de las dos escalas que este fichero ya documentó.
        let calidad = match self.routing_policy {
            PoliticaDeOrden::Odar => self.calidad_ajustada_por_salud(peer)?,
            // Thompson no se corrige por salud: la muestra ya lleva la incertidumbre dentro, y
            // multiplicarla por `P(servir)` convertiría dos fuentes de varianza en una sola cifra
            // sin forma de separarlas al diagnosticar.
            PoliticaDeOrden::Thompson => self.reliability.calidad_muestreada_de(peer)?,
        };
        let Some(alpha) = self.cascade_conformal else {
            return Some(calidad);
        };
        let Some(umbral) = self.reliability.umbral_conformal(alpha) else {
            return Some(calidad);
        };
        // Salvaguarda: un filtro que vacía el enjambre no es un filtro, es una caída.
        if self.reliability.aceptables_sobre(umbral) == 0 {
            return Some(calidad);
        }
        // La calidad ajustada y el umbral viven en la misma escala (calidad relativa), así que la
        // comparación es legítima. Mezclar escalas —un 2,0 relativo contra un 0,6 absoluto— es el
        // error que el comentario de `build_registry` ya avisa de no cometer.
        if calidad >= f64::from(umbral) {
            return Some(calidad);
        }
        None
    }

    /// El umbral calibrado y cuántas células lo superan ahora mismo.
    ///
    /// Sin esta cifra, un operador no puede distinguir «el filtro no hizo nada» de «el filtro dejó
    /// fuera a todas», que son el mismo síntoma en la respuesta y dos diagnósticos opuestos.
    #[must_use]
    pub fn celulas_aceptables(&self) -> Option<(f32, usize)> {
        let alpha = self.cascade_conformal?;
        let umbral = self.reliability.umbral_conformal(alpha)?;
        Some((umbral, self.reliability.aceptables_sobre(umbral)))
    }

    /// Pares apartados ahora mismo, con sus fallos consecutivos. Para `/health`.
    #[must_use]
    pub fn peers_degraded(&self) -> BTreeMap<String, u32> {
        self.reliability.degradados()
    }

    /// La foto de **este** nodo, con la forma que publica `GET /v1/metrics`.
    ///
    /// Vive en un método y no dentro de `dispatch` por un motivo concreto: el agregado tiene que
    /// publicar exactamente lo mismo de cada par que publica de sí mismo. Si las dos formas se
    /// escribieran por separado, el día que se añada una cifra a una y no a la otra, el agregado
    /// mentiría en la mitad de sus filas y nadie lo vería.
    #[must_use]
    pub fn metricas_propias(&self) -> serde_json::Value {
        let relativas = self.reliability.calidades_relativas();
        #[allow(clippy::cast_precision_loss)]
        let calidad_media = if relativas.is_empty() {
            None
        } else {
            let suma: f32 = relativas.values().sum();
            Some(suma / relativas.len() as f32)
        };
        // Desviacion media de la calidad entre pares. Es la cifra que dice si el router tiene
        // margen para elegir: con todos los pares igual de buenos, ordenar no aporta nada, y sin
        // esta cifra no habia forma de saberlo desde fuera.
        #[allow(clippy::cast_precision_loss)]
        let calidad_sigma = if relativas.is_empty() {
            None
        } else {
            let desviaciones: Vec<f64> = relativas
                .keys()
                .filter_map(|peer| self.reliability.posterior_de(peer))
                .map(|posterior| posterior.sigma)
                .collect();
            if desviaciones.is_empty() {
                None
            } else {
                let suma: f64 = desviaciones.iter().sum();
                Some(suma / desviaciones.len() as f64)
            }
        };
        serde_json::json!({
            "node": self.node_id,
            "requests_total": self.metricas.peticiones(),
            "requests_failed": self.metricas.fallidas(),
            // p50/p95/p99 sobre las últimas `MUESTRAS_DE_LATENCIA` peticiones. `null` cuando no
            // hay muestras: un cero fingiría una latencia que nadie ha medido.
            "requests_duration_ms": {
                "p50": self.metricas.percentil_ms(0.50),
                "p95": self.metricas.percentil_ms(0.95),
                "p99": self.metricas.percentil_ms(0.99),
            },
            "peers_alive": self.peers_with_ingress().len(),
            "peers_degraded": self.peers_degraded().len(),
            // El filtro conformal, si está encendido: `null` cuando no se configuró, y si no el
            // umbral calibrado con las observaciones presentes y cuántas células lo superan.
            // Las dos cifras juntas son la única forma de distinguir «no filtró nada» de «dejó
            // fuera a todas», que en la respuesta se ven igual y son diagnósticos opuestos.
            "cascade_conformal": self.celulas_aceptables(),
            // La politica de orden con la que se decide, publicada para que un operador pueda
            // distinguir "ordena igual que siempre" de "esta muestreando" sin leer el arranque.
            "routing_policy": self.routing_policy.to_string(),
            // La relativa al prompt, que es la que ordena; la absoluta vive en `/health`.
            "quality_score_avg": calidad_media,
            // Incertidumbre media (sigma) de esa misma calidad. `null` cuando no hay medidas.
            "quality_sigma_avg": calidad_sigma,
            "in_flight": self.in_flight_len(),
            "window_samples": MUESTRAS_DE_LATENCIA,
        })
    }

    /// La foto del enjambre: este nodo y todos sus pares, en paralelo.
    ///
    /// # Qué agrega y qué no
    ///
    /// El `summary` **suma contadores y no promedia percentiles**. Sumar p50 de diez nodos daría un
    /// número que no es el p50 de nadie: lo que se publica del conjunto es el máximo de cada
    /// percentil, que responde a la pregunta que se hace de verdad —«¿cuál es la peor latencia que
    /// está sufriendo alguien?»—. La media se evita a propósito por la misma razón por la que se
    /// evita en `/v1/metrics`.
    ///
    /// # Los pares que no contestan
    ///
    /// Se marcan `unreachable: true` con el motivo, se cuentan en
    /// [`Self::peers_metrics_unreachable`] y **no** abortan el agregado: la mitad del valor de esta
    /// ruta es que sigue contestando cuando algo está mal, y abortar al primer par muerto la
    /// convertiría en inútil justo entonces.
    pub async fn metricas_agregadas(&self) -> serde_json::Value {
        let propias = self.metricas_propias();
        let pares = self.peers_with_ingress();
        // En paralelo y con plazo por par: en serie, diez pares con uno muerto costarían 2 s cada
        // uno y el agregado tardaría veinte segundos en decir lo que ya sabía.
        let consultas = pares.into_iter().map(|(node_id, base)| async move {
            let resultado = Self::metricas_de_un_par(&base).await;
            (node_id, resultado)
        });
        let respuestas = futures_join_all(consultas).await;
        let mut por_par = serde_json::Map::new();
        let mut inalcanzables: Vec<String> = Vec::new();
        for (node_id, resultado) in respuestas {
            match resultado {
                Ok(valor) => {
                    por_par.insert(node_id, valor);
                }
                Err(motivo) => {
                    inalcanzables.push(node_id.clone());
                    por_par.insert(
                        node_id,
                        serde_json::json!({ "unreachable": true, "reason": motivo }),
                    );
                }
            }
        }
        if !inalcanzables.is_empty() {
            // El contador vive en el estado para que `/health` lo publique sin que nadie tenga que
            // consultar el agregado: un operador que mira `/health` tiene que enterarse de que su
            // foto del enjambre está incompleta.
            self.peers_metrics_unreachable.fetch_add(
                u64::try_from(inalcanzables.len()).unwrap_or(u64::MAX),
                std::sync::atomic::Ordering::Relaxed,
            );
            warn!(
                peers = ?inalcanzables,
                "el agregado de métricas no pudo leer a algunos pares"
            );
        }

        // Resumen: sumas de contadores y **máximos** de percentiles, no medias.
        let mut total_requests = propias["requests_total"].as_u64().unwrap_or(0);
        let mut total_failed = propias["requests_failed"].as_u64().unwrap_or(0);
        let mut p50_max = propias["requests_duration_ms"]["p50"].as_u64();
        let mut p95_max = propias["requests_duration_ms"]["p95"].as_u64();
        let mut p99_max = propias["requests_duration_ms"]["p99"].as_u64();
        let mut in_flight_total = propias["in_flight"].as_u64().unwrap_or(0);
        for valor in por_par.values() {
            if valor["unreachable"].as_bool() == Some(true) {
                continue;
            }
            total_requests += valor["requests_total"].as_u64().unwrap_or(0);
            total_failed += valor["requests_failed"].as_u64().unwrap_or(0);
            in_flight_total += valor["in_flight"].as_u64().unwrap_or(0);
            for (destino, origen) in [
                (&mut p50_max, valor["requests_duration_ms"]["p50"].as_u64()),
                (&mut p95_max, valor["requests_duration_ms"]["p95"].as_u64()),
                (&mut p99_max, valor["requests_duration_ms"]["p99"].as_u64()),
            ] {
                if let Some(nuevo) = origen {
                    *destino = Some(destino.map_or(nuevo, |actual| actual.max(nuevo)));
                }
            }
        }

        serde_json::json!({
            "self": propias,
            "peers": por_par,
            "summary": {
                "nodes": 1 + por_par.len() - inalcanzables.len(),
                "unreachable": inalcanzables,
                "total_requests": total_requests,
                "total_failed": total_failed,
                // Máximo del enjambre, no media: ver el `//!` de este método.
                "p50_worst": p50_max,
                "p95_worst": p95_max,
                "p99_worst": p99_max,
                "in_flight_total": in_flight_total,
            },
        })
    }

    /// Pide `GET /v1/metrics` al ingress de un par.
    pub(super) async fn metricas_de_un_par(base: &str) -> Result<serde_json::Value, String> {
        let endpoint = Endpoint::parse(&format!("{base}{METRICS_PATH}"))
            .map_err(|error| format!("URL inválida: {error}"))?;
        match get(&endpoint, PEER_METRICS_TIMEOUT).await {
            Ok(response) if response.status < 400 => serde_json::from_str(&response.body)
                .map_err(|error| format!("respuesta ilegible: {error}")),
            Ok(response) => Err(format!("respondió {}", response.status)),
            Err(error) => Err(error.to_string()),
        }
    }

    /// Cuántas veces el agregado no pudo leer a un par, sumando todas sus llamadas.
    ///
    /// Es acumulativo y no un gauge: un par que falló una vez y ahora contesta sigue siendo
    /// información —dice que hubo un bache— y un gauge lo borraría.
    #[must_use]
    pub fn peers_metrics_unreachable(&self) -> u64 {
        self.peers_metrics_unreachable
            .load(std::sync::atomic::Ordering::Relaxed)
    }
}
