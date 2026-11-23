// Reads a run of the test of coverage and says what happened in it.
//
// A run is the file `scripts/measure-coverage.py` writes: one row for every task asked of
// every arm, an arm being a cell alone or the tissue (`hecate`). This program counts the rows
// again by itself and prints, for each kind of work and for all of them together: what every
// arm got right, the best cell, the tissue against it task by task with the exact sign test,
// what some cell got right, what the tissue got right that no cell did, and how the tissue
// arrived at its answers.
//
//   read_run <run.json>                    what happened in a run
//   read_run <run.json> --check            and whether it agrees with the summary in the file
//   read_run <run.json> --against <other>  the tissue of one run against the tissue of another,
//                                          task by task (the same tissue with and without a cell)
//
// It ends with status 1 when a file cannot be read, and with --check when its count differs
// from the summary the file carries.

import std;
import os;
import json;

let TISSUE = "hecate";

struct Task { kind: i64, name: const u8[:] }

struct Row {
    arm: i64,
    task: i64,
    right: bool,
    path: i64,
    served: i64,
    generations: i64,
    seconds: f64,
}

// The number of a name in a list, added to it the first time it is seen.
fn id_of(names: const u8[:][>..]&, name: const u8[:]) -> i64 {
    for known, i in names {
        if known == name { return i; }
    }
    names.push(name);
    return names.len - 1;
}

fn task_of(tasks: Task[>..]&, kind: i64, name: const u8[:]) -> i64 {
    for known, i in tasks {
        if known.kind == kind && known.name == name { return i; }
    }
    tasks.push(Task { kind: kind, name: name });
    return tasks.len - 1;
}

// The exact two-sided sign test on the tasks two arms answer differently.
fn sign_test(only_a: i64, only_b: i64) -> f64 {
    let n = only_a + only_b;
    if n == 0 { return 1.0; }
    let k = min(only_a, only_b);
    var term = 1.0;
    for i in n { term *= 0.5; }
    var tail = 0.0;
    let upto = k + 1;
    for i in upto {
        tail += term;
        term = term * (n - i) / (i + 1);
    }
    return min(1.0, 2.0 * tail);
}

fn verdict(only_ours: i64, only_theirs: i64) -> const u8[:] {
    let p = sign_test(only_ours, only_theirs);
    if p < 0.05 && only_theirs > only_ours { return "below"; }
    if p < 0.05 { return "above"; }
    return "not told apart";
}

fn padded(out: u8[>..]&, text: const u8[:], width: i64) {
    out.append(text);
    var k = text.len;
    while k < width { out.push(' '); k += 1; }
}

// 1 right, 0 wrong, -1 not asked: what `arm` did with `task`.
fn cell_of(grid: i64[:], tasks: i64, arm: i64, task: i64) -> i64 {
    return grid[arm * tasks + task];
}

// One arm against another over the tasks of a kind (every kind when `kind` is below zero)
// that both were asked: how many, what each got right, and what only one of them did.
struct Pair { shared: i64, a_right: i64, b_right: i64, only_a: i64, only_b: i64 }

fn pair_of(grid_a: i64[:], arm_a: i64, grid_b: i64[:], arm_b: i64, tasks: Task[:], kind: i64) -> Pair {
    var pair = Pair { shared: 0, a_right: 0, b_right: 0, only_a: 0, only_b: 0 };
    for task, t in tasks {
        if kind >= 0 && task.kind != kind { continue; }
        let a = cell_of(grid_a, tasks.len, arm_a, t);
        let b = cell_of(grid_b, tasks.len, arm_b, t);
        if a < 0 || b < 0 { continue; }
        pair.shared += 1;
        pair.a_right += a;
        pair.b_right += b;
        if a == 1 && b == 0 { pair.only_a += 1; }
        if b == 1 && a == 0 { pair.only_b += 1; }
    }
    return pair;
}

fn right_of(grid: i64[:], tasks: Task[:], arm: i64, kind: i64) -> i64 {
    var right = 0;
    for task, t in tasks {
        if kind >= 0 && task.kind != kind { continue; }
        if cell_of(grid, tasks.len, arm, t) == 1 { right += 1; }
    }
    return right;
}

fn asked_of(grid: i64[:], tasks: Task[:], arm: i64, kind: i64) -> i64 {
    var asked = 0;
    for task, t in tasks {
        if kind >= 0 && task.kind != kind { continue; }
        if cell_of(grid, tasks.len, arm, t) >= 0 { asked += 1; }
    }
    return asked;
}

// The cell with most right answers of a kind: the first of them, in the order of the run.
fn best_cell(grid: i64[:], tasks: Task[:], arms: const u8[:][:], kind: i64) -> i64 {
    var best: i64 = -1;
    var most: i64 = -1;
    for arm, a in arms {
        if arm == TISSUE { continue; }
        let right = right_of(grid, tasks, a, kind);
        if right > most { most = right; best = a; }
    }
    return best;
}

fn print_pair_line(label: const u8[:], pair: Pair, ours: const u8[:], theirs: const u8[:]) {
    var line: u8[>..] = [];
    format(line, "  ", label, ": ", pair.shared, " tasks · ", ours, " ", pair.a_right, " · ", theirs, " ",
           pair.b_right, " · only ", ours, " ", pair.only_a, " · only ", theirs, " ", pair.only_b,
           " · sign test p=");
    format_flt(line, sign_test(pair.only_a, pair.only_b), 4);
    format(line, " · ", ours, " is ", verdict(pair.only_a, pair.only_b));
    print(line);
}

// What happened in one kind of work (every kind when `kind` is below zero).
fn print_kind(label: const u8[:], grid: i64[:], tasks: Task[:], arms: const u8[:][:], kind: i64) {
    var tissue: i64 = -1;
    for arm, a in arms { if arm == TISSUE { tissue = a; } }
    var of = 0;
    for task in tasks { if kind < 0 || task.kind == kind { of += 1; } }
    print("");
    print(label, ": ", of, " tasks");
    for arm, a in arms {
        let asked = asked_of(grid, tasks, a, kind);
        if asked == 0 { continue; }
        var line: u8[>..] = [];
        line.append("  ");
        if arm == TISSUE { padded(line, "the tissue", 40); } else { padded(line, arm, 40); }
        format_int(line, right_of(grid, tasks, a, kind), 10, 5, ' ');
        format(line, " of ", asked);
        print(line);
    }
    let best = best_cell(grid, tasks, arms, kind);
    guard tissue >= 0 && best >= 0 else { return; }
    print_pair_line("the tissue against its best cell", pair_of(grid, tissue, grid, best, tasks, kind),
                    "the tissue", arms[best]);
    // What some cell had, and what the tissue did with it.
    var some = 0;
    var nobody_but_the_tissue = 0;
    var lost = 0;
    for task, t in tasks {
        if kind >= 0 && task.kind != kind { continue; }
        var any = false;
        for arm, a in arms {
            if arm != TISSUE && cell_of(grid, tasks.len, a, t) == 1 { any = true; }
        }
        let ours = cell_of(grid, tasks.len, tissue, t);
        if any { some += 1; }
        if ours == 1 && !any { nobody_but_the_tissue += 1; }
        if ours == 0 && any { lost += 1; }
    }
    print("  some cell right: ", some, " · the tissue right where no cell was: ", nobody_but_the_tissue,
          " · the tissue wrong where some cell was right: ", lost);
}

// The rows of a run, read into the lists the caller keeps: the arms, the kinds and the tasks
// by number, and every row. The names are slices of `text` and of `decoded`, which the caller
// keeps as long as it uses them. false: the file is not a run.
fn load(text: u8[:], doc: json::Node[>..]&, decoded: u8[>..]&, arms: const u8[:][>..]&,
        kinds: const u8[:][>..]&, tasks: Task[>..]&, paths: const u8[:][>..]&,
        cells: const u8[:][>..]&, rows: Row[>..]&) -> bool {
    let root, err = json::parse(text, doc, decoded);
    guard root else { print(err); return false; }
    let list = json::member(root, "rows");
    guard list else { print("no rows in the file: not a run of measure-coverage.py"); return false; }
    json::each(list) { row =>
        let arm, has_arm = json::as_string(json::member(row, "arm"));
        let kind, has_kind = json::as_string(json::member(row, "kind"));
        let task, has_task = json::as_string(json::member(row, "task"));
        let right, has_right = json::as_bool(json::member(row, "right"));
        if has_arm && has_kind && has_task && has_right {
            let path, has_path = json::as_string(json::member(row, "composition"));
            let served, has_served = json::as_string(json::member(row, "served_by"));
            let generations, has_generations = json::as_i64(json::member(row, "generations"));
            let seconds, has_seconds = json::as_f64(json::member(row, "seconds"));
            var entry = Row {
                arm: id_of(arms, arm),
                task: task_of(tasks, id_of(kinds, kind), task),
                right: right,
                path: -1,
                served: -1,
                generations: -1,
                seconds: -1.0,
            };
            if has_path { entry.path = id_of(paths, path); }
            if has_served { entry.served = id_of(cells, served); }
            if has_generations { entry.generations = generations; }
            if has_seconds { entry.seconds = seconds; }
            rows.push(entry);
        }
    };
    return rows.len > 0;
}

// What each arm did with each task: 1, 0, or -1 where it was not asked.
fn grid_of(rows: Row[:], arms: i64, tasks: i64, out: i64[>..]&) {
    let cells = arms * tasks;
    for i in cells { out.push(-1); }
    for row in rows {
        if row.right { out[row.arm * tasks + row.task] = 1; } else { out[row.arm * tasks + row.task] = 0; }
    }
}

// How the tissue arrived at its answers: by path, by the cell whose answer came back, and
// what a task cost.
fn print_how(rows: Row[:], tissue: i64, paths: const u8[:][:], cells: const u8[:][:], grid: i64[:],
             tasks: i64, arms: i64) {
    print("");
    print("how the tissue arrived (and, of those tasks, how many some cell alone had right):");
    for path, p in paths {
        var of = 0;
        var right = 0;
        var some = 0;
        for row in rows {
            if row.arm == tissue && row.path == p {
                of += 1;
                if row.right { right += 1; }
                var any = false;
                for a in arms {
                    if a != tissue && cell_of(grid, tasks, a, row.task) == 1 { any = true; }
                }
                if any { some += 1; }
            }
        }
        var line: u8[>..] = [];
        line.append("  ");
        padded(line, path, 24);
        format_int(line, right, 10, 5, ' ');
        format(line, " right of ", of, " · some cell ", some);
        print(line);
    }
    print("whose answer came back:");
    for cell, c in cells {
        var of = 0;
        for row in rows { if row.arm == tissue && row.served == c { of += 1; } }
        var line: u8[>..] = [];
        line.append("  ");
        padded(line, cell, 24);
        format_int(line, of, 10, 5, ' ');
        print(line);
    }
    var generations = 0;
    var counted = 0;
    var seconds: f64[>..] = [];
    for row in rows {
        if row.arm != tissue { continue; }
        if row.generations >= 0 { generations += row.generations; counted += 1; }
        if row.seconds >= 0.0 { seconds.push(row.seconds); }
    }
    if counted > 0 && seconds.len > 0 {
        sort(seconds[..]);
        var line: u8[>..] = [];
        line.append("generations a task: ");
        format_flt(line, (generations as f64) / counted, 2);
        line.append(" · seconds a task, the median: ");
        format_flt(line, seconds[seconds.len / 2], 1);
        print(line);
    }
}

// Whether the count made here is the one the file carries in `per_kind`. Prints every
// difference; true when there is none.
fn agrees(text: u8[:], grid: i64[:], tasks: Task[:], arms: const u8[:][:], kinds: const u8[:][:]) -> bool {
    var doc: json::Node[>..] = [];
    var decoded: u8[>..] = [];
    let root, err = json::parse(text, doc, decoded);
    guard root else { print(err); return false; }
    let stored = json::member(root, "per_kind");
    guard stored else { print("check: the file carries no summary to compare with"); return false; }
    var tissue: i64 = -1;
    for arm, a in arms { if arm == TISSUE { tissue = a; } }
    var differences = 0;
    var compared = 0;
    for kind, k in kinds {
        let entry = json::member(stored, kind);
        if !entry { continue; }
        let best = best_cell(grid, tasks, arms, k);
        let pair = pair_of(grid, tissue, grid, best, tasks, k);
        let name, has_name = json::as_string(json::member(entry, "best_cell"));
        let best_right, a = json::as_i64(json::member(entry, "best_cell_right"));
        let tissue_right, b = json::as_i64(json::member(entry, "tissue_right"));
        let only_tissue, c = json::as_i64(json::member(entry, "only_the_tissue"));
        let only_best, d = json::as_i64(json::member(entry, "only_the_best_cell"));
        let p, e = json::as_f64(json::member(entry, "p_sign_test"));
        let said, f = json::as_string(json::member(entry, "the_tissue_is"));
        let gap = sign_test(pair.only_a, pair.only_b) - p;
        compared += 1;
        if !(has_name && a && b && c && d && e && f) || name != arms[best] || best_right != pair.b_right
            || tissue_right != pair.a_right || only_tissue != pair.only_a || only_best != pair.only_b
            || gap > 0.0001 || gap < -0.0001 || said != verdict(pair.only_a, pair.only_b) {
            differences += 1;
            print("check: DIFFERENT in ", kind, ": here best cell ", arms[best], " ", pair.b_right,
                  ", the tissue ", pair.a_right, ", only the tissue ", pair.only_a, ", only the best cell ",
                  pair.only_b);
        }
    }
    if differences == 0 && compared > 0 {
        print("");
        print("check: the count made here agrees with the summary the file carries (", compared, " kinds)");
    }
    return differences == 0 && compared > 0;
}

fn main() {
    let given = args();
    var path: const u8[:] = "";
    var other: const u8[:] = "";
    var check = false;
    var i = 1;
    while i < given.len {
        if given[i] == "--check" {
            check = true;
        } else if given[i] == "--against" && i + 1 < given.len {
            other = given[i + 1];
            i += 1;
        } else {
            path = given[i];
        }
        i += 1;
    }
    guard path.len > 0 else {
        print("usage: read_run <run.json> [--check] [--against <other run.json>]");
        exit(1);
    }

    // The two files are read first and kept to the end: every name below is a part of them.
    var text: u8[>..] = [];
    var doc: json::Node[>..] = [];
    var decoded: u8[>..] = [];
    var text_b: u8[>..] = [];
    var doc_b: json::Node[>..] = [];
    var decoded_b: u8[>..] = [];
    guard read_file(path, text) else { print("cannot read ", path); exit(1); }

    var arms: const u8[:][>..] = [];
    var kinds: const u8[:][>..] = [];
    var tasks: Task[>..] = [];
    var paths: const u8[:][>..] = [];
    var cells: const u8[:][>..] = [];
    var rows: Row[>..] = [];
    guard load(text[..], doc, decoded, arms, kinds, tasks, paths, cells, rows) else { exit(1); }

    // The other run, when there is one: read before anything is counted, so that the two
    // are counted over the same list of tasks.
    var arms_b: const u8[:][>..] = [];
    var paths_b: const u8[:][>..] = [];
    var cells_b: const u8[:][>..] = [];
    var rows_b: Row[>..] = [];
    if other.len > 0 {
        guard read_file(other, text_b) else { print("cannot read ", other); exit(1); }
        guard load(text_b[..], doc_b, decoded_b, arms_b, kinds, tasks, paths_b, cells_b, rows_b) else { exit(1); }
    }

    var grid: i64[>..] = [];
    grid_of(rows[..], arms.len, tasks.len, grid);
    var tissue: i64 = -1;
    for arm, a in arms { if arm == TISSUE { tissue = a; } }

    print(path, ": ", rows.len, " rows · ", tasks.len, " tasks · ", arms.len, " arms");
    for kind, k in kinds { print_kind(kind, grid[..], tasks[..], arms[..], k); }
    if kinds.len > 1 { print_kind("every kind together", grid[..], tasks[..], arms[..], -1); }
    if tissue >= 0 { print_how(rows[..], tissue, paths[..], cells[..], grid[..], tasks.len, arms.len); }

    var failed = false;
    if check && !agrees(text[..], grid[..], tasks[..], arms[..], kinds[..]) { failed = true; }

    if other.len > 0 {
        var grid_b: i64[>..] = [];
        grid_of(rows_b[..], arms_b.len, tasks.len, grid_b);
        var tissue_b: i64 = -1;
        for arm, a in arms_b { if arm == TISSUE { tissue_b = a; } }
        guard tissue >= 0 && tissue_b >= 0 else { print("one of the two runs did not ask the tissue"); exit(1); }
        print("");
        print("the tissue of ", path);
        print("against the tissue of ", other, ":");
        for kind, k in kinds {
            print_pair_line(kind, pair_of(grid[..], tissue, grid_b[..], tissue_b, tasks[..], k), "the first", "the second");
        }
        print_pair_line("every kind together", pair_of(grid[..], tissue, grid_b[..], tissue_b, tasks[..], -1),
                        "the first", "the second");
    }
    if failed { exit(1); }
}
