/* SafeTrip Mangystau — offline client. Every request goes to the local server (or, in the preview build, to data
   precomputed by the same server code). No CDN, no tiles, no fonts from the internet. */
"use strict";
const PREVIEW = window.SAFETRIP_STATIC || null;
// in the static preview, ready-made routes use precomputed results; a route the user builds is assessed in the browser (assess_local.js)
const PV = () => !!PREVIEW && !!S.presetId;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
/* typography: a number stays with its unit, "7 ч 35 мин" stays whole, "Бекет-Ата" never breaks at the hyphen */
const UNITS = "км|ч|мин|сағ|л|м|мм|м/с|°C|km|h|min|L|m|mm|m/s|%|с|s|ppl|°";
const RX_U = new RegExp(`(\\d)\\s+(?=(?:${UNITS})(?![\\p{L}]))`, "gu");
function typo(s) { return String(s).replace(RX_U, "$1\u00a0").replace(/(\d)\s+(ч|h|сағ)\s+(\d)/gu, "$1\u00a0$2\u00a0$3").replace(/(\p{L})-(?=\p{L})/gu, "$1\u2011"); }
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag); const raw = tag === "textarea" || tag === "pre" || tag === "input";
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(raw ? String(c) : typo(c)));
  return el;
}
const store = {
  get(k, d) { try { const v = localStorage.getItem("st2." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("st2." + k, JSON.stringify(v)); } catch { /* private mode */ } },
};
const clone = (o) => JSON.parse(JSON.stringify(o));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* ------------------------------------------------------------------ icons (24×24, stroke) */
const IC = {
  fuel: '<path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M4 10h10M14 8h2.5A1.5 1.5 0 0 1 18 9.5V16a1.5 1.5 0 0 0 3 0V8.5L18 5.5"/>',
  nosignal: '<path d="M3 3l18 18M8.6 15.4a5 5 0 0 1 6.6-.2M5.2 12a10 10 0 0 1 4-2.4M18.8 12a10 10 0 0 0-2.4-1.7M2 8.5a15 15 0 0 1 4.5-2.8M22 8.5A15 15 0 0 0 11 4.6M12 19h.01"/>',
  drop: '<path d="M12 3s6 6.6 6 11a6 6 0 0 1-12 0c0-4.4 6-11 6-11z"/>',
  car: '<path d="M5 16H3.5v-4.2L5.6 7h10.6l2.6 4.8H20.5V16H19M5 16a2 2 0 1 0 4 0 2 2 0 0 0-4 0zm10 0a2 2 0 1 0 4 0 2 2 0 0 0-4 0M9 16h6M4 11.8h16"/>',
  cars: '<path d="M3 15H2v-3l1.5-3h7l1.8 3H13v3h-1M3 15a1.5 1.5 0 1 0 3 0 1.5 1.5 0 0 0-3 0m5.5 0a1.5 1.5 0 1 0 3 0 1.5 1.5 0 0 0-3 0M15 6h4l2 3v3"/><path d="M17 19l4-4M21 19l-4-4" />',
  wind: '<path d="M9.6 4.6A2 2 0 1 1 11 8H2M12.6 19.4A2 2 0 1 0 14 16H2M17.5 8a2.5 2.5 0 1 1 2 4H2"/>',
  thermo: '<path d="M14 14.8V4.5a2 2 0 1 0-4 0v10.3a4 4 0 1 0 4 0zM12 9v7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  sunset: '<path d="M12 9V3M8 6l4-3 4 3M4.9 12.9l1.4 1.4M2 19h2M20 19h2M17.7 14.3l1.4-1.4M22 22H2M16 19a4 4 0 0 0-8 0"/>',
  cliff: '<path d="M3 20h18M3 20V9l5-1 2 4 3-1 2 9M17 20v-6l4-1"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
  dome: '<path d="M12 2.5v2.5M6 20v-7a6 6 0 0 1 12 0v7M4 20h16M10 20v-3.5a2 2 0 0 1 4 0V20"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  chev: '<path d="M9 5l7 7-7 7"/>',
  back: '<path d="M15 5l-7 7 7 7"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.1"/>',
  doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  calc: '<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M8.5 7.5h7M9 12h.01M12 12h.01M15 12h.01M9 15.5h.01M12 15.5h.01M15 15.5h.01"/>',
  pin: '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M6 12h12"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  down: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
  gps: '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="2.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12.5A1.5 1.5 0 0 0 8.5 21h7a1.5 1.5 0 0 0 1.5-1.5L18 7M9 7V4.5A1.5 1.5 0 0 1 10.5 3h3A1.5 1.5 0 0 1 15 4.5V7"/>',
  retry: '<path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5"/>',
  copy: '<rect x="8.5" y="8.5" width="12" height="12" rx="2.5"/><path d="M15.5 8.5V6a2.5 2.5 0 0 0-2.5-2.5H6A2.5 2.5 0 0 0 3.5 6v7A2.5 2.5 0 0 0 6 15.5h2.5"/>',
  warn: '<path d="M12 9v4.5M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
  shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
  route: '<circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M8 19h7.5a3.5 3.5 0 0 0 0-7h-7a3.5 3.5 0 0 1 0-7H16"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
  chat: '<path d="M21 12a8.5 8.5 0 0 1-12.4 7.6L3 21l1.4-5.4A8.5 8.5 0 1 1 21 12z"/>',
  sos: '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8v4.5M12 16h.01"/>',
  tree: '<path d="M12 22v-6M7 16h10l-3.5-5H16l-4-7-4 7h2.5z"/>',
  bed: '<path d="M3 18V7M3 14h18v4M21 14v-2.5A2.5 2.5 0 0 0 18.5 9H11v5M7 11.5h.01"/>',
  cross: '<path d="M9.5 4h5v5.5H20v5h-5.5V20h-5v-5.5H4v-5h5.5z"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  star: '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9 6.8 19.6l1-5.8-4.3-4.1 5.9-.9z"/>',
  museum: '<path d="M3 9l9-5 9 5M5 9v9M9.5 9v9M14.5 9v9M19 9v9M3 20h18"/>',
  house: '<path d="M4 11l8-6 8 6v9H4zM10 20v-5h4v5"/>',
  siren: '<path d="M7 18v-6a5 5 0 0 1 10 0v6M5 18h14v3H5zM12 3v1.5M4.2 6.2l1.1 1.1M19.8 6.2l-1.1 1.1"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.8 3.8 5.8 3.8 9s-1.3 6.2-3.8 9c-2.5-2.8-3.8-5.8-3.8-9S9.5 5.8 12 3z"/>',
};
const svg = (name, size = 20, sw = 2) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[name] || ""}</svg>`;
const ico = (name, size, sw) => h("span", { html: svg(name, size, sw), style: { display: "inline-grid", flex: "none" } });

/* ------------------------------------------------------------------ text */
const TX = {
  ru: {
    offline: "Офлайн", w_title: "Помощник в дороге", w_badge: "Без интернета, на этом устройстве", lv: ["Низкий", "Средний", "Высокий"], all_done: "Всё сделано",
    todo_n: (d, n) => `Что сделать: ${d} из ${n}`, arr_on: (d) => `прибытие ${d}`, call: "Позвонить", dt_note: "Если к этому времени вы не выйдете на связь, близкие поймут, что нужна помощь.", earlier: "Раньше", later: "Позже", date_l: "День", time_l: "Время",
    more_h: "Подробнее", p_leave: "План для визит-центра", p_leave_sub: "Текст для гида или родных", leave_rule: "Если мы не вышли на связь к этому времени, звоните 112.", leave_note: "Оставьте этот текст тому, кто остаётся на связи: гиду, родным или в визит-центре.", leave_copied: "План скопирован", leave_copy: "Скопировать план", leave_open: (d, n) => `Меры: сделано ${d} из ${n}`, first_do: "Что сделать:", p_days: "Маршрут по дням", p_cond: "Машина, группа и погода", p_sms: "Сообщение спасателям", p_sms_sub: "Место, люди, вода, что случилось", stops_n: (n) => `${n} ${plural(n, ["точка", "точки", "точек"])}`, pv_people: (n) => `${n} ${plural(n, ["человек", "человека", "человек"])}`, map_show: "Показать на карте", tab_plan: "Маршрут", tab_ask: "Помощник", tab_sos: "SOS", done: "Готово", close: "Закрыть", back: "Назад",
    routes: "Маршруты", ready_routes: "Готовые маршруты", my_route: "Свой маршрут", my_route_off: "В офлайн-версии на ноутбуке: превью показывает только готовые расчёты", my_route_sub: "Соберите маршрут из точек на карте", scenarios: "сценария",
    search: "Поиск", alt_h: "Безопаснее", alt_title: (lv) => `Объезд: ${lv.toLowerCase()}`, alt_sub: (more, names) => `${more}. Не будет: ${names}.`, alt_added: (names) => `Зато появится: ${names}.`, alt_show: "На карте", alt_hide: "Скрыть", alt_note: "Те же точки, путь в обход участков с проблемами. Объезд проверен по тем же правилам.", risk_red: "Высокий риск", risk_yellow: "Средний риск", risk_green: "Низкий риск", risk_insufficient_data: "Не хватает данных",
    by_road: "по дорогам", driving: "за рулём", arrival: "прибытие", how_calc: "Как посчитано", updated: "Пересчитано по новым условиям",
    no_risk: "Опасных факторов по правилам не найдено.", sacred_hint: "На маршруте святые места: правила посещения ниже.",
    combo_red: "Нет связи и одна машина на бездорожье: вместе это высокий риск.",
    what_wrong: "Что может пойти не так", todo: "Сделайте до выезда", of: "из", ready: "готово",
    sacred: "Святые места на маршруте", rules_full: "Правила полностью", route: "Маршрут", edit: "Изменить", day: "День", days_n: ["день", "дня", "дней"],
    depart: "Выезд", stop_min: "стоянка", overnight: "ночёвка", add_point: "Добавить точку", add_day: "Добавить день", move_up: "Выше", move_down: "Ниже", remove_pt: "Убрать точку", remove_day: "Убрать день",
    conditions: "Машина и группа", drive: "Привод", drive_4wd: "4×4", drive_awd: "AWD", drive_2wd: "Обычный", vehicles: "Машин в группе", people: "Человек",
    water: "Вода на поездку", water_hint: (x) => `${x} л на человека в день, при жаре нужно 5`, range: "Запас хода на полном баке", fuel: "Топливо в баке сейчас",
    weather: "Погода по прогнозу", temp: "Температура днём", gust: "Порывы ветра", rain: "Осадки за 3 дня", per_day_wx: "В сценарии погода задана по дням. Изменение заменит её одним значением на всю поездку.",
    as_forecast: "по прогнозу", camps: "Стоянки с палатками", cliff: "До края обрыва", cliff_auto: "по карте обрывов", camp: "Лагерь",
    note_preview: "Это демо-версия: все расчёты выполнены заранее тем же кодом, что в приложении. В приложении можно задать любые значения, собрать свой маршрут и задать любой вопрос.",
    data_note: "Дороги, места и святыни из OpenStreetMap и Википедии (данные на 28.11.2026). Покрытие связи — оценка по размеру населённых пунктов.",
    km: "км", h: "ч", min: "мин", L: "л", ms: "м/с", mm: "мм", m: "м",
    f: { fuel_gap: "Долго без заправки", no_coverage_long: "Долго без связи", sor_wet: "Мокрый сор после дождя", vehicle_mismatch: "Нужна машина 4×4",
      single_vehicle_offroad: "Одна машина на бездорожье", wind_dust: "Сильный ветер и пыль", heat_water: "Жара, мало воды", long_drive: "Слишком долго за рулём",
      after_sunset: "Приезд после заката", cliff_camp: "Палатка у края обрыва", permit_required: "Нужен пропуск", sacred_site_rules: "Святое место" },
    sev_red: "Высокий", sev_yellow: "Средний",
    ctx_at: "Я сейчас", ctx_to: "Еду в", ctx_time: "Время", ctx_title: "Где вы сейчас", ctx_note: "Помощник считает время, топливо и расстояния от этой точки.",
    ask_ph: "Спросите о поездке", send: "Отправить", svc: "Работает без интернета. Ответы только из базы мест и расчётов маршрута, у каждого есть источник.",
    hello: "Здравствуйте! Спросите про закат, заправки, правила святынь, расстояния или экстренные номера. Если в базе нет ответа, я так и скажу.",
    sugg: ["Успеем до заката?", "Где тут можно залить бак?", "Что надеть девушке в подземную мечеть?", "Насколько опасна поездка?", "Номер экстренных служб", "Где поспать возле Бекет-Ата?", "Какая завтра погода?", "gde blizhaishaya zapravka?"],
    no_data: "Нет в базе", answer_info: "Как получен ответ", lang: "Язык", topic: "Тема", recognized: "Распознано", time: "Время ответа", sources: "Источники",
    how_rules: "по правилам", how_emb: "EmbeddingGemma", how_llm: "Gemma 3 4B на устройстве", s: "с",
    preview_free: "В демо-версии ответы подготовлены заранее для вопросов-подсказок. В приложении можно спросить что угодно: вопрос разбирает Gemma 3 прямо на ноутбуке, без интернета.",
    intents: { sunset_eta: "Закат и прибытие", nearest_fuel: "Ближайшая заправка", fuel_range: "Хватит ли топлива", rules: "Правила посещения", hours: "Часы работы", contacts: "Экстренные номера",
      distance: "Расстояние", trip_risk: "Риск поездки", lodging: "Ночлег", describe: "О месте", out_of_scope: "Вне базы" },
    langs: { ru: "русский", kk: "казахский", en: "английский" },
    sos_title: "Экстренная помощь", sos_112: "Единый номер экстренных служб", sos_101: "Пожарная служба и ЧС (МЧС)", where: "Где вы", point: "Место", manual: "Ввести координаты", mode_point: "Точка маршрута", mode_coords: "Координаты", lat: "Широта", lon: "Долгота", coords: "Координаты",
    who: "Кто и что с собой", water_left: "Воды осталось", vehicle: "Машина", vehicle_ph: "Марка, номер", what: "Что случилось", what_ph: "Например: застряли в соре, все целы",
    quick: ["Застряли в соре", "Сломалась машина", "Кончилось топливо", "Нужен врач", "Заблудились"], quick_txt: ["Zastryali v sore, vse tsely", "Slomalas mashina, vse tsely", "Konchilos toplivo", "Nuzhen vrach", "Zabludilis"],
    back_by: "Вернёмся до", to: "Кому", msg: "Сообщение", latin: "латиница", copy: "Скопировать текст", gps_btn: "Определить по GPS", gps_here: "Я здесь, по GPS", gps_wait: "Определяю место…", gps_ok: (a) => `Координаты по GPS, точность ±${a} м`, gps_err: "Не удалось определить место. Введите координаты вручную.", gps_denied: "Нет доступа к геолокации. Разрешите её в настройках браузера.", gps_near: (n, km) => `Ближайшая точка маршрута: ${n}, ${km} км`, wipe: "Удалить данные с устройства", wipe_text: "Удалятся отметки о сделанных мерах, ваш маршрут, переписка с помощником и данные для SOS. Отменить это нельзя.", wipe_btn: "Удалить", clear_chat: "Очистить чат", chat_cleared: "Чат очищен", undo: "Вернуть", retry: "Повторить", copy_ans: "Скопировать ответ", ans_copied: "Ответ скопирован", copied: "Текст скопирован", open_sms: "Открыть в Сообщениях",
    sos_note: "Приложение ничего не отправляет само. Когда появится связь, отправьте текст на 112 или близким. Контрольное время сохраняется на этом устройстве.",
    sos_route: "Маршрут, чтобы оставить близким", none: "Не выбрано", prepared: "Подготовлено к отправке", need_coords: "Укажите точку или координаты",
    place_type: { settlement: "Посёлок", city: "Город", fuel: "АЗС", nature: "Природа", water: "Вода", medical: "Медицина", sacred_site: "Святыня", attraction: "Достопримечательность",
      emergency: "Экстренная служба", emergency_service: "Экстренная служба", viewpoint: "Смотровая площадка", protected_area: "Заповедная зона", museum: "Музей", lodging: "Ночлег" },
    fields: { description: "Описание", rules: "Правила посещения", hours: "Часы работы", population: "Население", brand: "Сеть АЗС", fuel_types: "Виды топлива", elevation: "Высота",
      heritage: "Охранный статус", distance_from_aktau: "Расстояние от Актау", lodging: "Ночлег", person: "Кому посвящено", elevation_source: "Источник высоты", contacts: "Контакты" },
    calc: { eta: "Время в пути", nearest_fuel: "Ближайшая заправка", fuel_range: "Хватит ли топлива", distance: "Расстояние", route: "Маршрут", fuel: "Заправки по пути", no_coverage: "Участки без связи", water: "Вода", sunset: "Закат и прибытие", factors: "Факторы риска" },
    ck: { from: "Откуда", to: "Куда", now: "Выезд", node: "Точка", station: "Заправка", distance_km: "Расстояние", drive_min: "За рулём", arrive_at: "Прибытие", sunset_at: "Закат", next_sunrise_at: "Восход", minutes_before_sunset: "Запас до заката", sunset_method: "Метод", available_range_km: "Запас хода сейчас", threshold_km: "Порог 80 %", fuel_fraction: "Топливо в баке", full_range_km: "Запас на полном баке", remaining_km: "Останется хода" },
    calc_title: "Как посчитано", calc_kicker: "Каждое число посчитано кодом на этом устройстве по графу дорог OSM и правилам из задания.",
    raw: "Показать запись расчёта", source: "Источник", date: "Дата", license: "Лицензия", link: "Ссылка", other_langs: "На других языках", translated: "перевод, ожидает проверки носителем",
    url_note: "Ссылка показана для проверки, приложение не выходит в интернет.", show_map: "Показать на карте", add_route: "В маршрут", pt_add: (d) => d ? `Добавить в день ${d}` : "Добавить в маршрут", pt_remove: "Убрать из маршрута", pt_added: (n, d) => `${n}: добавлено в день ${d}`, pt_removed: (n) => `${n}: убрано из маршрута`, pt_on_route: (no, days) => `точка ${no} маршрута, день ${days.join(", ")}`, pt_not_on_route: "не в маршруте", pt_no_road: "в OSM нет дороги сюда", pt_near: (n, km) => `Ближайшая точка с дорогой: ${n}, ${km} км по прямой. Дальше колея не нанесена на карту: этот участок приложение не оценивает.`, pt_near_add: (n) => `В маршрут: ${n}`, map_hint: "Или нажмите на точку на карте", ask_about: "Спросить", about_q: (n) => `Расскажи про ${n}`,
    tbl_stretch: "Отрезок", tbl_km: "км", tbl_max: "допустимо", tbl_place: "Место", tbl_arr: "прибытие", tbl_sun: "закат", tbl_margin: "запас", tbl_day: "день",
    distance: "Расстояние", drive_time: "За рулём", arrive_at: "Прибытие", per_day: "По дням", water_total: "Вода всего", per_person: "На человека в день", ppl: "Людей", trip_days: "Дней",
    rule_fuel: "Правило: отрезок без заправки не должен превышать 80 % запаса хода.", rule_cov: "Правило: больше 100 км или 2 часов подряд без связи — фактор риска.",
    rule_water: "Правило: в жару от +38 °C нужно не меньше 5 л на человека в день.", rule_sun: "Закат по формулам NOAA для координат точки.",
    about: "О приложении", theme: "Оформление", th_auto: "Авто", th_light: "Светлое", th_dark: "Тёмное", ai: "Искусственный интеллект на устройстве",
    ai_text: "Вопрос сначала разбирают правила, затем EmbeddingGemma 300M, а если не уверены — Gemma 3 4B. Модель только понимает вопрос. Факты, числа и ссылки берутся из базы и расчётов, поэтому помощник не выдумывает.",
    data: "Данные", data_text: "OpenStreetMap (ODbL) — дороги, места, соры, обрывы, заповедники. Википедия (CC BY-SA) — описания. Natural Earth — берег и границы. Экстренные номера — только официальные: 112 и 101.",
    privacy: "Приватность", privacy_text: "Ничего не уходит в интернет. Маршруты, контрольное время и SOS хранятся только на этом устройстве.",
    seg_on: "участок", fit_route: "Показать маршрут", layers: "Слои карты", l_coverage: "Связь (оценка)", l_sor: "Соры", l_restricted: "Заповедные зоны", l_cliffs: "Обрывы", l_places: "Места",
    more_stretch: (n) => `и ещё ${n} ${plural(n, ["участок", "участка", "участков"])}`, offroad_km: (k) => `${k} бездорожья одной машиной, без второй машины для буксировки`,
    need4: (k) => `${k} дороги, где нужен полный привод`, sor_why: (mm, k) => `${mm} мм осадков за 3 дня, ${k} по сору`,
    err: "Не получилось", retry: "Повторить",
  },
  kk: {
    offline: "Офлайн", w_title: "Жол көмекшісі", w_badge: "Интернетсіз, осы құрылғыда", lv: ["Төмен", "Орташа", "Жоғары"], all_done: "Бәрі орындалды",
    todo_n: (d, n) => `Не істеу керек: ${n} ішінен ${d}`, arr_on: (d) => `жету ${d}`, call: "Қоңырау шалу", dt_note: "Осы уақытқа дейін хабарласпасаңыз, жақындарыңыз көмек керек екенін түсінеді.", earlier: "Ертерек", later: "Кейінірек", date_l: "Күн", time_l: "Уақыт",
    more_h: "Толығырақ", p_leave: "Визит-орталыққа арналған жоспар", p_leave_sub: "Гидке немесе туыстарға арналған мәтін", leave_rule: "Осы уақытқа дейін байланысқа шықпасақ, 112-ге қоңырау шалыңыз.", leave_note: "Бұл мәтінді байланыста қалатын адамға қалдырыңыз: гидке, туыстарыңызға немесе визит-орталыққа.", leave_copied: "Жоспар көшірілді", leave_copy: "Жоспарды көшіру", leave_open: (d, n) => `Шаралар: ${n} ішінен ${d} орындалды`, first_do: "Не істеу керек:", p_days: "Күн бойынша маршрут", p_cond: "Көлік, топ және ауа райы", p_sms: "Құтқарушыларға хабарлама", p_sms_sub: "Орын, адамдар, су, не болды", stops_n: (n) => `${n} нүкте`, pv_people: (n) => `${n} адам`, map_show: "Картадан көрсету", tab_plan: "Маршрут", tab_ask: "Көмекші", tab_sos: "SOS", done: "Дайын", close: "Жабу", back: "Артқа",
    routes: "Маршруттар", ready_routes: "Дайын маршруттар", my_route: "Өз маршрутым", my_route_off: "Ноутбуктағы офлайн нұсқада: превью тек дайын есептерді көрсетеді", my_route_sub: "Картадағы нүктелерден маршрут құрыңыз", scenarios: "сценарий",
    search: "Іздеу", alt_h: "Қауіпсіздеу", alt_title: (lv) => `Айналма жол: ${lv.toLowerCase()}`, alt_sub: (more, names) => `${more}. Болмайды: ${names}.`, alt_added: (names) => `Есесіне пайда болады: ${names}.`, alt_show: "Картада", alt_hide: "Жасыру", alt_note: "Сол нүктелер, жол қиын учаскелерді айналып өтеді. Айналма жол сол ережелермен тексерілген.", risk_red: "Жоғары қауіп", risk_yellow: "Орташа қауіп", risk_green: "Төмен қауіп", risk_insufficient_data: "Деректер жетпейді",
    by_road: "жол бойынша", driving: "рульде", arrival: "жету", how_calc: "Қалай есептелді", updated: "Жаңа шарттармен қайта есептелді",
    no_risk: "Ережелер бойынша қауіп факторлары табылмады.", sacred_hint: "Маршрутта киелі орындар бар: келу ережелері төменде.",
    combo_red: "Байланыс жоқ және жолсыз жерде бір көлік: бірге бұл жоғары қауіп.",
    what_wrong: "Не болуы мүмкін", todo: "Жолға шықпас бұрын", of: "/", ready: "дайын",
    sacred: "Маршруттағы киелі орындар", rules_full: "Ережелер толық", route: "Маршрут", edit: "Өзгерту", day: "Күн", days_n: ["күн", "күн", "күн"],
    depart: "Шығу", stop_min: "аялдама", overnight: "түнеу", add_point: "Нүкте қосу", add_day: "Күн қосу", move_up: "Жоғары", move_down: "Төмен", remove_pt: "Нүктені алып тастау", remove_day: "Күнді алып тастау",
    conditions: "Көлік және топ", drive: "Жетек", drive_4wd: "4×4", drive_awd: "AWD", drive_2wd: "Қарапайым", vehicles: "Топтағы көлік", people: "Адам",
    water: "Сапарға су", water_hint: (x) => `адамға күніне ${x} л, ыстықта 5 л керек`, range: "Толық бакпен жүріс қоры", fuel: "Бактағы жанармай",
    weather: "Болжам бойынша ауа райы", temp: "Күндізгі температура", gust: "Жел екпіні", rain: "3 күндегі жауын", per_day_wx: "Сценарийде ауа райы күндер бойынша берілген. Өзгерту оны бүкіл сапарға бір мәнмен ауыстырады.",
    as_forecast: "болжам бойынша", camps: "Шатыр тұрақтары", cliff: "Жар жиегіне дейін", cliff_auto: "жарлар картасы бойынша", camp: "Лагерь",
    note_preview: "Бұл демо-нұсқа: барлық есеп қолданбадағы кодпен алдын ала орындалған. Қолданбада кез келген мән қоюға, өз маршрутыңызды құруға және кез келген сұрақ қоюға болады.",
    data_note: "Жолдар, орындар мен киелі жерлер OpenStreetMap пен Уикипедиядан (28.11.2026 деректері). Байланыс аймағы — елді мекен көлеміне қарай бағалау.",
    km: "км", h: "сағ", min: "мин", L: "л", ms: "м/с", mm: "мм", m: "м",
    f: { fuel_gap: "Жанармайсыз ұзақ жол", no_coverage_long: "Байланыссыз ұзақ жол", sor_wet: "Жаңбырдан кейінгі дымқыл сор", vehicle_mismatch: "4×4 көлік керек",
      single_vehicle_offroad: "Жолсыз жерде бір көлік", wind_dust: "Қатты жел мен шаң", heat_water: "Ыстық, су аз", long_drive: "Рульде тым ұзақ",
      after_sunset: "Күн батқаннан кейін жету", cliff_camp: "Шатыр жар жиегінде", permit_required: "Рұқсат қағаз керек", sacred_site_rules: "Киелі орын" },
    sev_red: "Жоғары", sev_yellow: "Орташа",
    ctx_at: "Қазір мен", ctx_to: "Бағытым", ctx_time: "Уақыт", ctx_title: "Қазір қайдасыз", ctx_note: "Көмекші уақытты, жанармайды және қашықтықты осы нүктеден есептейді.",
    ask_ph: "Сапар туралы сұраңыз", send: "Жіберу", svc: "Интернетсіз жұмыс істейді. Жауаптар тек орындар базасы мен маршрут есебінен, әрқайсысының дереккөзі бар.",
    hello: "Сәлеметсіз бе! Күн бату, жанармай бекеттері, киелі орын ережелері, қашықтық немесе шұғыл нөмірлер туралы сұраңыз. Базада жауап болмаса, солай деп айтамын.",
    sugg: ["Күн батқанша үлгереміз бе?", "Ең жақын жанармай бекеті қайда?", "Бекет атаға қалай киіну керек?", "Сапар қаншалықты қауіпті?", "Шұғыл қызмет нөмірі", "Ертең ауа райы қандай?", "Kun batqansha jetemiz be?"],
    no_data: "Базада жоқ", answer_info: "Жауап қалай алынды", lang: "Тіл", topic: "Тақырып", recognized: "Танылды", time: "Жауап уақыты", sources: "Дереккөздер",
    how_rules: "ережелер бойынша", how_emb: "EmbeddingGemma", how_llm: "құрылғыдағы Gemma 3 4B", s: "с",
    preview_free: "Демо-нұсқада жауаптар ұсынылған сұрақтарға алдын ала дайындалған. Қолданбада кез келген сұрақ қоюға болады: оны ноутбуктағы Gemma 3 интернетсіз талдайды.",
    intents: { sunset_eta: "Күн бату және жету", nearest_fuel: "Ең жақын бекет", fuel_range: "Жанармай жете ме", rules: "Келу ережелері", hours: "Жұмыс уақыты", contacts: "Шұғыл нөмірлер",
      distance: "Қашықтық", trip_risk: "Сапар қаупі", lodging: "Түнеу", describe: "Орын туралы", out_of_scope: "Базадан тыс" },
    langs: { ru: "орыс тілі", kk: "қазақ тілі", en: "ағылшын тілі" },
    sos_title: "Шұғыл көмек", sos_112: "Шұғыл қызметтердің бірыңғай нөмірі", sos_101: "Өрт сөндіру және ТЖ қызметі", where: "Қайдасыз", point: "Орын", manual: "Координат енгізу", mode_point: "Маршрут нүктесі", mode_coords: "Координаттар", lat: "Ендік", lon: "Бойлық", coords: "Координаттар",
    who: "Кім және не бар", water_left: "Қалған су", vehicle: "Көлік", vehicle_ph: "Маркасы, нөмірі", what: "Не болды", what_ph: "Мысалы: сорға батып қалдық, бәрі аман",
    quick: ["Сорға батып қалдық", "Көлік бұзылды", "Жанармай бітті", "Дәрігер керек", "Адасып қалдық"], quick_txt: ["Sorga batyp qaldyq, bari aman", "Kolik buzyldy, bari aman", "Zhanarmai bitti", "Dariger kerek", "Adasyp qaldyq"],
    back_by: "Қайту уақыты", to: "Кімге", msg: "Хабарлама", latin: "латын әрпі", copy: "Мәтінді көшіру", gps_btn: "GPS арқылы анықтау", gps_here: "Мен осындамын, GPS", gps_wait: "Орын анықталуда…", gps_ok: (a) => `GPS координаттары, дәлдігі ±${a} м`, gps_err: "Орынды анықтау мүмкін болмады. Координаттарды қолмен енгізіңіз.", gps_denied: "Геолокацияға рұқсат жоқ. Оны браузер баптауларында қосыңыз.", gps_near: (n, km) => `Маршруттың ең жақын нүктесі: ${n}, ${km} км`, wipe: "Құрылғыдағы деректерді жою", wipe_text: "Орындалған шаралар белгілері, маршрутыңыз, көмекшімен хат алмасу және SOS деректері жойылады. Мұны қайтару мүмкін емес.", wipe_btn: "Жою", clear_chat: "Чатты тазалау", chat_cleared: "Чат тазаланды", undo: "Қайтару", retry: "Қайталау", copy_ans: "Жауапты көшіру", ans_copied: "Жауап көшірілді", copied: "Мәтін көшірілді", open_sms: "Хабарламаларда ашу",
    sos_note: "Қолданба өзі ештеңе жібермейді. Байланыс пайда болғанда мәтінді 112-ге немесе жақындарыңызға жіберіңіз. Бақылау уақыты осы құрылғыда сақталады.",
    sos_route: "Жақындарға қалдыратын маршрут", none: "Таңдалмаған", prepared: "Жіберуге дайын", need_coords: "Нүктені немесе координатты көрсетіңіз",
    place_type: { settlement: "Ауыл", city: "Қала", fuel: "ЖҚС", nature: "Табиғат", water: "Су көзі", medical: "Медицина", sacred_site: "Киелі орын", attraction: "Көрікті жер",
      emergency: "Шұғыл қызмет", emergency_service: "Шұғыл қызмет", viewpoint: "Шолу алаңы", protected_area: "Қорғалатын аймақ", museum: "Мұражай", lodging: "Түнеу орны" },
    fields: { description: "Сипаттама", rules: "Келу ережелері", hours: "Жұмыс уақыты", population: "Халық саны", brand: "ЖҚС желісі", fuel_types: "Жанармай түрлері", elevation: "Биіктігі",
      heritage: "Қорғау мәртебесі", distance_from_aktau: "Ақтаудан қашықтық", lodging: "Түнеу", person: "Кімге арналған", elevation_source: "Биіктік дереккөзі", contacts: "Байланыс" },
    calc: { eta: "Жолдағы уақыт", nearest_fuel: "Ең жақын жанармай бекеті", fuel_range: "Жанармай жете ме", distance: "Қашықтық", route: "Маршрут", fuel: "Жолдағы жанармай бекеттері", no_coverage: "Байланыссыз бөліктер", water: "Су", sunset: "Күн бату және жету", factors: "Қауіп факторлары" },
    ck: { from: "Қайдан", to: "Қайда", now: "Шығу", node: "Нүкте", station: "Жанармай бекеті", distance_km: "Қашықтық", drive_min: "Рульде", arrive_at: "Жету", sunset_at: "Күн бату", next_sunrise_at: "Күн шығу", minutes_before_sunset: "Күн батқанға дейін қор", sunset_method: "Әдіс", available_range_km: "Қазіргі жүріс қоры", threshold_km: "80 % шегі", fuel_fraction: "Бактағы жанармай", full_range_km: "Толық бакпен қор", remaining_km: "Қалатын қор" },
    calc_title: "Қалай есептелді", calc_kicker: "Әр сан осы құрылғыда OSM жол графы мен тапсырма ережелері бойынша кодпен есептелді.",
    raw: "Есеп жазбасын көрсету", source: "Дереккөз", date: "Күні", license: "Лицензия", link: "Сілтеме", other_langs: "Басқа тілдерде", translated: "аударма, тіл иесінің тексеруін күтуде",
    url_note: "Сілтеме тексеру үшін көрсетілген, қолданба интернетке шықпайды.", show_map: "Картадан көрсету", add_route: "Маршрутқа", pt_add: (d) => d ? `${d}-күнге қосу` : "Маршрутқа қосу", pt_remove: "Маршруттан алып тастау", pt_added: (n, d) => `${n}: ${d}-күнге қосылды`, pt_removed: (n) => `${n}: маршруттан алынды`, pt_on_route: (no, days) => `маршруттың ${no}-нүктесі, ${days.join(", ")}-күн`, pt_not_on_route: "маршрутта жоқ", pt_no_road: "OSM-де мұнда жол жоқ", pt_near: (n, km) => `Жолы бар ең жақын нүкте: ${n}, түзу сызықпен ${km} км. Ары қарай жол картаға түспеген: бұл бөлікті қолданба бағаламайды.`, pt_near_add: (n) => `Маршрутқа: ${n}`, map_hint: "Немесе картадағы нүктені басыңыз", ask_about: "Сұрау", about_q: (n) => `${n} туралы айтып бер`,
    tbl_stretch: "Бөлік", tbl_km: "км", tbl_max: "рұқсат", tbl_place: "Орын", tbl_arr: "жету", tbl_sun: "күн бату", tbl_margin: "қор", tbl_day: "күн",
    distance: "Қашықтық", drive_time: "Рульде", arrive_at: "Жету", per_day: "Күндер бойынша", water_total: "Барлық су", per_person: "Адамға күніне", ppl: "Адам", trip_days: "Күн",
    rule_fuel: "Ереже: жанармайсыз бөлік жүріс қорының 80 %-нан аспауы керек.", rule_cov: "Ереже: 100 км-ден немесе 2 сағаттан артық байланыссыз жол — қауіп факторы.",
    rule_water: "Ереже: +38 °C-тан ыстықта адамға күніне кемінде 5 л су керек.", rule_sun: "Күн бату нүкте координаттары үшін NOAA формулаларымен есептелді.",
    about: "Қолданба туралы", theme: "Безендіру", th_auto: "Авто", th_light: "Ашық", th_dark: "Қараңғы", ai: "Құрылғыдағы жасанды интеллект",
    ai_text: "Сұрақты алдымен ережелер, содан кейін EmbeddingGemma 300M талдайды, сенімсіз болса — Gemma 3 4B. Модель тек сұрақты түсінеді. Деректер, сандар мен сілтемелер база мен есептен алынады, сондықтан көмекші ойдан шығармайды.",
    data: "Деректер", data_text: "OpenStreetMap (ODbL) — жолдар, орындар, сорлар, жарлар, қорықтар. Уикипедия (CC BY-SA) — сипаттамалар. Natural Earth — жағалау мен шекаралар. Шұғыл нөмірлер тек ресми: 112 және 101.",
    privacy: "Құпиялылық", privacy_text: "Интернетке ештеңе кетпейді. Маршруттар, бақылау уақыты және SOS тек осы құрылғыда сақталады.",
    seg_on: "бөлік", fit_route: "Маршрутты көрсету", layers: "Карта қабаттары", l_coverage: "Байланыс (бағалау)", l_sor: "Сорлар", l_restricted: "Қорғалатын аймақтар", l_cliffs: "Жарлар", l_places: "Орындар",
    more_stretch: (n) => `тағы ${n} бөлік`, offroad_km: (k) => `жолсыз жерде ${k} бір көлікпен, сүйреуге екінші көлік жоқ`,
    need4: (k) => `толық жетек керек ${k} жол`, sor_why: (mm, k) => `3 күнде ${mm} мм жауын, сор арқылы ${k}`,
    err: "Болмады", retry: "Қайталау",
  },
  en: {
    offline: "Offline", w_title: "Trip assistant", w_badge: "No internet, on this device", lv: ["Low", "Medium", "High"], all_done: "All done",
    todo_n: (d, n) => `What to do: ${d} of ${n}`, arr_on: (d) => `arrival ${d}`, call: "Call", dt_note: "If you are not in touch by then, your relatives will know you need help.", earlier: "Earlier", later: "Later", date_l: "Day", time_l: "Time",
    more_h: "Details", p_leave: "Plan for the visit centre", p_leave_sub: "Text for a guide or family", leave_rule: "If we have not been in touch by this time, call 112.", leave_note: "Leave this text with someone who stays in touch: a guide, family or the visit centre.", leave_copied: "Plan copied", leave_copy: "Copy plan", leave_open: (d, n) => `Measures: ${d} of ${n} done`, first_do: "What to do:", p_days: "Day by day", p_cond: "Car, group and weather", p_sms: "Message for rescuers", p_sms_sub: "Place, people, water, what happened", stops_n: (n) => `${n} ${n === 1 ? "stop" : "stops"}`, pv_people: (n) => `${n} ${n === 1 ? "person" : "people"}`, map_show: "Show on map", tab_plan: "Route", tab_ask: "Assistant", tab_sos: "SOS", done: "Done", close: "Close", back: "Back",
    routes: "Routes", ready_routes: "Ready-made routes", my_route: "My own route", my_route_off: "In the offline app on a laptop: this preview only shows precomputed results", my_route_sub: "Build a route from points on the map", scenarios: "scenarios",
    search: "Search", alt_h: "Safer option", alt_title: (lv) => `Detour: ${lv.toLowerCase()}`, alt_sub: (more, names) => `${more}. Avoids: ${names}.`, alt_added: (names) => `But adds: ${names}.`, alt_show: "Show on map", alt_hide: "Hide", alt_note: "Same stops, a path around the problem sections. The detour is checked by the same rules.", risk_red: "High risk", risk_yellow: "Medium risk", risk_green: "Low risk", risk_insufficient_data: "Not enough data",
    by_road: "by road", driving: "driving", arrival: "arrival", how_calc: "How it was calculated", updated: "Recalculated for the new conditions",
    no_risk: "No risk factors found by the rules.", sacred_hint: "There are sacred sites on the route: visiting rules below.",
    combo_red: "No signal and a single vehicle off-road: together this is high risk.",
    what_wrong: "What can go wrong", todo: "Before you leave", of: "of", ready: "done",
    sacred: "Sacred sites on the route", rules_full: "Full rules", route: "Route", edit: "Edit", day: "Day", days_n: ["day", "days", "days"],
    depart: "Departure", stop_min: "stop", overnight: "overnight", add_point: "Add a point", add_day: "Add a day", move_up: "Move up", move_down: "Move down", remove_pt: "Remove stop", remove_day: "Remove day",
    conditions: "Vehicle and group", drive: "Drive", drive_4wd: "4×4", drive_awd: "AWD", drive_2wd: "Regular", vehicles: "Vehicles", people: "People",
    water: "Water for the trip", water_hint: (x) => `${x} L per person per day, 5 needed in heat`, range: "Range on a full tank", fuel: "Fuel in the tank now",
    weather: "Forecast", temp: "Daytime temperature", gust: "Wind gusts", rain: "Rain over 3 days", per_day_wx: "The scenario has per-day weather. A change replaces it with one value for the whole trip.",
    as_forecast: "forecast", camps: "Tent camps", cliff: "Distance to cliff edge", cliff_auto: "from the cliff map", camp: "Camp",
    note_preview: "This is a demo: every calculation was run in advance by the same code as the app. In the app you can set any value, build your own route and ask anything.",
    data_note: "Roads, places and sacred sites from OpenStreetMap and Wikipedia (data as of 28 Nov 2026). Mobile coverage is an estimate from settlement size.",
    km: "km", h: "h", min: "min", L: "L", ms: "m/s", mm: "mm", m: "m",
    f: { fuel_gap: "Long stretch without fuel", no_coverage_long: "Long stretch without signal", sor_wet: "Wet salt flat after rain", vehicle_mismatch: "4×4 vehicle needed",
      single_vehicle_offroad: "Single vehicle off-road", wind_dust: "Strong wind and dust", heat_water: "Heat, too little water", long_drive: "Too long at the wheel",
      after_sunset: "Arrival after sunset", cliff_camp: "Tent near a cliff edge", permit_required: "Permit needed", sacred_site_rules: "Sacred site" },
    sev_red: "High", sev_yellow: "Medium",
    ctx_at: "I'm at", ctx_to: "Heading to", ctx_time: "Time", ctx_title: "Where you are now", ctx_note: "The assistant counts time, fuel and distance from this point.",
    ask_ph: "Ask about the trip", send: "Send", svc: "Works without internet. Answers come only from the places database and route calculations, each with a source.",
    hello: "Hello! Ask about sunset, fuel stations, sacred-site rules, distances or emergency numbers. If the database has no answer, I will say so.",
    sugg: ["Will we make it before sunset?", "Where is the nearest gas station?", "Can my wife wear trousers at Beket-Ata?", "How risky is our trip?", "Do we have enough fuel to get there?", "Emergency number", "What's the weather tomorrow?"],
    no_data: "Not in the database", answer_info: "How this answer was made", lang: "Language", topic: "Topic", recognized: "Recognised", time: "Answer time", sources: "Sources",
    how_rules: "by rules", how_emb: "EmbeddingGemma", how_llm: "Gemma 3 4B on device", s: "s",
    preview_free: "In this demo the answers were prepared in advance for the suggested questions. In the app you can ask anything: Gemma 3 parses the question on the laptop, offline.",
    intents: { sunset_eta: "Sunset and arrival", nearest_fuel: "Nearest fuel", fuel_range: "Enough fuel?", rules: "Visiting rules", hours: "Opening hours", contacts: "Emergency numbers",
      distance: "Distance", trip_risk: "Trip risk", lodging: "Overnight stay", describe: "About a place", out_of_scope: "Outside the database" },
    langs: { ru: "Russian", kk: "Kazakh", en: "English" },
    sos_title: "Emergency help", sos_112: "Single emergency number", sos_101: "Fire and emergency service", where: "Where you are", point: "Place", manual: "Enter coordinates", mode_point: "Route stop", mode_coords: "Coordinates", lat: "Latitude", lon: "Longitude", coords: "Coordinates",
    who: "Who and what you have", water_left: "Water left", vehicle: "Vehicle", vehicle_ph: "Model, plate", what: "What happened", what_ph: "E.g. stuck in a salt flat, nobody hurt",
    quick: ["Stuck in a salt flat", "Car broke down", "Out of fuel", "Need a doctor", "Lost"], quick_txt: ["Stuck in salt flat, all OK", "Car broke down, all OK", "Out of fuel", "Need a doctor", "Lost"],
    back_by: "Back by", to: "To", msg: "Message", latin: "Latin letters", copy: "Copy text", gps_btn: "Use GPS", gps_here: "I am here, by GPS", gps_wait: "Finding your location…", gps_ok: (a) => `GPS coordinates, accuracy ±${a} m`, gps_err: "Could not get your location. Enter the coordinates by hand.", gps_denied: "No access to location. Allow it in the browser settings.", gps_near: (n, km) => `Nearest route point: ${n}, ${km} km`, wipe: "Delete data on this device", wipe_text: "Your checked measures, your route, the assistant chat and SOS details will be deleted. This cannot be undone.", wipe_btn: "Delete", clear_chat: "Clear chat", chat_cleared: "Chat cleared", undo: "Undo", retry: "Try again", copy_ans: "Copy answer", ans_copied: "Answer copied", copied: "Text copied", open_sms: "Open in Messages",
    sos_note: "The app never sends anything by itself. When you get a signal, send the text to 112 or to relatives. The check-in time is kept on this device.",
    sos_route: "Route to leave with relatives", none: "Not selected", prepared: "Prepared for sending", need_coords: "Pick a point or enter coordinates",
    place_type: { settlement: "Village", city: "City", fuel: "Fuel station", nature: "Nature", water: "Water", medical: "Medical", sacred_site: "Sacred site", attraction: "Sight",
      emergency: "Emergency service", emergency_service: "Emergency service", viewpoint: "Viewpoint", protected_area: "Protected area", museum: "Museum", lodging: "Lodging" },
    fields: { description: "Description", rules: "Visiting rules", hours: "Opening hours", population: "Population", brand: "Fuel brand", fuel_types: "Fuel types", elevation: "Elevation",
      heritage: "Heritage status", distance_from_aktau: "Distance from Aktau", lodging: "Lodging", person: "Dedicated to", elevation_source: "Elevation source", contacts: "Contacts" },
    calc: { nearest_fuel: "Nearest fuel", fuel_range: "Enough fuel?", distance: "Distance", route: "Route", fuel: "Fuel stops on the way", no_coverage: "Stretches without signal", water: "Water", sunset: "Sunset and arrival", factors: "Risk factors" },
    ck: { from: "From", to: "To", now: "Departure", node: "Point", station: "Fuel station", distance_km: "Distance", drive_min: "Driving", arrive_at: "Arrival", sunset_at: "Sunset", next_sunrise_at: "Sunrise", minutes_before_sunset: "Margin before sunset", sunset_method: "Method", available_range_km: "Range now", threshold_km: "80% threshold", fuel_fraction: "Fuel in tank", full_range_km: "Range on a full tank", remaining_km: "Range left" },
    calc_title: "How it was calculated", calc_kicker: "Every number was computed on this device from the OSM road graph and the rules of the brief.",
    raw: "Show calculation record", source: "Source", date: "Date", license: "License", link: "Link", other_langs: "In other languages", translated: "translation, awaiting native review",
    url_note: "The link is shown for checking; the app does not go online.", show_map: "Show on map", add_route: "Add", pt_add: (d) => d ? `Add to day ${d}` : "Add to route", pt_remove: "Remove from route", pt_added: (n, d) => `${n}: added to day ${d}`, pt_removed: (n) => `${n}: removed from the route`, pt_on_route: (no, days) => `stop ${no}, day ${days.join(", ")}`, pt_not_on_route: "not on the route", pt_no_road: "no road here in OSM", pt_near: (n, km) => `Nearest point with a road: ${n}, ${km} km in a straight line. The track beyond is not mapped, so the app does not assess that part.`, pt_near_add: (n) => `Add ${n}`, map_hint: "Or tap a point on the map", ask_about: "Ask", about_q: (n) => `Tell me about ${n}`,
    tbl_stretch: "Stretch", tbl_km: "km", tbl_max: "allowed", tbl_place: "Place", tbl_arr: "arrival", tbl_sun: "sunset", tbl_margin: "margin", tbl_day: "day",
    distance: "Distance", drive_time: "Driving", arrive_at: "Arrival", per_day: "By day", water_total: "Total water", per_person: "Per person per day", ppl: "People", trip_days: "Days",
    rule_fuel: "Rule: a stretch without fuel must not exceed 80% of the range.", rule_cov: "Rule: more than 100 km or 2 hours in a row without signal is a risk factor.",
    rule_water: "Rule: from +38 °C at least 5 L per person per day.", rule_sun: "Sunset from NOAA formulas for the point's coordinates.",
    about: "About", theme: "Appearance", th_auto: "Auto", th_light: "Light", th_dark: "Dark", ai: "On-device AI",
    ai_text: "Rules read the question first, then EmbeddingGemma 300M, and if they are unsure, Gemma 3 4B. The model only understands the question. Facts, numbers and links come from the database and calculations, so the assistant does not make things up.",
    data: "Data", data_text: "OpenStreetMap (ODbL): roads, places, salt flats, cliffs, reserves. Wikipedia (CC BY-SA): descriptions. Natural Earth: coastline and borders. Emergency numbers are official only: 112 and 101.",
    privacy: "Privacy", privacy_text: "Nothing goes to the internet. Routes, check-in time and SOS stay on this device.",
    seg_on: "stretch", fit_route: "Show route", layers: "Map layers", l_coverage: "Signal (estimate)", l_sor: "Salt flats", l_restricted: "Protected areas", l_cliffs: "Cliffs", l_places: "Places",
    more_stretch: (n) => `and ${n} more ${n === 1 ? "stretch" : "stretches"}`, offroad_km: (k) => `${k} off-road with one vehicle, no second car to tow`,
    need4: (k) => `${k} of road that needs four-wheel drive`, sor_why: (mm, k) => `${mm} mm of rain in 3 days, ${k} across salt flat`,
    err: "Something went wrong", retry: "Try again",
  },
};
const ROUTE_TITLES = {
  "Впадина Карагие, полдня": ["Қарақия ойпаты, жарты күн", "Karagiye Depression, half a day"],
  "Форт-Шевченко и музей Шевченко": ["Форт-Шевченко және Шевченко мұражайы", "Fort-Shevchenko and the Shevchenko Museum"],
  "Актау — Курык": ["Ақтау — Құрық", "Aktau to Kuryk"],
  "Шеркала через Шетпе": ["Шетпе арқылы Шерқала", "Sherkala via Shetpe"],
  "Торыш и Шакпак-Ата": ["Торыш және Шақпақ ата", "Torysh and Shakpak-Ata"],
  "Султан-Эпе и Кенты-Баба": ["Сұлтан эпе және Кенті баба", "Sultan-Epe and Kenty-Baba"],
  "Паломнический маршрут Шопан-Ата — Бекет-Ата": ["Шопан ата — Бекет ата зиярат жолы", "Pilgrimage: Shopan-Ata to Beket-Ata"],
  "Бозжыра с ночёвкой в палатке": ["Бозжыра, шатырда түнеумен", "Bozzhyra with a night in a tent"],
  "Сор Тузбаир и гора-сфинкс": ["Тұзбайыр соры және Сфинкс тауы", "Tuzbair salt flat and the Sphinx"],
  "Перегон Актау — Бейнеу": ["Ақтау — Бейнеу жолы", "Aktau to Beyneu drive"],
  "Устюрт: родник Онере и Карынжарык": ["Үстірт: Өнере бұлағы және Қарынжарық", "Ustyurt: Onere spring and Karynzharyk"],
  "Кызылкуп из Жанаозена": ["Жаңаөзеннен Қызылкүп", "Kyzylkup from Zhanaozen"],
  "Каньон Саура и Тамшалы": ["Саура шатқалы және Тамшалы", "Saura Canyon and Tamshaly"],
  "Каньон Манат из Шетпе": ["Шетпеден Манат шатқалы", "Manat Canyon from Shetpe"],
  "Каньон Ыбыкты-Сай и Караман-Ата": ["Ыбықты сай шатқалы және Қараман ата", "Ybykty-Say Canyon and Karaman-Ata"],
  "Большое кольцо: Бекет-Ата, Бозжыра, Тузбаир": ["Үлкен шеңбер: Бекет ата, Бозжыра, Тұзбайыр", "Grand loop: Beket-Ata, Bozzhyra, Tuzbair"],
};
function plural(n, f) { n = Math.abs(n) % 100; const n1 = n % 10; if (n > 10 && n < 20) return f[2]; if (n1 > 1 && n1 < 5) return f[1]; if (n1 === 1) return f[0]; return f[2]; }
let LANG = store.get("lang", (navigator.language || "ru").slice(0, 2) === "kk" ? "kk" : "ru");
if (!TX[LANG]) LANG = "ru";
const t = (k) => TX[LANG][k] ?? TX.ru[k] ?? k;
const routeTitle = (ru) => { const r = ROUTE_TITLES[ru]; return LANG === "ru" || !r ? ru : r[LANG === "kk" ? 0 : 1]; };

/* ------------------------------------------------------------------ formatting (all times are Aktau, UTC+5) */
const pad = (n) => String(n).padStart(2, "0");
const num = (x, d = 1) => { const s = (+x).toFixed(d).replace(/\.0+$/, ""); return LANG === "en" ? s : s.replace(".", ","); };
const fmtKm = (x) => `${num(x, 1)} ${t("km")}`;
function fmtDur(m) { m = Math.round(m); const H = Math.floor(m / 60), M = m % 60; return H ? `${H} ${t("h")}${M ? " " + M + " " + t("min") : ""}` : `${M} ${t("min")}`; }
const hhmm = (iso) => (iso ? iso.slice(11, 16) : "");
const MONTHS = { ru: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
  kk: ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] };
const WD = { ru: ["вс", "пн", "вт", "ср", "чт", "пт", "сб"], kk: ["жс", "дс", "сс", "ср", "бс", "жм", "сн"], en: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] };
function dparts(iso) { const y = +iso.slice(0, 4), mo = +iso.slice(5, 7), d = +iso.slice(8, 10); return { y, mo, d, wd: new Date(Date.UTC(y, mo - 1, d)).getUTCDay() }; }
function fmtDate(iso, wd) { if (!iso) return ""; const p = dparts(iso); const s = LANG === "en" ? `${MONTHS.en[p.mo - 1]} ${p.d}` : `${p.d} ${MONTHS[LANG][p.mo - 1]}`; return wd ? `${WD[LANG][p.wd]}, ${s}` : s; }
function fmtRange(a, b) {
  if (!a) return ""; if (!b || a.slice(0, 10) === b.slice(0, 10)) return fmtDate(a, true);
  const p = dparts(a), q = dparts(b);
  if (p.mo === q.mo && p.y === q.y) return LANG === "en" ? `${MONTHS.en[p.mo - 1]} ${p.d}–${q.d}` : `${p.d}–${q.d} ${MONTHS[LANG][p.mo - 1]}`;
  return `${fmtDate(a)} – ${fmtDate(b)}`;
}
function daysWord(n) { return `${n} ${plural(n, t("days_n"))}`; }
function isoLocal(iso) { return iso ? iso.slice(0, 16) : ""; }
function localIso(v) { return v ? v.slice(0, 16) + ":00+05:00" : null; }
function nowAktau() { return new Date(Date.now() + 5 * 3600e3).toISOString().slice(0, 16); }
function hav(a, b) { const R = 6371, r = Math.PI / 180; const dl = (b[1] - a[1]) * r, dn = (b[0] - a[0]) * r; const x = Math.sin(dl / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dn / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); }

/* ------------------------------------------------------------------ state */
const S = { boot: null, places: {}, byNode: {}, edges: {}, edgeKm: {}, trip: null, result: null, presetId: null, done: new Set(store.get("done", [])),
  sel: null, groups: [], edit: false, open: new Map(), pv: { temp: "o", rain: "o", gust: "o" }, tab: "plan", ctx: {} };
const pname = (id) => { const p = S.places[id]; return p ? (p.names[LANG] || p.names.ru) : id; };
const placeByNode = (n) => S.byNode[n] || S.places[n];
const nodeName = (n) => { const p = placeByNode(n); return p ? pname(p.id) : n; };
const edgeKey = (id) => String(id).replace(/[fr]$/, "");

/* ------------------------------------------------------------------ backend: local server, or the preview data */
async function api(path, body) {
  if (PREVIEW) return previewApi(path, body);
  try {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    const j = await r.json().catch(() => ({ error: "bad response" }));
    if (!r.ok && !j.error) j.error = r.statusText;
    return j;
  } catch (e) { return { error: String(e.message || e) }; }
}
function variantKey(tr) {
  const v = tr.vehicle || {};
  return [tr.trip_id, String(v.drive || "").toUpperCase(), tr.vehicles || 1, S.pv.temp, S.pv.rain, S.pv.gust].join("|");
}
function normQ(s) { return String(s).toLowerCase().replace(/ё/g, "е").replace(/[^\p{L}\p{N}]+/gu, " ").trim(); }
let ENGINE = null;
function localEngine() {
  if (!ENGINE) ENGINE = new Promise((ok, no) => {
    const go = () => fetch("engine.json").then((r) => r.json()).then((d) => ok(new SafeTripEngine.Graph(d))).catch(no);
    if (window.SafeTripEngine) return go();
    const sc = document.createElement("script"); sc.src = "assess_local.js"; sc.onload = go; sc.onerror = () => no(new Error("assess_local.js")); document.head.append(sc);
  }).catch((e) => { ENGINE = null; throw e; });
  return ENGINE;
}
async function previewApi(path, body) {
  const D = PREVIEW;
  await new Promise((r) => setTimeout(r, path === "/api/ask" ? 380 : 30));
  if (path === "/api/bootstrap") return D.boot;
  if (path.startsWith("/api/trip")) return clone(D.trips[decodeURIComponent(path.split("id=")[1])]);
  if (path === "/api/assess") {
    if (!String(body.trip?.trip_id || "").startsWith("MY-")) { const k = variantKey(body.trip); const i = D.akeys[k]; if (i != null) return clone(D.results[i]); }
    try { const G = await localEngine(); return SafeTripEngine.assess(clone(body.trip), G, D.boot.mitigations); } catch (e) { return { error: String(e.message || e) }; }
  }
  if (path === "/api/ask") {
    const k = `${variantKey(S.trip)}|${normQ(body.question)}`; const i = D.qkeys[k];
    if (i != null) return clone(D.answers[i]);
    return { answer: t("preview_free"), citations: [], abstained: false, preview: true, lang: LANG };
  }
  if (path.startsWith("/api/cite")) {
    const ref = decodeURIComponent(path.split("ref=")[1]);
    const i = D.cites[`${variantKey(S.trip)}::${ref}`] ?? D.cites[ref];
    return i != null ? clone(D.cvals[i]) : { error: "preview: " + ref };
  }
  if (path === "/api/sos") return buildSos(body);
  return { error: "not found" };
}

/* ------------------------------------------------------------------ SOS text (same rules as safetrip/sos.py) */
const TR = { а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "e", ж: "zh", з: "z", и: "i", й: "y", к: "k", л: "l", м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t", у: "u", ф: "f",
  х: "kh", ц: "ts", ч: "ch", ш: "sh", щ: "sch", ъ: "", ы: "y", ь: "", э: "e", ю: "yu", я: "ya", ә: "a", ғ: "g", қ: "q", ң: "n", ө: "o", ұ: "u", ү: "u", һ: "h", і: "i",
  "—": "-", "–": "-", "«": '"', "»": '"', "№": "N", "’": "'", "…": "..." };
function latin(s) {
  let out = "";
  for (const ch of String(s || "")) { const lo = ch.toLowerCase(); if (lo in TR) { const x = TR[lo]; out += ch !== lo && x ? x[0].toUpperCase() + x.slice(1) : x; } else out += ch; }
  return out.replace(/[^\x00-\x7f]/g, "").replace(/\s+/g, " ").trim();
}
function fitSms(head, desc, tail) {
  const sep = desc ? " " : ""; const room = 160 - head.length - tail.length - sep.length - (tail ? 2 : 0);
  if (desc.length > room) { let cut = desc.slice(0, Math.max(room, 0)); if (cut.includes(" ") && cut.length > 12) cut = cut.slice(0, cut.lastIndexOf(" ")); desc = cut.replace(/[ ,.;:-]+$/, ""); }
  let p = head + (desc ? sep + desc : ""); if (tail) p = p.replace(/\.+$/, "") + ". " + tail; return p.slice(0, 160);
}
function buildSos(b) {
  let { lat, lon } = b;
  if ((lat == null || lon == null) && b.node) { const p = placeByNode(b.node); if (p) { lon = p.c[0]; lat = p.c[1]; } }
  if (lat == null || lon == null || isNaN(lat) || isNaN(lon)) return { sms: null, length: 0, status: "need_coordinates", status_text: t("need_coords") };
  let head = `SOS ${Math.abs(lat).toFixed(5)}${lat >= 0 ? "N" : "S"} ${Math.abs(lon).toFixed(5)}${lon >= 0 ? "E" : "W"}`;
  const bits = [];
  if (b.people) bits.push(`${Math.trunc(b.people)} ppl`);
  if (b.vehicle) bits.push(latin(b.vehicle).slice(0, 24));
  if (b.water_l != null) { const w = +b.water_l; bits.push(`water ${w === Math.trunc(w) ? w : Math.round(w * 10) / 10}L`); }
  if (bits.length) head += " " + bits.join(", ") + ".";
  const tail = b.checkin ? `Back by ${b.checkin.slice(8, 10)}.${b.checkin.slice(5, 7)} ${b.checkin.slice(11, 16)}` : "";
  const sms = fitSms(head, latin(b.text), tail);
  return { sms, length: sms.length, status: "prepared", status_text: t("prepared") };
}

/* ------------------------------------------------------------------ factor catalogue */
const FMETA = {
  fuel_gap: ["fuel", "red"], sor_wet: ["drop", "red"], vehicle_mismatch: ["car", "red"], no_coverage_long: ["nosignal", "orange"],
  single_vehicle_offroad: ["cars", "orange"], wind_dust: ["wind", "orange"], heat_water: ["thermo", "orange"], long_drive: ["clock", "orange"],
  after_sunset: ["sunset", "orange"], cliff_camp: ["cliff", "orange"], permit_required: ["lock", "orange"], sacred_site_rules: ["dome", "indigo"],
};
const ORDER = ["fuel_gap", "vehicle_mismatch", "sor_wet", "no_coverage_long", "single_vehicle_offroad", "heat_water", "after_sunset", "long_drive", "wind_dust", "cliff_camp", "permit_required"];
function factorEdges(f) {
  const ev = f.evidence || {}; const segs = S.result?.segments || [];
  if (Array.isArray(ev.edges) && ev.edges.length) return ev.edges;
  const s = String(f.segment);
  if (/^e\d+[fr]?$/.test(s) && S.edges[edgeKey(s)]) return [s];
  if (ev.edge) return [ev.edge];
  const seg = segs.find((x) => x.id === s && x.day === f.day) || segs.find((x) => x.id === s);
  if (seg) return seg.edges || [];
  if (s === "day") return segs.filter((x) => x.day === f.day).flatMap((x) => x.edges || []);
  return [];
}
function factorPoint(f) {
  const s = String(f.segment); const p = placeByNode(s); if (p) return p.c;
  const camp = (S.trip?.camps || []).find((c) => c.id === s); if (camp) return camp.coordinates || placeByNode(camp.node)?.c;
  return null;
}
function groupFactors(r) {
  const by = new Map();
  for (const f of r.factors || []) {
    const key = f.code === "sacred_site_rules" ? "sacred:" + f.segment : f.code;
    if (!by.has(key)) by.set(key, { key, code: f.code, items: [], days: new Set(), edges: [] });
    const g = by.get(key); g.items.push(f); g.days.add(f.day);
    for (const e of factorEdges(f)) if (!g.edges.includes(e)) g.edges.push(e);
  }
  const gs = [...by.values()];
  gs.forEach((g) => { g.km = g.edges.reduce((s, e) => s + (S.edgeKm[edgeKey(e)] || 0), 0); g.mits = mitsFor(r, g); });
  return gs.sort((a, b) => (ORDER.indexOf(a.code) + 99 * (a.code === "sacred_site_rules")) - (ORDER.indexOf(b.code) + 99 * (b.code === "sacred_site_rules")));
}
function mitsFor(r, g) {
  const seen = new Set(), out = [];
  for (const m of r.mitigations || []) {
    if (m.factor !== g.code) continue;
    if (g.code === "sacred_site_rules" && m.segment !== g.items[0].segment) continue;
    const txt = m["text_" + LANG] || m.text_ru; const k = m.code + "|" + (m.param ?? "") + "|" + (g.code === "sacred_site_rules" ? m.segment : "");
    if (seen.has(k)) continue; seen.add(k); out.push({ key: k, text: txt, code: m.code });
  }
  return out;
}
function primary(g) {
  const k = ["distance_km", "drive_min", "rain_72h_mm", "gust_m_s"].find((x) => (g.items[0].evidence || {})[x] != null);
  return k ? g.items.reduce((a, b) => (((b.evidence || {})[k] || 0) > ((a.evidence || {})[k] || 0) ? b : a), g.items[0]) : g.items[0];
}
function where(g) {
  const segs = S.result?.segments || []; const f = primary(g); const s = String(f.segment);
  const days = [...g.days].sort(); const dayTxt = days.length > 1 ? `${t("day")} ${days[0]}–${days[days.length - 1]}` : `${t("day")} ${days[0]}`;
  if (g.code === "long_drive") return dayTxt;
  if (placeByNode(s)) return `${nodeName(s)} · ${dayTxt}`;
  const camp = (S.trip?.camps || []).find((c) => c.id === s); if (camp) return `${t("camp")} · ${nodeName(camp.node || camp.id)} · ${dayTxt}`;
  const edges = g.items.length > 1 && !["single_vehicle_offroad", "vehicle_mismatch", "sor_wet", "wind_dust"].includes(g.code) ? factorEdges(f) : g.edges;
  if (edges.length) {
    const ia = segs.findIndex((x) => (x.edges || []).includes(edges[0]));
    let ib = -1; for (let i = segs.length - 1; i >= 0; i--) if ((segs[i].edges || []).includes(edges[edges.length - 1])) { ib = i; break; }
    if (ia >= 0) {
      if (ib < ia) ib = ia;
      const names = [segs[ia].from, ...segs.slice(ia, ib + 1).map((x) => x.to)].map(nodeName);
      const path = names.length > 3 ? [names[0], names[Math.floor(names.length / 2)], names[names.length - 1]] : names;
      return `${path.join(" → ")} · ${dayTxt}`;
    }
  }
  return dayTxt;
}
function why(g) {
  const items = g.items, e = items[0].evidence || {}, more = items.length > 1;
  const longest = (k) => items.reduce((a, b) => ((b.evidence || {})[k] > (a.evidence || {})[k] ? b : a), items[0]).evidence || {};
  switch (g.code) {
    case "fuel_gap": { const x = longest("distance_km"); return ({ ru: `${fmtKm(x.distance_km)} без заправки, а допустимо ${fmtKm(x.threshold_km)} (80 % от запаса ${fmtKm(x.available_range_km)})`,
      kk: `${fmtKm(x.distance_km)} жанармайсыз, рұқсат ${fmtKm(x.threshold_km)} (${fmtKm(x.available_range_km)} қордың 80 %-ы)`, en: `${fmtKm(x.distance_km)} without fuel, ${fmtKm(x.threshold_km)} allowed (80% of ${fmtKm(x.available_range_km)} range)` })[LANG]; }
    case "no_coverage_long": { const x = longest("distance_km"); const s = ({ ru: `${fmtKm(x.distance_km)} подряд без связи, ${fmtDur(x.drive_min)} за рулём`, kk: `${fmtKm(x.distance_km)} қатарынан байланыссыз, рульде ${fmtDur(x.drive_min)}`, en: `${fmtKm(x.distance_km)} in a row without signal, ${fmtDur(x.drive_min)} of driving` })[LANG];
      return more ? `${s}, ${t("more_stretch")(items.length - 1)}` : s; }
    case "single_vehicle_offroad": return t("offroad_km")(fmtKm(g.km));
    case "vehicle_mismatch": return t("need4")(fmtKm(g.km));
    case "sor_wet": return t("sor_why")(num(e.rain_72h_mm), fmtKm(g.km));
    case "wind_dust": return ({ ru: `порывы до ${num(longest("gust_m_s").gust_m_s)} м/с на открытой местности (порог 15 м/с)`, kk: `ашық жерде жел екпіні ${num(longest("gust_m_s").gust_m_s)} м/с дейін (шегі 15 м/с)`, en: `gusts up to ${num(longest("gust_m_s").gust_m_s)} m/s on open ground (limit 15 m/s)` })[LANG];
    case "heat_water": return ({ ru: `+${num(e.temp_c)} °C, а воды ${num(e.water_l_per_person_day)} л на человека в день вместо 5`, kk: `+${num(e.temp_c)} °C, адамға күніне 5 л орнына ${num(e.water_l_per_person_day)} л су`, en: `+${num(e.temp_c)} °C with ${num(e.water_l_per_person_day)} L per person per day instead of 5` })[LANG];
    case "long_drive": { const x = longest("drive_min"); return ({ ru: `${fmtDur(x.drive_min)} за рулём за день, больше 8 часов`, kk: `бір күнде рульде ${fmtDur(x.drive_min)}, 8 сағаттан көп`, en: `${fmtDur(x.drive_min)} of driving in a day, over 8 hours` })[LANG]; }
    case "after_sunset": return ({ ru: `прибытие в ${hhmm(e.arrive_at)}, а закат в ${hhmm(e.sunset_at)}`, kk: `${hhmm(e.arrive_at)} жетесіз, күн ${hhmm(e.sunset_at)} батады`, en: `arrival at ${hhmm(e.arrive_at)}, sunset at ${hhmm(e.sunset_at)}` })[LANG];
    case "cliff_camp": return ({ ru: `палатка в ${num(e.distance_m, 0)} м от края, нужно не меньше 30 м`, kk: `шатыр жиектен ${num(e.distance_m, 0)} м жерде, кемінде 30 м керек`, en: `tent ${num(e.distance_m, 0)} m from the edge, at least 30 m needed` })[LANG];
    case "permit_required": { const z = (S.boot.layers.restricted?.features || []).find((f) => f.properties.id === e.zone); return z ? z.properties.name : S.places[e.zone] ? pname(e.zone) : e.zone || ""; }
    case "sacred_site_rules": { const r = (e.rules || {})[LANG] || ""; return r.length > 170 ? r.slice(0, r.lastIndexOf(" ", 165)) + "…" : r; }
  }
  return "";
}

/* ------------------------------------------------------------------ plan pane */
function anim(el, cls) { el.classList.remove("push", "pop"); void el.offsetWidth; el.classList.add(cls); }
function goPage(pg) { S.page = pg; renderPlan(); anim($("#pane-plan"), "push"); $("#p-body").scrollTop = 0; if (innerWidth < 880 && SH.state === "peek") setSheet("mid"); }
function pageBack() { if (String(S.page || "").startsWith("f")) { S.sel = null; drawMap(); } S.page = null; renderPlan(); anim($("#pane-plan"), "pop"); $("#p-body").scrollTop = 0; }
function subHead(title, onBack, backLabel) {
  return h("div", { class: "subhead" }, h("button", { class: "back", id: "page-back", onclick: onBack }, ico("back", 20, 2.6), h("span", {}, backLabel)), title ? h("h1", {}, title) : null);
}
function renderPage(box, r) {
  const pg = S.page; const tr = S.trip;
  if (pg === "days") { box.append(subHead(t("p_days"), pageBack, t("tab_plan"))); renderTimeline(box, r); return true; }
  if (pg === "leave") { box.append(subHead(t("p_leave"), pageBack, t("tab_plan"))); renderLeave(box, r); return true; }
  if (pg === "sacred") { box.append(subHead(t("sacred"), pageBack, t("tab_plan"))); renderSacred(box); return true; }
  if (pg === "cond") {
    box.append(subHead(t("p_cond"), pageBack, t("tab_plan"))); renderConditions(box);
    if (PV()) box.append(h("div", { class: "preview-note" }, ico("info", 18), h("span", {}, t("note_preview"))));
    box.append(h("p", { class: "foot" }, (r?.notes || {})[LANG] || "", " ", t("data_note"))); return true;
  }
  if (pg && pg.startsWith("f")) {
    const g = S.groups[+pg.slice(1)]; if (!g) { S.page = null; return false; }
    const [icn, col] = FMETA[g.code] || ["warn", "orange"];
    box.append(subHead("", pageBack, t("tab_plan")));
    box.append(h("div", { class: "f-head" }, h("span", { class: `tile t-${col}`, html: svg(icn, 26, 2) }), h("h1", {}, t("f")[g.code] || g.code),
      h("span", { class: `tag ${col === "red" ? "red" : "orange"}` }, t(col === "red" ? "sev_red" : "sev_yellow"))));
    box.append(h("p", { class: "f-why" }, why(g)), h("p", { class: "f-where" }, where(g)));
    box.append(h("button", { class: "btn tinted", id: "f-map", onclick: () => focusGroup(g) }, ico("pin", 18), t("map_show")));
    if (g.mits.length) {
      const nd = g.mits.filter((m) => S.done.has(doneKey(m))).length;
      box.append(h("div", { class: "sec-h" }, h("h2", {}, t("todo")), h("span", { class: "aux muted" }, `${nd}/${g.mits.length}`)));
      const grp = h("div", { class: "group mits" }); g.mits.forEach((m) => grp.append(mitRow(m))); box.append(grp);
    }
    return true;
  }
  return false;
}
// the return time follows the trip until the user sets it by hand; returns true when it changed
function ensureCheckin() {
  const arr = S.result?.calc?.route?.arrive_at;
  const key = `${S.trip?.trip_id || ""}|${arr || ""}`;
  if (SOS.checkin && (SOS.checkinManual || SOS.checkinKey === key)) return false;
  SOS.checkinKey = key;
  SOS.checkin = arr ? new Date(Date.parse(arr) + (8 + 5) * 3600e3).toISOString().slice(0, 14) + "00" : new Date(Date.now() + 13 * 3600e3).toISOString().slice(0, 14) + "00";
  return true;
}
function leaveText(r) {
  const tr = S.trip; const v = tr.vehicle || {}; ensureCheckin();
  const title = S.presetId ? routeTitle(tr.title) : (tr.title && tr.title !== "MY" ? tr.title : t("my_route"));
  const drive = t(String(v.drive || "").toUpperCase() === "2WD" ? "drive_2wd" : String(v.drive || "").toUpperCase() === "AWD" ? "drive_awd" : "drive_4wd");
  const L = [`SafeTrip · ${title}`, ""];
  tr.days.forEach((d) => L.push(`${t("day")} ${d.day}, ${fmtDate(d.start_at, true)}, ${hhmm(d.start_at)}: ${d.nodes.map(nodeName).join(" → ")}`));
  L.push([`${t("vehicles")}: ${tr.vehicles || 1}`, drive, tr.people ? t("pv_people")(tr.people) : null, tr.water_l != null ? `${t("water")}: ${num(tr.water_l)} ${t("L")}` : null].filter(Boolean).join(" · "));
  if (r) {
    const main = S.groups.filter((g) => g.code !== "sacred_site_rules");
    L.push(`${t("risk_" + r.risk)}${main.length ? ": " + main.map((g) => t("f")[g.code] || g.code).join(", ") : ""}`);
    const ms = S.groups.flatMap((g) => g.mits); if (ms.length) L.push(t("leave_open")(ms.filter((m) => S.done.has(doneKey(m))).length, ms.length));
  }
  L.push("", `${t("back_by")}: ${dtLabel(SOS.checkin)}`, t("leave_rule"));
  return L.join("\n");
}
function renderLeave(box, r) {
  const txt = leaveText(r);
  box.append(h("div", { class: "leave", id: "leave-text" }, txt));
  box.append(h("div", { class: "group", style: { marginTop: "14px" } }, dtRow(t("back_by"), SOS.checkin, (v) => { SOS.checkin = v; SOS.checkinManual = true; sosChanged(); renderPlan(); }, t("dt_note"))));
  box.append(h("div", { style: { marginTop: "14px" } }, h("button", { class: "btn", id: "leave-copy", onclick: () => copyText(txt, t("leave_copied")) }, ico("copy", 19, 2.2), t("leave_copy"))));
  box.append(h("p", { class: "caption" }, t("leave_note")));
}
function focusGroup(g) {
  const cs = g.edges.map((id) => S.edges[edgeKey(id)]).filter(Boolean).flat(); const pt = groupAnchor(g); if (pt) cs.push(pt);
  if (innerWidth < 880) setSheet("peek");
  if (cs.length) setTimeout(() => { const xs = cs.map((c) => c[0]), ys = cs.map((c) => c[1]); const pd = .06; fitBounds([[Math.min(...xs) - pd, Math.min(...ys) - pd], [Math.max(...xs) + pd, Math.max(...ys) + pd]]); }, innerWidth < 880 ? 380 : 0);
}
function renderPlan() {
  const box = $("#pane-plan"); const keep = box.scrollTop; box.innerHTML = "";
  const tr = S.trip; if (!tr) return;
  const r = S.result && !S.result.error ? S.result : null;
  if (S.page && renderPage(box, r)) return;
  const d0 = tr.days[0], dl = tr.days[tr.days.length - 1];
  const title = S.presetId ? routeTitle(tr.title) : (tr.title && tr.title !== "MY" ? tr.title : t("my_route"));
  const ppl = tr.people ? `${tr.people} ${LANG === "ru" ? plural(tr.people, ["человек", "человека", "человек"]) : LANG === "kk" ? "адам" : tr.people === 1 ? "person" : "people"}` : null;
  box.append(h("div", { class: "trip-head" },
    h("button", { class: "trip-title", id: "pick-route", onclick: openPicker, "aria-label": t("routes") + ": " + title }, h("h1", {}, title), h("span", { class: "dd", html: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>' })),
    h("div", { class: "when" }, [daysWord(tr.days.length), fmtRange(d0?.start_at, dl?.start_at), ppl].filter(Boolean).join(" · "))));
  if (S.result?.error) box.append(h("div", { class: "group" }, h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("err")), h("span", { class: "subt" }, S.result.error)))));
  if (r) box.append(hero(r), h("div", { class: "updated", id: "updated" }, t("updated")));
  if (r) renderFactors(box, r);
  // everything else lives on its own page
  const sac = S.groups.filter((g) => g.code === "sacred_site_rules");
  const km = r?.calc?.route?.distance_km; const nStops = routeNodes().length;
  const v = tr.vehicle || {}; const w = tr.weather || {};
  const nav = h("div", { class: "group nav" });
  const navRow = (icn, title, sub, page, id) => h("button", { class: "row with-ic", id, onclick: () => goPage(page) }, h("span", { class: "tile", html: svg(icn, 20, 2) }), h("span", { class: "grow" }, h("span", { class: "title" }, title), sub ? h("span", { class: "subt" }, sub) : null), ico("chev", 15, 2.6));
  nav.append(navRow("route", t("p_days"), [t("stops_n")(nStops), daysWord(tr.days.length), km != null ? `${Math.round(km)} ${t("km")}` : null].filter(Boolean).join(" · "), "days", "go-days"));
  if (sac.length) nav.append(navRow("dome", t("sacred"), sac.map((g) => nodeName(g.items[0].segment)).join(", "), "sacred", "go-sacred"));
  nav.append(navRow("car", t("p_cond"), [t(String(v.drive || "").toUpperCase() === "2WD" ? "drive_2wd" : String(v.drive || "").toUpperCase() === "AWD" ? "drive_awd" : "drive_4wd"), tr.people ? t("pv_people")(tr.people) : null, w.temp_c != null ? `${num(w.temp_c)} °C` : null].filter(Boolean).join(" · "), "cond", "go-cond"));
  nav.append(navRow("doc", t("p_leave"), t("p_leave_sub"), "leave", "go-leave"));
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("more_h"))), nav);
  // data date and "conditions may change" stay visible on the main screen (brief 3.1)
  box.append(h("p", { class: "caption", id: "data-note" }, (r?.notes || {})[LANG] || "", " ", t("data_note")));
  box.scrollTop = keep;
}
function hero(r) {
  const lv = r.risk; const route = (r.calc || {}).route || {};
  const icon = { red: "warn", yellow: "warn", green: "shield", insufficient_data: "info" }[lv] || "info";
  const main = S.groups.filter((g) => g.code !== "sacred_site_rules");
  let line;
  if (lv === "insufficient_data" || r.status === "insufficient_data") line = (r["summary_" + LANG] || "").split(/(?<=\.)\s/)[0];
  else if (!main.length) line = t("no_risk") + (S.groups.length ? " " + t("sacred_hint") : "");
  else {
    const names = main.map((g) => t("f")[g.code]);
    line = names.join(" · ");
    const codes = new Set(main.map((g) => g.code));
    if (lv === "red" && codes.has("no_coverage_long") && codes.has("single_vehicle_offroad") && !["fuel_gap", "sor_wet", "vehicle_mismatch"].some((c) => codes.has(c))) line += ". " + t("combo_red");
  }
  const li = { green: 0, yellow: 1, red: 2 }[lv];
  const el = h("div", { class: `hero v-${lv}`, id: "hero" },
    h("div", { class: "hero-top" }, h("div", { class: "hero-ic", html: svg(icon, 22, 2.2) }), h("div", { style: { minWidth: 0 } }, h("h3", {}, t("risk_" + lv)), h("p", {}, line))),
    li != null ? [h("div", { class: "meter3", "aria-hidden": "true" }, ["g", "y", "r"].map((c, i) => h("i", { class: c + (i === li ? " on" : "") }))),
      h("div", { class: "meter3-l", "aria-hidden": "true" }, t("lv").map((x, i) => h("span", { class: i === li ? "on" : "" }, x)))] : null,
    route.distance_km != null ? h("div", { class: "stats" },
      h("div", { class: "stat" }, h("b", { class: fmtDur(route.drive_min).length > 10 ? "long" : null }, fmtDur(route.drive_min)), h("span", {}, t("driving"))),
      h("div", { class: "stat" }, h("b", {}, `${Math.round(route.distance_km)} ${t("km")}`), h("span", {}, t("by_road"))),
      h("div", { class: "stat" }, h("b", {}, hhmm(route.arrive_at)), h("span", {}, t("arr_on")(fmtDate(route.arrive_at))))) : null,
    h("button", { class: "how", id: "how", onclick: () => openCalc() }, h("span", {}, t("how_calc")), ico("chev", 16, 2.4)));
  return el;
}
function renderFactors(box, r) {
  const main = S.groups.filter((g) => g.code !== "sacred_site_rules"), sac = S.groups.filter((g) => g.code === "sacred_site_rules");
  if (main.length) {
    const allM = main.flatMap((g) => g.mits); const nDone = allM.filter((m) => S.done.has(doneKey(m))).length;
    box.append(h("div", { class: "sec-h" }, h("h2", {}, t("what_wrong")), allM.length ? h("span", { class: "aux muted", title: t("todo"), style: { display: "inline-flex", gap: "4px", alignItems: "center" } }, ico("check", 14, 2.6), `${nDone}/${allM.length}`) : null));
    const grp = h("div", { class: "group" });
    main.forEach((g, gi) => {
      const idx = S.groups.indexOf(g); const [icn, col] = FMETA[g.code] || ["warn", "orange"];
      const nd = g.mits.filter((m) => S.done.has(doneKey(m))).length; const all = g.mits.length && nd === g.mits.length;
      grp.append(h("button", { class: "row with-ic factor" + (all ? " ok" : ""), onclick: () => openFactor(idx) },
        h("span", { class: `tile t-${col}`, html: svg(icn, 20, 2), style: { alignSelf: "flex-start", marginTop: "11px" } }),
        h("span", { class: "grow" }, h("span", { class: "title" }, t("f")[g.code] || g.code), h("span", { class: "subt" }, why(g)),
          g.mits.length && !all ? h("span", { class: "mit1" }, h("b", {}, t("first_do")), " ", g.mits.find((m) => !S.done.has(doneKey(m)))?.text || g.mits[0].text) : null),
        all ? h("span", { class: "done-ic", html: svg("check", 16, 3) }) : h("span", { class: `tag ${col === "red" ? "red" : "orange"}` }, t(col === "red" ? "sev_red" : "sev_yellow")), ico("chev", 15, 2.6)));
    });
    box.append(grp);
    renderAlt(box, r);
  } else if (r.risk === "green") {
    box.append(h("div", { class: "sec-h" }, h("h2", {}, t("what_wrong"))), h("div", { class: "group" }, h("div", { class: "empty-ok" }, h("span", { class: "tile t-green", html: svg("check", 18, 2.6) }), h("span", {}, t("no_risk")))));
  }
}
// safer variant of the same trip: same points, around the road pieces that raised a factor (computed by the engine)
function renderAlt(box, r) {
  const a = r.safe_alternative; if (!a) { S.showAlt = false; return; }
  const names = a.removed.map((c) => (t("f")[c] || c).toLowerCase()).join(", ");
  const more = [`+${fmtKm(a.extra_km)}`, a.extra_min > 0 ? `+${fmtDur(a.extra_min)}` : null].filter(Boolean).join(", ");
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("alt_h"))));
  box.append(h("div", { class: "group" },
    h("button", { class: "row with-ic alt-row" + (S.showAlt ? " on" : ""), id: "alt-row", "aria-pressed": String(!!S.showAlt), onclick: () => { S.showAlt = !S.showAlt; drawMap(); if (S.showAlt) fitAlt(); renderPlan(); } },
      h("span", { class: "tile t-green", html: svg("route", 20, 2), style: { alignSelf: "flex-start", marginTop: "11px" } }),
      h("span", { class: "grow" }, h("span", { class: "title" }, t("alt_title")(t("risk_" + a.risk))),
        h("span", { class: "subt" }, t("alt_sub")(more, names)),
        a.added.length ? h("span", { class: "subt" }, t("alt_added")(a.added.map((c) => (t("f")[c] || c).toLowerCase()).join(", "))) : null),
      h("span", { class: "link alt-show" }, S.showAlt ? t("alt_hide") : t("alt_show")))));
  box.append(h("p", { class: "caption" }, t("alt_note")));
}
function altEdges() { return S.showAlt && S.result?.safe_alternative ? S.result.safe_alternative.segments.flatMap((s) => s.edges) : []; }
function fitAlt() {
  const cs = altEdges().concat(routeEdges()).map((id) => S.edges[edgeKey(id)]).filter(Boolean).flat(); if (!cs.length) return;
  const xs = cs.map((c) => c[0]), ys = cs.map((c) => c[1]); fitBounds([[Math.min(...xs) - .04, Math.min(...ys) - .04], [Math.max(...xs) + .04, Math.max(...ys) + .04]]);
}
function renderSacred(box) {
  const sac = S.groups.filter((g) => g.code === "sacred_site_rules");
  if (sac.length) {
    const grp = h("div", { class: "group" });
    sac.forEach((g) => {
      const idx = S.groups.indexOf(g); const f = g.items[0]; const cite = (f.citations || [])[0];
      grp.append(h("div", { class: "row with-ic factor tap" + (S.sel === idx ? " on" : ""), role: "button", tabindex: "0", onclick: () => selectGroup(idx) },
        h("span", { class: "tile t-indigo", html: svg("dome", 18, 2.2), style: { alignSelf: "flex-start", marginTop: "11px" } }),
        h("span", { class: "grow" }, h("span", { class: "title" }, nodeName(f.segment)), h("span", { class: "subt" }, `${t("day")} ${f.day}`), h("span", { class: "why" }, why(g)),
          cite ? h("button", { class: "link", style: { fontSize: "14px", marginTop: "5px" }, onclick: (e) => { e.stopPropagation(); openCite(cite); } }, t("rules_full")) : null)));
    });
    box.append(grp);
  }
}
const doneKey = (m) => `${S.trip?.trip_id}|${m.key}`;
function ring(d, n) { const c = 2 * Math.PI * 9, f = n ? d / n : 0; return h("span", { class: "ring", html: `<svg width="22" height="22" viewBox="0 0 22 22"><circle cx="11" cy="11" r="9" fill="none" stroke="var(--fill-2)" stroke-width="2.5"/>${f > 0 ? `<circle cx="11" cy="11" r="9" fill="none" stroke="${f >= 1 ? "var(--green)" : "var(--blue)"}" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="${(c * f).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 11 11)"/>` : ""}${f >= 1 ? '<path d="M7 11.3l2.7 2.7L15.2 8.5" fill="none" stroke="var(--green)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>' : ""}</svg>` }); }
function mitRow(m) {
  const on = S.done.has(doneKey(m));
  const el = h("div", { class: "sub" + (on ? " done" : ""), role: "checkbox", "aria-checked": String(on), tabindex: "0" },
    h("span", { class: "check", html: svg("check", 14, 3) }), h("span", { class: "txt" }, m.text));
  const tog = () => { const k = doneKey(m); S.done.has(k) ? S.done.delete(k) : S.done.add(k); store.set("done", [...S.done]); renderPlan(); };
  el.onclick = tog; el.onkeydown = (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); tog(); } };
  return el;
}
function renderTimeline(box, r) {
  const tr = S.trip;
  if (!PV()) box.append(h("div", { class: "sec-h" }, h("h2", {}), h("button", { class: "aux", onclick: () => { S.edit = !S.edit; renderPlan(); } }, S.edit ? t("done") : t("edit"))));
  const grp = h("div", { class: "group tl" });
  const segs = r?.segments || [];
  tr.days.forEach((d, di) => {
    const ds = segs.filter((s) => s.day === d.day);
    const headR = S.edit
      ? [h("button", { class: "link", onclick: () => openDt(t("depart"), isoLocal(d.start_at), (v) => { d.start_at = localIso(v); changed(); }) }, dtLabel(isoLocal(d.start_at))),
        tr.days.length > 1 ? h("button", { class: "rm", "aria-label": t("remove_day"), html: svg("minus", 14, 3), onclick: () => { tr.days.splice(di, 1); tr.days.forEach((x, i) => (x.day = i + 1)); changed(); } }) : null]
      : [h("span", {}, `${t("depart")} ${hhmm(d.start_at)}`)];
    grp.append(h("div", { class: "tl-day" }, h("span", { class: "grow" }, S.edit ? `${t("day")} ${d.day}` : `${t("day")} ${d.day} · ${fmtDate(d.start_at, true)}`), headR));
    const pts = d.nodes;
    pts.forEach((n, ni) => {
      const segIn = ds[ni - 1], segOut = ds[ni];
      const time = ni === 0 ? (segOut ? hhmm(segOut.depart_at) : hhmm(d.start_at)) : segIn ? hhmm(segIn.arrive_at) : "";
      let note = (d.point_types || {})[n] === "overnight" ? t("overnight") : null;
      const st = (d.stops || []).find((s) => s.node === n); if (!note && st && ni > 0 && ni < pts.length - 1) note = `${t("stop_min")} ${st.minutes} ${t("min")}`;
      grp.append(h("div", { class: "tl-stop" + (ni === 0 ? " first" : "") + (ni === pts.length - 1 ? " last" : "") },
        h("time", {}, time), h("span", { class: "dot" }, h("i", {}, routeNodes().indexOf(n) + 1)), h("span", { class: "nm" }, nodeName(n), note ? h("small", {}, note) : null),
        S.edit ? h("span", { class: "ed" },
          h("button", { class: "mv", type: "button", "aria-label": t("move_up"), title: t("move_up"), disabled: ni === 0 || null, html: svg("up", 15, 2.4), onclick: () => { [d.nodes[ni - 1], d.nodes[ni]] = [d.nodes[ni], d.nodes[ni - 1]]; changed(); } }),
          h("button", { class: "mv", type: "button", "aria-label": t("move_down"), title: t("move_down"), disabled: ni === pts.length - 1 || null, html: svg("down", 15, 2.4), onclick: () => { [d.nodes[ni + 1], d.nodes[ni]] = [d.nodes[ni], d.nodes[ni + 1]]; changed(); } }),
          h("button", { class: "rm", type: "button", "aria-label": t("remove_pt"), title: t("remove_pt"), html: svg("minus", 14, 3), onclick: () => { d.nodes.splice(ni, 1); d.stops = (d.stops || []).filter((s) => d.nodes.includes(s.node)); changed(); } })) : h("span")));
      if (segOut && ni < pts.length - 1) grp.append(h("div", { class: "tl-leg" }, h("span"), h("span", { class: "dot" }), h("span", {}, `${fmtKm(segOut.distance_km)} · ${fmtDur(segOut.drive_min)} · ${(segOut.surfaces || []).map((s) => surf(s)).join(", ")}`)));
    });
    if (S.edit) grp.append(h("div", { class: "row" }, h("span", { class: "tile t-blue", html: svg("plus", 16, 2.6), style: { width: "22px", height: "22px", borderRadius: "11px" } }), combo((node) => { d.nodes.push(node); changed(); })));
  });
  if (S.edit) grp.append(h("button", { class: "row", onclick: addDay }, h("span", { class: "grow link" }, t("add_day"))));
  box.append(grp);
  if (S.edit) box.append(h("p", { class: "caption" }, t("map_hint")));
}
function surf(s) { return ({ asphalt: { ru: "асфальт", kk: "асфальт", en: "asphalt" }, gravel: { ru: "гравий", kk: "қиыршық тас", en: "gravel" }, dirt: { ru: "грунт", kk: "топырақ жол", en: "dirt" }, offroad: { ru: "бездорожье", kk: "жолсыз", en: "off-road" } }[s] || {})[LANG] || s; }
function addDay() {
  const tr = S.trip; const last = tr.days[tr.days.length - 1];
  const next = last ? new Date(Date.parse(last.start_at) + 29 * 3600e3).toISOString().slice(0, 11) + "08:00" : nowAktau();
  tr.days.push({ day: tr.days.length + 1, nodes: last ? [last.nodes[last.nodes.length - 1]] : [], start_at: localIso(next), stops: [] }); changed();
}
function combo(onPick) {
  const wrap = h("div", { class: "combo" }); const inp = h("input", { type: "text", placeholder: t("add_point"), role: "combobox", "aria-expanded": "false", "aria-label": t("add_point") });
  const ul = h("ul", { role: "listbox" }); wrap.append(inp, ul);
  let items = [], idx = 0; const norm = (s) => s.toLowerCase().replace(/ё/g, "е").replace(/[\s\-–—()«»"'.]/g, "");
  const render = () => {
    const q = norm(inp.value);
    const RANK = { city: 0, settlement: 1, sacred_site: 1, attraction: 2, nature: 2, viewpoint: 2, museum: 2, lodging: 3, fuel: 4, water: 4, medical: 5, emergency: 5 };
    const score = (p) => {
      const raw = Object.values(p.names); const rank = RANK[p.type] ?? 3; if (!q) return rank;
      if (raw.some((n) => norm(n).startsWith(q))) return rank;
      if (raw.some((n) => n.toLowerCase().split(/[\s\-–—()«»"'.]+/).some((w) => norm(w).startsWith(q)))) return 10 + rank;
      return 20 + rank;
    };
    items = S.boot.places.filter((p) => p.node && (!q || Object.values(p.names).some((n) => norm(n).includes(q)))).sort((a, b) => score(a) - score(b) || pname(a.id).localeCompare(pname(b.id))).slice(0, 40);
    ul.innerHTML = ""; idx = 0;
    items.forEach((p, i) => ul.append(h("li", { role: "option", "aria-selected": String(i === 0), onmousedown: (e) => { e.preventDefault(); pick(p); } }, pname(p.id), h("small", {}, t("place_type")[p.type] || ""))));
    ul.classList.toggle("open", items.length > 0); inp.setAttribute("aria-expanded", String(items.length > 0));
  };
  const pick = (p) => { inp.value = ""; ul.classList.remove("open"); onPick(p.node); };
  inp.addEventListener("focus", render); inp.addEventListener("input", render); inp.addEventListener("blur", () => setTimeout(() => ul.classList.remove("open"), 150));
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); idx = Math.max(0, Math.min(items.length - 1, idx + (e.key === "ArrowDown" ? 1 : -1))); $$("li", ul).forEach((li, i) => li.setAttribute("aria-selected", String(i === idx))); }
    if (e.key === "Enter" && items[idx]) { e.preventDefault(); pick(items[idx]); }
    if (e.key === "Escape") ul.classList.remove("open");
  });
  return wrap;
}
function segCtl(opts, cur, onPick, small) {
  return h("div", { class: "seg" + (small ? " small" : ""), role: "group" }, opts.map(([v, label]) => h("button", { "aria-pressed": String(String(cur) === String(v)), onclick: () => onPick(v) }, label)));
}
function stepper(val, min, max, onSet, step = 1) {
  return h("div", { class: "stepper" },
    h("button", { "aria-label": "−", disabled: val <= min, html: svg("minus", 16, 2.4), onclick: () => onSet(Math.max(min, val - step)) }),
    h("button", { "aria-label": "+", disabled: val >= max, html: svg("plus", 16, 2.4), onclick: () => onSet(Math.min(max, val + step)) }));
}
function slider(label, val, min, max, step, unit, onSet, hint) {
  const out = h("b", {}, `${val} ${unit}`);
  const inp = h("input", { type: "range", min, max, step, value: val, "aria-label": label });
  const paint = () => inp.style.setProperty("--p", ((inp.value - min) / (max - min)) * 100 + "%"); paint();
  inp.oninput = () => { out.textContent = `${inp.value} ${unit}`; paint(); onSet(+inp.value, true); };
  inp.onchange = () => onSet(+inp.value, false);
  return h("label", { class: "slider-row" }, h("div", { class: "top" }, h("span", {}, label), out), inp, hint ? h("div", { class: "hint" }, hint) : null);
}
function renderConditions(box) {
  const tr = S.trip; tr.vehicle = tr.vehicle || { drive: "4WD", full_range_km: 600, fuel_fraction: 1 }; tr.weather = tr.weather || { temp_c: 20, gust_m_s: 5, rain_72h_mm: 0 };
  const v = tr.vehicle, w = tr.weather; const nd = tr.days.length;
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("conditions"))));
  const g = h("div", { class: "group" });
  const drives = PV() ? [["4WD", t("drive_4wd")], ["2WD", t("drive_2wd")]] : [["4WD", t("drive_4wd")], ["AWD", t("drive_awd")], ["2WD", t("drive_2wd")]];
  const curDrive = String(v.drive || "").toUpperCase();
  g.append(h("div", { class: "row ctl" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("drive"))), h("div", { style: { width: PV() ? "180px" : "220px" } }, segCtl(drives, curDrive, (x) => { v.drive = x; changed(); }))));
  const vmax = PV() ? 2 : 10;
  g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("vehicles"))), h("span", { class: "val" }, tr.vehicles || 1), stepper(tr.vehicles || 1, 1, vmax, (x) => { tr.vehicles = x; changed(); })));
  const ppd = tr.people && nd ? (tr.water_l || 0) / tr.people / nd : 0;
  if (PV()) {
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("people"))), h("span", { class: "val" }, tr.people)));
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("water")), h("span", { class: "subt" }, t("water_hint")(num(ppd)))), h("span", { class: "val" }, `${num(tr.water_l || 0, 0)} ${t("L")}`)));
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("range"))), h("span", { class: "val" }, fmtKm(v.full_range_km))));
  } else {
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("people"))), h("span", { class: "val" }, tr.people || 1), stepper(tr.people || 1, 1, 40, (x) => { tr.people = x; changed(); })));
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("water")), h("span", { class: "subt" }, t("water_hint")(num(ppd)))), h("span", { class: "val" }, `${num(tr.water_l || 0, 0)} ${t("L")}`), stepper(tr.water_l || 0, 0, 400, (x) => { tr.water_l = x; changed(); }, 5)));
    g.append(slider(t("range"), v.full_range_km ?? 600, 150, 1200, 10, t("km"), (x, live) => { v.full_range_km = x; changed(live); }));
    g.append(slider(t("fuel"), Math.round((v.fuel_fraction ?? 1) * 100), 0, 100, 5, "%", (x, live) => { v.fuel_fraction = x / 100; changed(live); }));
  }
  box.append(g);
  const perDay = (w.days && w.days.length) || tr.days.some((d) => d.weather);
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("weather"))));
  const wg = h("div", { class: "group" });
  if (PV()) {
    const base = PREVIEW.base[tr.trip_id] || w;
    const row = (label, k, unit, opts) => wg.append(h("div", { class: "row ctl" }, h("span", { class: "grow" }, h("span", { class: "title" }, label)),
      h("div", { style: { width: "176px" } }, segCtl(opts.filter((o) => o === "o" || +o !== +(base[k === "temp" ? "temp_c" : k === "gust" ? "gust_m_s" : "rain_72h_mm"] ?? 0)).map((o) => [o, o === "o" ? `${num(base[k === "temp" ? "temp_c" : k === "gust" ? "gust_m_s" : "rain_72h_mm"] ?? 0)} ${unit}` : `${o} ${unit}`]), S.pv[k], (x) => { S.pv[k] = x; applyPv(); changed(); }, true))));
    row(t("temp"), "temp", "°C", PREVIEW.variants.temp); row(t("gust"), "gust", t("ms"), PREVIEW.variants.gust); row(t("rain"), "rain", t("mm"), PREVIEW.variants.rain);
  } else {
    const wx = (k) => (x, live) => { delete w.days; tr.days.forEach((d) => delete d.weather); w[k] = x; changed(live); };
    wg.append(slider(t("temp"), w.temp_c ?? 20, -25, 50, 1, "°C", wx("temp_c")), slider(t("gust"), w.gust_m_s ?? 5, 0, 35, 1, t("ms"), wx("gust_m_s")), slider(t("rain"), w.rain_72h_mm ?? 0, 0, 80, 1, t("mm"), wx("rain_72h_mm")));
  }
  box.append(wg);
  if (perDay) box.append(h("p", { class: "caption" }, t("per_day_wx")));
  const camps = tr.camps || [];
  if (camps.length) {
    box.append(h("div", { class: "sec-h" }, h("h2", {}, t("camps"))));
    const cg = h("div", { class: "group" });
    camps.forEach((c) => {
      const val = c.cliff_distance_m;
      cg.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, nodeName(c.node || c.id)), h("span", { class: "subt" }, `${t("day")} ${c.day || 1} · ${t("cliff")}`)),
        PV() ? h("span", { class: "val" }, val != null ? `${val} ${t("m")}` : t("cliff_auto"))
          : h("input", { class: "field", type: "number", min: "0", step: "1", value: val ?? "", placeholder: t("cliff_auto"), style: { width: "150px" }, oninput: (e) => { if (e.target.value === "") delete c.cliff_distance_m; else c.cliff_distance_m = +e.target.value; changed(true); } })));
    });
    box.append(cg);
  }
}
function applyPv() {
  const tr = S.trip; const base = clone(PREVIEW.trips[tr.trip_id].weather || {}); const days0 = PREVIEW.trips[tr.trip_id].days;
  tr.weather = base; tr.days.forEach((d, i) => { if (days0[i]?.weather) d.weather = clone(days0[i].weather); else delete d.weather; });
  const set = (k, v) => { delete tr.weather.days; tr.days.forEach((d) => delete d.weather); tr.weather[k] = v; };
  if (S.pv.temp !== "o") set("temp_c", +S.pv.temp); if (S.pv.gust !== "o") set("gust_m_s", +S.pv.gust); if (S.pv.rain !== "o") set("rain_72h_mm", +S.pv.rain);
}

/* recalculation */
let deb, liveDeb;
function changed(live) {
  if (!PREVIEW) store.set("trip", S.trip);
  clearTimeout(deb); clearTimeout(liveDeb);
  if (live) { liveDeb = setTimeout(() => runAssess(true), 220); return; }
  renderPlan(); drawMap();
  deb = setTimeout(() => runAssess(true), 120);
}
let seq = 0;
async function runAssess(flash) {
  const tr = S.trip;
  if (!tr.days.some((d) => d.nodes.length >= 2)) { S.result = null; S.groups = []; renderPlan(); drawMap(); return; }
  const my = ++seq; const res = await api("/api/assess", { trip: tr }); if (my !== seq) return;
  const prev = S.result?.risk; S.result = res; S.groups = res.error ? [] : groupFactors(res);
  if (S.sel != null && S.sel >= S.groups.length) S.sel = null;
  renderPlan(); drawMap(); fillCtx();
  if (routeNodes().join() !== S.fitSig) fitRoute();
  if (flash && !res.error) { const hEl = $("#hero"); if (hEl && prev && prev !== res.risk) { hEl.classList.add("pulse"); } const u = $("#updated"); if (u) { u.classList.add("show"); setTimeout(() => u.classList.remove("show"), 1800); } }
}
async function loadPreset(id) {
  S.presetId = id || null; S.sel = null; S.edit = false; S.page = null; S.pv = { temp: "o", rain: "o", gust: "o" };
  if (id) S.trip = clone(await api("/api/trip?id=" + encodeURIComponent(id)));
  else {
    const fuel = S.boot.places.filter((p) => p.type === "fuel" && p.node).map((p) => p.id);
    S.trip = { trip_id: "MY-" + Date.now().toString(36).slice(-5).toUpperCase(), title: "", days: [{ day: 1, nodes: ["aktau"], start_at: localIso(nowAktau().slice(0, 11) + "08:00"), stops: [] }],
      vehicle: { drive: "4WD", full_range_km: 600, fuel_fraction: 1 }, vehicles: 1, people: 4, water_l: 40, weather: { temp_c: 20, gust_m_s: 5, rain_72h_mm: 0 }, fuel_stations: fuel };
    S.edit = true; S.page = "days";
  }
  if (!PREVIEW) { store.set("preset", S.presetId); store.set("trip", S.trip); }
  S.ctx = {}; S.result = null; S.groups = [];
  renderPlan(); fillCtx(); await runAssess(false); fitRoute(); resetChat();
}

/* ------------------------------------------------------------------ route picker */
function openPicker() {
  const routes = new Map();
  for (const tr of S.boot.trips) { if (!routes.has(tr.title)) routes.set(tr.title, []); routes.get(tr.title).push(tr); }
  const list = [...routes.entries()].sort((a, b) => routeTitle(a[0]).localeCompare(routeTitle(b[0])));
  const body = h("div");
  const search = h("input", { type: "search", placeholder: t("search"), "aria-label": t("search") });
  const res = h("div");
  const draw = () => {
    res.innerHTML = ""; const q = search.value.toLowerCase().trim();
    if (!q) res.append(h("div", { class: "group", style: { marginTop: "12px" } }, h("button", { class: "row with-ic", id: "new-route", onclick: () => { closeSheet(); loadPreset(null); } },
      h("span", { class: "tile t-blue", html: svg("plus", 18, 2.6) }), h("span", { class: "grow" }, h("span", { class: "title" }, t("my_route")), h("span", { class: "subt" }, t("my_route_sub"))), ico("chev", 16, 2.4))));
    res.append(h("div", { class: "sec-h" }, h("h2", { style: { fontSize: "13px", fontWeight: 400, color: "var(--label-2)", textTransform: "uppercase", letterSpacing: "0" } }, t("ready_routes"))));
    const g = h("div", { class: "group" });
    list.filter(([title]) => !q || routeTitle(title).toLowerCase().includes(q) || title.toLowerCase().includes(q)).forEach(([title, trips]) => {
      const days = Math.max(...trips.map((x) => x.days));
      const cur = trips.some((x) => x.id === S.presetId);
      g.append(h("button", { class: "row with-ic", onclick: () => (trips.length === 1 ? pick(trips[0].id) : variants(title, trips)) },
        h("span", { class: `tile ${cur ? "t-blue" : "t-gray"}`, html: svg("route", 17, 2.2) }),
        h("span", { class: "grow" }, h("span", { class: "title" }, routeTitle(title)), h("span", { class: "subt" }, `${daysWord(days)}${trips.length > 1 ? " · " + trips.length + " " + t("scenarios") : ""}`)),
        cur ? h("span", { class: "link", html: svg("check", 18, 2.6) }) : null, ico("chev", 16, 2.4)));
    });
    res.append(g);
  };
  const pick = (id) => { closeSheet(); loadPreset(id); };
  const variants = (title, trips) => {
    const b = h("div");
    b.append(h("div", { class: "big-title" }, routeTitle(title)), h("div", { class: "kicker" }, `${trips.length} ${t("scenarios")}`));
    const g = h("div", { class: "group" });
    trips.slice().sort((a, b2) => a.id.localeCompare(b2.id)).forEach((x) => {
      const d = x.desc || {};
      const bits = [fmtRange(x.start, x.end), d.drive ? (d.drive === "2WD" ? t("drive_2wd") : d.drive === "AWD" ? "AWD" : "4×4") : null, d.vehicles ? `${d.vehicles} ${LANG === "ru" ? plural(d.vehicles, ["машина", "машины", "машин"]) : LANG === "kk" ? "көлік" : d.vehicles > 1 ? "cars" : "car"}` : null, d.temp != null ? `${d.temp > 0 ? "+" : ""}${d.temp} °C` : null, d.rain ? `${d.rain} ${t("mm")}` : null].filter(Boolean);
      g.append(h("button", { class: "row", onclick: () => pick(x.id) }, h("span", { class: "grow" }, h("span", { class: "title" }, bits.slice(0, 2).join(" · ")), h("span", { class: "subt" }, [x.id, ...bits.slice(2)].join(" · "))),
        x.id === S.presetId ? h("span", { class: "link", html: svg("check", 18, 2.6) }) : null, x.risk ? h("span", { class: "tag " + (x.risk === "red" ? "red" : x.risk === "yellow" ? "orange" : "gray") }, t("risk_" + x.risk).split(" ")[0]) : null));
    });
    b.append(g);
    openSheet("", b, { back: () => openPicker() });
  };
  search.oninput = draw;
  body.append(h("label", { class: "search" }, ico("search", 17), search), res); draw();
  openSheet(t("routes"), body);
}

/* ------------------------------------------------------------------ sheets */
let sheetBack = null;
function openSheet(title, content, opts = {}) {
  const wasOpen = $("#sheet").classList.contains("open");
  $("#sheet-title").textContent = title; const b = $("#sheet-body"); b.innerHTML = ""; b.append(content); b.scrollTop = 0;
  if (wasOpen) anim(b, "swap");
  sheetBack = opts.back || null;
  const back = $("#sheet-back"); back.innerHTML = ""; if (sheetBack) back.append(ico("back", 20, 2.6), h("span", {}, t("back")));
  $("#sheet-done").textContent = t("done");
  $("#sheet").classList.add("open"); $("#scrim").classList.add("open"); $("#sheet").setAttribute("aria-hidden", "false");
  setTimeout(() => $("#sheet").focus({ preventScroll: true }), 50);
}
function closeSheet() { $("#sheet").classList.remove("open"); $("#scrim").classList.remove("open"); $("#sheet").setAttribute("aria-hidden", "true"); }

function kv(rows) {
  const g = h("div", { class: "group" });
  rows.filter((r) => r && r[1] != null && r[1] !== "").forEach(([k, v]) => {
    const long = typeof v !== "string" && typeof v !== "number" ? true : String(v).length > 24;
    g.append(long ? h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "subt" }, k), h("span", { class: "title", style: { marginTop: "2px", overflowWrap: "anywhere" } }, v)))
      : h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, k)), h("span", { class: "val" }, v)));
  });
  return g;
}
function citeParts(ref) {
  if (ref.startsWith("kb:place:")) { const [pid, field] = ref.slice(9).split("#"); return [pname(pid), t("fields")[field] || field]; }
  if (ref.startsWith("calc:")) { const part = ref.split("#")[1] || "route"; return [t("calc")[part] || part, t("calc_title")]; }
  return [ref, ""];
}
function citeLabel(ref) { const [a, b] = citeParts(ref); return b ? `${a} · ${b.toLowerCase()}` : a; }
async function openCite(ref, back, snap) {
  const body = h("div"); openSheet("", body, { back });
  const r = snap || await api("/api/cite?ref=" + encodeURIComponent(ref));
  if (r.error) { body.append(h("div", { class: "prose" }, `${t("err")}: ${r.error}`)); return; }
  if (r.kind === "calc") return renderCalcPart(body, r.part, r.record, ref);
  const name = (r.names || {})[LANG]?.[0] || pname(r.place);
  body.append(h("div", { class: "big-title" }, name), h("div", { class: "kicker" }, [t("place_type")[r.type], t("fields")[r.field] || r.field].filter(Boolean).join(" · ")));
  const st = r.lang_status || {};
  const main = r.text[LANG] || r.text.ru || r.text.en || (typeof r.value === "string" ? r.value : "");
  body.append(h("div", { class: "prose" }, st[LANG] === "translated" ? h("small", {}, t("translated")) : null, main || JSON.stringify(r.value)));
  const others = ["kk", "ru", "en"].filter((l) => l !== LANG && r.text[l] && r.text[l] !== main);
  if (others.length) {
    const d = h("details", { class: "raw" }, h("summary", {}, t("other_langs")));
    others.forEach((l) => d.append(h("div", { class: "prose", style: { marginTop: "8px" } }, h("small", {}, t("langs")[l] + (st[l] === "translated" ? " · " + t("translated") : "")), r.text[l])));
    body.append(d);
  }
  if (r.source) {
    const s = r.source; let dom = ""; try { dom = new URL(s.url).hostname.replace(/^www\./, ""); } catch { dom = s.url || ""; }
    body.append(h("div", { class: "sec-h" }, h("h2", { style: { fontSize: "17px" } }, t("source"))),
      kv([[t("source"), s.name], [t("date"), /^\d{4}-\d\d-\d\d/.test(s.date || s.retrieved || "") ? fmtDate(s.date || s.retrieved) + " " + (s.date || s.retrieved).slice(0, 4) : s.date || s.retrieved], [t("license"), s.license], [t("link"), h("span", { style: { wordBreak: "break-all", fontSize: "13px" } }, decodeURI(s.url || ""))]]),
      h("p", { class: "caption" }, t("url_note")));
  }
  if (r.coordinates) body.append(h("div", { style: { marginTop: "18px" } }, h("button", { class: "btn tinted", onclick: () => { closeSheet(); flyTo(r.coordinates, 40); } }, ico("pin", 18), t("show_map"))));
}
async function openCalc() {
  const id = S.trip.trip_id; const body = h("div");
  body.append(h("div", { class: "kicker", style: { marginTop: "2px" } }, t("calc_kicker")));
  const g = h("div", { class: "group" });
  const parts = [["route", "route", "t-blue"], ["fuel", "fuel", "t-orange"], ["no_coverage", "nosignal", "t-gray"], ["water", "drop", "t-teal"], ["sunset", "sunset", "t-purple"], ["factors", "warn", "t-red"]];
  parts.forEach(([p, icn, col]) => { if (p !== "factors" && !(S.result?.calc || {})[p]) return; g.append(h("button", { class: "row with-ic", onclick: () => openCite(`calc:${id}#${p}`, openCalc) }, h("span", { class: `tile ${col}`, html: svg(icn, 17, 2.2) }), h("span", { class: "grow" }, h("span", { class: "title" }, t("calc")[p])), ico("chev", 16, 2.4))); });
  body.append(g);
  openSheet(t("calc_title"), body);
}
function splitPair(id) {
  // "aktau-fuel-zhanaozen-sinooil" -> two known place ids
  const ids = Object.keys(S.places); for (let i = 1; i < id.length; i++) { if (id[i] !== "-") continue; const a = id.slice(0, i), b = id.slice(i + 1); if ((S.places[a] || S.byNode[a]) && (S.places[b] || S.byNode[b])) return [a, b]; }
  return null && ids;
}
function stretchName(id, day) {
  const pr = splitPair(id); if (pr) return `${nodeName(pr[0])} → ${nodeName(pr[1])}`;
  return `${t("seg_on")} · ${t("day")} ${day}`;
}
function renderCalcPart(body, part, rec, ref) {
  body.append(h("div", { class: "big-title" }, t("calc")[part] || part), h("div", { class: "kicker" }, `${routeTitle(S.trip.title || "") || S.trip.trip_id} · ${S.trip.trip_id}`));
  const tbl = (head, rows) => h("div", { class: "tbl-wrap" }, h("table", { class: "tbl" }, h("tr", {}, head.map((x, i) => h("th", { class: i ? "n" : "" }, x))), rows.map((r) => h("tr", {}, r.map((x, i) => h("td", { class: i ? "n" : "" }, x))))));
  if (part === "route" && rec && rec.days) {
    body.append(kv([[t("distance"), fmtKm(rec.distance_km)], [t("drive_time"), fmtDur(rec.drive_min)], [t("arrive_at"), `${fmtDate(rec.arrive_at, true)}, ${hhmm(rec.arrive_at)}`]]));
    if (rec.days) { body.append(h("div", { class: "sec-h" }, h("h2", { style: { fontSize: "17px" } }, t("per_day")))); body.append(kv(Object.entries(rec.days).map(([d, x]) => [`${t("day")} ${d}`, fmtDur(x.drive_min)]))); }
  } else if (part === "fuel" && Array.isArray(rec)) {
    body.append(tbl([t("tbl_stretch"), t("tbl_km"), t("tbl_max")], rec.map((x) => [h("span", {}, stretchName(x.id, x.day), h("br"), h("small", { style: { color: "var(--label-2)" } }, `${t("day")} ${x.day}`)), h("span", { class: x.distance_km > x.threshold_km ? "over" : "" }, num(x.distance_km)), num(x.threshold_km, 0)])));
    body.append(h("p", { class: "caption" }, t("rule_fuel")));
  } else if (part === "no_coverage" && Array.isArray(rec)) {
    body.append(tbl([t("tbl_stretch"), t("tbl_km"), t("drive_time")], rec.map((x) => [`${t("seg_on")} ${x.id} · ${t("day")} ${x.day}`, h("span", { class: x.distance_km > 100 || x.drive_min > 120 ? "over" : "" }, num(x.distance_km)), fmtDur(x.drive_min)])));
    body.append(h("p", { class: "caption" }, t("rule_cov")));
  } else if (part === "water" && rec) {
    body.append(kv([[t("water_total"), `${num(rec.water_l)} ${t("L")}`], [t("ppl"), num(rec.people, 0)], [t("trip_days"), rec.days], [t("per_person"), `${num(rec.l_per_person_day)} ${t("L")}`]]), h("p", { class: "caption" }, t("rule_water")));
  } else if (part === "sunset" && Array.isArray(rec)) {
    body.append(tbl([t("tbl_place"), t("tbl_arr"), t("tbl_sun")], rec.map((x) => [h("span", {}, nodeName(x.node), h("br"), h("small", { style: { color: "var(--label-2)" } }, `${t("day")} ${x.day}`)), h("span", { class: x.minutes_before_sunset < 0 ? "over" : "" }, hhmm(x.arrive_at)), hhmm(x.sunset_at)])));
    body.append(h("p", { class: "caption" }, t("rule_sun")));
  } else if (rec && typeof rec === "object" && !Array.isArray(rec) && part !== "factors") {
    const rows = [];
    for (const [k, v] of Object.entries(rec)) {
      if (v == null || Array.isArray(v) || typeof v === "object") continue;
      const lab = t("ck")[k]; if (!lab) continue;
      let val = v;
      if (/_km$/.test(k)) val = fmtKm(v); else if (k === "drive_min") val = fmtDur(v); else if (k === "minutes_before_sunset") val = (v < 0 ? "−" : "") + fmtDur(Math.abs(v));
      else if (/_at$|^now$/.test(k)) val = `${fmtDate(v, true)}, ${hhmm(v)}`; else if (["from", "to", "node"].includes(k)) val = nodeName(v); else if (k === "station") val = pname(v);
      else if (k === "fuel_fraction") val = `${Math.round(v * 100)} %`; else if (k === "sunset_method") val = v === "astronomical_noaa" ? "NOAA" : v;
      else if (typeof v === "number") val = num(v);
      rows.push([lab, val]);
    }
    body.append(kv(rows));
    if (rec.sunset_at) body.append(h("p", { class: "caption" }, t("rule_sun")));
  } else if (part === "factors" && rec) {
    const g = h("div", { class: "group" });
    (rec.factors || []).forEach((f) => g.append(h("div", { class: "row with-ic" }, h("span", { class: `tile t-${(FMETA[f.code] || [])[1] || "gray"}`, html: svg((FMETA[f.code] || ["warn"])[0], 17, 2.2) }), h("span", { class: "grow" }, h("span", { class: "title" }, t("f")[f.code] || f.code), h("span", { class: "subt" }, `${f.segment} · ${t("day")} ${f.day}`)))));
    body.append(kv([[t("risk_" + rec.risk) ? h("b", {}, t("risk_" + rec.risk)) : rec.risk, `${(rec.factors || []).length}`]]), h("div", { style: { height: "12px" } }), g);
  }
  body.append(h("details", { class: "raw" }, h("summary", {}, t("raw")), h("pre", {}, ref + "\n" + JSON.stringify(rec, null, 1))));
}
function openWipe() {
  const b = h("div");
  b.append(h("p", { class: "prose" }, t("wipe_text")));
  b.append(h("div", { style: { marginTop: "18px", display: "grid", gap: "10px" } },
    h("button", { class: "btn danger", id: "wipe-yes", onclick: () => { try { Object.keys(localStorage).filter((k) => k.startsWith("st2.")).forEach((k) => localStorage.removeItem(k)); } catch { /* private mode */ } location.reload(); } }, t("wipe_btn")),
    h("button", { class: "btn tinted", onclick: openAbout }, t("close"))));
  openSheet(t("wipe"), b, { back: openAbout });
}
function openAbout() {
  const b = h("div");
  const th = document.documentElement.dataset.theme || "auto";
  b.append(h("div", { class: "group" }, h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("theme"))),
    h("div", { style: { width: "230px" } }, segCtl([["auto", t("th_auto")], ["light", t("th_light")], ["dark", t("th_dark")]], th, (x) => { if (x === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = x; store.set("theme", x); openAbout(); }, true)))));
  const sec = (title, icn, col, text) => [h("div", { class: "sec-h" }, h("h2", { style: { fontSize: "17px" } }, title)), h("div", { class: "group" }, h("div", { class: "row with-ic" }, h("span", { class: `tile ${col}`, html: svg(icn, 17, 2.2), style: { alignSelf: "flex-start", marginTop: "12px" } }), h("span", { class: "grow" }, h("span", { class: "subt", style: { color: "var(--label)", fontSize: "14.5px" } }, text))))];
  b.append(...sec(t("ai"), "chat", "t-indigo", t("ai_text")), ...sec(t("data"), "globe", "t-green", t("data_text")), ...sec(t("privacy"), "lock", "t-gray", t("privacy_text")));
  if (!PREVIEW) b.append(h("div", { class: "group", style: { marginTop: "22px" } }, h("button", { class: "row", id: "wipe", onclick: openWipe }, h("span", { class: "grow" }, h("span", { class: "title danger" }, t("wipe"))))));
  b.append(h("p", { class: "foot" }, "SafeTrip Mangystau 1.0 · AI Hackathon 2026"));
  openSheet(t("about"), b);
}

/* ------------------------------------------------------------------ pickers (own, localized) */
function pickList(title, items, cur, onPick, back) {
  const g = h("div", { class: "group" });
  items.forEach(([v, label, sub]) => g.append(h("button", { class: "row", onclick: () => { onPick(v); closeSheet(); } },
    h("span", { class: "grow" }, h("span", { class: "title" }, label), sub ? h("span", { class: "subt" }, sub) : null), v === cur ? h("span", { class: "link", html: svg("check", 18, 2.6) }) : null)));
  openSheet(title, g, { back });
}
const shiftIso = (v, min) => { const d = new Date(Date.parse(v.slice(0, 16) + ":00Z") + min * 60e3); return d.toISOString().slice(0, 16); };
function dtLabel(v) { return v ? `${fmtDate(v, true)}, ${v.slice(11, 16)}` : "—"; }
function dtRow(label, value, onSet, note) {
  return h("button", { class: "row", onclick: () => openDt(label, value, onSet, note) }, h("span", { class: "grow" }, h("span", { class: "title" }, label)), h("span", { class: "val wrap" }, dtLabel(value)), ico("chev", 15, 2.6));
}
function openDt(label, value, onSet, note) {
  let v = (value || nowAktau()).slice(0, 16);
  const body = h("div");
  const draw = () => {
    body.innerHTML = "";
    body.append(h("div", { class: "big-title", style: { textAlign: "center", margin: "8px 0 18px" } }, dtLabel(v)));
    body.append(h("div", { class: "group" },
      h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("date_l")), h("span", { class: "subt" }, fmtDate(v, true))), stepper(0, -9, 9, (x) => { v = shiftIso(v, x * 1440); draw(); })),
      h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("time_l")), h("span", { class: "subt" }, v.slice(11, 16))), stepper(0, -9, 9, (x) => { v = shiftIso(v, x * 30); draw(); }))));
    if (note) body.append(h("p", { class: "caption" }, note));
    body.append(h("div", { style: { marginTop: "18px" } }, h("button", { class: "btn", onclick: () => { onSet(v); closeSheet(); } }, t("done"))));
  };
  draw(); openSheet(label, body);
}

/* ------------------------------------------------------------------ GPS: works without internet */
const HAS_GPS = !PREVIEW && "geolocation" in navigator;
function locate() {
  return new Promise((ok, no) => {
    if (!HAS_GPS) return no(new Error(t("gps_err")));
    navigator.geolocation.getCurrentPosition((p) => ok({ lat: p.coords.latitude, lon: p.coords.longitude, acc: Math.round(p.coords.accuracy || 0) }),
      (e) => no(new Error(e && e.code === 1 ? t("gps_denied") : t("gps_err"))), { enableHighAccuracy: true, timeout: 20000, maximumAge: 60000 });
  });
}
function kmBetween(a, b) { const R = 6371, r = Math.PI / 180, dLa = (b[1] - a[1]) * r, dLo = (b[0] - a[0]) * r; const x = Math.sin(dLa / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dLo / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); }
async function gpsHere() {
  toast(t("gps_wait"));
  try {
    const g = await locate(); let best = null;
    for (const n of routeNodes()) { const p = placeByNode(n); if (!p) continue; const d = kmBetween([g.lon, g.lat], p.c); if (!best || d < best.d) best = { n, d }; }
    if (!best) throw new Error(t("gps_err"));
    S.ctx.node = best.n; fillCtx(); toast(t("gps_near")(nodeName(best.n), num(best.d, best.d < 10 ? 1 : 0))); return true;
  } catch (e) { toast(e.message); return false; }
}
async function gpsSos() {
  toast(t("gps_wait"));
  try { const g = await locate(); SOS.manual = true; SOS.lat = g.lat.toFixed(5); SOS.lon = g.lon.toFixed(5); sosChanged(); toast(t("gps_ok")(g.acc)); }
  catch (e) { toast(e.message); }
}

/* ------------------------------------------------------------------ assistant */
function routeNodes() { const s = []; (S.trip?.days || []).forEach((d) => d.nodes.forEach((n) => { if (!s.includes(n)) s.push(n); })); return s; }
function fillCtx() {
  const tr = S.trip; if (!tr) return; const d0 = tr.days[0];
  if (!S.ctx.node && d0) S.ctx.node = d0.nodes[0];
  if (!S.ctx.target && d0) S.ctx.target = d0.nodes[d0.nodes.length - 1];
  if (!S.ctx.now && d0) S.ctx.now = d0.start_at;
  const b = $("#ctx-btn"); b.innerHTML = "";
  b.append(h("span", { class: "tile t-blue", html: svg("pin", 16, 2.2), style: { width: "26px", height: "26px" } }),
    h("span", { class: "grow" }, h("b", {}, `${nodeName(S.ctx.node || "")} → ${nodeName(S.ctx.target || "")}`), h("span", {}, `${fmtDate(S.ctx.now, true)}, ${hhmm(S.ctx.now)}`)),
    ...(PREVIEW ? [] : [ico("chev", 16, 2.4)]));
  b.disabled = !!PREVIEW; b.style.cursor = PREVIEW ? "default" : "pointer";
}
function openCtx() {
  if (PREVIEW) return;
  const nodes = routeNodes(); const b = h("div");
  const items = nodes.map((n) => [n, nodeName(n), t("place_type")[placeByNode(n)?.type] || ""]);
  const row = (key, label) => h("button", { class: "row", onclick: () => pickList(label, items, S.ctx[key], (n) => { S.ctx[key] = n; fillCtx(); setTimeout(openCtx, 320); }, openCtx) },
    h("span", { class: "grow" }, h("span", { class: "title" }, label)), h("span", { class: "val wrap" }, nodeName(S.ctx[key] || "")), ico("chev", 15, 2.6));
  if (HAS_GPS) b.append(h("div", { class: "group", style: { marginBottom: "18px" } }, h("button", { class: "row with-ic", id: "ctx-gps", onclick: async () => { if (await gpsHere()) openCtx(); } },
    h("span", { class: "tile", html: svg("gps", 20, 2) }), h("span", { class: "grow" }, h("span", { class: "title link" }, t("gps_here"))))));
  b.append(h("div", { class: "group" }, row("node", t("ctx_at")), row("target", t("ctx_to")),
    dtRow(t("ctx_time"), isoLocal(S.ctx.now), (v) => { S.ctx.now = localIso(v); fillCtx(); setTimeout(openCtx, 320); })), h("p", { class: "caption" }, t("ctx_note")));
  openSheet(t("ctx_title"), b);
}
const ASKED = new Set();
let HIST = []; // [{q, r, at}]: the conversation, kept on this device
function saveHist() { if (!PREVIEW) store.set("chat", { trip_id: S.trip?.trip_id, hist: HIST.slice(-30) }); }
function suggList() { return PREVIEW ? (PREVIEW.sugg[LANG] || t("sugg")) : t("sugg"); }
function dropAfter() { for (const e of $$("#chat .sugg.after")) e.parentNode.removeChild(e); }
function syncClear() { const b = $("#chat-clear"); if (b) { b.style.visibility = HIST.length ? "visible" : "hidden"; b.disabled = !HIST.length; b.setAttribute("aria-label", t("clear_chat")); b.title = t("clear_chat"); } }
function resetChat(keep) {
  const c = $("#chat"); c.innerHTML = ""; ASKED.clear();
  if (!keep) { HIST = []; saveHist(); }
  c.append(h("div", { class: "welcome" },
    h("b", {}, t("w_title")), h("p", {}, t("hello")),
    HIST.length ? null : h("div", { class: "sugg", id: "suggest" }, suggList().slice(0, 4).map((q) => h("button", { class: "chip", type: "button", onclick: () => ask(q) }, q)))));
  for (const m of HIST) { ASKED.add(m.q); addMsg("out", [document.createTextNode(m.q)], null, m.at); renderAnswer(m.q, m.r, m.at); }
  if (HIST.length) renderSuggest();
  syncClear(); requestAnimationFrame(() => { c.scrollTop = c.scrollHeight; });
}
function restoreChat() {
  const sv = PREVIEW ? null : store.get("chat", null);
  HIST = sv && sv.trip_id === S.trip?.trip_id && Array.isArray(sv.hist) ? sv.hist : [];
  resetChat(true);
}
function clearChat() {
  if (!HIST.length || BUSY) return;
  const before = HIST; HIST = []; saveHist(); resetChat(true);
  toast(t("chat_cleared"), [t("undo"), () => { HIST = before; saveHist(); resetChat(true); }]);
}
function renderSuggest() {
  dropAfter();
  const rest = suggList().filter((q) => !ASKED.has(q)).slice(0, 3); if (!rest.length) return;
  $("#chat").append(h("div", { class: "sugg after" }, rest.map((q) => h("button", { class: "chip", type: "button", onclick: () => ask(q) }, q))));
}
const clock = (at) => { const d = at ? new Date(at) : new Date(); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
function addMsg(kind, kids, meta, at) {
  const el = h("div", { class: "msg " + kind }, kids, h("span", { class: "meta" }, meta || null, clock(at)));
  $("#chat").append(el); requestAnimationFrame(() => { $("#chat").scrollTop = $("#chat").scrollHeight; }); return el;
}
async function copyText(s, okMsg) {
  let ok = false; try { await navigator.clipboard.writeText(s); ok = true; } catch { /* fall back */ }
  if (!ok) { const ta = h("textarea", { style: { position: "fixed", opacity: 0 } }, s); document.body.append(ta); ta.select(); try { ok = document.execCommand("copy"); } catch { ok = false; } ta.remove(); }
  toast(ok ? okMsg : s);
}
function renderAnswer(q, r, at) {
  if (r.error) {
    const again = h("button", { class: "retry", type: "button", onclick: (e) => {
      const m = e.currentTarget.closest(".msg"); HIST = HIST.filter((x) => x.r !== r); saveHist(); syncClear();
      m.previousElementSibling?.classList.contains("out") && m.previousElementSibling.remove(); m.remove(); ask(q); } }, ico("retry", 14, 2.4), t("retry"));
    return addMsg("in", [h("span", { class: "nodata", html: svg("warn", 14, 2.4) + `<span>${esc(t("err"))}</span>` }), h("br"), document.createTextNode(r.error), h("br"), again], null, at);
  }
  const kids = [];
  if (r.abstained) kids.push(h("span", { class: "nodata" }, ico("info", 14, 2.4), t("no_data")), h("br"));
  kids.push(document.createTextNode(typo(r.answer)));
  const cites = r.citations || [];
  if (cites.length) kids.push(h("span", { class: "srcs" }, cites.map((c) => { const [a, b] = citeParts(c); return h("button", { class: "src", type: "button", onclick: () => openCite(c, null, (r.records || {})[c]) }, ico(c.startsWith("calc:") ? "calc" : "doc", 15, 2.2), h("span", {}, a, h("small", {}, b))); })));
  const meta = [h("button", { type: "button", "aria-label": t("copy_ans"), title: t("copy_ans"), html: svg("copy", 13, 2.2), onclick: () => copyText(typo(r.answer), t("ans_copied")) })];
  if (!r.preview) meta.push(h("button", { type: "button", "aria-label": t("answer_info"), title: t("answer_info"), html: svg("info", 14, 2.2), onclick: () => openInfo(r, q) }));
  return addMsg("in", kids, meta, at);
}
let BUSY = false;
async function ask(text) {
  text = (text || "").trim(); if (!text || BUSY) return; BUSY = true; ASKED.add(text); dropAfter();
  $("#suggest")?.remove();
  const at = Date.now();
  addMsg("out", [document.createTextNode(text)], null, at); $("#q").value = ""; autosize(); $("#send").disabled = true;
  const wait = h("div", { class: "msg in typing", "aria-label": "…" }, h("i"), h("i"), h("i")); $("#chat").append(wait); $("#chat").scrollTop = $("#chat").scrollHeight;
  const ctx = { trip_id: S.trip?.trip_id, node: S.ctx.node, target: S.ctx.target, now: S.ctx.now };
  if (S.trip?.vehicle) ctx.fuel_fraction = S.trip.vehicle.fuel_fraction;
  let r; try { r = await api("/api/ask", { question: text, context: ctx }); } catch (e) { r = { error: String(e?.message || e) }; }
  wait.remove(); BUSY = false; autosize();
  HIST.push({ q: text, r, at }); saveHist(); syncClear();
  renderAnswer(text, r, at); if (!r.error) renderSuggest();
  requestAnimationFrame(() => { const c = $("#chat"); const last = [...c.querySelectorAll(".msg.out")].pop(); if (last) c.scrollTop = Math.max(0, last.offsetTop - c.offsetTop - 12); });
}
function howLabel(how) { how = String(how || ""); return how.startsWith("rules") ? t("how_rules") : how.startsWith("emb") ? t("how_emb") : how.startsWith("llm") ? t("how_llm") : how || "—"; }
function openInfo(r, q) {
  const b = h("div");
  b.append(h("div", { class: "prose" }, h("small", {}, "“"), q));
  b.append(h("div", { style: { height: "14px" } }), kv([[t("lang"), t("langs")[r.lang] || r.lang], [t("topic"), t("intents")[r.intent] || r.intent], [t("recognized"), howLabel(r.how)], [t("time"), r.seconds != null ? `${num(r.seconds, 2)} ${t("s")}` : null]]));
  if ((r.citations || []).length) {
    b.append(h("div", { class: "sec-h" }, h("h2", { style: { fontSize: "17px" } }, t("sources"))));
    const g = h("div", { class: "group" }); r.citations.forEach((c) => g.append(h("button", { class: "row with-ic", onclick: () => openCite(c, () => openInfo(r, q), (r.records || {})[c]) }, h("span", { class: `tile ${c.startsWith("calc:") ? "t-purple" : "t-blue"}`, html: svg(c.startsWith("calc:") ? "calc" : "doc", 16, 2.2) }), h("span", { class: "grow" }, h("span", { class: "title" }, citeParts(c)[0]), h("span", { class: "subt" }, citeParts(c)[1])), ico("chev", 16, 2.4)))); b.append(g);
  }
  b.append(h("p", { class: "caption" }, t("ai_text")));
  openSheet(t("answer_info"), b);
}
function autosize() { const q = $("#q"); q.style.height = "auto"; q.style.height = Math.min(120, q.scrollHeight + 1) + "px"; $("#send").disabled = !q.value.trim(); }

/* ------------------------------------------------------------------ SOS */
const SOS = Object.assign({ node: "", manual: false, lat: "", lon: "", people: 4, water: 10, vehicle: "", text: "", checkin: "" }, PREVIEW ? {} : store.get("sos", {}));
function renderSos() {
  const box = $("#pane-sos"); const keepFocus = document.activeElement?.id; box.innerHTML = "";
  if (ensureCheckin() && SOS.res) sosChanged();
  if (!SOS.node && !SOS.manual) { const rn = routeNodes(); SOS.node = rn[Math.min(1, rn.length - 1)] || ""; }
  const phone = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>';
  if (SOS.page === "sms") return renderSosForm(box, phone, keepFocus);
  if (SOS.page === "route") {
    box.append(subHead(t("sos_route"), () => { SOS.page = null; renderSos(); anim($("#pane-sos"), "pop"); $("#p-body").scrollTop = 0; }, t("tab_sos")));
    box.append(h("div", { class: "group" }, (S.trip?.days || []).map((d) => h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, d.nodes.map(nodeName).join(" → ")), h("span", { class: "subt" }, `${t("day")} ${d.day} · ${fmtDate(d.start_at, true)}, ${hhmm(d.start_at)}`))))));
    box.append(h("p", { class: "caption" }, t("sos_note"))); return;
  }
  box.append(h("div", { class: "subhead sos-head" }, h("h1", {}, t("sos_title"))));
  box.append(h("div", { class: "sos-top" },
    h("a", { class: "call main", href: "tel:112", "aria-label": `${t("call")} 112` }, h("span", { class: "ph", html: phone }), h("b", {}, "112"), h("span", {}, t("sos_112"))),
    h("a", { class: "call", href: "tel:101", "aria-label": `${t("call")} 101` }, h("span", { class: "ph", html: phone }), h("b", {}, "101"), h("span", {}, t("sos_101")))));
  const res0 = SOS.res || {}; const ok0 = res0.status === "prepared";
  const go = (pg) => { SOS.page = pg; renderSos(); anim($("#pane-sos"), "push"); $("#p-body").scrollTop = 0; if (innerWidth < 880) setSheet("full"); };
  box.append(h("div", { class: "group nav", style: { marginTop: "18px" } },
    h("button", { class: "row with-ic", id: "go-sms", onclick: () => go("sms") }, h("span", { class: "tile", html: svg("chat", 20, 2) }), h("span", { class: "grow" }, h("span", { class: "title" }, t("p_sms")), h("span", { class: "subt" }, ok0 ? (res0.status_text || t("prepared")) : t("p_sms_sub"))), ico("chev", 15, 2.6)),
    h("button", { class: "row with-ic", id: "go-sosroute", onclick: () => go("route") }, h("span", { class: "tile", html: svg("route", 20, 2) }), h("span", { class: "grow" }, h("span", { class: "title" }, t("sos_route")), h("span", { class: "subt" }, (S.trip?.days || []).map((d) => d.nodes.length).reduce((a, b) => a + b, 0) ? daysWord((S.trip?.days || []).length) : "")), ico("chev", 15, 2.6))));
  box.append(h("p", { class: "caption" }, t("sos_note")));
}
function renderSosForm(box, phone, keepFocus) {
  box.append(subHead(t("p_sms"), () => { SOS.page = null; renderSos(); anim($("#pane-sos"), "pop"); $("#p-body").scrollTop = 0; }, t("tab_sos")));
  // the result first
  const res = SOS.res || {}; const ok = res.status === "prepared";
  box.append(h("div", { class: "phone" },
    h("div", { class: "phone-h" }, h("span", { class: "grow" }, `${t("to")}: `, h("b", {}, "112")), h("span", { class: "pill " + (ok ? "ok" : "need") }, ok ? ico("check", 12, 3) : ico("info", 12, 2.6), res.status_text || "")),
    h("div", { class: "phone-b" }, h("div", { class: "sms" + (ok ? "" : " empty"), id: "sms" }, res.sms || t("need_coords")),
      h("div", { class: "sms-meta" }, h("span", {}, `${res.length || 0} / 160 · ${t("latin")}`), h("span", { class: "meter" }, h("i", { style: { width: `${Math.min(100, ((res.length || 0) / 160) * 100)}%` } }))))));
  box.append(h("div", { style: { marginTop: "12px", display: "grid", gap: "10px" } },
    h("button", { class: "btn", disabled: !ok, onclick: copySms }, ico("copy", 19, 2.2), t("copy")),
    !PREVIEW && ok ? h("a", { class: "btn tinted", href: "sms:112?&body=" + encodeURIComponent(res.sms || ""), style: { textDecoration: "none" } }, t("open_sms")) : null));
  // where
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("where"))));
  // two modes with the same number of rows, so switching never moves the page
  const nodes = routeNodes();
  const p = placeByNode(SOS.node);
  const setMode = (manual) => {
    if (manual === SOS.manual) return;
    // start the fields from the chosen point, so the message stays ready and the user only corrects it
    if (manual && SOS.lat === "" && SOS.lon === "" && p) { SOS.lat = p.c[1].toFixed(5); SOS.lon = p.c[0].toFixed(5); }
    SOS.manual = manual; sosChanged();
  };
  box.append(h("div", { class: "sos-mode", id: "sos-mode" }, segCtl([[0, t("mode_point")], [1, t("mode_coords")]], SOS.manual ? 1 : 0, (v) => setMode(!!+v))));
  const g = h("div", { class: "group" });
  if (!SOS.manual) {
    g.append(h("button", { class: "row", id: "sos-node", onclick: () => pickList(t("where"), nodes.map((n) => [n, nodeName(n), t("place_type")[placeByNode(n)?.type] || ""]), SOS.node, (n) => { SOS.node = n; sosChanged(); }) },
      h("span", { class: "grow" }, h("span", { class: "title" }, t("point"))), h("span", { class: "val wrap" }, SOS.node ? nodeName(SOS.node) : t("none")), ico("chev", 15, 2.6)));
    g.append(h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("coords"))), h("span", { class: "val coords" }, p ? `${p.c[1].toFixed(5)} N, ${p.c[0].toFixed(5)} E` : "—")));
  } else {
    g.append(h("label", { class: "row", for: "sos-lat" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("lat"))), h("input", { class: "field", id: "sos-lat", inputmode: "decimal", autocomplete: "off", placeholder: "43.60000", value: SOS.lat, oninput: (e) => { SOS.lat = e.target.value.replace(",", "."); sosChanged(true); } })));
    g.append(h("label", { class: "row", for: "sos-lon" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("lon"))), h("input", { class: "field", id: "sos-lon", inputmode: "decimal", autocomplete: "off", placeholder: "51.20000", value: SOS.lon, oninput: (e) => { SOS.lon = e.target.value.replace(",", "."); sosChanged(true); } })));
  }
  if (HAS_GPS) g.append(h("button", { class: "row", id: "sos-gps", onclick: gpsSos }, h("span", { class: "grow" }, h("span", { class: "title link" }, t("gps_btn"))), h("span", { class: "link", html: svg("gps", 19, 2.2) })));
  box.append(g);
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("who"))));
  box.append(h("div", { class: "group" },
    h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("people"))), h("span", { class: "val" }, SOS.people), stepper(SOS.people, 1, 40, (x) => { SOS.people = x; sosChanged(); })),
    h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("water_left"))), h("span", { class: "val" }, `${SOS.water} ${t("L")}`), stepper(SOS.water, 0, 200, (x) => { SOS.water = x; sosChanged(); })),
    h("div", { class: "row" }, h("span", { class: "grow" }, h("span", { class: "title" }, t("vehicle"))), h("input", { class: "field", id: "sos-veh", placeholder: t("vehicle_ph"), value: SOS.vehicle, style: { width: "55%" }, oninput: (e) => { SOS.vehicle = e.target.value; sosChanged(true); } }))));
  box.append(h("div", { class: "sec-h" }, h("h2", {}, t("what"))));
  box.append(h("div", { class: "chips wrap", style: { marginBottom: "10px" } }, t("quick").map((q, i) => h("button", { class: "chip", onclick: () => { SOS.text = LANG === "en" ? t("quick_txt")[i] : q; sosChanged(); } }, q))));
  box.append(h("div", { class: "group" }, h("div", { class: "row" }, h("textarea", { class: "field", id: "sos-text", rows: 2, placeholder: t("what_ph"), oninput: (e) => { SOS.text = e.target.value; sosChanged(true); } }, SOS.text)),
    dtRow(t("back_by"), SOS.checkin, (v) => { SOS.checkin = v; SOS.checkinManual = true; sosChanged(); }, t("dt_note"))));
  if (keepFocus) { const el = document.getElementById(keepFocus); if (el) { el.focus(); if (el.setSelectionRange && el.value) el.setSelectionRange(el.value.length, el.value.length); } }
}
let sosT;
function sosChanged(typing) {
  if (!PREVIEW) store.set("sos", { ...SOS, res: undefined });
  clearTimeout(sosT);
  const go = async () => {
    const body = { lat: SOS.manual && SOS.lat !== "" ? +SOS.lat : null, lon: SOS.manual && SOS.lon !== "" ? +SOS.lon : null, node: SOS.manual ? null : SOS.node || null,
      people: SOS.people, water_l: SOS.water, vehicle: SOS.vehicle, text: SOS.text, checkin: localIso(SOS.checkin), lang: LANG };
    SOS.res = await api("/api/sos", body);
    if (typing) { // update in place, keep the caret
      const sms = $("#sms"); if (sms) { sms.textContent = SOS.res.sms || t("need_coords"); sms.classList.toggle("empty", SOS.res.status !== "prepared"); const m = $(".sms-meta span"); if (m) m.textContent = `${SOS.res.length || 0} / 160 · ${t("latin")}`; const mi = $(".meter i"); if (mi) mi.style.width = `${Math.min(100, ((SOS.res.length || 0) / 160) * 100)}%`; }
      return;
    }
    renderSos();
  };
  sosT = setTimeout(go, typing ? 160 : 0);
}
async function copySms() { const s = SOS.res?.sms; if (s) copyText(s, t("copied")); }
function toast(msg, action) {
  const el = $("#toast"); el.textContent = msg; el.classList.toggle("act", !!action);
  if (action) el.append(h("button", { type: "button", onclick: () => { clearTimeout(toast.t); el.classList.remove("show", "act"); action[1](); } }, action[0]));
  el.classList.add("show"); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("show", "act"), action ? 5000 : 1900);
}

/* ------------------------------------------------------------------ map: SVG, own projection, no tiles */
const GENERIC = /^(подземная мечеть|подземный некрополь|мечеть|мавзолей|некрополь|музей|underground mosque|mosque|museum)\s+|\s+(жер асты мешіті|мешіті|кесенесі|underground mosque|mosque|museum)$/i;
const mapName = (id) => { const n = pname(id); const s2 = n.replace(GENERIC, ""); return s2.length >= 3 ? s2 : n; };
const M = { k: 1, x: 0, y: 0, W: 800, H: 600, svg: null, g: {}, on: Object.assign({ coverage: false, sor: true, restricted: true, cliffs: true, places: true }, store.get("layers", {})), raf: 0 };
const COSL = Math.cos(43.6 * Math.PI / 180);
const proj = ([lon, lat]) => [(lon - 50.5) * COSL * 100, (46.0 - lat) * 100];
const NS = "http://www.w3.org/2000/svg";
const sv = (tag, a = {}) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(a)) if (v != null) el.setAttribute(k, v); return el; };
const pathD = (cs) => cs.map((c, i) => { const [x, y] = proj(c); return (i ? "L" : "M") + x.toFixed(2) + " " + y.toFixed(2); }).join("");
const ringsD = (rs) => rs.map((r) => pathD(r) + "Z").join("");
function geomD(g) {
  if (!g) return ""; const c = g.coordinates;
  return g.type === "LineString" ? pathD(c) : g.type === "MultiLineString" ? c.map(pathD).join("") : g.type === "Polygon" ? ringsD(c) : g.type === "MultiPolygon" ? c.map(ringsD).join("") : "";
}
const PTYPE = { fuel: ["fuel", "var(--poi)"], sacred_site: ["dome", "var(--poi)"], nature: ["tree", "var(--green)"], attraction: ["star", "var(--poi)"], viewpoint: ["eye", "var(--poi)"],
  protected_area: ["tree", "var(--green)"], water: ["drop", "var(--cyan)"], medical: ["cross", "var(--red)"], emergency: ["siren", "var(--red)"], emergency_service: ["siren", "var(--red)"],
  lodging: ["bed", "var(--poi)"], museum: ["museum", "var(--poi)"] };
function initMap() {
  const s = $("#map"); M.svg = s;
  const world = sv("g", { id: "world" }); const screen = sv("g", { id: "screen" }); s.append(world, screen); M.world = world; M.screen = screen;
  for (const n of ["land", "coverage", "restricted", "sor", "cliffs", "border", "roadcase", "road", "hl", "routecase", "route", "flag"]) { const g = sv("g", { "data-l": n }); world.append(g); M.g[n] = g; }
  const B = S.boot.layers.basemap?.features || [];
  const vec = { "vector-effect": "non-scaling-stroke" };
  B.filter((f) => f.properties.kind === "land").forEach((f) => M.g.land.append(sv("path", { d: geomD(f.geometry), fill: "var(--land)", stroke: "var(--land-edge)", "stroke-width": 1, "fill-rule": "evenodd", ...vec })));
  B.filter((f) => f.properties.kind === "border").forEach((f) => M.g.border.append(sv("path", { d: geomD(f.geometry), fill: "none", stroke: "var(--border)", "stroke-width": 1.4, "stroke-dasharray": "6 3 1.5 3", ...vec })));
  const L = S.boot.layers;
  (L.coverage?.features || []).forEach((f) => M.g.coverage.append(sv("path", { d: geomD(f.geometry), fill: "var(--cov)", stroke: "var(--cov-edge)", "stroke-width": .8, ...vec })));
  (L.restricted?.features || []).forEach((f) => M.g.restricted.append(sv("path", { d: geomD(f.geometry), fill: "var(--reserve)", stroke: "var(--reserve-edge)", "stroke-width": 1.1, "stroke-dasharray": "5 3", "fill-rule": "evenodd", ...vec })));
  (L.sor?.features || []).forEach((f) => M.g.sor.append(sv("path", { d: geomD(f.geometry), fill: "var(--sor)", stroke: "var(--sor-edge)", "stroke-width": 1, "stroke-dasharray": "1.5 2.5", "fill-rule": "evenodd", ...vec })));
  (L.cliffs?.features || []).forEach((f) => M.g.cliffs.append(sv("path", { d: geomD(f.geometry), fill: "none", stroke: "var(--cliff)", "stroke-width": 1.6, ...vec })));
  const W = { asphalt: 3.2, gravel: 2.4, dirt: 1.6, offroad: 1.4 };
  for (const [id, sf, flags, cs] of S.boot.edges) {
    S.edges[id] = cs; let km = 0; for (let i = 1; i < cs.length; i++) km += hav(cs[i - 1], cs[i]); S.edgeKm[id] = km;
    const d = pathD(cs);
    if (sf === "asphalt" || sf === "gravel") {
      M.g.roadcase.append(sv("path", { d, fill: "none", stroke: "var(--road-case)", "stroke-width": W[sf] + 1.6, "stroke-linecap": "round", "stroke-linejoin": "round", ...vec }));
      M.g.road.append(sv("path", { d, fill: "none", stroke: "var(--road)", "stroke-width": W[sf], "stroke-linecap": "round", "stroke-linejoin": "round", ...vec }));
    } else M.g.road.append(sv("path", { d, fill: "none", stroke: "var(--road-dirt)", "stroke-width": W[sf], "stroke-dasharray": sf === "offroad" ? "1 3.5" : "4 3", "stroke-linecap": "round", ...vec }));
  }
  wireMap(); applyLayers(); resizeMap(); new ResizeObserver(resizeMap).observe(s);
}
function resizeMap() { const r = M.svg.getBoundingClientRect(); M.W = r.width || 800; M.H = r.height || 600; M.svg.setAttribute("viewBox", `0 0 ${M.W} ${M.H}`); if (!M.inited) { M.inited = true; fitBounds([[50.4, 41.4], [56.2, 45.6]]); } else view(); }
function insets() {
  const mob = innerWidth < 880; const p = $("#panel").getBoundingClientRect();
  return mob ? { l: 24, r: 64, t: 40, b: Math.max(40, $("#panel").offsetHeight - sheetY(SH.state)) + 24 } : { l: p.right + 32, r: 72, t: 40, b: 40 };
}
function fitBounds([[x1, y1], [x2, y2]], ins = insets()) {
  const [a, b] = proj([x1, y2]), [c, d] = proj([x2, y1]); const w = Math.max(80, M.W - ins.l - ins.r), hh = Math.max(80, M.H - ins.t - ins.b);
  const k = Math.min(w / Math.max(c - a, .01), hh / Math.max(d - b, .01)); M.k = Math.max(0.6, Math.min(k, 2500));
  M.x = ins.l + (w - (c - a) * M.k) / 2 - a * M.k; M.y = ins.t + (hh - (d - b) * M.k) / 2 - b * M.k; view();
}
function flyTo(c, km = 40) { const [x, y] = proj(c); const ins = insets(); M.k = Math.max(M.k, (M.W - ins.l - ins.r) / (km / 1.113)); M.x = ins.l + (M.W - ins.l - ins.r) / 2 - x * M.k; M.y = ins.t + (M.H - ins.t - ins.b) / 2 - y * M.k; view(); }
function zoomAt(f, px, py) { const k = Math.max(0.6, Math.min(4000, M.k * f)); f = k / M.k; M.x = px - (px - M.x) * f; M.y = py - (py - M.y) * f; M.k = k; view(); }
function view() { M.world.setAttribute("transform", `translate(${M.x.toFixed(2)} ${M.y.toFixed(2)}) scale(${M.k.toFixed(4)})`); if (!M.raf) M.raf = requestAnimationFrame(() => { M.raf = 0; drawScreen(); drawScale(); }); }
function drawScale() {
  const pxPerKm = M.k / 1.1132; const nice = [1, 2, 5, 10, 20, 25, 50, 100, 200]; const target = 90 / pxPerKm; const km = nice.find((n) => n >= target) || 200;
  const el = $("#scale"); el.innerHTML = ""; el.append(`${km} ${t("km")}`, h("i", { style: { width: `${Math.round(km * pxPerKm)}px` } }));
}
function wireMap() {
  const s = M.svg; const pts = new Map(); let last = null, moved = 0, downAt = 0;
  s.addEventListener("wheel", (e) => { e.preventDefault(); const r = s.getBoundingClientRect(); zoomAt(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0018)), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  s.addEventListener("pointerdown", (e) => { if (e.button > 0) return; s.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); last = null; moved = 0; downAt = Date.now(); s.classList.add("drag"); });
  s.addEventListener("pointermove", (e) => {
    if (!pts.has(e.pointerId)) return; const prev = pts.get(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]);
    if (pts.size === 1) { M.x += e.clientX - prev[0]; M.y += e.clientY - prev[1]; moved += Math.abs(e.clientX - prev[0]) + Math.abs(e.clientY - prev[1]); view(); }
    else if (pts.size === 2) { const [p, q] = [...pts.values()]; const d = Math.hypot(p[0] - q[0], p[1] - q[1]); if (last) { const r = s.getBoundingClientRect(); zoomAt(d / last, (p[0] + q[0]) / 2 - r.left, (p[1] + q[1]) / 2 - r.top); } last = d; moved = 99; }
  });
  const up = (e) => { pts.delete(e.pointerId); if (!pts.size) s.classList.remove("drag"); last = null; };
  s.addEventListener("pointerup", (e) => { const tap = moved < 6 && pts.size === 1 && Date.now() - downAt < 500; up(e); if (tap) mapTap(e); });
  s.addEventListener("pointercancel", up);
  s.addEventListener("dblclick", (e) => { const r = s.getBoundingClientRect(); zoomAt(2, e.clientX - r.left, e.clientY - r.top); });
  $("#zin").onclick = () => zoomAt(1.7, M.W / 2, M.H / 2); $("#zout").onclick = () => zoomAt(1 / 1.7, M.W / 2, M.H / 2); $("#zfit").onclick = fitRoute;
  s.addEventListener("keydown", (e) => { const st = 60; if (e.key === "ArrowLeft") M.x += st; else if (e.key === "ArrowRight") M.x -= st; else if (e.key === "ArrowUp") M.y += st; else if (e.key === "ArrowDown") M.y -= st; else if (e.key === "+" || e.key === "=") return zoomAt(1.4, M.W / 2, M.H / 2); else if (e.key === "-") return zoomAt(1 / 1.4, M.W / 2, M.H / 2); else return; view(); });
  $("#layers-btn").onclick = (e) => { e.stopPropagation(); const p = $("#layers-pop"); p.hidden = !p.hidden; $("#layers-btn").setAttribute("aria-expanded", String(!p.hidden)); if (!p.hidden) renderLayers(); };
  document.addEventListener("pointerdown", (e) => { if (!e.target.closest("#layers-pop, #layers-btn")) $("#layers-pop").hidden = true; if (!e.target.closest(".tip, #map")) closeTip(); });
}
function renderLayers() {
  const p = $("#layers-pop"); p.innerHTML = "";
  const sw = { coverage: "var(--blue)", sor: "var(--sor-edge)", restricted: "var(--reserve-edge)", cliffs: "var(--cliff)", places: "var(--indigo)" };
  for (const k of ["coverage", "sor", "restricted", "cliffs", "places"]) {
    p.append(h("div", { class: "row" }, h("span", { style: { width: "14px", height: "14px", borderRadius: "4px", background: sw[k], flex: "none" } }), h("span", { class: "grow" }, h("span", { class: "title" }, t("l_" + k))),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: M.on[k], "aria-label": t("l_" + k), onchange: (e) => { M.on[k] = e.target.checked; store.set("layers", M.on); applyLayers(); } }), h("i"))));
  }
}
function applyLayers() { for (const k of ["coverage", "sor", "restricted", "cliffs"]) M.g[k].style.display = M.on[k] ? "" : "none"; drawScreen(); }
function routeEdges() { return (S.result?.segments || []).flatMap((s) => s.edges || []); }
const edgesD = (ids) => ids.map((id) => S.edges[edgeKey(id)]).filter(Boolean).map(pathD).join("");
function drawMap() {
  if (!M.svg) return;
  for (const n of ["hl", "routecase", "route"]) M.g[n].innerHTML = "";
  const ids = routeEdges(); const vec = { "vector-effect": "non-scaling-stroke", fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" };
  if (ids.length) {
    const d = edgesD(ids);
    M.g.routecase.append(sv("path", { d, stroke: "var(--route-case)", "stroke-width": 9, ...vec }));
    M.g.route.append(sv("path", { d, stroke: "var(--route)", "stroke-width": 5.5, opacity: S.sel != null && S.groups[S.sel]?.edges.length ? .45 : 1, ...vec }));
  }
  S.groups.forEach((g, i) => {
    if (g.code === "sacred_site_rules" || !g.edges.length) return;
    const col = (FMETA[g.code] || [])[1] === "red" ? "var(--red)" : "var(--orange)"; const on = S.sel === i; if (!on) return;
    M.g.hl.append(sv("path", { d: edgesD(g.edges), stroke: col, "stroke-width": on ? 6.5 : 5.5, ...vec }));
  });
  const alt = altEdges();
  if (alt.length) {
    const d = edgesD(alt);
    M.g.hl.append(sv("path", { d, stroke: "#fff", "stroke-width": 8, ...vec }), sv("path", { d, stroke: "var(--green)", "stroke-width": 5, "stroke-dasharray": "2 9", ...vec, "stroke-linecap": "round" }));
  }
  // put highlights above the route
  M.g.route.after(M.g.hl);
  drawScreen();
}
function screenXY(c) { const [x, y] = proj(c); return [x * M.k + M.x, y * M.k + M.y]; }
function groupAnchor(g) {
  const f = g.items[0]; const p = factorPoint(f); if (p) return p;
  if (!g.edges.length) return null; const mid = S.edges[edgeKey(g.edges[Math.floor(g.edges.length / 2)])]; return mid ? mid[Math.floor(mid.length / 2)] : null;
}
function drawScreen() {
  const G = M.screen; if (!G || !S.boot) return; G.innerHTML = "";
  const rn = new Set(routeNodes()); const boxes = []; const k = M.k;
  const visible = ([sx, sy]) => sx > -40 && sy > -20 && sx < M.W + 40 && sy < M.H + 20;
  const collide = (b) => boxes.some((o) => !(b[2] < o[0] || b[0] > o[2] || b[3] < o[1] || b[1] > o[3]));
  const label = (text, sx, sy, cls, size, dx = 9, force) => {
    const w = text.length * size * 0.56 + 6; const b = [sx + dx - 2, sy - size * .75, sx + dx + w, sy + size * .4];
    if (!force && collide(b)) return false; boxes.push(b);
    const tx = sv("text", { x: sx + dx, y: sy + size * 0.36, class: "mk-label " + cls, "font-size": size }); tx.textContent = typo(text); G.append(tx); return true;
  };
  const route = [...rn].map((n) => S.byNode[n]).filter(Boolean);
  // factor badges
  const badges = [];
  S.groups.forEach((g, i) => { const a = groupAnchor(g); if (!a) return; const [sx, sy] = screenXY(a); if (!visible([sx, sy])) return; const by = g.code === "sacred_site_rules" ? sy - 20 : sy; badges.push([g, i, sx, by]); boxes.push([sx - 14, by - 14, sx + 14, by + 14]); });
  // direction arrows along the route, every ~130 px of screen length
  const arrows = [];
  if (S.result?.segments && k > 3) {
    for (const seg of S.result.segments) {
      let chain = [];
      for (const id of seg.edges || []) {
        let cs = S.edges[edgeKey(id)]; if (!cs) continue;
        if (chain.length) { const L = chain[chain.length - 1]; if (hav(L, cs[cs.length - 1]) < hav(L, cs[0])) cs = cs.slice().reverse(); }
        else if (/r$/.test(String(id))) cs = cs.slice().reverse();
        chain = chain.concat(cs);
      }
      let acc = 60;
      for (let i = 1; i < chain.length; i++) {
        const a = screenXY(chain[i - 1]), b = screenXY(chain[i]); const d = Math.hypot(b[0] - a[0], b[1] - a[1]); acc += d;
        if (acc >= 130 && d > 0.5) { acc = 0; if (visible(b)) arrows.push([b[0], b[1], Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI]); }
      }
    }
  }
  // route stops: numbered like the plan
  const order = routeNodes(); const stopEls = []; const stopPos = []; const labelEls = [];
  for (const p of route) {
    const [sx, sy] = screenXY(p.c); if (!visible([sx, sy])) continue;
    const r = 10; const no = order.indexOf(p.node) + 1;
    const gEl = sv("g", { class: "mk", transform: `translate(${sx.toFixed(1)} ${sy.toFixed(1)})`, "data-id": p.id });
    gEl.append(sv("circle", { r: r + 2, fill: "var(--route-case)" }), sv("circle", { r, fill: "var(--route)" }));
    const tx = sv("text", { "text-anchor": "middle", y: 4, "font-size": 11.5, "font-weight": 700, fill: "#fff" }); tx.textContent = no; gEl.append(tx);
    stopEls.push(gEl); stopPos.push([p, sx, sy]); boxes.push([sx - r - 2, sy - r - 2, sx + r + 2, sy + r + 2]);
  }
  // their names never hide: right of the pin, or left if that side is taken
  for (const [p, sx, sy] of stopPos) {
    const txt = typo(mapName(p.id)); const size = 13; const w = txt.length * size * 0.56 + 4;
    const minX = innerWidth >= 880 ? $("#panel").getBoundingClientRect().right + 8 : 8, maxX = M.W - 60;
    // right, left, above, below the pin: the first place that is free and on screen
    const cands = [[sx + 14, sy + size * .36, "start"], [sx - 14, sy + size * .36, "end"], [sx, sy - 15, "middle"], [sx, sy + 24, "middle"]].map(([x, y, a]) => {
      const x0 = a === "start" ? x : a === "end" ? x - w : x - w / 2; return [x, y, a, [x0 - 2, y - size * .8, x0 + w + 2, y + size * .3]]; });
    const fits = (c) => c[3][0] >= minX && c[3][2] <= maxX;
    const ends = p.node === order[0] || p.node === order[order.length - 1];
    const pick = cands.find((c) => fits(c) && !collide(c[3])) || (ends ? cands.find(fits) || cands[0] : null);
    if (!pick) continue;
    boxes.push(pick[3]);
    labelEls.push(Object.assign(sv("text", { x: pick[0], y: pick[1], "text-anchor": pick[2], class: "mk-label route", "font-size": size }), { textContent: txt }));
  }
  // other places
  const showPoi = M.on.places;
  const routeIds = new Set(route.map((p) => p.id));
  const others = S.boot.places.filter((p) => !routeIds.has(p.id)).map((p) => {
    const pri = p.type === "city" ? 0 : p.sacred ? 1 : p.type === "settlement" ? (k > 90 ? 2 : 9) : (k > 260 ? 3 : (k > 120 && ["nature", "attraction", "viewpoint", "protected_area"].includes(p.type)) ? 4 : 9);
    return [p, pri];
  }).filter(([p, pri]) => pri < 9 && (showPoi || p.type === "city")).sort((a, b) => a[1] - b[1]);
  const poiEls = [];
  for (const [p] of others) {
    const [sx, sy] = screenXY(p.c); if (!visible([sx, sy])) continue;
    if ((p.node && rn.has(p.node)) || stopPos.some(([, x, y]) => Math.hypot(x - sx, y - sy) < 30)) continue;
    if (p.type === "city" || p.type === "settlement") {
      const r = p.type === "city" ? 4 : 2.6; const b = [sx - r, sy - r, sx + r, sy + r]; if (collide(b) && p.type !== "city") continue;
      const gEl = sv("g", { class: "mk", transform: `translate(${sx.toFixed(1)} ${sy.toFixed(1)})`, "data-id": p.id });
      gEl.append(sv("circle", { r, fill: p.type === "city" ? "var(--map-ink)" : "var(--label-2)", stroke: "var(--map-halo)", "stroke-width": 1.5 })); poiEls.push(gEl); boxes.push(b);
      label(pname(p.id), sx, sy, p.type === "city" ? "city" : "", p.type === "city" ? 13.5 : 11.5, r + 4, p.type === "city");
    } else {
      const [icn, col] = PTYPE[p.type] || ["pin", "var(--gray)"]; const R = 10; const b = [sx - R, sy - R, sx + R, sy + R]; if (collide(b)) continue; boxes.push(b);
      const gEl = sv("g", { class: "mk", transform: `translate(${sx.toFixed(1)} ${sy.toFixed(1)})`, "data-id": p.id });
      gEl.append(sv("circle", { r: R, fill: col, stroke: "var(--map-halo)", "stroke-width": 1.5 }));
      const gi = sv("g", { transform: "translate(-6 -6) scale(.5)", fill: "none", stroke: "#fff", "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round" }); gi.innerHTML = IC[icn]; gEl.append(gi);
      poiEls.push(gEl);
      if (k > 200) label(pname(p.id), sx, sy, "", 11.5, R + 3);
    }
  }
  poiEls.forEach((e) => G.insertBefore(e, G.firstChild));
  const ag = sv("g", { "pointer-events": "none" }); G.insertBefore(ag, poiEls.length ? poiEls[0].nextSibling : G.firstChild);
  for (const [x, y, a] of arrows) if (!stopPos.some(([, px, py]) => Math.hypot(px - x, py - y) < 20)) ag.append(sv("path", { d: "M-2.5 -3.5 L1.8 0 L-2.5 3.5", transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${a.toFixed(0)})`, fill: "none", stroke: "#fff", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  labelEls.forEach((e) => G.append(e)); stopEls.forEach((e) => G.append(e));
  if (M.pick && S.places[M.pick]) { const [px, py] = screenXY(S.places[M.pick].c); if (visible([px, py])) G.append(sv("circle", { cx: px, cy: py, r: 15, fill: "none", stroke: "var(--blue)", "stroke-width": 3, class: "pick-ring", "pointer-events": "none" })); }
  placeTip();
  // badges on top
  for (const [g, i, sx, sy] of badges) {
    const [icn, col] = FMETA[g.code] || ["warn", "orange"]; const on = S.sel === i; const s = on ? 30 : 24;
    const by = sy;
    const gEl = sv("g", { class: "badge-f", transform: `translate(${sx.toFixed(1)} ${by.toFixed(1)})`, "data-g": i, role: "button" });
    gEl.append(sv("rect", { x: -s / 2 - 2, y: -s / 2 - 2, width: s + 4, height: s + 4, rx: 9, fill: "var(--card)", opacity: .95 }), sv("rect", { x: -s / 2, y: -s / 2, width: s, height: s, rx: 7, fill: col === "red" ? "var(--risk-r)" : col === "orange" ? "var(--risk-y)" : "var(--gray)" }));
    const gi = sv("g", { transform: `translate(${-s * .33} ${-s * .33}) scale(${s * .66 / 24})`, fill: "none", stroke: col === "orange" ? "#1c1c1e" : "#fff", "stroke-width": 2.4, "stroke-linecap": "round", "stroke-linejoin": "round" }); gi.innerHTML = IC[icn]; gEl.append(gi);
    G.append(gEl);
  }
}
function mapTap(e) {
  const badge = e.target.closest?.(".badge-f"); if (badge) { closeTip(); selectGroup(+badge.dataset.g, true); return; }
  const r = M.svg.getBoundingClientRect(); const px = e.clientX - r.left, py = e.clientY - r.top;
  // nearest shown place within a finger's reach; route stops win ties
  let best = null, bd = 24;
  for (const p of S.boot.places) {
    const [sx, sy] = screenXY(p.c); const d = Math.hypot(sx - px, sy - py) - (p.node && routeNodes().includes(p.node) ? 6 : 0);
    if (d < bd && $(`#screen [data-id="${CSS.escape(p.id)}"]`)) { bd = d; best = p; }
  }
  if (!best) { closeTip(); return; }
  openTip(best);
}
// where a place stands in the trip: [{day, idx}] (idx = position in that day)
function routeSpots(node) { const out = []; (S.trip?.days || []).forEach((d) => d.nodes.forEach((n, i) => { if (n === node) out.push({ day: d.day, idx: i }); })); return out; }
function tipAdd(p) {
  const tr = S.trip; let d = tr.days[tr.days.length - 1];
  if (!d) { tr.days.push({ day: 1, nodes: [], start_at: localIso(nowAktau().slice(0, 11) + "08:00"), stops: [] }); d = tr.days[0]; }
  d.nodes.push(p.node); S.fitSig = routeNodes().join(); // picked on the map: keep the map where it is
  toast(t("pt_added")(pname(p.id), d.day)); changed(); openTip(p);
}
function tipRemove(p) {
  const tr = S.trip; let n = 0;
  tr.days.forEach((d) => { const before = d.nodes.length; d.nodes = d.nodes.filter((x) => x !== p.node); n += before - d.nodes.length; d.stops = (d.stops || []).filter((s) => d.nodes.includes(s.node)); });
  if (n) { S.fitSig = routeNodes().join(); toast(t("pt_removed")(pname(p.id))); changed(); } openTip(p);
}
function nearestRoadPlace(p) {
  let best = null;
  for (const q of S.boot.places) if (q.node && q.id !== p.id) { const km = kmBetween(p.c, q.c); if (!best || km < best.km) best = { p: q, km }; }
  return best;
}
function openTip(p) {
  closeTip(); M.pick = p.id;
  const spots = routeSpots(p.node); const order = routeNodes(); const no = order.indexOf(p.node) + 1;
  const editable = !PV() && !!p.node;
  // no road in the OSM data: name the nearest place that has one, so the user can plan the approach honestly
  const near = p.node ? null : nearestRoadPlace(p);
  const status = spots.length ? t("pt_on_route")(no, [...new Set(spots.map((x) => x.day))]) : p.node ? t("pt_not_on_route") : t("pt_no_road");
  const desc = (p.fields || []).includes("description");
  const tip = h("div", { class: "tip", role: "dialog", "aria-label": pname(p.id) },
    h("div", { class: "tip-h" },
      spots.length ? h("span", { class: "tip-no" }, no) : h("span", { class: "tip-dot", style: { background: p.type === "city" || p.type === "settlement" ? "var(--map-ink)" : (PTYPE[p.type] || [])[1] || "var(--gray)" } }),
      h("span", { class: "grow" }, h("b", {}, pname(p.id)), h("span", { class: "subt" }, [t("place_type")[p.type] || p.type, status].filter(Boolean).join(" · "))),
      h("button", { class: "tip-x", type: "button", "aria-label": t("close"), html: svg("x", 14, 2.6), onclick: closeTip })),
    editable ? (spots.length
      ? h("button", { class: "btn tinted danger-t", id: "tip-remove", onclick: () => tipRemove(p) }, ico("minus", 16, 2.6), t("pt_remove"))
      : h("button", { class: "btn", id: "tip-add", onclick: () => tipAdd(p) }, ico("plus", 16, 2.6), t("pt_add")(S.trip.days.length > 1 ? S.trip.days[S.trip.days.length - 1].day : 0))) : null,
    near ? h("p", { class: "tip-note", id: "tip-near" }, t("pt_near")(pname(near.p.id), Math.round(near.km))) : null,
    near && !PV() ? h("button", { class: "btn tinted", id: "tip-near-add", onclick: () => tipAdd(near.p) }, ico("plus", 16, 2.6), t("pt_near_add")(pname(near.p.id))) : null,
    h("div", { class: "acts" },
      desc ? h("button", { class: "btn tinted", onclick: () => { closeTip(); openCite(`kb:place:${p.id}#description`); } }, ico("doc", 16), t("source")) : null,
      h("button", { class: "btn tinted", onclick: () => { closeTip(); setTab("ask"); ask(t("about_q")(p.names[LANG] || p.names.ru)); } }, ico("chat", 16), t("ask_about"))));
  document.body.append(tip); M.tip = tip; placeTip(); drawScreen();
}
// keep the card next to its point while the map moves; on a phone it sits above the sheet
function placeTip() {
  const tip = M.tip; if (!tip) return; const p = S.places[M.pick]; if (!p) return closeTip();
  if (innerWidth < 880) { tip.classList.add("docked"); tip.style.setProperty("--tip-b", `${innerHeight - $("#panel").getBoundingClientRect().top}px`); return; }
  const r = M.svg.getBoundingClientRect(); const [sx, sy] = screenXY(p.c); const x = r.left + sx, y = r.top + sy;
  const w = tip.offsetWidth, hgt = tip.offsetHeight; const left0 = innerWidth >= 880 ? $("#panel").getBoundingClientRect().right + 12 : 12;
  let left = x - w / 2, top = y - hgt - 18, below = false;
  if (top < r.top + 12) { top = y + 18; below = true; }
  left = Math.max(left0, Math.min(left, r.right - w - 12));
  tip.style.left = `${left}px`; tip.style.top = `${top}px`;
  tip.classList.toggle("below", below); tip.style.setProperty("--caret", `${Math.max(16, Math.min(w - 16, x - left))}px`);
  tip.hidden = x < left0 - 20 || x > r.right || y < r.top || y > r.bottom;
}
function closeTip() { if (M.tip) { M.tip.remove(); M.tip = null; } if (M.pick) { M.pick = null; drawScreen(); } }
function openFactor(i) { S.sel = i; S.page = "f" + i; renderPlan(); anim($("#pane-plan"), "push"); drawMap(); $("#p-body").scrollTop = 0; }
function selectGroup(i, fromMap) {
  if (fromMap && S.groups[i] && S.groups[i].code !== "sacred_site_rules") { setTab("plan"); openFactor(i); if (innerWidth < 880) setSheet("mid"); return; }
  if (fromMap && S.groups[i]) { setTab("plan"); S.sel = i; goPage("sacred"); drawMap(); return; }
  S.sel = S.sel === i && !fromMap ? null : i; renderPlan(); drawMap();
  if (S.sel == null) return;
  const g = S.groups[i]; const cs = g.edges.map((id) => S.edges[edgeKey(id)]).filter(Boolean).flat(); const pt = groupAnchor(g); if (pt) cs.push(pt);
  if (fromMap) { setTab("plan"); if (innerWidth < 880) setSheet("mid"); requestAnimationFrame(() => { const el = $$("#pane-plan .factor")[0] && $$("#pane-plan .factor.on")[0]; if (el) el.scrollIntoView({ block: "center", behavior: "smooth" }); }); }
  else if (innerWidth < 880) setSheet("peek");
  if (cs.length) setTimeout(() => { const xs = cs.map((c) => c[0]), ys = cs.map((c) => c[1]); const pd = .06; fitBounds([[Math.min(...xs) - pd, Math.min(...ys) - pd], [Math.max(...xs) + pd, Math.max(...ys) + pd]]); }, innerWidth < 880 ? 380 : 0);
}
function fitRoute() { S.fitSig = routeNodes().join();
  const cs = routeEdges().map((id) => S.edges[edgeKey(id)]).filter(Boolean).flat();
  routeNodes().forEach((n) => { const p = placeByNode(n); if (p) cs.push(p.c); });
  if (!cs.length) return fitBounds([[50.4, 41.4], [56.2, 45.6]]);
  const xs = cs.map((c) => c[0]), ys = cs.map((c) => c[1]); fitBounds([[Math.min(...xs) - .04, Math.min(...ys) - .04], [Math.max(...xs) + .04, Math.max(...ys) + .04]]);
}

/* ------------------------------------------------------------------ phone bottom sheet */
const SH = { state: "mid" };
function sheetY(state) { const p = $("#panel"); const H = p.offsetHeight; return state === "full" ? 0 : state === "peek" ? Math.max(0, H - 210) : Math.max(0, H - Math.round(innerHeight * 0.5)); }
function setSheet(state) { if (innerWidth >= 880) return; SH.state = state; const y = sheetY(state); $("#panel").style.setProperty("--sheet-y", y + "px"); $("#panel").style.setProperty("--sheet-pad", y + "px"); }
function wireSheet() {
  const p = $("#panel"); let y0 = null, base = 0, last = 0, lt = 0, v = 0;
  const start = (e) => { if (innerWidth >= 880 || e.target.closest("button, input, select")) return; y0 = e.clientY; base = sheetY(SH.state); last = y0; lt = Date.now(); p.classList.add("dragging"); e.currentTarget.setPointerCapture(e.pointerId); };
  const move = (e) => { if (y0 == null) return; const y = Math.max(0, base + e.clientY - y0); p.style.setProperty("--sheet-y", y + "px"); const now = Date.now(); v = (e.clientY - last) / Math.max(1, now - lt); last = e.clientY; lt = now; };
  const end = (e) => {
    if (y0 == null) return; p.classList.remove("dragging"); const dy = e.clientY - y0; const cur = base + dy; y0 = null;
    if (Math.abs(dy) < 4) { setSheet(SH.state === "full" ? "mid" : SH.state === "mid" ? "full" : "mid"); return; }
    const cands = ["full", "mid", "peek"].map((s) => [s, sheetY(s)]);
    let target = cands.reduce((a, b) => (Math.abs(b[1] - cur) < Math.abs(a[1] - cur) ? b : a))[0];
    if (v > .6) target = SH.state === "full" ? "mid" : "peek"; else if (v < -.6) target = SH.state === "peek" ? "mid" : "full";
    setSheet(target);
  };
  for (const el of [$("#grabber"), $("#p-head")]) { el.addEventListener("pointerdown", start); el.addEventListener("pointermove", move); el.addEventListener("pointerup", end); el.addEventListener("pointercancel", end); }
  addEventListener("resize", () => { if (innerWidth < 880) setSheet(SH.state); else $("#panel").style.removeProperty("--sheet-y"); });
}

/* ------------------------------------------------------------------ shell */
function openLangMenu() {
  const m = $("#lang-menu"); if (!m.hidden) { m.hidden = true; return; }
  m.innerHTML = "";
  [["kk", "Қазақша", "ҚАЗ"], ["ru", "Русский", "РУС"], ["en", "English", "ENG"]].forEach(([code, name, short]) => m.append(h("button", { role: "menuitemradio", "aria-checked": String(code === LANG), onclick: () => { m.hidden = true; LANG = code; store.set("lang", LANG); applyLang(); } },
    h("span", { class: "ck", html: code === LANG ? svg("check", 18, 2.8) : "" }), name, h("small", {}, short))));
  const r = $("#lang-btn").getBoundingClientRect(); m.style.top = `${r.bottom + 8}px`; m.style.left = `${Math.max(12, Math.min(r.right - 220, innerWidth - 232))}px`;
  m.hidden = false; $("#lang-btn").setAttribute("aria-expanded", "true");
}
function setTab(name) {
  S.tab = name; $$("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  $$(".pane").forEach((p) => p.classList.toggle("active", p.id === "pane-" + name));
  $("#p-body").classList.toggle("ask", name === "ask"); $("#p-body").scrollTop = 0;
  if (name === "sos") sosChanged();
  if (name === "ask") { if (innerWidth < 880) setSheet("full"); else setTimeout(() => $("#q").focus({ preventScroll: true }), 60); }
}
function applyLang() {
  document.documentElement.lang = LANG;
  $$("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  $$("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  $$("[data-i18n-aria]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.i18nAria)); el.title = t(el.dataset.i18nAria); });
  $("#lang-cur").textContent = { kk: "ҚАЗ", ru: "РУС", en: "ENG" }[LANG];
  $("#net").textContent = t("offline");
  if (S.boot) { if (S.result && !S.result.error) S.groups = groupFactors(S.result); renderPlan(); fillCtx(); resetChat(true); renderSos(); drawScreen(); drawScale(); if (!$("#layers-pop").hidden) renderLayers(); }
}
async function main() {
  const th = store.get("theme", null); if (th && th !== "auto") document.documentElement.dataset.theme = th;
  $("#lang-btn").onclick = (e) => { e.stopPropagation(); openLangMenu(); };
  document.addEventListener("pointerdown", (e) => { if (!e.target.closest("#lang-menu, #lang-btn")) { $("#lang-menu").hidden = true; $("#lang-btn").setAttribute("aria-expanded", "false"); } });
  $$("[data-tab]").forEach((b) => (b.onclick = () => setTab(b.dataset.tab)));
  $("#sheet-done").onclick = closeSheet; $("#scrim").onclick = closeSheet; $("#sheet-back").onclick = () => sheetBack && sheetBack();
  $("#more").onclick = openAbout; $("#ctx-btn").onclick = openCtx; $("#chat-clear").onclick = clearChat;
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeSheet(); closeTip(); $("#layers-pop").hidden = true; $("#lang-menu").hidden = true; } });
  $("#ask-form").onsubmit = (e) => { e.preventDefault(); ask($("#q").value); };
  $("#q").addEventListener("input", autosize);
  $("#q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask($("#q").value); } });
  wireSheet(); applyLang();
  S.boot = await api("/api/bootstrap");
  if (S.boot.error) { $("#pane-plan").append(h("div", { class: "prose" }, `${t("err")}: ${S.boot.error}`)); return; }
  S.boot.places.forEach((p) => { S.places[p.id] = p; if (p.node && (!S.byNode[p.node] || p.id === p.node)) S.byNode[p.node] = p; });
  initMap(); setSheet(SH.state);
  const saved = PREVIEW ? null : store.get("trip", null); const pid = PREVIEW ? PREVIEW.start : store.get("preset", "T-021");
  if (saved && saved.days && saved.trip_id) { S.trip = saved; S.presetId = pid; renderPlan(); fillCtx(); await runAssess(false); fitRoute(); restoreChat(); }
  else await loadPreset(pid || "T-021");
  renderSos();
  applyLang();
}
main();
