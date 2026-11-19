//! What a model file says of its own architecture, and what its context will cost in memory.
//!
//! # Why it exists
//!
//! `up` decided whether a model fitted from the size of its file, with a factor on top. That
//! leaves out the memory the engine reserves for the context, which does not depend on the size
//! of the file: it depends on how many layers the model has, how wide its attention keys are,
//! how many tokens of context it is given and for how many answers at once. Measured on this
//! machine with two models of the same file size (2 GB): one took 2,6 GB with four slots of
//! 4 096 tokens, the other 3,9 GB. The second left the accelerator too full for the next cell,
//! which was started on the processor and ran five times slower.
//!
//! A GGUF file carries the numbers that decide it in its header. This module reads those, and
//! nothing else: no tensor is touched and a file of several gigabytes is read for a few
//! kilobytes.

use std::io::{BufReader, Read, Seek, SeekFrom};
use std::path::Path;

/// What decides the memory of a model's context, as its file states it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Shape {
    /// Transformer blocks.
    pub blocks: u64,
    /// Width of the residual stream.
    pub width: u64,
    /// Attention heads.
    pub heads: u64,
    /// Heads that keep keys and values (fewer than `heads` with grouped-query attention).
    pub heads_kv: u64,
}

/// Bytes of one cached number: the engine keeps keys and values in half precision.
const BYTES_PER_NUMBER: u64 = 2;

impl Shape {
    /// Bytes the engine reserves per token of context: a key and a value per block, each as
    /// wide as the heads that keep them.
    #[must_use]
    pub const fn bytes_per_token(&self) -> u64 {
        if self.heads == 0 {
            return 0;
        }
        2 * self.blocks * (self.width / self.heads * self.heads_kv) * BYTES_PER_NUMBER
    }

    /// GiB reserved for `tokens` of context in each of `slots` answers generated at once.
    #[must_use]
    pub fn context_gib(&self, tokens: u32, slots: u32) -> f64 {
        #[allow(clippy::cast_precision_loss)]
        let bytes = self.bytes_per_token() as f64 * f64::from(tokens) * f64::from(slots);
        bytes / (1024.0 * 1024.0 * 1024.0)
    }
}

/// The longest key or string this reader will hold in memory. A header that states more is
/// not one this reader understands.
const MAX_TEXT: u64 = 1 << 20;

fn number<const N: usize>(reader: &mut impl Read) -> Option<[u8; N]> {
    let mut bytes = [0_u8; N];
    reader.read_exact(&mut bytes).ok()?;
    Some(bytes)
}

fn u32_of(reader: &mut impl Read) -> Option<u32> {
    number::<4>(reader).map(u32::from_le_bytes)
}

fn u64_of(reader: &mut impl Read) -> Option<u64> {
    number::<8>(reader).map(u64::from_le_bytes)
}

fn text(reader: &mut impl Read) -> Option<String> {
    let length = u64_of(reader)?;
    if length > MAX_TEXT {
        return None;
    }
    let mut bytes = vec![0_u8; usize::try_from(length).ok()?];
    reader.read_exact(&mut bytes).ok()?;
    Some(String::from_utf8_lossy(&bytes).into_owned())
}

/// Bytes of a value of a fixed-size type, by its GGUF type number.
const fn fixed_size(kind: u32) -> Option<u64> {
    match kind {
        0 | 1 | 7 => Some(1),
        2 | 3 => Some(2),
        4..=6 => Some(4),
        10..=12 => Some(8),
        _ => None,
    }
}

/// A value of a header: a number this reader can use, or something it passed over.
#[derive(Debug, Clone, Copy)]
enum Value {
    Number(u64),
    Other,
}

impl Value {
    const fn number(self) -> Option<u64> {
        match self {
            Self::Number(value) => Some(value),
            Self::Other => None,
        }
    }
}

/// Reads a value as an unsigned number when it is one, and skips it otherwise. `None` when the
/// header cannot be followed any further.
fn value<R: Read + Seek>(reader: &mut R, kind: u32) -> Option<Value> {
    match kind {
        4 => u32_of(reader).map(|value| Value::Number(u64::from(value))),
        10 => u64_of(reader).map(Value::Number),
        5 => u32_of(reader).map(|value| {
            u64::try_from(i64::from(value.cast_signed())).map_or(Value::Other, Value::Number)
        }),
        8 => {
            let length = u64_of(reader)?;
            reader
                .seek(SeekFrom::Current(i64::try_from(length).ok()?))
                .ok()?;
            Some(Value::Other)
        }
        9 => {
            let inner = u32_of(reader)?;
            let count = u64_of(reader)?;
            if let Some(size) = fixed_size(inner) {
                let bytes = size.checked_mul(count)?;
                reader
                    .seek(SeekFrom::Current(i64::try_from(bytes).ok()?))
                    .ok()?;
            } else if inner == 8 {
                for _ in 0..count {
                    let length = u64_of(reader)?;
                    reader
                        .seek(SeekFrom::Current(i64::try_from(length).ok()?))
                        .ok()?;
                }
            } else {
                // An array of arrays: not something a header of a model this reader has seen
                // carries. It is not guessed at.
                return None;
            }
            Some(Value::Other)
        }
        other => {
            let size = fixed_size(other)?;
            reader
                .seek(SeekFrom::Current(i64::try_from(size).ok()?))
                .ok()?;
            Some(Value::Other)
        }
    }
}

/// Reads the shape of a model from the header of its GGUF file.
///
/// `None` when the file is not GGUF, is of a version this reader does not know, or does not
/// state the four numbers: the caller then falls back to what it did before, the size of the
/// file. A shape is never guessed.
#[must_use]
pub fn shape_of(path: &Path) -> Option<Shape> {
    let mut reader = BufReader::new(std::fs::File::open(path).ok()?);
    shape_from(&mut reader)
}

/// As [`shape_of`], from anything that can be read and skipped through.
pub fn shape_from<R: Read + Seek>(reader: &mut R) -> Option<Shape> {
    if &number::<4>(reader)? != b"GGUF" {
        return None;
    }
    let version = u32_of(reader)?;
    if !(2..=3).contains(&version) {
        return None;
    }
    let _tensors = u64_of(reader)?;
    let pairs = u64_of(reader)?;
    let (mut blocks, mut width, mut heads, mut heads_kv) = (None, None, None, None);
    for _ in 0..pairs {
        let key = text(reader)?;
        let kind = u32_of(reader)?;
        let read = value(reader, kind)?.number();
        // The keys are `<architecture>.block_count` and so on: the architecture is whatever
        // the file says, so the suffix is what is matched.
        if key.ends_with(".block_count") {
            blocks = read;
        } else if key.ends_with(".embedding_length") {
            width = read;
        } else if key.ends_with(".attention.head_count") {
            heads = read;
        } else if key.ends_with(".attention.head_count_kv") {
            heads_kv = read;
        }
        if blocks.is_some() && width.is_some() && heads.is_some() && heads_kv.is_some() {
            break;
        }
    }
    let heads = heads?;
    Some(Shape {
        blocks: blocks?,
        width: width?,
        heads,
        // A model without grouped-query attention does not say: every head keeps its own.
        heads_kv: heads_kv.unwrap_or(heads),
    })
    .filter(|shape| shape.heads > 0 && shape.blocks > 0 && shape.width > 0)
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn string(text: &str) -> Vec<u8> {
        let mut bytes = (text.len() as u64).to_le_bytes().to_vec();
        bytes.extend_from_slice(text.as_bytes());
        bytes
    }

    fn pair_u32(key: &str, value: u32) -> Vec<u8> {
        let mut bytes = string(key);
        bytes.extend_from_slice(&4_u32.to_le_bytes());
        bytes.extend_from_slice(&value.to_le_bytes());
        bytes
    }

    /// A header like a real one: the architecture, a vocabulary of strings in the way, an array
    /// of numbers, and the four keys scattered among them.
    fn header(with_kv: bool) -> Vec<u8> {
        let mut pairs: Vec<Vec<u8>> = Vec::new();
        let mut name = string("general.architecture");
        name.extend_from_slice(&8_u32.to_le_bytes());
        name.extend_from_slice(&string("llama"));
        pairs.push(name);
        pairs.push(pair_u32("llama.block_count", 28));
        let mut vocabulary = string("tokenizer.ggml.tokens");
        vocabulary.extend_from_slice(&9_u32.to_le_bytes());
        vocabulary.extend_from_slice(&8_u32.to_le_bytes());
        vocabulary.extend_from_slice(&3_u64.to_le_bytes());
        for token in ["a", "bc", "def"] {
            vocabulary.extend_from_slice(&string(token));
        }
        pairs.push(vocabulary);
        pairs.push(pair_u32("llama.embedding_length", 3072));
        let mut scores = string("tokenizer.ggml.scores");
        scores.extend_from_slice(&9_u32.to_le_bytes());
        scores.extend_from_slice(&6_u32.to_le_bytes());
        scores.extend_from_slice(&3_u64.to_le_bytes());
        scores.extend_from_slice(&[0_u8; 12]);
        pairs.push(scores);
        pairs.push(pair_u32("llama.attention.head_count", 24));
        if with_kv {
            pairs.push(pair_u32("llama.attention.head_count_kv", 8));
        }
        let mut file = b"GGUF".to_vec();
        file.extend_from_slice(&3_u32.to_le_bytes());
        file.extend_from_slice(&0_u64.to_le_bytes());
        file.extend_from_slice(&(pairs.len() as u64).to_le_bytes());
        for pair in pairs {
            file.extend_from_slice(&pair);
        }
        file
    }

    #[test]
    fn the_shape_is_read_from_the_header_past_everything_that_is_in_the_way() {
        let shape = shape_from(&mut std::io::Cursor::new(header(true))).expect("a shape");
        assert_eq!(
            shape,
            Shape {
                blocks: 28,
                width: 3072,
                heads: 24,
                heads_kv: 8
            }
        );
        // A key and a value per block, 1 024 numbers wide, two bytes each.
        assert_eq!(shape.bytes_per_token(), 2 * 28 * 1024 * 2);
        // Four slots of 4 096 tokens: what was measured on the accelerator, 1,75 GiB.
        let reserved = shape.context_gib(4096, 4);
        assert!((reserved - 1.75).abs() < 0.01, "{reserved}");

        // Without grouped-query attention every head keeps its keys.
        let plain = shape_from(&mut std::io::Cursor::new(header(false))).expect("a shape");
        assert_eq!(plain.heads_kv, 24);
        assert_eq!(plain.bytes_per_token(), 2 * 28 * 3072 * 2);
    }

    #[test]
    fn what_is_not_a_model_file_gives_no_shape_and_is_not_guessed_at() {
        assert_eq!(
            shape_from(&mut std::io::Cursor::new(b"not a model".to_vec())),
            None
        );
        assert_eq!(shape_from(&mut std::io::Cursor::new(Vec::new())), None);
        let mut cut = header(true);
        cut.truncate(cut.len() - 30);
        assert_eq!(
            shape_from(&mut std::io::Cursor::new(cut)),
            None,
            "a header cut short is not a shape"
        );
        let mut future = header(true);
        future[4] = 9;
        assert_eq!(
            shape_from(&mut std::io::Cursor::new(future)),
            None,
            "an unknown version"
        );
        assert_eq!(shape_of(Path::new("/no/such/file.gguf")), None);
    }
}
