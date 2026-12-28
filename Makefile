BLOOD ?= blood
PYTHON ?= python3
export BLOOD_JOBS ?= 2

.PHONY: build test clean

build:
	$(BLOOD) build blood_grex.main --release -o ./blood-grex

test: build
	$(BLOOD) check
	$(BLOOD) test
	$(PYTHON) -B tests/test_cli.py

clean:
	rm -rf blood-grex .blood
