# DDIA Study — task runner. Targets marked (P1.x) are implemented in that unit.
PY ?= python3

.PHONY: help dev test validate content-sync state extract

help:
	@echo "make dev           run backend + frontend (P1.3)"
	@echo "make test          backend + frontend tests (P1.1+)"
	@echo "make validate      validate content/ against schemas (P1.1)"
	@echo "make content-sync  validate + upsert content into SQLite and FTS (P1.1)"
	@echo "make state         regenerate docs/build/STATE.md from build-state.json"
	@echo "make extract       re-run Phase 0 PDF extraction into source/ (needs poppler-utils)"

state:
	$(PY) scripts/render_state.py

extract:
	$(PY) scripts/extract_pdf.py

dev test validate content-sync:
	@echo "'make $@' is not implemented yet (see docs/build/STATE.md)"; exit 1
