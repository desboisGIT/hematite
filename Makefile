.PHONY: verify check examples compare consumer

PYTHON ?= python3
SEEDS ?= 256
ROUNDS ?= 128

verify: check programs

.PHONY: programs
programs: examples compare consumer

# CI runs these parts on separate machines, because Blood already uses every processor. Together they are `make verify`.
# Parts that end in 1 and 2 are the halves of a part, for the machine where it takes longest.
.PHONY: ci-tests ci-tests-1 ci-tests-2 ci-guard ci-guard-1 ci-guard-2 ci-examples ci-compare
ci-tests: ci-tests-1 ci-tests-2
ci-tests-1: check-docs check-lint check-debug
ci-tests-2: check-release check-seeds check-exp check-log check-sincos
ci-guard: check-guard
ci-examples: examples consumer
ci-compare: compare

TEST_FILES = $(wildcard src/*_tests.blood examples/*_tests.blood examples/*/*_tests.blood)
SLOW_FILES = src/convolve_tests.blood src/pool_tests.blood examples/digits/digits_tests.blood examples/letters/letters_tests.blood
ci-guard-1:
	blood test --engine native --guard --frozen $(SLOW_FILES)

ci-guard-2:
	$(PYTHON) validation/test_files.py $(TEST_FILES)
	blood test --engine native --guard --frozen $(filter-out $(SLOW_FILES),$(TEST_FILES))

.PHONY: extended
extended: | build
	$(MAKE) check-exp EXP_COUNT=1000000
	$(MAKE) check-log LOG_COUNT=1000000
	$(MAKE) check-sincos SINCOS_COUNT=1000000
	blood test --release --seeds 4096 --frozen
	blood test --engine native --asan --frozen
	blood test --engine native --guard=underflow --frozen
	blood build --frozen validation.main -o build/validate
	$(PYTHON) validation/compare.py --rounds 2048 --min-distinct 25000
	$(PYTHON) validation/compare.py --science --rounds 2048 --min-distinct 75000
	$(PYTHON) validation/compare.py --grid

# The parts are independent: `make -j4 verify` runs them side by side.
.PHONY: check-docs check-lint check-debug check-release check-guard check-seeds
check: check-docs check-lint check-debug check-release check-guard check-seeds check-exp check-log check-sincos

# Public functions and types need a description, and functions a place in docs/API.md.
# Snippets in docs/TRAINING.md must be copies of code in examples/letters.
check-docs:
	$(PYTHON) validation/documented.py
	$(PYTHON) validation/numpy_recipes.py
	blood test --frozen examples.numpy_tests

check-lint: | build
	blood check --frozen
	blood lint --frozen --json > build/lint.json || { cat build/lint.json; exit 1; }
	$(PYTHON) -c 'import json, sys; d = json.load(open("build/lint.json")); sys.exit(str(d["findings"]) if d["count"] else 0)'

check-debug:
	blood test --frozen

check-release:
	blood test --release --frozen

check-guard:
	blood test --engine native --guard --frozen

check-seeds:
	blood test --release --seeds $(SEEDS) --frozen

build:
	mkdir -p build

# The code in the README and the skill must be copies of the example files.
.PHONY: check-snippets
check-snippets: | build
	awk '/^```blood$$/{code=1; next} /^```$$/{code=0} code' README.md > build/readme.txt
	cat examples/main.blood examples/xor.blood | diff -u - build/readme.txt
	awk '/^```blood$$/{code=1; next} /^```$$/{code=0} code' skills/hematite/SKILL.md > build/skill.txt
	cat examples/predict.blood examples/xor.blood | sed 's/^namespace examples[.].*/namespace demo/' | diff -u - build/skill.txt

examples: check-snippets | build
	blood build --frozen examples.predict.main -o build/predict
	./build/predict
	blood build --frozen examples.main -o build/center
	./build/center
	blood build --frozen examples.xor.main -o build/xor
	./build/xor
	blood build --frozen examples.views.main -o build/views
	./build/views
	blood build --frozen examples.nearest.main -o build/nearest
	./build/nearest
	blood build --release --frozen examples.threads.main -o build/product-threads
	./build/product-threads
	blood build --release --frozen examples.threads_timing.main -o build/threads
	./build/threads 130 130 1
	blood test --release --frozen examples.threads_tests
	blood build --frozen native_example.main -o build/native
	./build/native
	blood build --frozen examples.sensors.main -o build/sensors
	blood build --frozen examples.decay.main -o build/decay
	blood build --frozen examples.heat.main -o build/heat
	blood build --frozen examples.regression.main -o build/regression
	blood build --frozen examples.gaussian.main -o build/gaussian
	blood test --release --frozen digits.digits_tests
	blood build --release --frozen digits.network.main -o build/network
	blood build --release --frozen images.train.main -o build/train-images
	blood build --release --frozen images.predict.main -o build/predict-images
	blood test --release --frozen letters.letters_tests
	blood build --release --frozen letters.train.main -o build/train-letters
	blood build --release --frozen letters.generate.main -o build/generate-letters
	$(PYTHON) validation/apps.py

.PHONY: compare-arrays compare-numerics compare-migration
compare: compare-arrays compare-numerics compare-migration

compare-arrays: | build
	blood build --frozen validation.main -o build/validate
	$(PYTHON) validation/compare.py --rounds $(ROUNDS)
	$(PYTHON) validation/compare.py --grid
	$(PYTHON) validation/compare.py --science --rounds $(ROUNDS)

compare-numerics: | build
	blood build --release --frozen validation.products.main -o build/products
	$(PYTHON) validation/products.py
	blood build --release --frozen validation.linear.main -o build/linear
	$(PYTHON) validation/linear.py
	blood build --release --frozen validation.single.main -o build/single
	$(PYTHON) validation/single.py
	blood build --release --frozen validation.gradients.main -o build/gradients
	$(PYTHON) validation/gradients.py
	blood build --release --frozen validation.scores.main -o build/scores
	$(PYTHON) validation/scores.py
	blood build --release --frozen validation.images.main -o build/images
	$(PYTHON) validation/images.py
	blood build --release --frozen validation.layers.main -o build/layers
	$(PYTHON) validation/layers.py
	blood build --release --frozen validation.optimizers.main -o build/optimizers
	$(PYTHON) validation/optimizers.py
	blood build --frozen validation.files.main -o build/files
	$(PYTHON) validation/files.py

compare-migration:
	$(PYTHON) validation/migration.py

# Isolated downstream consumer, including a deliberate compile failure.
# Only files in an ephemeral directory are changed by the negative test.
consumer:
	@set -eu; root=$$PWD; revision=$$(git rev-parse HEAD); \
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; cd "$$tmp"; \
	blood new consumer; cd consumer; \
	blood pkg add "file://$$root" --rev "$$revision" --name hematite; \
	blood pkg add blas; \
	sed 's/namespace examples/namespace consumer/' "$$root/examples/main.blood" > main.blood; \
	blood run --release; \
	blood pkg add csv; \
	for app in xor table sensors decay heat views regression gaussian threads; do \
		sed 's/examples[.]/consumer./g' "$$root/examples/$$app.blood" > "$$app.blood"; \
	done; \
	blood run --release consumer.xor.main; \
	blood run --release consumer.views.main; \
	blood run --release consumer.threads.main; \
	blood run --release consumer.sensors.main < "$$root/examples/data/sensors.csv"; \
	blood run --release consumer.decay.main < "$$root/examples/data/decay.csv"; \
	blood run --release consumer.heat.main > heat.json; \
	blood run --release consumer.regression.main < "$$root/examples/data/regression.csv"; \
	blood run --release consumer.gaussian.main < "$$root/examples/data/gaussian.csv"; \
	cp "$$root/validation/escape.blood.txt" escape.blood; \
	if blood check >check.log 2>&1; then echo "dangling view was accepted"; exit 1; fi; \
	grep view_escapes check.log; \
	cp "$$root/validation/alias.blood.txt" escape.blood; \
	if blood check >check.log 2>&1; then echo "aliased output was accepted"; exit 1; fi; \
	grep call_aliases check.log; \
	cp "$$root/validation/apply.blood.txt" escape.blood; \
	if blood check >check.log 2>&1; then echo "a tensor updated from itself was accepted"; exit 1; fi; \
	grep call_aliases check.log

.PHONY: benchmark
benchmark: | build
	blood build --release --frozen benchmarks.main -o build/measure
	blood build --release --frozen benchmarks.science.main -o build/measure-science
	blood build --release --frozen benchmarks.elements.main -o build/measure-elements
	blood build --release --frozen benchmarks.products.main -o build/measure-products
	$(PYTHON) benchmarks/baseline.py
	$(PYTHON) benchmarks/run.py --baseline build/measure-v03 --science-baseline build/measure-science-v03
	./build/measure-elements
	./build/measure-products

EXP_COUNT ?= 10000
.PHONY: check-exp
check-exp: | build
	blood build --release --frozen validation.exp.main -o build/check-exp
	$(PYTHON) validation/exp.py $(EXP_COUNT)

LOG_COUNT ?= 10000
.PHONY: check-log
check-log: | build
	blood build --release --frozen validation.log.main -o build/check-log
	$(PYTHON) validation/log.py $(LOG_COUNT)

SINCOS_COUNT ?= 10000
.PHONY: check-sincos
check-sincos: | build
	blood build --release --frozen validation.sincos.main -o build/check-sincos
	$(PYTHON) validation/sincos.py $(SINCOS_COUNT)
