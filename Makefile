PYTHON := .venv/bin/python

.PHONY: database queries measure race start stop destroy test

# The marker file is newer than requirements.txt only after a complete install.
.venv/installed: requirements.txt
	python3 -m venv .venv
	$(PYTHON) -m pip install --quiet --disable-pip-version-check -r requirements.txt
	touch $@

# Create and fill everything, starting from a fresh clone.
database: .venv/installed start
	$(PYTHON) -m records.build

queries: .venv/installed start
	$(PYTHON) -m records.queries

# Rewrites the plans in plans/. Takes about two minutes.
measure: .venv/installed start
	$(PYTHON) -m records.measure

# Rewrites results/overfill.txt.
race: .venv/installed start
	$(PYTHON) -m records.race

# With DATABASE_URL set, the server is somebody else's job (Docker, for example).
start:
ifndef DATABASE_URL
	scripts/cluster.sh start
endif

stop:
	scripts/cluster.sh stop

destroy:
	scripts/cluster.sh destroy

test: .venv/installed start
	$(PYTHON) -m pytest
