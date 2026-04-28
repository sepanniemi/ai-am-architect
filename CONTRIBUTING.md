# Contributing to A(I) am Architect

Thanks for your interest! This project is open-source under Apache-2.0.

## Dev setup

```bash
git clone https://github.com/sepanniemi/ai-am-architect
cd ai-am-architect
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
make test
```

## Pull requests

- Open an issue first for non-trivial changes.
- All PRs run `ruff`, `pytest`, schema-lint, and PlantUML render in CI.
- Add tests for behavior changes.
- Sign your commits (`git commit -s`) — Developer Certificate of Origin applies.

## Reporting issues

Use GitHub Issues. For security vulnerabilities, see `SECURITY.md`.
