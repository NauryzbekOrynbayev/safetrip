# SUBMISSION — SafeTrip Mangystau

| | |
|---|---|
| Репозиторий, финальный коммит | https://github.com/NauryzbekOrynbayev/safetrip, ветка `main`; пакет собран из коммита [`5a84790`](https://github.com/NauryzbekOrynbayev/safetrip/commit/5a847901843ded977801d607c5ba0ba1fe148a1b); следующий коммит меняет только `SUBMISSION.md` |
| Команда | Nauryzbek Orynbayev, +7 775 342 9983 |
| Офлайн-пакет | GitHub Release [v1.0](https://github.com/NauryzbekOrynbayev/safetrip/releases/tag/v1.0): `safetrip-offline.tar.gz` разделён на две части из‑за лимита GitHub 2 ГБ на файл — [part0](https://github.com/NauryzbekOrynbayev/safetrip/releases/download/v1.0/safetrip-offline.tar.gz.part0), [part1](https://github.com/NauryzbekOrynbayev/safetrip/releases/download/v1.0/safetrip-offline.tar.gz.part1). Склеить: `cat safetrip-offline.tar.gz.part0 safetrip-offline.tar.gz.part1 > safetrip-offline.tar.gz` (Docker-образ `safetrip:1.0`, `docker load < safetrip-offline.tar.gz`) |
| Размер пакета | 2 906 448 124 байт (сжатый образ целиком, вместе с Python и библиотеками) |
| Данные и модели в распакованном виде | 2 822 688 157 байт: модели 2 818 471 072 + `data/` 4 217 085 (лимит 4 000 000 000) |
| Демо-видео | https://youtu.be/Br1t4w-zCJ8 |
| Презентация | [`docs/SafeTrip-presentation.pdf`](docs/SafeTrip-presentation.pdf), также в Release v1.0 |
| SHA-256 | `8162adc22e3149e54833e724d04a888ac878cec1f37a6c05f534ad8bdfe77bca` |

Проверка после скачивания:

```bash
sha256sum safetrip-offline.tar.gz        # должно совпасть с SHA-256 выше
docker load < safetrip-offline.tar.gz
docker run --rm --network none --cpus 4 --memory 8g safetrip:1.0 assess --trips /app/data/trips/trips_val.jsonl --out /tmp/a.jsonl
```

Результаты на собственной валидации: `results/assess_val.jsonl`, `results/answers_val.jsonl`, метрики — `results/metrics_*.json` и README.

Состав: код (`safetrip/`, `web/`, `tools/`, `tests/`), `data/` (база знаний, граф и геослои с источниками, `mitigations.csv`, поездки и вопросы train/val, эталонная разметка, JSON-схемы), `Makefile`, `README.md`, `docs/presentation.md`, `docs/demo_script.md`.
