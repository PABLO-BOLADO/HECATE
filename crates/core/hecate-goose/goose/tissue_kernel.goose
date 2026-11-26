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

// Punctuation outside ASCII that the rule turns into a space: the bytes it takes at `i`, or
// 0 when what is there is not one of them. The no-break space, the inverted marks, the
// angle quotes, the degree, the signs of multiplying and dividing, and the dashes, quotes,
// bullet and ellipsis of typography. None is a letter or a digit.
fn spacing(text: const u8[:], i: i64) -> i64 {
    let c = text[i];
    if c == 0xC2 && i + 1 < text.len {
        let s = text[i + 1];
        if s == 0xA0 || s == 0xA1 || s == 0xAB || s == 0xB0 || s == 0xBB || s == 0xBF { return 2; }
        return 0;
    }
    if c == 0xC3 && i + 1 < text.len {
        let s = text[i + 1];
        if s == 0x97 || s == 0xB7 { return 2; }
        return 0;
    }
    if c == 0xE2 && i + 2 < text.len && text[i + 1] == 0x80 {
        let s = text[i + 2];
        if (s >= 0x90 && s <= 0x95) || s == 0x98 || s == 0x99 || s == 0x9C || s == 0x9D
            || s == 0xA2 || s == 0xA6 {
            return 3;
        }
    }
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
        } else if spacing(text, i) > 0 {
            out.push(' ');
            i += spacing(text, i);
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

// Whether `text` from `from` is a whole number written with commas between its thousands: one
// to three digits, then one group or more of a comma and three digits, then at most a point
// and digits.
fn parts_its_thousands(text: u8[:], from: i64) -> bool {
    var i = from;
    while i < text.len && is_digit(text[i]) { i += 1; }
    guard i > from && i - from <= 3 else { return false; }
    var groups = 0;
    while i < text.len && text[i] == ',' {
        guard i + 3 < text.len else { return false; }
        guard is_digit(text[i + 1]) && is_digit(text[i + 2]) && is_digit(text[i + 3]) else { return false; }
        i += 4;
        groups += 1;
    }
    guard groups > 0 else { return false; }
    if i == text.len { return true; }
    guard text[i] == '.' && i + 1 < text.len else { return false; }
    for k in i + 1..text.len { guard is_digit(text[k]) else { return false; } }
    return true;
}

// The number a word states, canonical (`4`, `-2.5`), appended to `out`. false: it states none.
// Commas that part the thousands are dropped; any other comma is a decimal comma.
fn canonical(word: u8[:], out: u8[>..]&) -> bool {
    var from = 0;
    if word.len > 0 && word[0] == '-' { from = 1; }
    if parts_its_thousands(word, from) {
        var without: u8[>..] = [];
        for c in word { if c != ',' { without.push(c); } }
        return canonical_of(without[..], out);
    }
    return canonical_of(word, out);
}

fn canonical_of(text: u8[:], out: u8[>..]&) -> bool {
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

// Groups the answers of a question by what they say.
//
// `texts` holds the answers one after another and `ends` where each one ends. `groups`
// receives, for each answer, the number of its group in order of first appearance, or -1 for
// an answer without words. An answer joins the first group whose first member it agrees
// with. Returns the number of groups, or -1 when a text is not one this kernel reads.
fn group_into(texts: const u8[:], ends: const i32[:], groups: i32[:]) -> i32 {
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

export "hecate_agreement" fn agreement(texts: const u8[:], ends: const i32[:], groups: i32[:]) -> i32 {
    return group_into(texts, ends, groups);
}

// How many independent voices stand behind a group: the families of its answers whose cell
// counts as a voice, each once. `group` below zero: behind all the answers together.
fn support_of(group: i32, groups: i32[:], families: const i32[:], counts: const i32[:]) -> i32 {
    var seen: i32[>..] = [];
    for g, i in groups {
        if (group < 0 || g == group) && counts[i] != 0 {
            var known = false;
            for family in seen {
                if family == families[i] { known = true; }
            }
            if !known { seen.push(families[i]); }
        }
    }
    return seen.len as i32;
}

// The whole judgement of a round of answers, in one call: how they group, whether one group
// is settled, and whether the cells still to answer could change it.
//
// `families` numbers the model family of the cell of each answer and `counts` says, with a
// value other than zero, that its cell counts as a voice (a cell nobody has checked, in a
// tissue whose others have a record, does not). `waiting` is how many voices have not
// answered. `out` receives the number of groups, the group that is settled or -1, 1 when the
// answer is decided without the cells waited for or 0, and then the group of each answer
// (-1 for an answer without words): three integers and one for each answer.
//
// A group is settled with two voices or more behind it and strictly more than behind any
// other. It is decided without the rest when, besides, every cell still to answer joining
// the runner-up could not catch it up. Returns 0, or -1 when a text is not one the kernel
// reads or the sizes do not fit.
export "hecate_judge" fn judge(texts: const u8[:], ends: const i32[:], families: const i32[:],
                               counts: const i32[:], waiting: i32, out: i32[:]) -> i32 {
    let n = ends.len;
    guard families.len == n && counts.len == n && out.len == n + 3 else { return -1; }
    var groups: i32[>..] = [];
    for k in n { groups.push(-1); }
    let count = group_into(texts, ends, groups[..]);
    guard count >= 0 else { return -1; }
    var best: i32 = 0;
    var best_at: i32 = -1;
    var second: i32 = 0;
    for g in count {
        let behind = support_of(g, groups[..], families, counts);
        if behind > best {
            second = best;
            best = behind;
            best_at = g;
        } else if behind > second {
            second = behind;
        }
    }
    var settled: i32 = -1;
    if count >= 2 && best >= 2 && second < best { settled = best_at; }
    var decided: i32 = 0;
    if waiting > 0 {
        if count >= 2 {
            if best >= 2 && best > second + waiting { decided = 1; }
        } else {
            let all = support_of(-1, groups[..], families, counts);
            if all >= 2 && all > waiting { decided = 1; }
        }
    }
    out[0] = count;
    out[1] = settled;
    out[2] = decided;
    for g, i in groups { out[i + 3] = g; }
    return 0;
}

// Ways a cell says it does not know. Lower case; looked for inside the answer.
let NOT_KNOWING: const u8[:][28] = [
    "don't have information",
    "don't have any information",
    "don't have enough",
    "do not have information",
    "do not have any information",
    "do not have enough",
    "not enough information",
    "no record of",
    "not aware of",
    "not familiar with",
    "no tengo informaci\xC3\xB3n",
    "no dispongo de",
    "unknown",
    "not specified",
    "not provided",
    "not given",
    "not mentioned",
    "no information",
    "don't know",
    "do not know",
    "cannot be determined",
    "can't be determined",
    "cannot determine",
    "unable to determine",
    "no lo s\xC3\xA9",
    "no se especifica",
    "no se indica",
    "se desconoce",
];

fn is_blank(c: u8) -> bool { c == ' ' || (c >= 9 && c <= 13) }

// Whether what a cell wrote says that it does not know, and nothing else: thirty words at
// most, no digit, and one of the ways of saying it. 1, 0, or -1 for a text the kernel does
// not read. A text with a digit before anything it does not read is 0 whatever follows.
fn shrug(text: const u8[:]) -> i32 {
    var lower: u8[>..] = [];
    var words = 0;
    var inside = false;
    var i = 0;
    while i < text.len {
        let c = text[i];
        if c < 128 {
            if is_digit(c) { return 0; }
            if is_blank(c) {
                inside = false;
                lower.push(c);
            } else {
                if !inside { inside = true; words += 1; }
                if c >= 'A' && c <= 'Z' { lower.push(c + 32); } else { lower.push(c); }
            }
            i += 1;
        } else if c == 0xC2 && i + 1 < text.len && text[i + 1] == 0xA0 {
            // a no-break space parts two words
            inside = false;
            lower.push(c);
            lower.push(text[i + 1]);
            i += 2;
        } else if c == 0xE2 && i + 2 < text.len && text[i + 1] == 0x80 && text[i + 2] == 0x99 {
            // the apostrophe of typography is an apostrophe
            if !inside { inside = true; words += 1; }
            lower.push(39);
            i += 3;
        } else if spacing(text, i) > 0 {
            if !inside { inside = true; words += 1; }
            let taken = spacing(text, i);
            for k in taken { lower.push(text[i + k]); }
            i += taken;
        } else {
            guard c == 0xC3 && i + 1 < text.len else { return -1; }
            let second = text[i + 1];
            guard second >= 0x80 && second <= 0xBF else { return -1; }
            if !inside { inside = true; words += 1; }
            lower.push(c);
            if second <= 0x9E { lower.push(second + 0x20); } else { lower.push(second); }
            i += 2;
        }
    }
    if words > 30 { return 0; }
    for phrase in NOT_KNOWING {
        if find(lower[..], phrase) >= 0 { return 1; }
    }
    return 0;
}

// For each answer, 1 when it says it does not know and 0 when it answers. Returns 0, or -1
// when a text is not one the kernel reads.
export "hecate_shrugs" fn shrugs(texts: const u8[:], ends: const i32[:], out: i32[:]) -> i32 {
    guard out.len == ends.len else { return -1; }
    var from: i64 = 0;
    for end, position in ends {
        let verdict = shrug(texts[from..end]);
        guard verdict >= 0 else { return -1; }
        out[position] = verdict;
        from = end;
    }
    return 0;
}

// Whether a text holds white space outside ASCII: the rule trims and counts words by it, and
// this kernel does so by ASCII alone.
fn has_wide_space(text: const u8[:]) -> bool {
    var i = 0;
    while i + 1 < text.len {
        let c = text[i];
        let s = text[i + 1];
        if c == 0xC2 && (s == 0x85 || s == 0xA0) { return true; }
        if i + 2 < text.len {
            let t = text[i + 2];
            if c == 0xE1 && s == 0x9A && t == 0x80 { return true; }
            if c == 0xE2 && s == 0x80 && ((t >= 0x80 && t <= 0x8A) || t == 0xA8 || t == 0xA9 || t == 0xAF) {
                return true;
            }
            if c == 0xE2 && s == 0x81 && t == 0x9F { return true; }
            if c == 0xE3 && s == 0x80 && t == 0x80 { return true; }
        }
        i += 1;
    }
    return false;
}

fn is_dress(c: u8) -> bool { c == '*' || c == '`' || is_blank(c) }

// Where a reply concludes and where its working is: the rule of `split_conclusion`.
//
// `out` receives four integers, places in the text: where the answer starts and ends, and
// where the working starts and ends, the start being -1 when there is no working. The answer
// is what follows the last "Answer:"; a long reply without it concludes on its last line.
// false: the text holds white space this kernel does not read.
fn conclusion(text: const u8[:], out: i32[:]) -> bool {
    guard !has_wide_space(text) else { return false; }
    let marker = "answer:";
    var at: i64 = -1;
    var k = text.len - marker.len;
    while k >= 0 && at < 0 {
        var same = true;
        for m in marker.len {
            var c = text[k + m];
            if c >= 'A' && c <= 'Z' { c += 32; }
            if c != marker[m] { same = false; }
        }
        if same { at = k; }
        k -= 1;
    }
    var from: i64 = 0;
    var to = text.len;
    while from < to && is_blank(text[from]) { from += 1; }
    while to > from && is_blank(text[to - 1]) { to -= 1; }
    out[2] = -1;
    out[3] = -1;
    if at >= 0 {
        var a = at + marker.len;
        var b = text.len;
        while a < b && is_dress(text[a]) { a += 1; }
        while b > a && is_dress(text[b - 1]) { b -= 1; }
        if a < b {
            var wa: i64 = 0;
            var wb = at;
            while wa < wb && is_blank(text[wa]) { wa += 1; }
            while wb > wa && is_blank(text[wb - 1]) { wb -= 1; }
            while wb > wa && (text[wb - 1] == '*' || text[wb - 1] == '`' || text[wb - 1] == '#') { wb -= 1; }
            while wb > wa && is_blank(text[wb - 1]) { wb -= 1; }
            out[0] = a as i32;
            out[1] = b as i32;
            if wa < wb {
                out[2] = wa as i32;
                out[3] = wb as i32;
            }
            return true;
        }
        out[0] = from as i32;
        out[1] = to as i32;
        return true;
    }
    var words = 0;
    var inside = false;
    var line: i64 = -1;
    for i in from..to {
        if is_blank(text[i]) {
            inside = false;
            if text[i] == 10 { line = i; }
        } else if !inside {
            inside = true;
            words += 1;
        }
    }
    if words > 40 && line >= 0 {
        var a = line + 1;
        var b = to;
        while a < b && is_dress(text[a]) { a += 1; }
        while b > a && is_dress(text[b - 1]) { b -= 1; }
        if a < b {
            var wb = line;
            while wb > from && is_blank(text[wb - 1]) { wb -= 1; }
            out[0] = a as i32;
            out[1] = b as i32;
            out[2] = from as i32;
            out[3] = wb as i32;
            return true;
        }
    }
    out[0] = from as i32;
    out[1] = to as i32;
    return true;
}

// The conclusion and the working of every reply of a round, in one call: four integers a
// reply, as `conclusion` writes them. Returns 0, or -1 when a text is not one the kernel
// reads or the sizes do not fit.
export "hecate_conclusions" fn conclusions(texts: const u8[:], ends: const i32[:], out: i32[:]) -> i32 {
    guard out.len == ends.len * 4 else { return -1; }
    var from: i64 = 0;
    for end, position in ends {
        guard conclusion(texts[from..end], out[position * 4..position * 4 + 4]) else { return -1; }
        from = end;
    }
    return 0;
}

fn main() {
}
