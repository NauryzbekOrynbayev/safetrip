# Demo video

`record.js` records the demo video with Playwright: a terminal page that replays real `docker run --network none` runs
(outputs captured from the actual run, questions in `questions.jsonl`) and the web UI served by the same image in a Docker
network created with `--internal` (no route to the internet). Every request from the page to any other host is blocked and
counted; the recorded run reported 0.

```bash
docker network create --internal safetrip-offline
docker run -d --name safetrip-demo --network safetrip-offline safetrip:1.0 serve --host 0.0.0.0 --port 8080
APP=http://<container-ip>:8080/ node tools/demo_video/record.js   # frames -> /tmp/claude-0/vid/frames
```

Frames are assembled into an H.264 MP4 with ffmpeg (concat demuxer with the real frame timestamps).

## Вступление (24 с)

`intro/intro.html`: нарисованные сцены (Актау, Бозжыра, сор Тузбаир, Бекет‑Ата), солнце и затем гроза. Кадры строит `intro/render.js` (функция `render(t)`, 30 кадров/с). Склейка: `ffmpeg -framerate 30 -i frames/%05d.jpg intro.mp4`, затем concat с демо. Всё нарисовано в коде, чужие видео и картинки не используются.

## Мобильная версия (без терминала)

`mobile/record_m.js` записывает приложение в корпусе телефона: экран 390×844 (статус-бар 44 px, приложение 390×766, полоса жестов) (`mobile/stage.html`), подписи справа. Запуск: сервер `python -m safetrip serve --port 8080`, затем `node mobile/record_m.js`. Все запросы вне приложения блокируются и считаются (в записи 0).
