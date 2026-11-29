# SafeTrip Mangystau. Everything after `make models` / `make wheels` runs offline.
PY      ?= python3
IMAGE   ?= safetrip:1.0
BASE    ?= python:3.13-slim
DIST    ?= dist
STATE   ?= state

.PHONY: eval-blind help test data labels eval eval-assess eval-ask results serve models wheels image package docker-test clean

help:
	@echo "make test          unit tests (assess control cases, assistant on the brief example, SOS)"
	@echo "make data          rebuild graph, layers, knowledge base, trips and questions from data/raw"
	@echo "make labels        gold labels for trips with the independent reference implementation"
	@echo "make eval          metrics on the frozen validation split -> results/"
	@echo "make serve         offline web UI on http://127.0.0.1:8080"
	@echo "make models        download the two GGUF models (preparation only, needs internet)"
	@echo "make wheels        build the portable llama-cpp-python wheel into vendor/wheels (needs a C++ compiler)"
	@echo "make image         docker image $(IMAGE) (no network needed during the build)"
	@echo "make package       offline package $(DIST)/safetrip-offline.tar.gz + SHA-256"
	@echo "make docker-test   run assess/ask inside the image with --network none"

test:
	$(PY) -m pytest -q

data:
	$(PY) tools/build_graph.py
	$(PY) tools/make_enrichments.py
	$(PY) tools/build_kb.py
	$(PY) tools/make_trips.py
	$(PY) tools/reference_labels.py
	$(PY) tools/make_questions.py

labels:
	$(PY) tools/reference_labels.py

results:
	mkdir -p results

eval-assess: results
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip assess --trips data/trips/trips_val.jsonl --out results/assess_val.jsonl
	$(PY) tools/eval_assess.py --pred results/assess_val.jsonl --gold data/labels/assess_gold_val.jsonl --json results/metrics_assess_val.json

eval-ask: results
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip ask --questions data/questions/qa_val_nogold.jsonl --out results/answers_val.jsonl
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip ask --mode baseline --questions data/questions/qa_val_nogold.jsonl --out results/answers_val_baseline.jsonl
	$(PY) tools/eval_ask.py --pred results/answers_val.jsonl --gold data/questions/qa_val.jsonl --json results/metrics_ask_val.json
	$(PY) tools/eval_ask.py --pred results/answers_val_baseline.jsonl --gold data/questions/qa_val.jsonl --json results/metrics_ask_val_baseline.json

eval-blind: results
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip ask --questions data/questions/qa_blind_nogold.jsonl --out results/answers_blind_after_fix.jsonl
	$(PY) tools/eval_ask.py --pred results/answers_blind_after_fix.jsonl --gold data/questions/qa_blind.jsonl --json results/metrics_ask_blind_after_fix.json
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip ask --questions data/questions/qa_blind2_nogold.jsonl --out results/answers_blind2_after_fix.jsonl
	$(PY) tools/eval_ask.py --pred results/answers_blind2_after_fix.jsonl --gold data/questions/qa_blind2.jsonl --json results/metrics_ask_blind2_after_fix.json

eval: eval-assess eval-ask

serve:
	SAFETRIP_STATE=$(STATE) $(PY) -m safetrip serve --port 8080

models:
	$(PY) tools/pull_models.py --dest models

wheels:
	mkdir -p vendor/wheels
	CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_OPENMP=OFF -DLLAMA_CURL=OFF" \
	  $(PY) -m pip wheel --no-deps -w vendor/wheels llama-cpp-python==0.3.38
	$(PY) -m pip download --only-binary=:all: --python-version 3.13 --platform manylinux_2_17_x86_64 -d vendor/wheels \
	  numpy==2.2.6 typing_extensions diskcache jinja2 MarkupSafe

image:
	docker build --build-arg BASE=$(BASE) -t $(IMAGE) .

package: image
	mkdir -p $(DIST)
	docker save $(IMAGE) | gzip -1 > $(DIST)/safetrip-offline.tar.gz
	cd $(DIST) && sha256sum safetrip-offline.tar.gz | tee safetrip-offline.tar.gz.sha256
	@stat -c "package size: %s bytes (limit 4000000000)" $(DIST)/safetrip-offline.tar.gz

docker-test:
	mkdir -p /tmp/st-io && cp data/trips/trips_val.jsonl data/questions/qa_val_nogold.jsonl /tmp/st-io/
	docker run --rm --network none --cpus 4 --memory 8g -v /tmp/st-io:/io $(IMAGE) assess --trips /io/trips_val.jsonl --out /io/assess_val.jsonl
	docker run --rm --network none --cpus 4 --memory 8g -v /tmp/st-io:/io $(IMAGE) ask --questions /io/qa_val_nogold.jsonl --out /io/answers_val.jsonl
	$(PY) tools/eval_assess.py --pred /tmp/st-io/assess_val.jsonl --gold data/labels/assess_gold_val.jsonl | head -12
	$(PY) tools/eval_ask.py --pred /tmp/st-io/answers_val.jsonl --gold data/questions/qa_val.jsonl | head -20

clean:
	rm -rf $(STATE) results/*.tmp **/__pycache__
