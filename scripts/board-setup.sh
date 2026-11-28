#!/usr/bin/env bash
#
# HECATE · sets a board up as a second node, from the laptop, over ssh.
#
# The guide for the day (docs/operations/second-node.md) is a list of commands typed on two
# machines. This runs the board's half from the laptop, one step at a time, and says after
# each step what it found. Every step can be run again: it looks before it does.
#
#   bash scripts/board-setup.sh <user@board> look       what the board is: nothing is changed
#   bash scripts/board-setup.sh <user@board> binary     copy hecate-node, check it starts
#   bash scripts/board-setup.sh <user@board> model      copy the model file
#   bash scripts/board-setup.sh <user@board> engine     build llama.cpp there (long; in the background)
#   bash scripts/board-setup.sh <user@board> engine-log how that build is going
#   bash scripts/board-setup.sh <user@board> check      hecate-node check, with the laptop as seed
#   bash scripts/board-setup.sh <user@board> up         start the cell, wait until it generates
#   bash scripts/board-setup.sh <user@board> status     is the cell up, what its node says
#   bash scripts/board-setup.sh <user@board> log        the last lines the cell and its engine wrote
#   bash scripts/board-setup.sh <user@board> stop       stop the cell and its engine
#   bash scripts/board-setup.sh <user@board> forget     remove what the board's node learnt of the cells
#   bash scripts/board-setup.sh <user@board> all        look, binary, model, then says what is next
#
# What it reads from the environment:
#   HECATE_TOKEN      the secret of the tissue (needed by check and up). It is sent to the board
#                     on the standard input of ssh and kept there in ~/.hecate/token, readable
#                     by its user only. The node on the board takes it from its environment
#                     and curl from a file: it is never an argument of a command (what `ps`
#                     shows) and never printed.
#   HECATE_LAPTOP     the address of the laptop's door, e.g. http://192.168.1.160:8080
#                     (needed by check and up)
#   HECATE_BOARD_BINARY  the ARM64 binary (default: what scripts/build-aarch64.sh wrote)
#   HECATE_BOARD_MODEL   the model file to copy (default: the Phi-3.5-mini of the guide, if it is
#                        where the guide's download put it)
#   HECATE_BOARD_ENGINE_COMMIT  the commit of llama.cpp to build (default: the laptop's, 19cce69)
#   HECATE_BOARD_UP      what else to give `up` (default: --draft none --engine-slots 1)
#   HECATE_SSH           the ssh command (default: ssh). Options go here: "ssh -p 2222"
#   HECATE_SCP           the scp command, if it cannot be told from HECATE_SSH ("scp -P 2222")
#
# Nothing here has been run against a board. Its steps were run against this script's own
# `--self-test`, which checks the pieces that need no board. Exit code: 0 when the step did
# what it says, 1 when it did not, 2 when something it needs is missing.

set -Euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/target}"
BINARY="${HECATE_BOARD_BINARY:-$TARGET_DIR/aarch64-unknown-linux-gnu/release/hecate-node}"
MODEL="${HECATE_BOARD_MODEL:-C:/hecate-engines/models-board/Phi-3.5-mini-instruct-Q4_K_M.gguf}"
ENGINE_COMMIT="${HECATE_BOARD_ENGINE_COMMIT:-19cce69}"
UP_OPTIONS="${HECATE_BOARD_UP:---draft none --engine-slots 1}"
SSH="${HECATE_SSH:-ssh}"
# Where everything of HECATE lives on the board: one folder in the home of its user.
HOME_ON_BOARD='$HOME/hecate'
# The newest C library the binary asks for (scripts/build-aarch64.sh reads it when it builds).
GLIBC_NEEDED="2.30"

say() { printf '  %s\n' "$1"; }
good() { printf '  ok    %s\n' "$1"; }
bad() { printf '  FAIL  %s\n' "$1" >&2; }
note() { printf '  note  %s\n' "$1"; }

# Whether version $1 is at least version $2 (dotted numbers).
at_least() {
    [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | head -1)" = "$2" ]
}

# The scp that goes with $SSH: the same options, with -P for the port.
copy_command() {
    if [ -n "${HECATE_SCP:-}" ]; then
        printf '%s' "$HECATE_SCP"
        return
    fi
    local command="${SSH/#ssh/scp}"
    printf '%s' "${command/ -p / -P }"
}

# Copies a file to the board. The destination is relative to the home of its user.
copy_to_board() {
    # shellcheck disable=SC2046
    $(copy_command) -q -o BatchMode=yes -o ConnectTimeout=10 "$1" "$BOARD:$2"
}

# Runs a script on the board. It is sent on the standard input of a bash there: nothing of
# it is an argument, so no shell on either side —nor the path conversion of Git Bash— reads
# it before that bash does, whatever the login shell of the board's user is.
on_board() {
    # shellcheck disable=SC2086
    printf '%s\n' "$1" | $SSH -o BatchMode=yes -o ConnectTimeout=10 "$BOARD" bash -s
}

# What the operator passes on to the node is typed on the laptop and run on the board: it is
# checked to be what it says, an address and a list of options, before it travels.
checked_values() {
    case "${HECATE_LAPTOP:-}" in
        *[!A-Za-z0-9.:/_-]*)
            bad "HECATE_LAPTOP has characters an address does not have"
            exit 2
            ;;
    esac
    case "$UP_OPTIONS" in
        *[!A-Za-z0-9\ .:/_=,-]*)
            bad "HECATE_BOARD_UP has characters the options of \`up\` do not have"
            exit 2
            ;;
    esac
    case "$ENGINE_COMMIT" in
        "" | *[!0-9a-f]*)
            bad "HECATE_BOARD_ENGINE_COMMIT is not a commit: hexadecimal digits only"
            exit 2
            ;;
    esac
    case "$(basename "$MODEL")" in
        *[!A-Za-z0-9._-]*)
            bad "the name of the model file has characters other than letters, digits, dot, dash and underscore: rename it"
            exit 2
            ;;
    esac
}

need_token_and_laptop() {
    if [ -z "${HECATE_TOKEN:-}" ]; then
        bad "HECATE_TOKEN is not set: the secret both cells share"
        exit 2
    fi
    if [ -z "${HECATE_LAPTOP:-}" ]; then
        bad "HECATE_LAPTOP is not set: the door of the laptop's cell, e.g. http://192.168.1.160:8080"
        exit 2
    fi
    checked_values
}

# Puts the token on the board without it ever being an argument: it travels on the standard
# input of ssh and is written to a file only its user can read.
send_token() {
    # shellcheck disable=SC2086
    printf '%s' "$HECATE_TOKEN" | $SSH -o BatchMode=yes -o ConnectTimeout=10 "$BOARD" \
        'umask 077 && mkdir -p ~/.hecate && chmod 700 ~/.hecate && cat > ~/.hecate/token \
         && printf "Authorization: Bearer %s\n" "$(cat ~/.hecate/token)" > ~/.hecate/header \
         && chmod 600 ~/.hecate/token ~/.hecate/header'
}

step_look() {
    printf 'the board %s\n' "$BOARD"
    local seen
    if ! seen="$(on_board '
        echo "arch=$(uname -m)"
        echo "kernel=$(uname -r)"
        echo "glibc=$(ldd --version 2>/dev/null | head -1 | grep -o "[0-9]*\.[0-9]*$")"
        echo "jetson=$( [ -f /etc/nv_tegra_release ] && head -1 /etc/nv_tegra_release | tr -d "#" | cut -c1-60 || echo no)"
        echo "memory_free_mib=$(awk "/MemAvailable/ {print int(\$2/1024)}" /proc/meminfo)"
        echo "memory_total_mib=$(awk "/MemTotal/ {print int(\$2/1024)}" /proc/meminfo)"
        echo "disk_free_mib=$(df -m --output=avail "$HOME" | tail -1 | tr -d " ")"
        echo "cmake=$(command -v cmake >/dev/null && cmake --version | head -1 | grep -o "[0-9.]*$" || echo no)"
        echo "git=$(command -v git >/dev/null && echo yes || echo no)"
        echo "cuda=$(ls -d /usr/local/cuda* 2>/dev/null | head -1 || true)"
        echo "nvcc=$( (command -v nvcc || ls /usr/local/cuda/bin/nvcc) 2>/dev/null | head -1)"
        echo "engine=$(ls $HOME/hecate/llama.cpp/build/bin/llama-server 2>/dev/null || true)"
        echo "node=$(ls $HOME/hecate/hecate-node 2>/dev/null || true)"
        echo "models=$(ls $HOME/hecate/models/*.gguf 2>/dev/null | wc -l)"
        echo "address=$(hostname -I 2>/dev/null | cut -d" " -f1)"
        echo "compiler=$(command -v g++ >/dev/null && command -v make >/dev/null && echo yes || echo no)"
        echo "curl=$(command -v curl >/dev/null && echo yes || echo no)"
        echo "python3=$(command -v python3 >/dev/null && echo yes || echo no)"
        echo "port=$( (ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null) | grep -c ":8080 " )"
        echo "swap_mib=$(awk "/SwapTotal/ {print int(\$2/1024)}" /proc/meminfo)"
        echo "running=$(pgrep -x hecate-node >/dev/null 2>&1 && echo node; pgrep -x llama-server >/dev/null 2>&1 && echo engine)"
    ')"; then
        bad "the board does not answer over ssh: \`$SSH $BOARD\` has to open a shell without asking for a password (ssh-copy-id)"
        return 1
    fi
    local arch glibc jetson free total disk cmake git nvcc engine node models address
    arch="$(printf '%s\n' "$seen" | sed -n 's/^arch=//p')"
    glibc="$(printf '%s\n' "$seen" | sed -n 's/^glibc=//p')"
    jetson="$(printf '%s\n' "$seen" | sed -n 's/^jetson=//p')"
    free="$(printf '%s\n' "$seen" | sed -n 's/^memory_free_mib=//p')"
    total="$(printf '%s\n' "$seen" | sed -n 's/^memory_total_mib=//p')"
    disk="$(printf '%s\n' "$seen" | sed -n 's/^disk_free_mib=//p')"
    cmake="$(printf '%s\n' "$seen" | sed -n 's/^cmake=//p')"
    git="$(printf '%s\n' "$seen" | sed -n 's/^git=//p')"
    nvcc="$(printf '%s\n' "$seen" | sed -n 's/^nvcc=//p')"
    engine="$(printf '%s\n' "$seen" | sed -n 's/^engine=//p')"
    node="$(printf '%s\n' "$seen" | sed -n 's/^node=//p')"
    models="$(printf '%s\n' "$seen" | sed -n 's/^models=//p')"
    address="$(printf '%s\n' "$seen" | sed -n 's/^address=//p')"
    local failed=0
    if [ "$arch" = aarch64 ]; then good "64-bit ARM ($arch)"; else bad "the board says it is \`$arch\`, and the binary is for aarch64"; failed=1; fi
    if [ -n "$glibc" ] && at_least "$glibc" "$GLIBC_NEEDED"; then
        good "its C library is glibc $glibc; the binary asks for $GLIBC_NEEDED or newer"
    else
        bad "its C library is glibc ${glibc:-unknown} and the binary asks for $GLIBC_NEEDED: build on the board (scripts/build-aarch64.sh --native)"
        failed=1
    fi
    if [ "$jetson" != no ]; then good "a Jetson: $jetson"; else note "no /etc/nv_tegra_release: the node will not take it for a Jetson; start the cell with --accelerator shared if it has a GPU on its system memory"; fi
    say "memory: ${free:-?} MiB free of ${total:-?} · disk: ${disk:-?} MiB free · its address: ${address:-?}"
    if [ -n "$free" ] && [ "$free" -lt 4500 ]; then note "under 4,5 GiB free: the model of the guide (2,2 GiB and its context) will be tight; close what else runs there"; fi
    if [ -n "$disk" ] && [ "$disk" -lt 6000 ]; then note "under 6 GiB of disk: the engine's build and one model need about that"; fi
    if [ "$git" = yes ] && [ "$cmake" != no ]; then good "git and cmake $cmake are there, to build the engine"; else note "to build the engine the board needs git and cmake: sudo apt-get install -y git cmake build-essential"; fi
    if [ -n "$nvcc" ]; then good "the CUDA compiler is there: $nvcc"; else note "no nvcc found: the engine would be built for the processor (install the CUDA toolkit of JetPack, or accept a slow cell)"; fi
    local field
    field() { printf '%s\n' "$seen" | sed -n "s/^$1=//p" | tr '\n' ' ' | sed 's/ *$//'; }
    if [ "$(field compiler)" = yes ]; then good "a C++ compiler and make are there"; else note "no g++ or make: sudo apt-get install -y build-essential"; fi
    if [ "$(field curl)" != yes ]; then note "no curl on the board: \`status\` will not read the node"; fi
    if [ "$(field port)" != 0 ] && [ -z "$(field running)" ]; then note "something that is not HECATE listens on port 8080 of the board"; fi
    if [ -n "$(field running)" ]; then note "already running on the board: $(field running)"; fi
    say "swap: $(field swap_mib) MiB (a board with none stops a build that runs out of memory)"
    # Whether the board reaches the laptop: asked now, before gigabytes are copied.
    if [ -n "${HECATE_LAPTOP:-}" ]; then
        checked_values
        local reached
        reached="$(on_board "command -v curl >/dev/null || { echo nocurl; exit 0; }; curl -s -m 5 -o /dev/null -w '%{http_code}' $HECATE_LAPTOP/health" 2>/dev/null || true)"
        case "$reached" in
            nocurl) note "no curl on the board: whether it reaches the laptop was not looked at (sudo apt-get install -y curl)" ;;
            # 400 is the door of a tissue with a token saying it speaks its TLS to other
            # machines: curl was heard, which is what is asked here.
            200 | 400 | 401) good "the board reaches the laptop's door ($HECATE_LAPTOP answered $reached)" ;;
            *) bad "the board does not reach $HECATE_LAPTOP (it answered \`${reached:-nothing}\`): the laptop's cell is not up, or its firewall closes port 8080"; failed=1 ;;
        esac
    else
        note "HECATE_LAPTOP is not set: whether the board reaches the laptop was not looked at"
    fi
    if [ -n "$node" ]; then good "hecate-node is on the board"; else say "hecate-node is not on the board yet (step: binary)"; fi
    say "model files on the board: ${models:-0} (step: model)"
    if [ -n "$engine" ]; then good "the engine is built"; else say "the engine is not built yet (step: engine)"; fi
    return "$failed"
}

step_binary() {
    if [ ! -f "$BINARY" ]; then
        bad "no ARM64 binary at $BINARY: bash scripts/build-aarch64.sh, or set HECATE_BOARD_BINARY"
        exit 2
    fi
    local here there
    here="$(sha256sum "$BINARY" | cut -d' ' -f1)"
    on_board "mkdir -p $HOME_ON_BOARD/models" || { bad "the board does not answer"; return 1; }
    there="$(on_board "sha256sum $HOME_ON_BOARD/hecate-node 2>/dev/null | cut -d' ' -f1" || true)"
    if [ "$here" = "$there" ]; then
        good "the board already has this binary"
    else
        say "copying the binary ($(du -h "$BINARY" | cut -f1))"
        copy_to_board "$BINARY" "hecate/hecate-node.new" || { bad "the copy failed"; return 1; }
        on_board "chmod +x $HOME_ON_BOARD/hecate-node.new && mv $HOME_ON_BOARD/hecate-node.new $HOME_ON_BOARD/hecate-node"
        there="$(on_board "sha256sum $HOME_ON_BOARD/hecate-node | cut -d' ' -f1")"
        if [ "$here" != "$there" ]; then bad "the copy on the board is not the file that was sent"; return 1; fi
        good "copied, and it is the same file on both sides"
    fi
    # The first time this binary runs anywhere but the machine it was built on.
    local version
    if version="$(on_board "$HOME_ON_BOARD/hecate-node --version" 2>&1)"; then
        good "it starts on the board: $version"
    else
        bad "it does not start on the board: $version"
        note "see \"If the binary does not start\" in docs/operations/second-node.md"
        return 1
    fi
    case "$version" in
        *aarch64-linux*) ;;
        *) note "it says it was built for something else than aarch64-linux" ;;
    esac
}

step_model() {
    if [ ! -f "$MODEL" ]; then
        bad "no model file at $MODEL: set HECATE_BOARD_MODEL"
        exit 2
    fi
    checked_values
    local name size there sum sum_there
    name="$(basename "$MODEL")"
    size="$(wc -c < "$MODEL" | tr -d ' ')"
    # The same bytes, not the same number of them: a copy cut and resumed, or a disk that
    # wrote badly, keeps the size (asked for by an outside reviewer on 2026-11-25).
    sum="$(sha256sum "$MODEL" | cut -c1-64)"
    there="$(on_board "(wc -c < $HOME_ON_BOARD/models/$name) 2>/dev/null | tr -d ' '" || true)"
    if [ "$size" = "$there" ]; then
        sum_there="$(on_board "sha256sum $HOME_ON_BOARD/models/$name | cut -c1-64" || true)"
        if [ "$sum" = "$sum_there" ]; then
            good "the board already has $name ($size bytes, the same digest)"
            return 0
        fi
        note "the board has a $name of the same size and another digest: it is copied again"
    fi
    say "copying $name ($(du -h "$MODEL" | cut -f1)): minutes on a wireless network"
    on_board "mkdir -p $HOME_ON_BOARD/models"
    copy_to_board "$MODEL" "hecate/models/$name.part" || { bad "the copy failed"; return 1; }
    on_board "mv $HOME_ON_BOARD/models/$name.part $HOME_ON_BOARD/models/$name"
    there="$(on_board "wc -c < $HOME_ON_BOARD/models/$name | tr -d ' '")"
    if [ "$size" != "$there" ]; then bad "the file on the board has $there bytes and the one sent has $size"; return 1; fi
    sum_there="$(on_board "sha256sum $HOME_ON_BOARD/models/$name | cut -c1-64" || true)"
    if [ "$sum" != "$sum_there" ]; then bad "the file on the board does not have the digest of the one sent"; return 1; fi
    good "copied: $name"
    local others
    others="$(on_board "ls $HOME_ON_BOARD/models/*.gguf | wc -l")"
    if [ "${others:-1}" -gt 1 ]; then note "the board has $others model files: \`up\` chooses the largest that fits; name one with HECATE_BOARD_UP='--model <name> …' if that is not the one meant"; fi
}

step_engine() {
    checked_values
    if on_board "test -x $HOME_ON_BOARD/llama.cpp/build/bin/llama-server"; then
        good "the engine is built: $(on_board "$HOME_ON_BOARD/llama.cpp/build/bin/llama-server --version 2>&1 | head -1")"
        local built
        built="$(on_board "cat $HOME_ON_BOARD/engine-built.txt 2>/dev/null" || true)"
        say "built as: ${built:-not written down (this script did not build it)}"
        case "$built" in
            "$ENGINE_COMMIT "*) ;;
            *) note "that is not the commit asked for ($ENGINE_COMMIT): to build it again, remove ~/hecate/llama.cpp/build on the board and run this step" ;;
        esac
        case "$built" in
            *processor*) note "it was built for the processor, without CUDA: the cell will be slow" ;;
        esac
        return 0
    fi
    if on_board "pgrep -f '[c]make --build build' >/dev/null"; then
        say "the build is running: bash scripts/board-setup.sh $BOARD engine-log"
        return 0
    fi
    say "starting the build of llama.cpp at $ENGINE_COMMIT on the board, in the background"
    # Two jobs: a board with 8 GB runs out of memory with more. With CUDA when its compiler is
    # there, for the processor when it is not — said in the log's first line.
    on_board "
        mkdir -p $HOME_ON_BOARD && cd $HOME_ON_BOARD || exit 1
        setsid nohup bash -c '
            set -e
            export PATH=/usr/local/cuda/bin:\$PATH
            if [ ! -d llama.cpp ]; then git clone https://github.com/ggml-org/llama.cpp; fi
            cd llama.cpp
            git fetch --quiet origin || true
            git checkout --quiet --detach $ENGINE_COMMIT
            if command -v nvcc >/dev/null; then
                echo \"HECATE: building with CUDA\"
                built=CUDA
                cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON
            else
                echo \"HECATE: no nvcc, building for the processor\"
                built=processor
                cmake -B build -DCMAKE_BUILD_TYPE=Release
            fi
            cmake --build build --config Release -j 2 --target llama-server
            echo \"$ENGINE_COMMIT \$built\" > ../engine-built.txt
            echo \"HECATE: build finished\"
        ' < /dev/null > engine-build.log 2>&1 &
        echo started
    " || { bad "the build could not be started"; return 1; }
    good "started; it takes a long while. Follow it with: bash scripts/board-setup.sh $BOARD engine-log"
}

step_engine_log() {
    on_board "tail -n 15 $HOME_ON_BOARD/engine-build.log 2>/dev/null || echo 'no build log on the board'"
    if on_board "test -x $HOME_ON_BOARD/llama.cpp/build/bin/llama-server"; then
        good "the engine is built"
    elif on_board "pgrep -f '[c]make --build build' >/dev/null"; then
        say "still building"
    else
        bad "the build is not running and there is no engine: read the log above"
        return 1
    fi
}

# The options `check` and `up` share. The token is read on the board from its file.
node_options() {
    printf '%s' "--models-dir $HOME_ON_BOARD/models --engine $HOME_ON_BOARD/llama.cpp/build/bin/llama-server --node-id board --ingress-seed $HECATE_LAPTOP $UP_OPTIONS"
}

step_check() {
    need_token_and_laptop
    send_token || { bad "the token could not be put on the board"; return 1; }
    on_board "cd $HOME_ON_BOARD && HECATE_TOKEN=\"\$(cat ~/.hecate/token)\" ./hecate-node check $(node_options)"
}

step_up() {
    need_token_and_laptop
    send_token || { bad "the token could not be put on the board"; return 1; }
    if on_board "pgrep -x hecate-node >/dev/null"; then
        note "a cell is already running on the board: stop it first (step: stop) to start it again"
        step_status
        return $?
    fi
    # Detached from this ssh session: its own session, nothing of ssh's on its input or output.
    # Only the node goes to the background: a whole list sent there would keep the session's
    # output. The log is emptied before the node starts, so a line of an earlier start is not
    # read as this one's, and only the board's user reads it.
    on_board "cd $HOME_ON_BOARD || exit 1
              umask 077
              : > cell.log
              chmod 600 cell.log
              export HECATE_TOKEN=\"\$(cat ~/.hecate/token)\"
              setsid nohup ./hecate-node up $(node_options) < /dev/null >> cell.log 2>&1 &
              echo \$! > cell.pid
              echo started" || { bad "the cell could not be started"; return 1; }
    say "the cell is starting; waiting for it to generate (the engine loads the model first)"
    sleep 3
    local waited=0 answered
    while [ "$waited" -lt 360 ]; do
        if on_board "sed 's/\x1b\[[0-9;]*m//g' $HOME_ON_BOARD/cell.log | grep -q 'the cell generates'"; then
            good "$(on_board "sed 's/\x1b\[[0-9;]*m//g' $HOME_ON_BOARD/cell.log | grep 'the cell generates' | tail -1 | cut -c1-200")"
            on_board "sed 's/\x1b\[[0-9;]*m//g' $HOME_ON_BOARD/cell.log | grep -E 'the machine this cell runs on|the model this cell serves|runs on the processor|slow' | cut -c1-220"
            return 0
        fi
        # Three answers: the node is there, it is not, or the board did not say.
        answered="$(on_board "pgrep -x hecate-node >/dev/null && echo there || echo gone" 2>/dev/null || true)"
        if [ -z "$answered" ]; then
            note "the board did not answer over ssh this time; asking again"
        elif [ "$answered" = gone ]; then
            bad "the cell stopped while starting; what it wrote last:"
            on_board "tail -n 25 $HOME_ON_BOARD/cell.log | sed 's/\x1b\[[0-9;]*m//g'"
            return 1
        fi
        sleep 5
        waited=$((waited + 5))
    done
    bad "the cell did not generate in six minutes; what it wrote last:"
    on_board "tail -n 15 $HOME_ON_BOARD/cell.log | sed 's/\x1b\[[0-9;]*m//g'"
    return 1
}

step_status() {
    if on_board "pgrep -x hecate-node >/dev/null"; then
        good "the cell is running on the board"
    else
        bad "no cell is running on the board"
        return 1
    fi
    on_board "curl -s -m 5 -H @\$HOME/.hecate/header http://127.0.0.1:8080/health \
        | python3 -c 'import json,sys
h=json.load(sys.stdin)
t=h.get(\"tissue\",{})
print(\"  node\", h.get(\"node\"), \"· model\", h.get(\"model\"), \"· cells it reaches:\", t.get(\"reachable\"), \"of\", t.get(\"cells\"))
print(\"  between nodes:\", h.get(\"between_nodes\"))' 2>/dev/null || echo '  its /health could not be read'"
    on_board "command -v tegrastats >/dev/null && (timeout 2 tegrastats --interval 1000 2>/dev/null | head -1 | cut -c1-200) || true"
}

step_log() {
    say "the cell:"
    on_board "tail -n 20 $HOME_ON_BOARD/cell.log 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' || echo 'no log'"
    say "its engine:"
    on_board "tail -n 12 /tmp/hecate-engine-board.log 2>/dev/null || echo 'no engine log'"
}

step_stop() {
    # The node first, by a signal it handles: it stops its engine. Then an engine left behind.
    # Every hecate-node and llama-server of this user: the board is taken to carry one cell.
    on_board "pkill -INT -x hecate-node 2>/dev/null
              for round in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do pgrep -x hecate-node >/dev/null || break; sleep 1; done
              pkill -x hecate-node 2>/dev/null; pkill -x llama-server 2>/dev/null; rm -f $HOME_ON_BOARD/cell.pid; true"
    # Three answers, not two: an ssh that fails is not "nothing runs there".
    local left
    left="$(on_board "(pgrep -x hecate-node >/dev/null || pgrep -x llama-server >/dev/null) && echo running || echo nothing" 2> /dev/null || true)"
    case "$left" in
        nothing) good "nothing of the cell runs on the board" ;;
        running)
            bad "something of the cell is still running on the board"
            return 1
            ;;
        *)
            bad "the board did not answer over ssh: whether the cell runs there is not known"
            return 1
            ;;
    esac
}

step_forget() {
    if ! on_board "rm -f ~/.hecate/*-competence.json" > /dev/null 2>&1; then
        bad "the board did not answer over ssh: what its node learnt is still there"
        return 1
    fi
    good "what the board's node had learnt of the cells is removed (a measurement starts from nothing)"
}

self_test() {
    local failed=0
    at_least 2.35 2.30 || { echo "FAIL at_least 2.35 2.30"; failed=1; }
    at_least 2.30 2.30 || { echo "FAIL at_least 2.30 2.30"; failed=1; }
    if at_least 2.27 2.30; then echo "FAIL at_least 2.27 2.30"; failed=1; fi
    if at_least 2.9 2.30; then echo "FAIL at_least 2.9 2.30 (2.9 is older than 2.30)"; failed=1; fi
    SSH="ssh -p 2222"
    [ "$(copy_command)" = "scp -P 2222" ] || { echo "FAIL copy_command: $(copy_command)"; failed=1; }
    SSH="ssh"
    [ "$(copy_command)" = "scp" ] || { echo "FAIL copy_command: $(copy_command)"; failed=1; }
    # What is run on the board arrives there as it was written: quotes, dollars and all.
    local sent='echo "a $HOME b" && echo '"'"'c d'"'"''
    local arrived
    arrived="$(printf '%s\n' "$sent" | bash -s)"
    [ "$arrived" = "$(bash -c "$sent")" ] || { echo "FAIL quoting: $arrived"; failed=1; }
    # The token never appears among the arguments of what is run on the board.
    HECATE_LAPTOP="http://192.0.2.1:8080"
    case "$(node_options)" in
        *token*) echo "FAIL: the options of the node name the token"; failed=1 ;;
    esac
    # pgrep is given a pattern that does not match the command that carries it.
    case "$(declare -f step_engine step_engine_log)" in
        *"pgrep -f 'cmake"*) echo "FAIL: pgrep would find its own command line"; failed=1 ;;
    esac
    # An address or options that carry a command are refused.
    if (HECATE_LAPTOP='http://x:8080;reboot' checked_values) > /dev/null 2>&1; then
        echo "FAIL: an address with a command in it was let through"; failed=1
    fi
    if (UP_OPTIONS='--draft none $(reboot)' checked_values) > /dev/null 2>&1; then
        echo "FAIL: options with a command in them were let through"; failed=1
    fi
    (HECATE_LAPTOP='http://192.168.1.160:8080' UP_OPTIONS='--draft none --engine-slots 1 --model phi-3.5' checked_values) > /dev/null 2>&1 \
        || { echo "FAIL: an ordinary address and options were refused"; failed=1; }
    if (ENGINE_COMMIT='19cce69;reboot' checked_values) > /dev/null 2>&1; then
        echo "FAIL: a commit with a command in it was let through"; failed=1
    fi
    if (MODEL='/x/a model$(reboot).gguf' checked_values) > /dev/null 2>&1; then
        echo "FAIL: a model name with a command in it was let through"; failed=1
    fi
    if [ "$failed" -eq 0 ]; then echo "self-test: ok"; else echo "self-test: FAILED"; fi
    return "$failed"
}

if [ "${1:-}" = "--self-test" ]; then
    self_test
    exit $?
fi
if [ $# -lt 2 ] || [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    sed -n '3,36p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 2
fi
BOARD="$1"
case "$2" in
    look) step_look ;;
    binary) step_binary ;;
    model) step_model ;;
    engine) step_engine ;;
    engine-log) step_engine_log ;;
    check) step_check ;;
    up) step_up ;;
    status) step_status ;;
    log) step_log ;;
    stop) step_stop ;;
    forget) step_forget ;;
    all)
        step_look && step_binary && step_model || exit 1
        say "next: \`engine\` (long), then with HECATE_TOKEN and HECATE_LAPTOP set: \`check\` and \`up\`"
        ;;
    *)
        bad "unknown step: $2"
        exit 2
        ;;
esac
