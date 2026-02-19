# Contributing

Thanks for contributing to Daily Planner.

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run Checks

```bash
pytest
python -m py_compile app.py planner/*.py integrations/*.py system/*.py system/scripts/*.py
```

## Guidelines

- Keep changes focused and incremental.
- Do not commit secrets (`.env`, tokens, credentials).
- Add or update tests when behavior changes.
- Keep UI changes keyboard-friendly and space-efficient.
