PYTHON ?= python3
VENV_PYTHON := $(shell command -v $(PYTHON) 2>/dev/null)

.PHONY: lint test plantuml schema-lint clean sync-package-data wheel

lint:
	ruff check .
	ruff format --check .

test:
	pytest

schema-lint:
	@for f in tests/fixtures/valid_*.md; do \
	  PYTHONPATH=. $(PYTHON) ci/schema-lint.py "$$f" || exit 1; \
	done

plantuml:
	bash ci/plantuml-render.sh tests/fixtures/diagram.puml /tmp/diagram.png

sync-package-data:
	$(PYTHON) tools/sync_package_data.py

wheel: sync-package-data
	cd mcp_server && python -m build --wheel

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ */__pycache__ */*/__pycache__
