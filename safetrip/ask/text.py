"""Language detection, normalisation, transliteration and fuzzy place-name matching (kk / ru / en)."""
from __future__ import annotations

import re
import unicodedata

KK_LETTERS = set("әғқңөұүһі")
KK_WORDS = {
    "ма", "ме", "ба", "бе", "па", "пе", "қайда", "бар", "жоқ", "керек", "жол", "жолмен", "жетеміз", "жетемін", "барамыз",
    "барамын", "неше", "қанша", "үшін", "туралы", "ережелері", "ережесі", "қалай", "кезде", "дейін", "бұл", "мен", "біз",
    "қай", "ең", "жақын", "жанармай", "күн", "батқанша", "уақыт", "сағат", "жауап", "орын", "болады", "болама", "ашық",
    "жабық", "телефоны", "нөмірі", "кіру", "бағасы", "барсақ", "жүру", "қауіпсіз", "жалғыз", "су", "ауруха",
}
KK_LATIN = {"qaida", "qalai", "qansha", "kerek", "zhol", "jol", "bara", "barsaq", "barmyz", "baramyz", "zhetemiz",
            "jetemiz", "zhanarmai", "janarmai", "qai", "eng", "zhaqyn", "jaqyn", "bolady", "ereje",
            "erezhe", "kun", "batqansha", "uaqyt", "sagat", "qauipsiz", "jalgyz", "zhalgyz", "turaly", "aitip", "ber",
            "beriniz", "berinizshi", "zhetedi", "jetedi", "zhete", "me", "ma", "be", "ba", "degen", "aityp", "baryp", "deyin", "batqanga", "kerek", "bolady", "qandai", "qandaı", "erezheler", "erejeler", "bar", "joq", "zhoq", "ulgeremiz", "nomiri"}
# Russian typed in Latin letters ("gde blizhaishaya zapravka", "skolko ehat do Sherkaly")
RU_LATIN = {"gde", "kak", "kakie", "kakaya", "kakoy", "kakoi", "skolko", "skolka", "chto", "est", "li", "mozhno", "nuzhno",
            "do", "ot", "ehat", "ekhat", "doehat", "doekhat", "uspeem", "uspeyu", "uspeu", "zakata", "zapravka", "zapravki",
            "blizhaishaya", "blizhayshaya", "pravila", "kogda", "rabotaet", "nomer", "telefon", "opasno", "daleko",
            "kilometrov", "nochevat", "perenochevat", "mesto", "tam", "tut", "zdes", "ili", "my", "nas", "nam", "eto",
            "benzin", "benzina", "hvatit", "khvatit", "dorogi", "doroga", "skoraya", "skoroi", "pogoda", "mechet", "mecheti"}
EN_WORDS = {"the", "is", "are", "where", "what", "how", "when", "can", "do", "does", "i", "we", "to", "nearest",
            "before", "sunset", "safe", "drive", "alone", "rules", "visit", "open", "phone", "far", "fuel", "gas",
            "station", "make", "it", "will", "there", "a", "of", "in", "for", "and", "should", "any", "much", "long",
            "about", "tell", "me", "my", "our", "us", "from", "by", "at", "on", "with", "which", "who", "near", "get",
            "reach", "arrive", "rules", "number", "call", "you", "your", "this", "that", "have", "has", "need", "there"}

FOLD = str.maketrans({"ә": "а", "ғ": "г", "қ": "к", "ң": "н", "ө": "о", "ұ": "у", "ү": "у", "һ": "х", "і": "и",
                      "ё": "е", "й": "и", "ъ": "", "ь": "", "э": "е"})

# Latin -> Cyrillic (covers English, Kazakh Latin 2021 and ad-hoc translit)
_LAT_MULTI = [("shch", "щ"), ("zh", "ж"), ("sh", "ш"), ("ch", "ч"), ("kh", "х"), ("ts", "ц"), ("yu", "ю"),
              ("ya", "я"), ("yo", "е"), ("ye", "е"), ("gh", "г"), ("ng", "нг"), ("oo", "у"), ("ou", "у"), ("dj", "дж")]
_LAT_ONE = {"a": "а", "b": "б", "c": "к", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "х", "i": "и", "j": "ж",
            "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "q": "к", "r": "р", "s": "с", "t": "т",
            "u": "у", "v": "в", "w": "у", "x": "кс", "y": "ы", "z": "з",
            "ä": "а", "ö": "о", "ü": "у", "ğ": "г", "ı": "ы", "ş": "ш", "ç": "ч", "ñ": "н", "ū": "у"}


def detect_lang(text: str) -> str:
    t = text.lower()
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return "ru"
    cyr = sum(1 for c in letters if "а" <= c <= "я" or c in "ёәғқңөұүһі")
    if any(c in KK_LETTERS for c in t):
        return "kk"
    words = re.findall(r"[\w'-]+", t)
    if cyr >= len(letters) / 2:
        if sum(1 for w in words if w in KK_WORDS) >= 1 and not any(w in {"ли", "как", "где", "что", "есть"} for w in words):
            return "kk"
        return "ru"
    kk_hits = sum(1 for w in words if w in KK_LATIN)
    en_hits = sum(1 for w in words if w in EN_WORDS)
    ru_hits = sum(1 for w in words if w in RU_LATIN)
    if ru_hits > max(kk_hits, en_hits):
        return "ru"
    return "kk" if kk_hits > en_hits else "en"


def translit_to_cyr(s: str) -> str:
    s = s.lower()
    out = []
    i = 0
    while i < len(s):
        for lat, cyr in _LAT_MULTI:
            if s.startswith(lat, i):
                out.append(cyr)
                i += len(lat)
                break
        else:
            out.append(_LAT_ONE.get(s[i], s[i]))
            i += 1
    return "".join(out)


def fold(s: str) -> str:
    """Lowercase, Latin->Cyrillic, Kazakh letters folded to Russian ones, punctuation removed."""
    s = unicodedata.normalize("NFC", s.lower())
    s = re.sub(r"[a-zäöüğışçñū]+", lambda m: translit_to_cyr(m.group(0)), s)
    s = s.translate(FOLD)
    s = re.sub(r"[^\w\s-]", " ", s)
    s = s.replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> list[str]:
    return [t for t in fold(s).split() if t]


_SUFFIXES = sorted(["ға", "ге", "қа", "ке", "на", "не", "да", "де", "та", "те", "дан", "ден", "тан", "тен", "нан", "нен",
                    "ның", "нің", "дың", "дің", "тың", "тің", "ды", "ді", "ты", "ті", "ны", "ні", "мен", "бен", "пен",
                    "ы", "і", "сы", "сі", "а", "е", "у", "ой", "ом", "ах", "ам", "ами", "ов", "ев", "ую", "ой", "ей",
                    "ым", "им", "ра", "ре", "ыра", "сына", "сіне", "ына", "іне"], key=len, reverse=True)
_SUF_FOLD = sorted({fold(x) for x in _SUFFIXES if fold(x)}, key=len, reverse=True)


def stem(tok: str) -> str:
    """Very light suffix stripping for Kazakh/Russian case endings (folded alphabet)."""
    for suf in _SUF_FOLD:
        if len(tok) - len(suf) >= 4 and tok.endswith(suf):
            return tok[: -len(suf)]
    return tok


def levenshtein(a: str, b: str, cap: int = 3) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            cur.append(v)
            best = min(best, v)
        if best > cap:
            return cap + 1
        prev = cur
    return prev[-1]


def skeleton(s: str) -> str:
    """Spelling-insensitive key: folded, spaces removed, doubled letters collapsed,
    common confusions unified (ж/дж/з, ы/и, е/э, х/к)."""
    s = fold(s).replace(" ", "")
    s = s.replace("дж", "ж").replace("зж", "ж").replace("ы", "и").replace("х", "к").replace("ш", "с")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s


def char_ngrams(s: str, n: int = 3) -> set[str]:
    s = f" {s} "
    return {s[i:i + n] for i in range(max(len(s) - n + 1, 1))}
