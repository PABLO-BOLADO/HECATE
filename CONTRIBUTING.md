# Contributing to HECATE

This repository is maintained without cloud CI: **verification is local and mandatory**. If
`just check` does not pass on your machine, the change does not go in.

- [Setting up the environment](#setting-up-the-environment)
- [Branch policy](#branch-policy)
- [Conventional Commits](#conventional-commits)
- [Pull request flow](#pull-request-flow)
- [Checklist before asking for review](#checklist-before-asking-for-review)
- [What may break and what may not](#what-may-break-and-what-may-not)

## Setting up the environment

Requirements: Rust (the `rust-toolchain` toolchain or newer), Python ≥ 3.10, `just` and Git.
On Windows, Git for Windows also provides the `bash` that the `.sh` scripts need.

```bash
rustup default stable                       # or whatever toolchain the repo asks for
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"    # Windows
.venv/bin/python   -m pip install -e ".[dev]"      # unix
rustup target add x86_64-pc-windows-gnu            # Windows only (GNU linker)
git config core.hooksPath .githooks                # or: bash scripts/install-hooks.sh
just doctor                                        # is everything there?
```

`just doctor` reports what is present and what is missing. It is the first thing to run when
something fails inexplicably.

## Branch policy

`main` is **protected**: it is only merged through a pull request, even though the repository
is public and the maintainer is a single person. The reason is not bureaucracy: `main` is
what `just audit` consumes, and a direct commit skips the review that the `pre-push` hook
cannot do (the hook checks that it passes, not that it is right).

Branch names:

| Prefix | For what | Example |
| --- | --- | --- |
| `feat/<scope>/<description>` | new functionality | `feat/router/latency-priority` |
| `fix/<scope>/<description>` | fixing a defect | `fix/worker-net/socket-leak` |
| `docs/<description>` | documentation only | `docs/scm-modularisation` |
| `perf/<scope>/<description>` | performance without behaviour change | `perf/profiler/bench-memory` |
| `refactor/<scope>/<description>` | restructuring without functional change | `refactor/workspace-core` |
| `test/<scope>/<description>` | tests only | `test/zoo/unknown-variant` |
| `chore/<description>` | tooling, dependencies, scaffolding | `chore/justfile` |

`<scope>` is the crate or the area, lowercase and hyphenated: `worker-net`, `scheduler`,
`router`, `profiler`, `orchestrator`, `dataplane`, `site`, `docs`.

**One branch, one subject.** A branch that fixes a defect and also reorders styles produces a
diff nobody can review and a `git bisect` that is useless.

## Conventional Commits

The subject follows the format:

```
<type>(<scope>): <imperative summary, lowercase, no trailing period>
```

Allowed types: `feat`, `fix`, `docs`, `perf`, `refactor`, `test`, `chore`.

Rules that are actually reviewed:

1. **The body explains why, not what.** The what is already in the diff. A commit that says
   "adds RwLock" says nothing; one that says *"with Mutex every request paid a mutual
   exclusion to read an already-created client"* does.
2. **Behaviour changes carry their measurement**, if there is one. If there is not, say so.
3. **One commit, one reason.** If the subject needs an "and", it is probably two commits.
4. **Never `git add -A` or `git add .`.** Explicit paths always. With `-A` you drag in work
   in progress unrelated to the commit; it happened once and it is documented in
   `docs/incidents/git-authorship.md`.

A real example from this repository:

```
perf(profiler): break the dependency chain of the memory benchmark

The benchmark read a buffer it also wrote, so the measured time included the
write and the read was serialised with it. The two buffers are separated so the
number is read bandwidth and not a mixture.
```

## Pull request flow

1. **Open a branch** from an up-to-date `main`, with the prefix from the table.
2. **Work in small commits**, each one green: `just check` must pass on every commit you
   publish, not just the last.
3. **Run the full verification** locally:

   ```bash
   just check     # lint + test (mandatory)
   just audit     # version, scaffolding, llms.txt and scripts/verify.sh
   ```

4. **Open the PR** with this minimum description:

   ```markdown
   ## Context
   What problem exists and why now.

   ## Change
   What the diff does, in two or three sentences.

   ## Verification run locally
   - [ ] `just check` green
   - [ ] `just audit` green
   - [ ] `cargo test --workspace`: N tests, 0 failures
   - [ ] `pytest`: N tests, 0 failures

   ## Risks and rollback
   What can break and how it is undone.
   ```

5. **Review**: even when the maintainer opens the PR, it is reviewed before merging. The goal
   is that the diff can still be read a year from now.

## Checklist before asking for review

- [ ] `just check` green (fmt, clippy with `-D warnings`, ruff, mypy, tests).
- [ ] `just audit` green (version aligned, scaffolding, `llms.txt`, `verify.sh`).
- [ ] If the public API of a crate in `crates/core/` changes, there is an ADR in `docs/adr/`.
- [ ] If a threshold or a declared guarantee changes, the documentation states the new number
      **and** the method it was obtained with.
- [ ] If it adds a `tokio::spawn`, it has a cancellation path (stored `JoinHandle` or
      `CancellationToken`) and a test that proves it.
- [ ] If it adds a lock, it is justified in `docs/performance/hot-paths.md`.
- [ ] No `unwrap()` in production code (tests may, with `allow`).
- [ ] The CHANGELOG has an entry under `## [Unreleased]`.

## What may break and what may not

| Group | Crates | Policy |
| --- | --- | --- |
| **Core** | `mesh-profiler`, `mesh-scheduler`, `mesh-router`, `mesh-worker-net`, `mesh-orchestrator` (plus `mesh-proto`, `mesh-discovery`, `hecate-node`) | Frozen API for v1.0. A breaking change needs an ADR and review. |
| **Experimental** | whatever lives in `crates/experimental/` | The API may change between minor commits. The quality may not: it passes the same checks. |

Detail and promotion criteria in [`docs/scm.md`](docs/scm.md).

### Hard project rules

1. **Zero cloud CI.** No GitHub Actions or equivalent services. The guarantee is
   `scripts/verify.sh` plus the `pre-push` hook.
2. **Zero stubs.** A `todo!()`, an `unimplemented!()` or a function returning a fixed value
   "for now" does not go in. If it is not there, the documentation says it is not there.
3. **Hybrid architecture.** What decides *who* runs *what* lives in Rust; what knows *how big
   a tensor is* lives in Python. A change that moves that frontier needs an ADR.
4. **A test is never deleted to make verification pass.** If a test gets in the way, it is
   because it found something: either the code is fixed or the contract change is justified
   in the PR.
