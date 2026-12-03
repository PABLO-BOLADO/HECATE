#!/usr/bin/env bash
#
# HECATE · the measurement of the day of the second machine (report, section 23.18), run from
# the laptop: the tissue without the board and with it, on a bank never asked.
#
# Each arrangement starts both machines from nothing (what the nodes learnt of the cells is
# removed), starts the laptop's cells, starts or leaves stopped the board's cell with
# scripts/board-setup.sh, teaches the tissue the same development tasks and asks the bank,
# only the tissue. An arrangement whose result is there is skipped: the day can be cut and
# taken up again. One line a step in <out>/day.log.
#
#   bash scripts/board-day.sh <user@board> rehearse          a quarter of an hour, on a bank that has
#                                                            been looked at: is every command right?
#   bash scripts/board-day.sh <user@board> run               the arrangements of section 23.18
#   bash scripts/board-day.sh <user@board> run laptop board  only those, by name
#   bash scripts/board-day.sh <user@board> read              the results that are there, pair by pair
#
# The arrangements, in the order of the report:
#   laptop          the laptop's cells, the board's cell stopped
#   board           the laptop's cells and the board
#   board-less-one  the laptop's cells without HECATE_DAY_LESS (its first general cell), and the board
#   laptop-again    as the first, to know what two runs of one tissue differ by
#
# What it reads from the environment:
#   HECATE_TOKEN       the secret of the tissue
#   HECATE_LAPTOP      the laptop's door as the board reaches it, e.g. http://192.168.1.160:8080
#   HECATE_DAY_CELLS   the cells file of the laptop (`hecate-node up --cells`)
#   HECATE_DAY_NODE    the hecate-node binary of the laptop (default: hecate-node on the path)
#   HECATE_DAY_MODELS  the laptop's models folder        HECATE_DAY_ENGINE  its llama-server
#   HECATE_DAY_PYTHON  the Python that runs the engines written in Python and this measurement
#   HECATE_DAY_FACTS   files of facts the learning cells were taught (optional, by spaces)
#   HECATE_DAY_BOARD_NODE   the name of the board's cell in the tissue (default: board)
#                           (default: phi-3.5-mini-instruct)
#   HECATE_DAY_LESS    the cell left out in `board-less-one` (default: llama)
#   HECATE_DAY_OUT     where the results go (default: ./board-day)
#   HECATE_BOARD_HOME, HECATE_BOARD_SERVICE   read by scripts/board-setup.sh: a board whose
#                        cell is a service in a folder of its own (e.g. /opt/hecate). Its own
#                        cell is stopped for the day and started again when the day ends
#   HECATE_DAY_NO_BOARD  1 to go on when the board does not answer: only to rehearse the
#                        laptop's half without a board
#
# It stops, on the laptop, every hecate-node and llama-server it finds before each arrangement:
# do not run it while another measurement is running on this machine.
#
# Nothing here has been run with a board. `rehearse` is how the day finds that out early.

set -Euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${HECATE_DAY_OUT:-$PWD/board-day}"
NODE="${HECATE_DAY_NODE:-hecate-node}"
PYTHON="${HECATE_DAY_PYTHON:-python}"
# The name of the board's cell in the tissue: what scripts/board-setup.sh starts it with.
BOARD_NODE="${HECATE_DAY_BOARD_NODE:-board}"
LESS="${HECATE_DAY_LESS:-llama}"
BANK="examples/bank-verifiable-test-14.json"
PER_FAMILY=20
TEACH_TASKS=80

say() { printf '%s\n' "$1" | tee -a "$OUT/day.log"; }

need() {
    local missing=0 name
    for name in HECATE_TOKEN HECATE_LAPTOP HECATE_DAY_CELLS HECATE_DAY_MODELS HECATE_DAY_ENGINE; do
        if [ -z "${!name:-}" ]; then echo "  FAIL  $name is not set" >&2; missing=1; fi
    done
    [ "$missing" -eq 0 ] || exit 2
    [ -f "$HECATE_DAY_CELLS" ] || { echo "  FAIL  no cells file at $HECATE_DAY_CELLS" >&2; exit 2; }
}

board() { bash "$ROOT/scripts/board-setup.sh" "$BOARD" "$@"; }

stop_the_laptop() {
    if command -v powershell > /dev/null 2>&1; then
        powershell -NoProfile -Command "Get-Process -Name hecate-node,llama-server -ErrorAction SilentlyContinue | Stop-Process -Force -Confirm:\$false; Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -match 'hecate.handlers|npu-cell|embedding_judge' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -Confirm:\$false }" > /dev/null 2>&1
    else
        pkill -x hecate-node 2> /dev/null
        pkill -x llama-server 2> /dev/null
    fi
    sleep 8
}

# How many cells the laptop's door lists.
listed() {
    curl -s -m 3 -H "Authorization: Bearer $HECATE_TOKEN" http://127.0.0.1:8080/v1/tissue/catalogue 2> /dev/null \
        | "$PYTHON" -I -c "import json,sys
try: print(len(json.load(sys.stdin).get('cells', [])))
except Exception: print(0)" 2> /dev/null
}

# One arrangement: $1 its name, $2 whether the board takes part (yes|no), $3 a cell of the
# laptop to leave out (or nothing).
arrangement() {
    local name="$1" with_board="$2" less="${3:-}"
    local out="$OUT/$name.json" work="$OUT/$name"
    if [ -s "$out" ]; then
        # A run that is there is kept only if this binary made it: one made by another is
        # another product's answer under this day's name (asked for by two outside reviewers).
        if [ -s "$work/binary.txt" ] && ! grep -qF "$(sha256sum "$(command -v "$NODE" 2> /dev/null || echo "$NODE")" | cut -d' ' -f1)" "$work/binary.txt"; then
            say "$name: NOT RUN, there is a run of another binary under this name; move $out away first"
            return 1
        fi
        say "$name: already there"
        return 0
    fi
    mkdir -p "$work"
    # Which binary answered, by what it says it is and by its digest: a run that cannot say
    # which binary it measured is not a result (asked for by an outside reviewer).
    {
        "$NODE" --version
        sha256sum "$(command -v "$NODE" 2> /dev/null || echo "$NODE")"
    } > "$work/binary.txt" 2>&1 || true
    stop_the_laptop
    # A board whose cell could not be stopped may still be in the tissue: the arrangement
    # "without the board" would not be that. HECATE_DAY_NO_BOARD=1 goes on without it, to
    # rehearse the laptop's half where there is no board.
    # From here the board may have had its own cell stopped: it is given back when the day
    # ends, however it ends ([give_the_board_back]).
    local asked_before="$BOARD_ASKED"
    BOARD_ASKED=1
    if ! { board stop && board forget; } >> "$work/board.log" 2>&1; then
        if [ "${HECATE_DAY_NO_BOARD:-0}" != 1 ]; then
            say "$name: NOT RUN, the board's cell could not be stopped and made to forget (see $work/board.log)"
            return 1
        fi
        say "$name: the board does not answer; going on without it (HECATE_DAY_NO_BOARD=1)"
        BOARD_ASKED="$asked_before"
    fi
    rm -f "${USERPROFILE:-$HOME}"/.hecate/*-competence.json
    # The laptop's cells, without the one left out; and the names of their models.
    "$PYTHON" -I -c "
import json, sys
cells = [c for c in json.load(open(sys.argv[1]))['cells'] if c['name'] != sys.argv[2]]
json.dump({'cells': cells}, open(sys.argv[3] + '/cells.json', 'w'), indent=1)
print(len(cells))" "$HECATE_DAY_CELLS" "$less" "$work" > "$work/count.txt"
    local want
    want="$(cat "$work/count.txt")"
    (cd "$work" && HECATE_TOKEN="$HECATE_TOKEN" "$NODE" up --cells "$work/cells.json" \
        --models-dir "$HECATE_DAY_MODELS" --engine "$HECATE_DAY_ENGINE" --python "$PYTHON" > up.log 2>&1 &)
    local ready=0 round
    for round in $(seq 1 240); do
        ready="$(listed)"
        [ "${ready:-0}" -ge "$want" ] && break
        sleep 5
    done
    say "$name: the laptop's cells in the catalogue ${ready:-0} of $want"
    if [ "${ready:-0}" -lt "$want" ]; then say "$name: NOT RUN, the laptop's tissue did not come up whole"; return 1; fi
    if [ "$with_board" = yes ]; then
        if ! board up >> "$work/board.log" 2>&1; then
            say "$name: NOT RUN, the board's cell did not come up (see $work/board.log)"
            return 1
        fi
        want=$((want + 1))
        for round in $(seq 1 60); do
            ready="$(listed)"
            [ "${ready:-0}" -ge "$want" ] && break
            sleep 5
        done
        say "$name: with the board, cells in the catalogue ${ready:-0} of $want"
        if [ "${ready:-0}" -lt "$want" ]; then say "$name: NOT RUN, the laptop does not list the board's cell"; return 1; fi
    fi
    # The models of the cells as the tissue lists them: what the measurement is told to expect.
    local models
    models="$(curl -s -m 5 -H "Authorization: Bearer $HECATE_TOKEN" http://127.0.0.1:8080/v1/tissue/catalogue \
        | "$PYTHON" -I -c "import json,sys
print(','.join(dict.fromkeys(c.get('model','') for c in json.load(sys.stdin).get('cells', []) if c.get('model'))))")"
    say "$name: asking ($models)"
    local facts=()
    if [ -n "${HECATE_DAY_FACTS:-}" ]; then
        # shellcheck disable=SC2206
        facts=(--facts $HECATE_DAY_FACTS)
    fi
    local code=0
    (cd "$ROOT" && PYTHONDONTWRITEBYTECODE=1 HECATE_TOKEN="$HECATE_TOKEN" "$PYTHON" -I scripts/measure-coverage.py \
        --node http://127.0.0.1:8080 --cells "$models" --tissue-only \
        --bank "$BANK" --per-family "$PER_FAMILY" "${facts[@]}" \
        --teach examples/bank-verifiable.json --teach-tasks "$TEACH_TASKS" --only reasoning,code \
        --out "$work/partial.json" > "$work/run.log" 2>&1) || code=$?
    curl -s -m 5 -H "Authorization: Bearer $HECATE_TOKEN" http://127.0.0.1:8080/health > "$work/health-laptop.json" 2> /dev/null
    if [ "$with_board" = yes ]; then board status > "$work/board-status.txt" 2>&1 || true; fi
    # With the board means the board answered: a tissue that lists its cell and is never
    # answered by it gives a file like any other, and it is the laptop alone. The run is
    # kept apart, under a name that is not read as a result, unless the board's cell
    # proposed in it and is still listed at the end.
    if [ "$with_board" = yes ] && [ "$code" -eq 0 ] && [ -s "$work/partial.json" ]; then
        local of_the_board still
        of_the_board="$("$PYTHON" -I -c "
import json, sys
rows = json.load(open(sys.argv[1], encoding='utf-8'))['rows']
print(sum(1 for r in rows if sys.argv[2] in (r.get('proposed_by') or [])))" "$work/partial.json" "$BOARD_NODE" 2> /dev/null)"
        still="$(listed)"
        if [ "${of_the_board:-0}" -lt 1 ] || [ "${still:-0}" -lt "$want" ]; then
            mv "$work/partial.json" "$OUT/$name.not-valid.json"
            say "$name: NOT VALID, the board's cell proposed on ${of_the_board:-0} tasks and the tissue lists ${still:-0} of $want cells at the end; kept as $name.not-valid.json"
            return 1
        fi
        say "$name: the board's cell proposed on $of_the_board tasks"
    fi
    if [ "$code" -eq 0 ] && [ -s "$work/partial.json" ]; then mv "$work/partial.json" "$out"; fi
    say "$name: exit $code $(date +%H:%M)"
    return "$code"
}

# When the day ends the board is given back: a board that keeps a cell of its own as a
# service had it stopped for the tissue's, and would otherwise be left with none.
BOARD_ASKED=0
give_the_board_back() {
    if [ "$BOARD_ASKED" != 1 ]; then
        say "the board was not touched: nothing to give back"
        return 0
    fi
    if board alone >> "$OUT/day.log" 2>&1; then
        say "the board is back to its own cell"
    else
        say "the board's own cell was NOT started again: bash scripts/board-setup.sh $BOARD alone"
        return 1
    fi
}

run_named() {
    case "$1" in
        laptop) arrangement laptop no ;;
        board) arrangement board yes ;;
        board-less-one) arrangement board-less-one yes "$LESS" ;;
        laptop-again) arrangement laptop-again no ;;
        *) echo "  FAIL  unknown arrangement: $1" >&2; return 2 ;;
    esac
}

read_results() {
    local pair first second
    for pair in "laptop board" "laptop laptop-again" "laptop board-less-one"; do
        first="${pair% *}"; second="${pair#* }"
        if [ -s "$OUT/$first.json" ] && [ -s "$OUT/$second.json" ]; then
            printf '\n=== %s against %s\n' "$first" "$second"
            bash "$ROOT/scripts/read-run.sh" "$OUT/$first.json" --against "$OUT/$second.json" | tail -n 6
        fi
    done
    # Prediction 2 of the report: the tasks answered with a single answer in hand.
    "$PYTHON" -I -c "
import json, os, sys
for name in ('laptop', 'board', 'board-less-one', 'laptop-again'):
    path = os.path.join(sys.argv[1], name + '.json')
    if not os.path.exists(path):
        continue
    rows = [r for r in json.load(open(path, encoding='utf-8'))['rows'] if r['arm'] == 'hecate']
    one = sum(1 for r in rows if len(r.get('proposed') or []) == 1)
    board = sum(1 for r in rows if sys.argv[2] in (r.get('proposed_by') or []))
    print(f'{name:15s} right {sum(r[\"right\"] for r in rows):3d} of {len(rows)} · a single answer in hand: {one} · seconds {sum(r[\"seconds\"] for r in rows):.0f} · tasks the board\'s cell proposed on: {board}')
" "$OUT" "$BOARD_NODE"
}

if [ $# -lt 2 ] || [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    sed -n '3,46p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 2
fi
BOARD="$1"
MODE="$2"
shift 2
mkdir -p "$OUT"
case "$MODE" in
    rehearse)
        need
        # A bank that has been looked at, a few tasks: the commands, not a result.
        BANK="examples/bank-verifiable-test-12.json"; PER_FAMILY=3; TEACH_TASKS=16
        OUT="$OUT/rehearsal"; mkdir -p "$OUT"
        trap 'say "interrupted"; give_the_board_back; exit 130' INT TERM
        say "rehearsal started $(date)"
        arrangement laptop no && arrangement board yes
        given_back=0
        give_the_board_back || given_back=1
        read_results
        say "rehearsal done: nothing of it is a result"
        # A board left without its cell is not a rehearsal that ended well.
        exit "$given_back"
        ;;
    run)
        need
        # A day cut short leaves no board without its cell.
        trap 'say "interrupted"; give_the_board_back; exit 130' INT TERM
        say "started $(date)"
        if [ $# -eq 0 ]; then set -- laptop board board-less-one laptop-again; fi
        for name in "$@"; do run_named "$name" || true; done
        stop_the_laptop
        given_back=0
        give_the_board_back || given_back=1
        say "all done $(date)"
        read_results
        # A board left without its cell is not a day that ended well.
        exit "$given_back"
        ;;
    read) read_results ;;
    *)
        echo "  FAIL  unknown mode: $MODE" >&2
        exit 2
        ;;
esac
