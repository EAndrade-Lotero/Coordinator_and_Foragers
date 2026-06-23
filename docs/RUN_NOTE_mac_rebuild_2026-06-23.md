# Run Note - Mac Rebuild Smoke Test - 2026-06-23

## Context
- Machine: MacBook Pro M1 Pro, Apple Silicon.
- Workspace: `/Users/thom/Projects/research/Coordinator_and_Foragers`.
- Goal: verify the freshly rebuilt Mac can execute a minimal repo-level check before installing the full Docker/PsyNet stack.

## Command

```bash
uv run --python 3.11 python -m py_compile $(find . -maxdepth 1 -name '*.py' -print | sort)
```

## Result
- Status: pass.
- Python: uv-managed Python 3.11.
- Scope: all top-level Python files in the repository parsed successfully.
- No Docker, PsyNet, Dallinger, database, or Redis services were installed or started.

## Next Step
Read the PsyNet virtual-environment path before deciding whether to install Docker Desktop. The repository docs currently recommend Docker for the full experiment run, but this rebuild intentionally stops at the first lightweight artifact.
