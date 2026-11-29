# Common tasks. PY can point to any Python with requirements.txt installed: make demo PY=~/.venvs/geomorph/bin/python
PY ?= python
.PHONY: test test-fast coverage demo docs-tables

test:            ## unit tests + end-to-end pipeline test on a small synthetic area (CPU, ~2 min)
	$(PY) -m unittest discover -s tests -v

test-fast:       ## unit tests only (seconds)
	SKIP_PIPELINE_TEST=1 $(PY) -m unittest discover -s tests -v

coverage:        ## line coverage of the library modules with the standard-library trace module
	$(PY) tools/coverage_report.py

demo:            ## full synthetic demo: data -> covariates -> LLP / dominant / DSMART -> evaluation -> figure (CPU, ~15 min)
	PY=$(PY) bash examples/synthetic/run_demo.sh demo_out 300

docs-tables:     ## regenerate the Markdown tables in docs/ from data/
	$(PY) tools/make_docs_tables.py
