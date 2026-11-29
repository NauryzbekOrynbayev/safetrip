# SUBMISSION — SafeTrip Mangystau

| | |
|---|---|
| Репозиторий, финальный коммит | https://github.com/NauryzbekOrynbayev/safetrip, ветка `main` |
| Офлайн-пакет | `safetrip-offline.tar.gz` (Docker-образ `safetrip:1.0`, `docker load < safetrip-offline.tar.gz`) — ссылка: _будет добавлена_ |
| Размер пакета | 2 906 433 534 байт (сжатый образ целиком, вместе с Python и библиотеками) |
| Данные и модели в распакованном виде | 2 822 688 157 байт: модели 2 818 471 072 + `data/` 4 217 085 (лимит 4 000 000 000) |
| Демо-видео | `safetrip-demo.mp4`, 2:18, 1920×1080 — ссылка: _будет добавлена_. Записано автоматически: `tools/demo_video/record.js` (Playwright против контейнера без выхода в интернет) |
| SHA-256 | `de431af76d44b0fc943a7d673ae86a6ebc8f59c248e098de89241c9031576c4d` |

Проверка после скачивания:

```bash
sha256sum safetrip-offline.tar.gz        # должно совпасть с SHA-256 выше
docker load < safetrip-offline.tar.gz
docker run --rm --network none --cpus 4 --memory 8g safetrip:1.0 assess --trips /app/data/trips/trips_val.jsonl --out /tmp/a.jsonl
```

Результаты на собственной валидации: `results/assess_val.jsonl`, `results/answers_val.jsonl`, метрики — `results/metrics_*.json` и README.

Состав: код (`safetrip/`, `web/`, `tools/`, `tests/`), `data/` (база знаний, граф и геослои с источниками, `mitigations.csv`, поездки и вопросы train/val, эталонная разметка, JSON-схемы), `Makefile`, `README.md`, `docs/presentation.md`, `docs/demo_script.md`.
