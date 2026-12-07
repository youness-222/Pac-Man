PY = python3

install:
	@echo "Install the school MiniLibX wheel yourself: pip install mlx-*.whl"
	@echo "(do NOT pip install the PyPI package named mlx: it is Apple ML)"
	$(PY) -m pip install flake8 mypy pyinstaller

assets:
	$(PY) tools/png_to_xpm.py graphics/images/*.png

test:
	$(PY) tests/smoke_test.py

run:
	$(PY) pac-man.py config.json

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

.PHONY: assets test install run debug clean lint lint-strict package
