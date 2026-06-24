set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

setup:
    uv python install 3.11
    uv run --python 3.11 python --version
    test -f requirements.txt
    test -f docs/RUN.md

smoke:
    uv run --python 3.11 python -m py_compile $(find . -maxdepth 1 -name '*.py' -print | sort)

lint:
    uvx ruff check --select E9,F63,F7,F82 .

test:
    bash docker/run pytest test.py

run:
    bash docker/psynet debug local

artifact-note label="run":
    mkdir -p docs
    note="docs/RUN_NOTE_$(date +%Y-%m-%d_%H%M%S)_{{label}}.md"; \
    { \
      printf '# Run Note - {{label}} - %s\n\n' "$(date +%Y-%m-%d)"; \
      printf '## Context\n- Machine: MacBook Pro M1 Pro, Apple Silicon.\n'; \
      printf -- '- Workspace: `%s`.\n' "$PWD"; \
      printf -- '- Goal: TODO\n\n'; \
      printf '## Command\n\n```bash\nTODO\n```\n\n'; \
      printf '## Result\n- Status: TODO\n- Output summary: TODO\n\n'; \
      printf '## Next Action\nTODO\n'; \
    } > "$note"; \
    printf '%s\n' "$note"
