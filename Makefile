PYTHON ?= python3

.PHONY: hygiene lint test experiments receipts check-numbers evidence verify clean

hygiene:
	$(PYTHON) tools/check_repo_hygiene.py

lint:
	$(PYTHON) tools/check_lint.py

test:
	$(PYTHON) tools/run_tests.py

experiments:
	PYTHONPATH=src $(PYTHON) experiments/run_all.py

receipts:
	$(PYTHON) tools/collect_metrics.py
	$(PYTHON) tools/check_numbers.py

check-numbers:
	$(PYTHON) tools/check_numbers.py

evidence:
	PYTHONPATH=src $(PYTHON) tools/render_diagrams.py
	PYTHONPATH=src $(PYTHON) tools/generate_charts.py
	PYTHONPATH=src $(PYTHON) tools/record_demo.py
	PYTHONPATH=src $(PYTHON) tools/build_pages.py

verify: hygiene lint test check-numbers

clean:
	rm -f junit.xml coverage.json
	find . -type d -name "__pycache__" -exec rm -rf {} +
