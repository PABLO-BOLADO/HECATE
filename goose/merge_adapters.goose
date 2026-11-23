// Merges what the cells of a tissue learnt: the adapters of several cells, averaged tensor by
// tensor, into one. It reads the adapters and nothing else: no data of any cell is here.
//
//   merge_adapters <out.safetensors> <adapter.safetensors> <adapter.safetensors> ...
//
// An adapter is a file of tensors in the `safetensors` layout: eight bytes with the length of
// a header, the header in JSON (for each tensor its type, its shape and where its values are)
// and then the values. Every adapter has to hold the same tensors, of the same shape, in
// 32-bit floats. The average is the one `scripts/federated-adapters.py` computes — the sum in
// the order the adapters are given, in 32-bit floats, divided by their number — so the two
// write the same values, bit for bit.
//
// It ends with status 1 when a file cannot be read or is not such a file, and with status 2
// when the adapters cannot be averaged by this program (different tensors or shapes, or a
// type other than 32-bit floats): the caller then falls back on its own merge.

import std;
import os;
import json;
import binary;

// A tensor of the adapters, by its place in the list of names.
struct Tensor {
    shape_at: i64,     // where its shape starts in the list of all the shapes
    rank: i64,
    values: i64,       // how many numbers it holds
    sum_at: i64,       // where its sum starts in the list of all the sums
}

// The header of an adapter: its length and its text. false: not such a file.
fn header_of(file: const u8[:]) -> i64, bool {
    let length, has_length = binary::read_u64le(file, 0);
    guard has_length else { return 0, false; }
    let size = length as i64;
    guard size > 1 && binary::range_ok(file, 8, size) else { return 0, false; }
    return size, true;
}

// What a header says of a tensor: where its values start and end, after the header. `shape`
// receives its shape. 0: all read; 1: the entry is not readable; 2: not 32-bit floats.
fn entry_of(entry: json::Node?, shape: i64[>..]&) -> i64, i64, i64 {
    let kind, has_kind = json::as_string(json::member(entry, "dtype"));
    guard has_kind else { return 0, 0, 1; }
    guard kind == "F32" else { return 0, 0, 2; }
    let dims = json::member(entry, "shape");
    let places = json::member(entry, "data_offsets");
    guard dims && places else { return 0, 0, 1; }
    var readable = true;
    json::each(dims) { dim =>
        let size, has_size = json::as_i64(dim);
        if has_size && size >= 0 { shape.push(size); } else { readable = false; }
    };
    var from: i64 = -1;
    var to: i64 = -1;
    json::each(places) { place =>
        let at, has_at = json::as_i64(place);
        if !has_at { readable = false; }
        if from < 0 { from = at; } else { to = at; }
    };
    guard readable && from >= 0 && to >= from else { return 0, 0, 1; }
    return from, to, 0;
}

// Adds the values of one adapter to the sums. The first adapter also says which tensors
// there are (`first`). 0: added; 1: not readable; 2: not the same tensors as the first.
fn add(file: const u8[:], doc: json::Node[>..]&, decoded: u8[>..]&, first: bool,
       names: const u8[:][>..]&, tensors: Tensor[>..]&, shapes: i64[>..]&, sums: f32[>..]&) -> i64 {
    let size, readable = header_of(file);
    guard readable else { return 1; }
    let root, err = json::parse(file[8..8 + size], doc, decoded);
    guard root else { write_stderr(err); write_stderr("\n"); return 1; }
    let data = 8 + size;
    if first {
        // The tensors, in the order of their names: the order they are written in.
        json::each(root) { child =>
            if child.key != "__metadata__" { names.push(child.key); }
        };
        sort(names[..]) { a, b => compare(a, b) < 0 };
    }
    var seen = 0;
    json::each(root) { child => if child.key != "__metadata__" { seen += 1; } };
    guard seen == names.len else { return 2; }
    for name, n in names {
        let entry = json::member(root, name);
        guard entry else { return 2; }
        var shape: i64[>..] = [];
        let from, to, status = entry_of(entry, shape);
        guard status == 0 else { return status; }
        var values: i64 = 1;
        for dim in shape { values *= dim; }
        guard to - from == values * 4 && binary::range_ok(file, data + from, values * 4) else { return 1; }
        if first {
            tensors.push(Tensor { shape_at: shapes.len, rank: shape.len, values: values,
                                  sum_at: sums.len });
            for dim in shape { shapes.push(dim); }
            for k in values {
                let value, has_value = binary::read_f32le(file, data + from + k * 4);
                sums.push(value);
            }
        } else {
            let tensor = tensors[n];
            guard tensor.rank == shape.len && tensor.values == values else { return 2; }
            for dim, d in shape {
                guard shapes[tensor.shape_at + d] == dim else { return 2; }
            }
            for k in values {
                let value, has_value = binary::read_f32le(file, data + from + k * 4);
                sums[tensor.sum_at + k] += value;
            }
        }
    }
    return 0;
}

fn main() {
    let given = args();
    guard given.len >= 3 else {
        print("usage: merge_adapters <out.safetensors> <adapter.safetensors> [<adapter.safetensors> ...]");
        exit(1);
    }
    // The first adapter is kept to the end: the names of the tensors are a part of it.
    var first: u8[>..] = [];
    guard read_file(given[2], first) else { print("cannot read ", given[2]); exit(1); }
    var doc: json::Node[>..] = [];
    var decoded: u8[>..] = [];
    var names: const u8[:][>..] = [];
    var tensors: Tensor[>..] = [];
    var shapes: i64[>..] = [];
    var sums: f32[>..] = [];
    let status = add(first[..], doc, decoded, true, names, tensors, shapes, sums);
    guard status == 0 else { print(given[2], ": not an adapter this program averages"); exit(status); }
    var adapters = 1;
    var i = 3;
    while i < given.len {
        var other: u8[>..] = [];
        guard read_file(given[i], other) else { print("cannot read ", given[i]); exit(1); }
        var doc_other: json::Node[>..] = [];
        var decoded_other: u8[>..] = [];
        var none: const u8[:][>..] = [];
        for name in names { none.push(name); }
        let added = add(other[..], doc_other, decoded_other, false, none, tensors, shapes, sums);
        guard added == 0 else {
            print(given[i], ": it does not hold the same tensors as ", given[2], ", or cannot be read");
            exit(added);
        }
        adapters += 1;
        i += 1;
    }

    // The header: every tensor with its type, its shape and where its values are.
    var header: u8[>..] = [];
    header.push('{');
    var at: i64 = 0;
    for tensor, n in tensors {
        if n > 0 { header.push(','); }
        json::format_key(header, names[n]);
        header.append("{\"dtype\":\"F32\",\"shape\":[");
        for d in tensor.rank {
            if d > 0 { header.push(','); }
            json::format_int(header, shapes[tensor.shape_at + d]);
        }
        header.append("],\"data_offsets\":[");
        json::format_int(header, at);
        header.push(',');
        at += tensor.values * 4;
        json::format_int(header, at);
        header.append("]}");
    }
    header.push('}');
    while header.len % 8 != 0 { header.push(' '); }

    var out: u8[>..] = [];
    binary::write_u64le(out, header.len as u64);
    out.append(header[..]);
    let among: f32 = adapters;
    for sum in sums { binary::write_f32le(out, sum / among); }
    guard write_file_atomic(given[1], out[..]) else { print("cannot write ", given[1]); exit(1); }
    print("merged ", adapters, " adapters: ", tensors.len, " tensors, ", sums.len, " values -> ", given[1]);
}
