# SafeTrip Mangystau — offline image. Runs with `--network none`; 4 CPU / 8 GB RAM are enough.
# The image build itself needs no network either: Python wheels are vendored in vendor/wheels
# (llama-cpp-python 0.3.38 built portably: no -march=native, AVX2/FMA, no OpenMP — see `make wheels`).
ARG BASE=python:3.13-slim
FROM ${BASE}
COPY vendor/wheels /tmp/wheels
RUN pip install --no-cache-dir --no-index --find-links /tmp/wheels llama-cpp-python numpy && rm -rf /tmp/wheels
WORKDIR /app
COPY models/embeddinggemma-300m-q8_0.gguf models/gemma3-4b-q4_k_m.gguf /app/models/
COPY safetrip /app/safetrip
COPY web /app/web
COPY data /app/data
COPY tools /app/tools
COPY tests /app/tests
COPY pytest.ini Makefile README.md /app/
ENV SAFETRIP_STATE=/app/state SAFETRIP_THREADS=4 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# fail the build if the shipped dense index (data/index) does not match the knowledge base or the models do not load
RUN python -c "from safetrip.ask.engine import Assistant; a = Assistant(use_llm=False); assert a.index.dense is not None and a.clf is not None" \
 && python -c "from safetrip.ask.intents import LLMIntent; assert LLMIntent.get('/app/models') is not None"
EXPOSE 8080
ENTRYPOINT ["python", "-m", "safetrip"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
