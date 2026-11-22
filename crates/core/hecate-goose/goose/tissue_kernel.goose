// The comparison of two answers of the tissue, in Goose.
//
// It is the rule of `mesh_router::tissue::same_answer`, byte for byte, for the text it reads:
// ASCII and the accented Latin letters the rule folds. Asked about any other text it answers
// -1 and the caller uses the rule as it is written in Rust.
//
// The C of this file is written by `goose --standalone --header`; the node calls it from one
// thread of its own, because a Goose program is called from the thread that started it.

import std;

struct Span { at: i32, len: i32 }

fn is_digit(c: u8) -> bool { c >= '0' && c <= '9' }

fn is_alnum(c: u8) -> bool {
    is_digit(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
}

// The letter an accented Latin letter is folded to, or 0 for a code point the rule keeps or
// drops in a way this kernel does not decide.
fn folded(cp: i32) -> u8 {
    if cp == 0xE0 || cp == 0xE1 || cp == 0xE2 || cp == 0xE4 { return 'a'; }
    if cp == 0xE8 || cp == 0xE9 || cp == 0xEA || cp == 0xEB { return 'e'; }
    if cp == 0xEC || cp == 0xED || cp == 0xEE || cp == 0xEF { return 'i'; }
    if cp == 0xF2 || cp == 0xF3 || cp == 0xF4 || cp == 0xF6 { return 'o'; }
    if cp == 0xF9 || cp == 0xFA || cp == 0xFB || cp == 0xFC { return 'u'; }
    if cp == 0xF1 { return 'n'; }
    return 0;
}

// The text in lower case, without accents, with a space where punctuation was.
// false: the text holds a byte this kernel does not read.
fn plain_of(text: const u8[:], out: u8[>..]&) -> bool {
    var i = 0;
    while i < text.len {
        let c = text[i];
        if c < 128 {
            if c >= 'A' && c <= 'Z' {
                out.push(c + 32);
            } else if is_alnum(c) || c == '.' || c == ',' || c == '-' || c == ':' {
                out.push(c);
            } else {
                out.push(' ');
            }
            i += 1;
        } else {
            guard c == 0xC3 && i + 1 < text.len else { return false; }
            let second = text[i + 1];
            guard second >= 0x80 && second <= 0xBF else { return false; }
            var cp: i32 = 0x40;
            cp += second;
            if cp >= 0xC0 && cp <= 0xDE && cp != 0xD7 { cp += 0x20; }
            let letter = folded(cp);
            guard letter != 0 else { return false; }
            out.push(letter);
            i += 2;
        }
    }
    return true;
}

// The words of a plain text: what is between spaces, without the punctuation at its ends.
fn words_of(plain: u8[:], out: Span[>..]&) {
    var i = 0;
    while i < plain.len {
        while i < plain.len && plain[i] == ' ' { i += 1; }
        var start = i;
        while i < plain.len && plain[i] != ' ' { i += 1; }
        var end = i;
        while start < end && !is_alnum(plain[start]) && plain[start] != '-' { start += 1; }
        while end > start && !is_alnum(plain[end - 1]) && plain[end - 1] != '-' { end -= 1; }
        // A dash that is not a minus sign in front of a digit is punctuation.
        if start < end && plain[start] == '-' && !(start + 1 < end && is_digit(plain[start + 1])) {
            while start < end && plain[start] == '-' { start += 1; }
            while end > start && plain[end - 1] == '-' { end -= 1; }
        }
        if start < end {
            out.push(Span { at: start as i32, len: (end - start) as i32 });
        }
    }
}

fn word(plain: u8[:], span: Span) -> u8[:] {
    return plain[span.at..span.at + span.len];
}

// The number a word states, canonical (`4`, `-2.5`), appended to `out`. false: it states none.
fn canonical(text: u8[:], out: u8[>..]&) -> bool {
    var negative = false;
    var from = 0;
    if text.len > 0 && text[0] == '-' { negative = true; from = 1; }
    // the whole part runs to the first point or comma; the fraction is the rest
    var point = from;
    while point < text.len && text[point] != '.' && text[point] != ',' { point += 1; }
    guard point > from else { return false; }
    for k in from..point { guard is_digit(text[k]) else { return false; } }
    var fraction_from = point;
    if point < text.len { fraction_from = point + 1; }
    for k in fraction_from..text.len { guard is_digit(text[k]) else { return false; } }
    var whole_from = from;
    while whole_from < point && text[whole_from] == '0' { whole_from += 1; }
    var fraction_to = text.len;
    while fraction_to > fraction_from && text[fraction_to - 1] == '0' { fraction_to -= 1; }
    let no_whole = whole_from == point;
    let no_fraction = fraction_to == fraction_from;
    if negative && !(no_whole && no_fraction) { out.push('-'); }
    if no_whole { out.push('0'); } else { out.append(text[whole_from..point]); }
    if !no_fraction {
        out.push('.');
        out.append(text[fraction_from..fraction_to]);
    }
    return true;
}

// The number an answer concludes with: the last of its words that states one.
fn final_number(plain: u8[:], spans: Span[:], out: u8[>..]&) -> bool {
    var k = spans.len;
    while k > 0 {
        k -= 1;
        if canonical(word(plain, spans[k]), out) { return true; }
    }
    return false;
}

// Whether a text carries code: then its last number is a detail of it, not its conclusion.
fn carries_code(text: const u8[:]) -> bool {
    for c, i in text {
        if c == '{' || c == '(' { return true; }
        if c == '`' && i + 2 < text.len && text[i + 1] == '`' && text[i + 2] == '`' { return true; }
    }
    return false;
}

fn same_words(pa: u8[:], sa: Span[:], from: i64, pb: u8[:], sb: Span[:]) -> bool {
    for k in sb.len {
        guard word(pa, sa[from + k]) == word(pb, sb[k]) else { return false; }
    }
    return true;
}

// 1: the two answers say the same; 0: they do not; -1: not a text this kernel reads.
fn same(a: const u8[:], b: const u8[:]) -> i32 {
    var pa: u8[>..] = [];
    var pb: u8[>..] = [];
    guard plain_of(a, pa) && plain_of(b, pb) else { return -1; }
    var sa: Span[>..] = [];
    var sb: Span[>..] = [];
    words_of(pa[..], sa);
    words_of(pb[..], sb);
    if sa.len == 0 || sb.len == 0 { return 0; }
    if sa.len == sb.len && same_words(pa[..], sa[..], 0, pb[..], sb[..]) { return 1; }
    if sa.len <= 40 && sb.len <= 40 && !carries_code(a) && !carries_code(b) {
        var na: u8[>..] = [];
        var nb: u8[>..] = [];
        if final_number(pa[..], sa[..], na) && final_number(pb[..], sb[..], nb) {
            if na[..] == nb[..] { return 1; }
            return 0;
        }
    }
    // the shorter, whole, inside the longer; one word only inside a short sentence
    if sa.len <= sb.len {
        if sa.len == 1 && sb.len > 8 { return 0; }
        for at in sb.len - sa.len + 1 {
            if same_words(pb[..], sb[..], at, pa[..], sa[..]) { return 1; }
        }
    } else {
        if sb.len == 1 && sa.len > 8 { return 0; }
        for at in sa.len - sb.len + 1 {
            if same_words(pa[..], sa[..], at, pb[..], sb[..]) { return 1; }
        }
    }
    return 0;
}

export "hecate_same_answer" fn same_answer(a: const u8[:], b: const u8[:]) -> i32 {
    return same(a, b);
}

// Whether a text has no word at all. -1: not a text this kernel reads.
fn wordless(text: const u8[:]) -> i32 {
    var plain: u8[>..] = [];
    guard plain_of(text, plain) else { return -1; }
    var spans: Span[>..] = [];
    words_of(plain[..], spans);
    if spans.len == 0 { return 1; }
    return 0;
}

// Groups the answers of a question by what they say, in one call.
//
// `texts` holds the answers one after another and `ends` where each one ends. `groups`
// receives, for each answer, the number of its group in order of first appearance, or -1 for
// an answer without words. An answer joins the first group whose first member it agrees
// with. Returns the number of groups, or -1 when a text is not one this kernel reads.
export "hecate_agreement" fn agreement(texts: const u8[:], ends: const i32[:], groups: i32[:]) -> i32 {
    guard groups.len == ends.len else { return -1; }
    var first: i32[>..] = [];
    var from: i64 = 0;
    for end, position in ends {
        let text = texts[from..end];
        let empty = wordless(text);
        guard empty >= 0 else { return -1; }
        var joined: i32 = -1;
        if empty == 0 {
            for representative, group in first {
                var start: i64 = 0;
                if representative > 0 { start = ends[representative - 1]; }
                let verdict = same(texts[start..ends[representative]], text);
                guard verdict >= 0 else { return -1; }
                if verdict == 1 { joined = group as i32; break; }
            }
            if joined < 0 {
                joined = first.len as i32;
                first.push(position as i32);
            }
        }
        groups[position] = joined;
        from = end;
    }
    return first.len as i32;
}

fn main() {
}
