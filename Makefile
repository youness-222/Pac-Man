PY="python3"
CONFIG_FILE="config.json"


run: 
	uv run $(PY) pac-man.py $(CONFIG_FILE)


install:
	@echo "Install the school MiniLibX wheel yourself: pip install mlx-*.whl"
	@echo "(do NOT pip install the PyPI package named mlx: it is Apple ML)"
	$(PY) -m pip install flake8 mypy pyinstaller



debug:
	$(PY) -m pdb pac-man.py config.json

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .mypy_cache build dist *.spec

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	flake8 .
	mypy . --strict

package:
	./build.sh

.PHONY: install run debug clean lint lint-strict package
