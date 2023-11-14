PYTHON := .venv/bin/python

.PHONY: test

# The marker file is newer than requirements.txt only after a complete install.
.venv/installed: requirements.txt
	python3 -m venv .venv
	$(PYTHON) -m pip install --quiet --disable-pip-version-check -r requirements.txt
	touch $@

test: .venv/installed
	$(PYTHON) -m pytest
