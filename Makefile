PYTHON := .venv/bin/python

.PHONY: start stop destroy test

# The marker file is newer than requirements.txt only after a complete install.
.venv/installed: requirements.txt
	python3 -m venv .venv
	$(PYTHON) -m pip install --quiet --disable-pip-version-check -r requirements.txt
	touch $@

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
