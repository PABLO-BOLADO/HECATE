# Legacy scripts

Scripts moved here on 2026-12-21 by the cleanup of commit `dc5fdd3f` (`v4.22.0`, round 104). The
audit found that no file in `scripts/`, `.github/`, `justfile`, `docs/` or `examples/` named any
of them (the only mention was each script's own usage line), so they were not part of the gate
and not called by anything. They are kept instead of deleted (R123: a superseded artifact is
marked, not erased) and can be taken back from here if one is needed.

| script | moved from | what it did |
| --- | --- | --- |
| `_pool_count.py` | `scripts/` | helper that counted pool entries |
| `oled-status.py` | `scripts/board/` | status on a board OLED display |
| `build-diagnostico-ejes-v82.py` | `scripts/` | built the v82 axis diagnosis |
| `cierra-fase-v93.py` | `scripts/` | closed a phase of round 93 |
| `cierra-fase.py` | `scripts/` | closed a phase (generic) |
| `compara-mismas-tareas-v93.py` | `scripts/` | compared the same tasks of round 93 |
| `cuenta-reglas-detalle.py` | `scripts/` | counted rules in detail |
| `diagnostica-depuracion-v95.py` | `scripts/` | diagnosed a debug of round 95 |
| `preflight-sabe-fallar.py` | `scripts/` | preflight of a rule that knows how to fail |
| `progreso-medida-v93.py` | `scripts/` | measured progress of round 93 |
| `sha-fase-v93.py` | `scripts/` | hashed a phase of round 93 |

They are listed in [`docs/operations/saneamiento-2026-12.md`](../../docs/operations/saneamiento-2026-12.md).
`ruff check` and `ruff format --check` still run over `scripts/legacy/` because they run over `.`.
