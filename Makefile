PYTHON ?= python3
PYTEST = $(PYTHON) -m pytest

.PHONY: test unit_test perf_test coverage lint doc run

# Tous les tests, performance comprise.
test:
	$(PYTEST)

# Tous les tests sauf les tests de performance.
unit_test:
	$(PYTEST) -m "not perf"

# Uniquement les tests de performance (-s pour afficher les temps mesurés).
perf_test:
	$(PYTEST) -m perf -s

# Rapport de couverture (hors tests de performance). Le rapport est généré
# même si des tests échouent, mais le code de retour reste celui de pytest.
coverage:
	$(PYTHON) -m coverage run -m pytest -m "not perf"; \
	status=$$?; \
	$(PYTHON) -m coverage report; \
	$(PYTHON) -m coverage html; \
	exit $$status

lint:
	ruff check .

doc:
	$(PYTHON) -m pdoc --html --force -o docs triangulator

run:
	$(PYTHON) -m triangulator
