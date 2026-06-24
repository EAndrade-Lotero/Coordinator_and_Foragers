# Run Note - Ultra Productivity Smoke Test - 2026-06-24

## Context
- Machine: MacBook Pro M1 Pro, Apple Silicon.
- Workspace: `/Users/thom/Projects/research/Coordinator_and_Foragers`.
- Goal: verify the new research-output command layer produces a fast, reproducible artifact without requiring Docker/PsyNet services.

## Command

```bash
just setup
just smoke
just lint
```

Equivalent underlying command:

```bash
uv run --python 3.11 python -m py_compile $(find . -maxdepth 1 -name '*.py' -print | sort)
```

## Result
- Status: passed.
- Scope: top-level Python files only.
- Python: `3.11.15` through `uv`.
- `just smoke` compiled the top-level Python files successfully.
- `just lint` passed with `ruff check --select E9,F63,F7,F82 .`.
- During lint, I found and fixed a pre-existing undefined-name bug:
  `helper_classes.py` referenced `COORDINATOR_ENDOWMENT`, while the repo defines
  and imports `COORDINATOR_INITIAL_ENDOWMENT`.
- Docker, PsyNet, Dallinger, database, and Redis are intentionally not started by this smoke check.

## Next Action
Use `just run` only when the local PsyNet/Docker runtime is intentionally being tested.
