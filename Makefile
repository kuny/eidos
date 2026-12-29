PYTHON ?= python3

.PHONY: test test-evidence test-tmux-guard test-schema

test: test-evidence test-tmux-guard test-schema

test-evidence:
	$(PYTHON) -m unittest discover -s tests -p 'test_evidence.py' -v

test-tmux-guard:
	$(PYTHON) -m unittest discover -s tests -p 'test_tmux_guard.py' -v

test-schema:
	$(PYTHON) tests/validate_schema.py
