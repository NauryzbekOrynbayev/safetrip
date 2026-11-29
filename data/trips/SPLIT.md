# Train / validation split (frozen 2026-11-28, before any metric was computed)

- Generator: `tools/make_trips.py` (seed 20261128). Split: shuffle of trip IDs with `random.Random(9)`; the first third
  goes to validation. Seed 9 is the first seed for which both parts contain all 12 factor codes and all three levels.
- `trips_train.jsonl` was used while developing and debugging rules; `trips_val.jsonl` was not used to tune anything.
- Gold labels: `data/labels/assess_gold_*.jsonl`, produced by `tools/reference_labels.py`, an independent implementation
  of brief section 4 (own graph loader, Dijkstra and timeline).
