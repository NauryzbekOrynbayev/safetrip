# SUBMISSION — SafeTrip Mangystau

| | |
|---|---|
| Репозиторий, финальный коммит | https://github.com/NauryzbekOrynbayev/safetrip-mangystau, ветка `main`; код и пакет собраны из коммита [`d20636b`](https://github.com/NauryzbekOrynbayev/safetrip-mangystau/commit/d20636b09549e8c43573adf47a3365a313268137); более поздние коммиты меняют только `SUBMISSION.md` и скрипты записи видео в `tools/demo_video/` |
| Офлайн-пакет | `safetrip-offline.tar.gz` (Docker-образ `safetrip:1.0`, `docker load < safetrip-offline.tar.gz`) — ссылка: _будет добавлена_ |
| Размер пакета | 2 906 438 842 байт (сжатый образ целиком, вместе с Python и библиотеками) |
| Данные и модели в распакованном виде | 2 822 688 157 байт: модели 2 818 471 072 + `data/` 4 217 085 (лимит 4 000 000 000) |
| Демо-видео | `safetrip-demo-mobile.mp4`, 2:17, 1920×1080, приложение на экране телефона 390×844 — ссылка: _будет добавлена_. Записано автоматически: `tools/demo_video/mobile/record_m.js` (Playwright против локального сервера, все внешние запросы блокируются, в записи их 0); вступление нарисовано в коде (`tools/demo_video/intro/`) |
| SHA-256 | `501f00ac92b08327b6eb3b8f7c00bad720fc2b087e0d6b155a21ee50374c61ad` |

Проверка после скачивания:

```bash
sha256sum safetrip-offline.tar.gz        # должно совпасть с SHA-256 выше
docker load < safetrip-offline.tar.gz
docker run --rm --network none --cpus 4 --memory 8g safetrip:1.0 assess --trips /app/data/trips/trips_val.jsonl --out /tmp/a.jsonl
```

Результаты на собственной валидации: `results/assess_val.jsonl`, `results/answers_val.jsonl`, метрики — `results/metrics_*.json` и README.

Состав: код (`safetrip/`, `web/`, `tools/`, `tests/`), `data/` (база знаний, граф и геослои с источниками, `mitigations.csv`, поездки и вопросы train/val, эталонная разметка, JSON-схемы), `Makefile`, `README.md`, `docs/presentation.md`, `docs/demo_script.md`.
