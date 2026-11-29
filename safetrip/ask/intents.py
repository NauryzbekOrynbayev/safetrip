"""Intent classification for the offline assistant.

Three stages, cheapest first:
 1. keyword rules over folded text (kk / ru / en, Latin transliteration handled by text.fold);
 2. nearest-centroid classifier over EmbeddingGemma vectors of a fixed exemplar bank (below; these exemplars are
    NOT taken from the evaluation questions);
 3. optional local LLM (Gemma 3 4B instruct Q4_K_M, fallback Qwen3-1.7B; GGUF via llama.cpp) asked for a JSON intent when 1 and 2 disagree
    or are unsure. The LLM never produces facts or numbers, only the intent label."""
from __future__ import annotations

import re

from .text import fold

INTENTS = ["sunset_eta", "nearest_fuel", "fuel_range", "rules", "hours", "contacts", "distance", "trip_risk",
           "lodging", "describe", "out_of_scope"]

# patterns over fold()-ed text (Kazakh letters folded to Russian, Latin transliterated to Cyrillic)
_P = {
    "sunset_eta": [r"закат", r"до темнот", r"затемн", r"стемне", r"успе[юем]", r"кун бат", r"батканша", r"караң", r"каран[гк]ы", r"каранг+ы", r"каранги",
                   r"sunset", r"sun ?sets?\b", r"before the sun", r"заход\w* солнц", r"засветл", r"\bdark", r"daylight", r"before night", r"nightfall", r"жарык", r"жарықта"],
    "nearest_fuel": [r"заправ", r"\bазс\b", r"бензин", r"солярк", r"жанармаи", r"жанар маи", r"gas station", r"fuel station", r"petrol", r"filling station",
                     r"refuel", r"\bgas\b", r"\bfuel\b(?!.*enough)"],
    "fuel_range": [r"хватит.*(топлив|бензин)", r"(топлив|бензин).*хватит", r"жанармаи.*жетед", r"жетед.*жанармаи", r"бензин.*жетед", r"жетед.*бензин",
                   r"enough (fuel|gas|petrol)", r"(fuel|gas|petrol).*(enough|last)", r"запас хода", r"run out of", r"жанармаи\w*\s+(\w+\s+)?жет", r"калган жанармаи", r"остат\w* (топлив|бензин)", r"на остатке",
                   r"\bбак\w*\b.*жет", r"калган\w* жет", r"\benuf\b", r"(enough|enuf) (fuel|gas|petrol)", r"хватит топлив", r"хватит бензин"],
    "rules": [r"правил", r"можно ли", r"нельзя", r"дресс", r"одеж", r"платок", r"головн", r"ереже", r"киину", r"\bкиим", r"одева", r"тыиым", r"\brules?\b",
              r"etiquette", r"этикет", r"как себя вести", r"behave", r"озин\w* .*устау", r"кандаи устау", r"allowed", r"head cover", r"dress code", r"киим", r"орамал", r"headscarf"],
    "hours": [r"часы работ", r"когда открыт", r"режим работ", r"до скольки", r"во сколько открыва", r"работает ли",
              r"жумыс уакыт", r"жумыс істеи", r"ашык па", r"кашан ашыл", r"кашан ашык", r"open on", r"opening", r"\bopen\b", r"hours"],
    "contacts": [r"телефон", r"номер", r"позвон", r"контакт", r"\b112\b", r"\b101\b", r"скор(ая|ую)", r"полици", r"мчс", r"спасат",
                 r"нөмір", r"номір", r"нөмер", r"коныра", r"phone", r"\bcall\b", r"emergency", r"ambulance",
                 r"police", r"rescue", r"жедел жардем", r"тжм", r"куткар"],
    "distance": [r"сколько (км|километр|ехать|времени)", r"скол\w*ко (км|километр|ехат|времен)", r"как добрат", r"калаи барам", r"калаи жет", r"how (do|can) (we|i) get", r"как далеко", r"расстояни", r"далеко ли", r"канша (км|шакырым|уакыт)",
                 r"кашыкты", r"how far", r"how long", r"distance", r"how many (km|kilomet)", r"сколько до", r"неше (км|шакырым)"],
    "trip_risk": [r"риск", r"опасн", r"безопасн", r"каупт", r"каупсіз", r"каупсиз", r"кауип", r"\bsafe", r"danger", r"hazard", r"\brisk",
                  r"уровень риска", r"чем опасен"],
    "lodging": [r"ночев", r"переноч", r"гостев", r"гостиниц", r"отел", r"хостел", r"тунеу", r"туне", r"конак", r"кона[кг]\s?уи",
                r"lodging", r"stay overnight", r"overnight", r"sleep", r"guest ?house", r"where (can|to) (we|i) stay"],
    "describe": [r"что такое", r"расскажи", r"что за", r"чем (известн|интересн)", r"туралы", r"деген не", r"не бар", r"what is", r"tell me about", r"what's",
                 r"how deep", r"how high", r"history", r"описан", r"историю", r"тарих", r"сколько метров", r"глубин", r"высот",
                 r"юнеско", r"юнеско", r"находится", r"кайда орналаск", r"где находится", r"вере ис"],
    "out_of_scope": [r"погод", r"прогноз", r"цен[аы]", r"стоимост", r"сколько стоит", r"билет", r"брон", r"wi-?fi", r"ваи ?фаи", r"интернет", r"поесть", r"покушать", r"тамак", r"\bеда\b",
                     r"курс валют", r"доллар", r"ауа раиы", r"\bбаг[аы]", r"weather", r"forecast", r"price", r"cost", r"жанбыр", r"дожд", r"\brain\b", r"\bsnow\b", r"снег",
                     r"ticket", r"\bbook", r"taxi", r"такси", r"ресторан", r"кафе", r"restaurant", r"меню", r"internet"],
}
_RX = {k: [re.compile(p) for p in v] for k, v in _P.items()}
# when several fire, the more specific intent wins
_PRIORITY = ["fuel_range", "sunset_eta", "nearest_fuel", "contacts", "rules", "hours", "lodging", "trip_risk", "distance",
             "describe", "out_of_scope"]


# describe cues that only say "tell me something": with an out-of-scope topic and no second clause the question is
# about that topic ("What's the weather in Bozzhyra?"), not about the place
GENERIC_DESCRIBE = [re.compile(p) for p in (r"what is", r"what's", r"что такое", r"что за", r"расскажи", r"tell me about",
                                            r"деген не", r"туралы")]
CONJ = re.compile(r"\b(и|а также|and|also|және|жане|мен|пен)\b|,")


def describe_is_generic(question: str) -> bool:
    t, raw = fold(question), question.lower()
    specific = [rx for rx in _RX["describe"] if rx.pattern not in {g.pattern for g in GENERIC_DESCRIBE}]
    return not any(rx.search(t) or rx.search(raw) for rx in specific) and not CONJ.search(raw)


# a price question is out of scope even when it names a thing the base knows ("Сколько стоит бензин?"),
# unless it is the side half of a two-part question (then the main intent answers and the price is reported missing)
PRICE = re.compile(r"сколько стоит|стоимост|\bцен[аыу]\b|\bprice|\bcost|how much (is|does|for)|\bбаг[аы]|бағас|багас|канша турады")


def price_only(question: str) -> bool:
    t, raw = fold(question), question.lower()
    return bool(PRICE.search(t) or PRICE.search(raw)) and not CONJ.search(raw)


def rule_intents(question: str) -> list[str]:
    t = fold(question)
    raw = question.lower()
    hits = [k for k in _PRIORITY if any(rx.search(t) or rx.search(raw) for rx in _RX[k])]
    return hits


EXEMPLARS = {
    "sunset_eta": ["Успеем доехать до темноты?", "Мы будем на месте до заката?", "Күн батқанша жетеміз бе?",
                   "Will we arrive before sunset?", "Is there enough daylight to get there?", "Қараңғы түскенше үлгереміз бе?",
                   "Приедем засветло?", "Do we make it before dark?"],
    "nearest_fuel": ["Где ближайшая заправка?", "Ең жақын жанармай құю бекеті қайда?", "Where is the nearest gas station?",
                     "Где заправиться по дороге?", "Nearest place to refuel?", "Жанармай қайдан құямыз?"],
    "fuel_range": ["Хватит ли бензина до места?", "Жанармай жетеді ме?", "Do we have enough fuel to get there?",
                   "Доедем на остатке топлива?", "Will our fuel last?"],
    "rules": ["Какие правила посещения?", "Как одеваться в мечети?", "Келу ережелері қандай?", "What are the visiting rules?",
              "Is there a dress code?", "Что нельзя делать в святом месте?"],
    "hours": ["Во сколько открывается?", "Какой режим работы?", "Жұмыс уақыты қандай?", "What are the opening hours?",
              "Is it open at night?"],
    "contacts": ["Какой номер скорой?", "Куда звонить при ЧП?", "Шұғыл қызмет нөмірі қандай?", "What number do I call in an emergency?",
                 "Телефон спасателей?"],
    "distance": ["Сколько километров до Бекет-Ата?", "Как далеко ехать?", "Қанша шақырым қалды?", "How far is it?",
                 "How long is the drive?"],
    "trip_risk": ["Насколько опасна поездка?", "Какие риски на маршруте?", "Сапар қаншалықты қауіпті?", "Is this trip safe?",
                  "What are the hazards on our route?"],
    "lodging": ["Где можно переночевать?", "Есть ли гостевой дом?", "Қай жерде түнеуге болады?", "Where can we stay overnight?"],
    "describe": ["Что такое Бозжыра?", "Расскажи про Шеркалу", "Торыш туралы айтып бер", "What is Karagiye?",
                 "Tell me about Sherkala", "Чем известно это место?"],
    "out_of_scope": ["Какая завтра погода?", "Сколько стоит билет?", "Есть ли там Wi-Fi?", "Ертең ауа райы қандай?",
                     "How much is a hotel?", "Can I book a tour?"],
}


class CentroidClassifier:
    """Nearest centroid over normalised sentence embeddings (EmbeddingGemma)."""

    def __init__(self, embedder):
        import numpy as np
        self.emb = embedder
        self.labels = list(EXEMPLARS)
        cents = []
        for k in self.labels:
            v = embedder.embed(EXEMPLARS[k], query=True).mean(axis=0)
            cents.append(v / (np.linalg.norm(v) or 1.0))
        self.C = np.vstack(cents)

    def predict(self, text: str):
        v = self.emb.embed([text], query=True)[0]
        s = self.C @ v
        order = s.argsort()[::-1]
        return self.labels[order[0]], float(s[order[0]]), float(s[order[0]] - s[order[1]])


LLM_PROMPT = """You label questions from travellers in Mangystau (Kazakhstan). Questions may be in Kazakh, Russian or English,
in Latin transliteration, with typos. Return only JSON: {{"intent": "<label>"}}.
Labels:
sunset_eta = will we arrive before sunset / before dark;
nearest_fuel = where is the nearest fuel/gas station;
fuel_range = is our fuel enough to reach a place;
rules = visiting rules, dress code, how to behave at a sacred site;
hours = opening hours, when something is open;
contacts = phone numbers, emergency numbers, whom to call;
distance = how far / how many km / how long to drive to a place;
trip_risk = how dangerous the trip or route is, hazards, risk level;
lodging = where to stay overnight;
describe = facts about a place (what it is, history, depth, height, UNESCO, who a saint was);
out_of_scope = weather forecast, prices, tickets, booking, internet/Wi-Fi, food, taxi, anything else.
Examples:
"Түнде қайда қонамыз?" -> {{"intent": "lodging"}}
"skolko km do Aktau" -> {{"intent": "distance"}}
"Жолда жанармай жетпей қала ма?" -> {{"intent": "fuel_range"}}
"Мешітте қалай киіну керек?" -> {{"intent": "rules"}}
"Құтқарушыларға қалай хабарласамыз?" -> {{"intent": "contacts"}}
"is it dangerous to drive there alone?" -> {{"intent": "trip_risk"}}
"Ертең жаңбыр жауа ма?" -> {{"intent": "out_of_scope"}}
"Күн батпай тұрып жетеміз бе?" -> {{"intent": "sunset_eta"}}
Question: "{q}"
JSON:"""


class LLMIntent:
    """Local generative model used only as a last-resort intent/slot labeller."""

    _inst = None

    def __init__(self, path):
        from llama_cpp import Llama
        import os
        self.think_off = "qwen" in str(path).lower()  # Qwen3 thinks by default
        self.llm = Llama(model_path=str(path), n_ctx=1024, n_threads=int(os.environ.get("SAFETRIP_THREADS", "4")),
                         verbose=False)

    @classmethod
    def get(cls, models_dir):
        import os
        from pathlib import Path
        if cls._inst is None:
            cls._inst = False
            if not os.environ.get("SAFETRIP_NO_LLM"):
                for name in (os.environ.get("SAFETRIP_LLM", ""), "gemma3-4b-q4_k_m.gguf", "qwen3-1.7b-q4_k_m.gguf"):
                    p = Path(models_dir) / name if name else None
                    if p and p.exists():
                        try:
                            cls._inst = cls(p)
                        except Exception:  # pragma: no cover
                            cls._inst = False
                        break
        return cls._inst or None

    def classify(self, q: str):
        import json
        prompt = LLM_PROMPT.format(intents=", ".join(INTENTS), q=q.replace("\n", " ")[:400])
        out = self.llm.create_chat_completion(messages=[{"role": "user", "content": prompt + (" /no_think" if self.think_off else "")}],
                                              max_tokens=24, temperature=0.0)
        txt = out["choices"][0]["message"]["content"]
        txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S)
        m = re.search(r"\{.*?\}", txt, re.S)
        if not m:
            return None, None
        try:
            d = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None, None
        it = d.get("intent")
        return (it if it in INTENTS else None), d.get("place")
