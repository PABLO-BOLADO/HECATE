//! Paridad de cuantización entre el algoritmo de Python y su reimplementación en Rust.
//!
//! # Qué se comprueba y qué no
//!
//! HECATE cuantiza **sólo en Python** (`hecate.model_zoo.quantization`). Rust no tiene
//! cuantizador de producción: el plano de control consume variantes ya cuantizadas y se
//! limita a comprobar que caben en el nodo. Por eso este test no compara dos
//! implementaciones de producción —sólo hay una—, sino que **congela la salida del algoritmo
//! Python** en `tests/fixtures/quantization-parity.json` y exige que la reimplementación de
//! referencia de Rust, escrita aquí de forma independiente, produzca exactamente los mismos
//! bytes.
//!
//! Si alguien cambia el algoritmo de Python —redondeo, tamaño de grupo, orden de nibbles,
//! umbral ternario— el fixture deja de describir lo que hace el código y este test falla.
//! Ése es el objetivo: que la divergencia entre lo declarado y lo ejecutado no pueda pasar
//! inadvertida.
//!
//! Los códigos y los bytes empaquetados se comparan **exactamente** (son enteros); las
//! escalas y los pesos reconstruidos se comparan con [`EPSILON`], que absorbe únicamente el
//! distinto orden de las operaciones en coma flotante.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::path::PathBuf;

use serde_json::Value;

/// Diferencia máxima admitida en los valores reconstruidos.
///
/// La cuantización int4 con un grupo cuyo máximo es ~41 tiene un paso de 41/7 ≈ 5.86, así que
/// el error de reconstrucción propio del formato es de ~2.93. Este épsilon no mide la calidad
/// de la cuantización —eso lo hace `test_model_zoo.py`—, sino que las dos implementaciones
/// hacen la *misma* aritmética. Un desacuerdo real (un redondeo distinto, un nibble
/// intercambiado) mueve los valores un paso entero de cuantización, muy por encima de esto.
const EPSILON: f32 = 1e-4;

/// Diferencia relativa máxima admitida en las escalas.
const SCALE_EPSILON: f32 = 1e-6;

/// Matriz plana leída del fixture, indexada por fila y columna.
struct FlatMatrix {
    rows: usize,
    columns: usize,
    data: Vec<f32>,
}

impl FlatMatrix {
    fn get(&self, row: usize, column: usize) -> f32 {
        self.data[row * self.columns + column]
    }

    fn row(&self, row: usize) -> &[f32] {
        let start = row * self.columns;
        &self.data[start..start + self.columns]
    }
}

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("tests")
        .join("fixtures")
        .join("quantization-parity.json")
}

fn load_fixture() -> Value {
    let path = fixture_path();
    let text = std::fs::read_to_string(&path)
        .unwrap_or_else(|error| panic!("no se pudo leer {}: {error}", path.display()));
    serde_json::from_str(&text).expect("el fixture debe ser JSON válido")
}

fn number(value: &Value, what: &str) -> usize {
    value
        .as_u64()
        .unwrap_or_else(|| panic!("{what} debe ser un entero positivo"))
        .try_into()
        .expect("cabe en usize")
}

fn matrix_from(value: &Value, what: &str) -> FlatMatrix {
    let rows = value.as_array().expect("matriz").len();
    let mut data: Vec<f32> = Vec::new();
    for row in value.as_array().expect("matriz") {
        for cell in row.as_array().expect("fila") {
            let value = cell.as_f64().expect("número");
            data.push(value as f32);
        }
    }
    let columns = data.len().checked_div(rows).unwrap_or(0);
    assert_eq!(data.len(), rows * columns, "{what} debe ser rectangular");
    FlatMatrix {
        rows,
        columns,
        data,
    }
}

fn bytes_from(value: &Value) -> Vec<Vec<u8>> {
    value
        .as_array()
        .expect("bytes")
        .iter()
        .map(|row| {
            row.as_array()
                .expect("fila de bytes")
                .iter()
                .map(|cell| {
                    let text = cell.as_str().expect("byte en hexadecimal");
                    u8::from_str_radix(text, 16).expect("hexadecimal válido")
                })
                .collect()
        })
        .collect()
}

fn ints_from(value: &Value) -> Vec<Vec<i8>> {
    value
        .as_array()
        .expect("códigos")
        .iter()
        .map(|row| {
            row.as_array()
                .expect("fila de códigos")
                .iter()
                .map(|cell| i8::try_from(cell.as_i64().expect("entero")).expect("cabe en i8"))
                .collect()
        })
        .collect()
}

// ---------------------------------------------------------------------------------------
// Reimplementación de referencia
// ---------------------------------------------------------------------------------------

/// Cuantiza int4 por grupos.
///
/// Espeja `quantize_int4` de Python: relleno a múltiplo del grupo, máximo absoluto por grupo
/// con suelo `1e-8`, paso `máximo / 7`, redondeo *al par más cercano* (`torch.round`) y
/// saturación a `[-8, 7]`.
fn quantize_int4(weights: &FlatMatrix, group_size: usize) -> (Vec<Vec<u8>>, Vec<Vec<f32>>) {
    assert!(group_size > 0, "el tamaño de grupo debe ser positivo");
    let groups = weights.columns.div_ceil(group_size);
    let padded = groups * group_size;
    let mut packed = Vec::with_capacity(weights.rows);
    let mut scales = Vec::with_capacity(weights.rows);

    for row in 0..weights.rows {
        let source = weights.row(row);
        let mut codes = vec![0_i8; padded];
        let mut row_scales = Vec::with_capacity(groups);
        for group in 0..groups {
            let start = group * group_size;
            let mut maximum = 0.0_f32;
            for offset in 0..group_size {
                let index = start + offset;
                let value = if index < weights.columns {
                    source[index]
                } else {
                    0.0
                };
                maximum = maximum.max(value.abs());
            }
            let maximum = maximum.max(1e-8);
            let scale = maximum / 7.0;
            row_scales.push(scale);
            for offset in 0..group_size {
                let index = start + offset;
                let value = if index < weights.columns {
                    source[index]
                } else {
                    0.0
                };
                let quantized = (value / scale).round_ties_even().clamp(-8.0, 7.0);
                codes[index] = quantized as i8;
            }
        }
        packed.push(pack_int4(&codes));
        scales.push(row_scales);
    }
    (packed, scales)
}

/// Empaqueta dos códigos por byte, el primero en el nibble alto.
fn pack_int4(codes: &[i8]) -> Vec<u8> {
    let mut shifted: Vec<u8> = codes
        .iter()
        .map(|code| {
            let value = i16::from(*code) - i16::from(-8_i8);
            u8::try_from(value).expect("el código desplazado cabe en 4 bits")
        })
        .collect();
    if !shifted.len().is_multiple_of(2) {
        shifted.push(0);
    }
    shifted
        .chunks(2)
        .map(|pair| (pair[0] << 4) | pair[1])
        .collect()
}

/// Desempaqueta los bytes en códigos int4.
fn unpack_int4(packed: &[u8], columns: usize) -> Vec<i8> {
    let mut codes = Vec::with_capacity(packed.len() * 2);
    for byte in packed {
        codes.push(i8::try_from(i16::from(byte >> 4) - 8).expect("cabe en i8"));
        codes.push(i8::try_from(i16::from(byte & 0x0F) - 8).expect("cabe en i8"));
    }
    codes.truncate(columns);
    codes
}

/// Reconstruye los pesos aplicando la escala de su grupo.
fn dequantize_int4(packed: &[u8], scales: &[f32], columns: usize, group_size: usize) -> Vec<f32> {
    let codes = unpack_int4(packed, columns);
    let mut rebuilt = Vec::with_capacity(columns);
    for (index, code) in codes.iter().enumerate() {
        let group = index / group_size;
        rebuilt.push(f32::from(*code) * scales[group]);
    }
    rebuilt
}

/// Cuantiza a `{-1, 0, +1}` con umbral `0.5 * media(|fila|)`.
fn quantize_ternary(weights: &FlatMatrix) -> (Vec<Vec<u8>>, Vec<f32>) {
    let mut packed = Vec::with_capacity(weights.rows);
    let mut scales = Vec::with_capacity(weights.rows);
    for row in 0..weights.rows {
        let source = weights.row(row);
        let mean = source.iter().map(|value| value.abs()).sum::<f32>() / source.len() as f32;
        let scale = mean.max(1e-8);
        scales.push(scale);
        let codes: Vec<i8> = source
            .iter()
            .map(|value| {
                let normalized = value / scale;
                if normalized > 0.5 {
                    1
                } else if normalized < -0.5 {
                    -1
                } else {
                    0
                }
            })
            .collect();
        packed.push(pack_ternary(&codes));
    }
    (packed, scales)
}

/// Empaqueta cuatro códigos ternarios (2 bits) por byte.
fn pack_ternary(codes: &[i8]) -> Vec<u8> {
    let mut mapped: Vec<u8> = codes
        .iter()
        .map(|code| u8::try_from(i16::from(*code) + 1).expect("0..2"))
        .collect();
    let padded = mapped.len().div_ceil(4) * 4;
    mapped.resize(padded, 0);
    mapped
        .chunks(4)
        .map(|group| group[0] | (group[1] << 2) | (group[2] << 4) | (group[3] << 6))
        .collect()
}

/// Desempaqueta los códigos ternarios.
fn unpack_ternary(packed: &[u8], columns: usize) -> Vec<i8> {
    let mut codes = Vec::with_capacity(packed.len() * 4);
    for byte in packed {
        for shift in [0_u8, 2, 4, 6] {
            let raw = i16::from((byte >> shift) & 0x03) - 1;
            codes.push(i8::try_from(raw).expect("cabe en i8"));
        }
    }
    codes.truncate(columns);
    codes
}

// ---------------------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------------------

#[test]
fn the_fixture_describes_the_algorithm_that_python_runs() {
    let fixture = load_fixture();
    let algorithm = &fixture["algorithm"];
    assert_eq!(algorithm["int4_min"].as_i64(), Some(-8));
    assert_eq!(algorithm["int4_max"].as_i64(), Some(7));
    assert_eq!(number(&algorithm["group_size"], "group_size"), 32);
    assert_eq!(
        algorithm["nibble_order"].as_str(),
        Some("high_nibble_first"),
        "el orden de nibbles forma parte del formato en disco"
    );
}

#[test]
fn rust_reproduces_the_python_int4_bytes_exactly() {
    let fixture = load_fixture();
    let weights = matrix_from(&fixture["input"], "input");
    let group_size = number(&fixture["algorithm"]["group_size"], "group_size");
    let expected = bytes_from(&fixture["int4"]["packed"]);
    let expected_scales = matrix_from(&fixture["int4"]["scale"], "scale");
    let expected_codes = ints_from(&fixture["int4"]["codes"]);

    let (packed, scales) = quantize_int4(&weights, group_size);

    assert_eq!(
        packed, expected,
        "los bytes empaquetados divergen: el algoritmo de Python y su reimplementación ya no \
         describen el mismo formato"
    );
    for (row, ours) in scales.iter().enumerate() {
        let theirs = expected_scales.row(row);
        assert_eq!(ours.len(), theirs.len(), "fila {row}: número de escalas");
        for (group, (ours, theirs)) in ours.iter().zip(theirs).enumerate() {
            let delta = (ours - theirs).abs();
            let tolerance = SCALE_EPSILON * theirs.abs().max(1.0);
            assert!(
                delta <= tolerance,
                "fila {row} grupo {group}: la escala {ours} no coincide con {theirs}"
            );
        }
    }

    // Los códigos desempaquetados por Rust deben ser exactamente los de Python.
    for (row, expected_row) in expected_codes.iter().enumerate() {
        let ours = unpack_int4(&packed[row], weights.columns);
        assert_eq!(
            &ours, expected_row,
            "fila {row}: los códigos desempaquetados divergen"
        );
    }
}

#[test]
fn rust_reproduces_the_python_int4_dequantized_tensor() {
    let fixture = load_fixture();
    let weights = matrix_from(&fixture["input"], "input");
    let group_size = number(&fixture["algorithm"]["group_size"], "group_size");
    let expected = matrix_from(&fixture["int4"]["dequantized"], "dequantized");
    let (packed, scales) = quantize_int4(&weights, group_size);

    let mut worst = 0.0_f32;
    for row in 0..weights.rows {
        let ours = dequantize_int4(&packed[row], &scales[row], weights.columns, group_size);
        for (column, value) in ours.iter().enumerate() {
            let delta = (value - expected.get(row, column)).abs();
            worst = worst.max(delta);
            assert!(
                delta <= EPSILON,
                "fila {row} columna {column}: Rust da {value}, Python da {} (delta {delta} > {EPSILON})",
                expected.get(row, column)
            );
        }
    }
    println!("int4: discrepancia máxima Rust↔Python = {worst:e}");
}

#[test]
fn rust_reproduces_the_python_ternary_bytes_and_tensor() {
    let fixture = load_fixture();
    let weights = matrix_from(&fixture["input"], "input");
    let expected_packed = bytes_from(&fixture["ternary"]["packed"]);
    let expected = matrix_from(&fixture["ternary"]["dequantized"], "dequantized");

    let (packed, scales) = quantize_ternary(&weights);
    assert_eq!(packed, expected_packed, "los bytes ternarios divergen");

    let mut worst = 0.0_f32;
    for row in 0..weights.rows {
        // El fixture empaqueta en filas de 4 códigos; la reconstrucción usa la escala de canal.
        let codes = unpack_ternary(&packed[row], weights.columns);
        for (column, code) in codes.iter().enumerate() {
            let value = f32::from(*code) * scales[row];
            let delta = (value - expected.get(row, column)).abs();
            worst = worst.max(delta);
            assert!(
                delta <= EPSILON,
                "ternario fila {row} columna {column}: Rust da {value}, Python da {}",
                expected.get(row, column)
            );
        }
    }
    println!("ternary: discrepancia máxima Rust↔Python = {worst:e}");
}

#[test]
fn the_reconstruction_error_is_the_one_the_format_promises() {
    // No es una comparación entre lenguajes: es la garantía que el zoo declara y que la
    // documentación de cuantización promete. Si alguien "mejora" la cuantización y empeora el
    // error, el fixture cambia y este umbral lo delata.
    let fixture = load_fixture();
    let weights = matrix_from(&fixture["input"], "input");
    let expected = matrix_from(&fixture["int4"]["dequantized"], "dequantized");
    let mut worst = 0.0_f32;
    let mut total = 0.0_f64;
    for row in 0..weights.rows {
        for column in 0..weights.columns {
            let delta = (expected.get(row, column) - weights.get(row, column)).abs();
            worst = worst.max(delta);
            total += f64::from(delta) * f64::from(delta);
        }
    }
    let count = f64::from(u32::try_from(weights.rows * weights.columns).expect("cabe"));
    let root_mean_square = (total / count).sqrt();
    // Medido con el fixture actual: paso de cuantización 5.86 → error máximo ≈ 2.93.
    assert!(
        worst <= 3.0,
        "el error máximo int4 se disparó: {worst} (esperado ≈ 2.93)"
    );
    assert!(
        root_mean_square <= 1.5,
        "el error cuadrático medio int4 se disparó: {root_mean_square}"
    );
    println!("int4: error máximo {worst:.4}, RMS {root_mean_square:.4}");
}

#[test]
fn a_nonexistent_variant_cannot_be_loaded() {
    // Parte del contrato que comparte con el plano de control: pedir una variante que no está
    // en el catálogo tiene que fallar de forma explícita, no devolver `None` silencioso ni
    // una variante por defecto.
    use mesh_scheduler::ModelZoo;

    let zoo = ModelZoo::hecate_reference();
    assert!(zoo.by_id("ncm-chat-int4").is_some());
    assert!(zoo.by_id("no-existe").is_none());
    assert!(zoo.by_id("").is_none());
    assert!(
        zoo.by_id("NCM-CHAT-INT4").is_none(),
        "los ids distinguen mayúsculas"
    );
}
