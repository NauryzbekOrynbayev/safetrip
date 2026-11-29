"""Writes data/raw/enrichments.json: curated facts, each tied to a cited source.

Every text is either quoted/paraphrased from the cited source in that language (lang_status=source) or a
translation of that text (lang_status=translated, pending native-speaker review). Nothing here is invented:
if no source gives a rule for a place, the place has no `rules` field.
Retrieved 2026-11-28 (Wikipedia via the public API; revision timestamps recorded in `rev`)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = "2026-11-28"
W = lambda lang, title, rev: {"name": f"Wikipedia ({lang})", "url": f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}",
                              "date": D, "license": "CC BY-SA 4.0", "rev": rev}
SOURCES = {
    "weproject": {"name": "WE Project: «Священные подземные мечети Мангистау: маршрут, история и правила посещения»",
                  "url": "https://weproject.media/articles/detail/svyashchennye-podzemnye-mecheti-mangistau-marshrut-istoriya-i-pravila-poseshcheniya/",
                  "date": "2026-06-24", "license": "© weproject.media, cited as short facts", "retrieved": D},
    "welcomekz_shakpak": {"name": "Welcome.kz: «Shakpak Ata Cave Mosque» (Zhanna Mukhatzhanova)",
                          "url": "https://welcome.kz/en/info-cities/mangystau/shakpak-ata-underground-mosque",
                          "date": "2022-06-06", "license": "© welcome.kz, cited as short facts", "retrieved": D},
    "mchs112": {"name": "МЧС РК, пресс-служба: «На экстренный номер 112 ...»",
                "url": "https://www.gov.kz/memleket/entities/emer/press/news/details/438709?lang=ru",
                "date": "2022-10-11", "license": "official government publication", "retrieved": D},
    "ru_shopan": W("ru", "Шопан-ата", "2026-10-06"), "ru_sultan": W("ru", "Султан-эпе", "2026-11-12"),
    "ru_masat": W("ru", "Масат-ата", "2026-01-20"), "ru_beket": W("ru", "Бекет-ата", "2026-09-09"),
    "ru_sherkala": W("ru", "Шеркала", "2026-03-30"), "ru_karagiye": W("ru", "Карагие", "2026-03-30"),
    "ru_torysh": W("ru", "Торыш", "2026-03-30"), "ru_karaman": W("ru", "Караман-Ата", "2026-11-02"),
    "ru_ustyurt": W("ru", "Устюртский заповедник", "2026-03-23"), "ru_fort": W("ru", "Форт-Шевченко", "2026-11-16"),
    "ru_kaidak": W("ru", "Кайдак", "2026-11-18"), "ru_kultuk": W("ru", "Мёртвый Култук", "2026-11-18"),
    "ru_aktau": W("ru", "Актау", "2026-11-14"), "ru_zhetybai": W("ru", "Жетыбай (Мангистауская область)", "2026-11-09"),
    "ru_kuryk": W("ru", "Курык", "2025-08-13"), "ru_shetpe": W("ru", "Шетпе", "2026-01-21"),
    "ru_beyneu": W("ru", "Бейнеу", "2026-08-14"),
    "kk_ustyurt": W("kk", "Үстірт қорығы", "2025-06-09"), "kk_tuzbair": W("kk", "Тұзбайыр", "2022-11-02"),
    "kk_bozzhyra": W("kk", "Бозжыра шатқалы", "2025-09-10"), "kk_karaman": W("kk", "Қараман ата жер асты мешіті", "2024-09-16"),
    "kk_shakpak": W("kk", "Шақпақ ата мешіті", "2025-01-17"), "kk_shopan": W("kk", "Шопан ата мешіті", "2025-12-04"),
    "kk_sultan": W("kk", "Сұлтан епе жер асты мешіті", "2026-08-16"), "kk_beket": W("kk", "Маңғыстау жер асты мешіті", "2024-02-08"),
}
S, T = "source", "translated"


def f(src, ru=None, kk=None, en=None, st=None, **extra):
    st = st or {}
    out = {"source": src, "lang_status": {}}
    for lang, txt in (("ru", ru), ("kk", kk), ("en", en)):
        if txt:
            out[lang] = txt
            out["lang_status"][lang] = st.get(lang, T)
    out.update(extra)
    return out


UNESCO_RU = ("В 2026 году на 48-й сессии Комитета всемирного наследия ЮНЕСКО включена в список Всемирного наследия в "
             "составе объекта «Скальные мечети и связанные с ними сакральные объекты Мангистау».")
UNESCO_KK = ("2026 жылы ЮНЕСКО Бүкіләлемдік мұра комитетінің 48-сессиясында «Маңғыстаудың жартастағы мешіттері және "
             "оларға байланысты киелі нысандар» объектісінің құрамында Бүкіләлемдік мұра тізіміне енгізілді.")
UNESCO_EN = ("In 2026, at the 48th session of the UNESCO World Heritage Committee, it was inscribed on the World Heritage List "
             "as part of the property “Rock-cut mosques and associated sacred sites of Mangystau”.")

PLACES = {
    "beket-ata": {"sources": ["weproject", "ru_beket", "kk_beket"], "aliases": ["Бекет ата", "Beket Ata", "Бекет-ата", "Бекетата", "Пір Бекет", "Пир Бекет"], "fields": {
        "description": f("weproject",
            ru="Подземная мечеть Бекет-ата — культово-мемориальный памятник XVII века и одна из главных духовных святынь Казахстана. Мечеть вырублена в скале на плато Устюрт; к ней спускаются по длинной извилистой лестнице. Внутри несколько небольших залов с куполами, в одном похоронен сам Бекет-ата. Рядом бьёт родник.",
            kk="Бекет ата жер асты мешіті — XVII ғасырдың діни-мемориалдық ескерткіші, Қазақстанның басты рухани қасиетті орындарының бірі. Мешіт Үстірт үстіртіндегі жартасқа қашалған, оған ұзын ирелең баспалдақпен түседі. Ішінде күмбезді бірнеше шағын бөлме бар, бірінде Бекет атаның өзі жерленген. Жанында бұлақ бар.",
            en="The underground mosque of Beket-Ata is a 17th-century memorial and religious site and one of Kazakhstan's main spiritual shrines. It is cut into a cliff on the Ustyurt plateau and reached by a long winding staircase. Inside are several small domed rooms; Beket-Ata himself is buried in one of them. A spring flows nearby.",
            st={"ru": S}),
        "rules": f("weproject",
            ru="Правила посещения: головной убор обязателен для всех (женщинам — платок, мужчинам — кепка или капюшон); выходить из помещений мечети принято спиной вперёд; в мечети есть отдельная комната только для женщин; спуск к мечети по крутой лестнице — нужна удобная обувь. Паломники едут по порядку: мавзолей Куйеутам, затем мечеть Шопан-ата, затем Бекет-ата; пропускать эти остановки не принято.",
            kk="Келу ережелері: бас киім барлығына міндетті (әйелдерге — орамал, ер адамдарға — кепка немесе капюшон); мешіт бөлмелерінен арқамен шығу дәстүрі бар; мешітте тек әйелдерге арналған жеке бөлме бар; мешітке тік баспалдақпен түседі — ыңғайлы аяқ киім керек. Зияратшылар ретімен жүреді: Күйеутам кесенесі, одан кейін Шопан ата мешіті, содан соң Бекет ата; бұл аялдамаларды өткізіп жіберу қабылданбаған.",
            en="Visiting rules: a head covering is required for everyone (a headscarf for women, a cap or hood for men); it is customary to leave the mosque rooms walking backwards; there is a separate room for women only; the descent to the mosque is a steep staircase, so wear comfortable shoes. Pilgrims follow a set order: the Kuyeutam mausoleum, then the Shopan-Ata mosque, then Beket-Ata; skipping these stops is not customary.",
            st={"ru": S}, value=["head_covering_required", "exit_backwards", "women_room", "steep_stairs_comfortable_shoes", "route_order_kuyeutam_shopan_beket"]),
        "distance_from_aktau": f("weproject",
            ru="По данным источника, мечеть находится в 280 км от Актау, дорога асфальтированная, путь занимает от четырёх часов. Маршрут: Актау — Жетыбай — Жанаозен (около 150 км), далее через Кызылсай по указателям.",
            kk="Дереккөз бойынша мешіт Ақтаудан 280 км жерде, жол асфальтталған, сапар кемінде төрт сағат алады. Бағыт: Ақтау — Жетібай — Жаңаөзен (шамамен 150 км), әрі қарай Қызылсай арқылы көрсеткіштер бойынша.",
            en="According to the source, the mosque is 280 km from Aktau by an asphalt road and the drive takes at least four hours. Route: Aktau — Zhetybai — Zhanaozen (about 150 km), then via Kyzylsai following the signs.",
            st={"ru": S}, value=280),
        "lodging": f("weproject",
            ru="При мечети есть гостевой дом с отдельными комнатами для ночлега — мужской и женской. Это не гостиница, а место отдыха паломников; угощение к общему дастархану приносят по желанию.",
            kk="Мешіттің жанында түнеуге арналған бөлек бөлмелері (ерлер және әйелдер) бар қонақ үй бар. Бұл қонақүй емес, зияратшылардың демалатын орны; ортақ дастарханға тағамды әркім қалауынша әкеледі.",
            en="There is a guest house at the mosque with separate rooms for the night, one for men and one for women. It is not a hotel but a rest place for pilgrims; bringing food to the shared table is optional.",
            st={"ru": S}),
        "person": f("ru_beket",
            ru="Бекет Мырзагулулы (1750—1813), известный как Бекет-ата и Пир Бекет, — казахский религиозный деятель-суфий, просветитель и батыр, почитаемый как святой (аулие).",
            kk="Бекет Мырзағұлұлы (1750—1813), Бекет ата және Пір Бекет деген атпен белгілі, — қазақтың сопылық дін қайраткері, ағартушы және батыр, әулие ретінде құрметтеледі.",
            en="Beket Myrzagululy (1750–1813), known as Beket-Ata and Pir Beket, was a Kazakh Sufi religious figure, educator and batyr venerated as a saint (auliye).",
            st={"ru": S}),
    }},
    "shopan-ata": {"sources": ["weproject", "ru_shopan", "kk_shopan"], "aliases": ["Шопан ата", "Shopan Ata", "Шопан-ата"], "fields": {
        "description": f("ru_shopan",
            ru="Шопан-ата — культово-мемориальный памятник X—XIX веков в Каракиянском районе: некрополь и подземная мечеть. Находится в 21 км к северу от села Сенек. С 1982 года — памятник истории и культуры республиканского значения. " + UNESCO_RU,
            kk="Шопан ата мешіті мен кешені — республикалық маңызы бар тарих және мәдениет ескерткіштерінің мемлекеттік тізіміне енген тарихи кешен. Сенек ауылынан солтүстікке қарай 21 км жерде орналасқан. " + UNESCO_KK,
            en="Shopan-Ata is a 10th–19th century memorial complex in Karakiya District: a necropolis and an underground mosque, 21 km north of Senek village. A monument of national significance since 1982. " + UNESCO_EN,
            st={"ru": S}),
        "rules": f("weproject",
            ru="По традиции паломник не отправляется к Бекет-ата, не остановившись сначала у Шопан-ата — духовного наставника Бекет-ата. Здесь читают молитву и оставляют пожертвования. Это место поклонения и молитвы, а не обычная достопримечательность.",
            kk="Дәстүр бойынша зияратшы Бекет атаға алдымен оның рухани ұстазы Шопан атаға тоқтамай бармайды. Мұнда дұға оқып, садақа қалдырады. Бұл қарапайым көрікті жер емес, тағзым мен дұға орны.",
            en="By tradition, pilgrims do not go to Beket-Ata without first stopping at Shopan-Ata, Beket-Ata's spiritual teacher. Visitors pray here and leave donations. It is a place of worship and prayer, not an ordinary sight.",
            st={"ru": S}, value=["stop_before_beket", "prayer_and_donation", "place_of_worship"]),
        "heritage": f("ru_shopan", ru=UNESCO_RU, kk=UNESCO_KK, en=UNESCO_EN, st={"ru": S}, value="UNESCO 2026"),
    }},
    "sultan-epe": {"sources": ["ru_sultan", "kk_sultan"], "aliases": ["Султан-упи", "Сұлтан үпі", "Sultan Epe", "Султан эпе"], "fields": {
        "description": f("ru_sultan",
            ru="Султан-эпе (Султан-упи) — культово-мемориальный памятник X—XIX веков в Тупкараганском районе: некрополь и подземная мечеть, в 57 км на северо-восток от Форт-Шевченко. С 1982 года — памятник истории и культуры республиканского значения. " + UNESCO_RU,
            kk="Сұлтан епе қорымы және жер асты мешіті — Маңғыстау облысының тарих және мәдениет ескерткіштері тізіміне енген діни сәулет ескерткіші; Форт-Шевченкодан солтүстік-шығысқа қарай 57 км жерде. " + UNESCO_KK,
            en="Sultan-Epe (Sultan-Upi) is a 10th–19th century memorial complex in Tupkaragan District, a necropolis with an underground mosque 57 km north-east of Fort-Shevchenko. " + UNESCO_EN,
            st={"ru": S}),
        "heritage": f("ru_sultan", ru=UNESCO_RU, kk=UNESCO_KK, en=UNESCO_EN, st={"ru": S}, value="UNESCO 2026"),
    }},
    "masat-ata": {"sources": ["ru_masat"], "aliases": ["Масат ата", "Masat Ata"], "fields": {
        "description": f("ru_masat",
            ru="Масат-ата — памятник религиозной архитектуры и некрополь республиканского значения, в 25 км к югу от посёлка Уштаган. Полуподземная однокамерная мечеть, вход ориентирован на юг; надгробия XIV—XVIII веков (койтасы) с тамгами.",
            kk="Масат ата — республикалық маңызы бар діни сәулет ескерткіші және қорым, Ұштаған кентінен оңтүстікке қарай 25 км. Жартылай жер асты бір бөлмелі мешіт, кіреберісі оңтүстікке қараған; XIV—XVIII ғасырлардың құлпытастары (қойтастар) таңбалары бар.",
            en="Masat-Ata is a religious architecture monument and necropolis of national significance, 25 km south of Ushtagan. A semi-underground single-room mosque with a south-facing entrance; 14th–18th century koytas gravestones bearing tamgas.",
            st={"ru": S}),
    }},
    "karaman-ata": {"sources": ["ru_karaman", "kk_karaman"], "aliases": ["Караман ата", "Қараман ата", "Karaman Ata"], "fields": {
        "description": f("ru_karaman",
            ru="Караман-Ата — один из наиболее ранних погребально-культовых комплексов Мангышлака, в Мангистауском районе. Назван в честь суфия Караман-ата. Памятник истории и культуры республиканского значения.",
            kk="Қараман ата қорымы және жер асты мешіті — Маңғыстау облысының республикалық маңызы бар тарих және мәдениет ескерткіштері тізіміне енген ансамбль, XIII—XIX ғасырлардағы діни сәулеттің бірі.",
            en="Karaman-Ata is one of the earliest burial and worship complexes of Mangyshlak, in Mangystau District, named after the Sufi Karaman-Ata; a monument of national significance.",
            st={"ru": S, "kk": S}),
    }},
    "shakpak-ata": {"sources": ["kk_shakpak", "welcomekz_shakpak"], "aliases": ["Шакпак ата", "Шақпақ ата", "Shakpak Ata"], "fields": {
        "description": f("kk_shakpak",
            kk="Шақпақ ата мешіті — республикалық маңызы бар тарих және мәдениет ескерткіштерінің мемлекеттік тізіміне енген діни сәулет өнері ескерткіші.",
            ru="Мечеть Шакпак-ата — памятник религиозной архитектуры, включённый в государственный список памятников истории и культуры республиканского значения.",
            en="The Shakpak-Ata mosque is a religious architecture monument on the state list of historical and cultural monuments of national significance.",
            st={"kk": S}),
        "rules": f("welcomekz_shakpak",
            en="Visitors are asked to cover their shoulders and knees and not to wear tight-fitting clothes. Silence must be observed inside, especially during prayers. There is no public transport: you get there by an off-road car or with a guided tour.",
            ru="Посетителей просят закрывать плечи и колени и не надевать облегающую одежду. Внутри нужно соблюдать тишину, особенно во время молитвы. Общественного транспорта нет: добраться можно на внедорожнике или с экскурсией.",
            kk="Келушілерден иық пен тізені жабуды және тар киім кимеуді сұрайды. Ішінде, әсіресе намаз кезінде, тыныштық сақтау керек. Қоғамдық көлік жоқ: жол талғамайтын көлікпен немесе экскурсиямен баруға болады.",
            st={"en": S}, value=["cover_shoulders_knees", "no_tight_clothes", "silence_inside", "offroad_or_tour"]),
        "hours": f("welcomekz_shakpak",
            en="According to the source, the mosque is open from 9:00 until sunset; entry is free.",
            ru="По данным источника, мечеть открыта с 9:00 до заката; вход бесплатный.",
            kk="Дереккөз бойынша мешіт 9:00-ден күн батқанға дейін ашық; кіру тегін.",
            st={"en": S}, value="09:00-sunset"),
    }},
    "sherkala": {"sources": ["ru_sherkala"], "aliases": ["Шерқала", "Sherkala", "Шер-Кала", "Львиная крепость"], "fields": {
        "description": f("ru_sherkala",
            ru="Шеркала — одиноко стоящая гора примерно в 94 км на северо-восток от Актау и в 18 км от села Шетпе. Название с персидского — «Львиная крепость». Склоны известняковые и отвесные, в горе много пещер; вокруг — россыпь шарообразных конкреций. Считается местной святыней.",
            kk="Шерқала — Ақтаудан солтүстік-шығысқа қарай шамамен 94 км, Шетпе ауылынан 18 км жердегі жеке тұрған тау. Атауы парсы тілінен — «Арыстан қамалы». Әктас беткейлері тік, тауда көп үңгір бар; айналасында шар тәрізді конкрециялар шашылып жатыр. Жергілікті киелі орын саналады.",
            en="Sherkala is a solitary mountain about 94 km north-east of Aktau and 18 km from Shetpe. The name comes from Persian, “Lion's fortress”. Its limestone slopes are sheer and riddled with caves; spherical concretions lie around it. It is considered a local shrine.",
            st={"ru": S}),
    }},
    "karagiye": {"sources": ["ru_karagiye"], "aliases": ["Карагие", "Батыр", "Қарақия", "Karagiye"], "fields": {
        "description": f("ru_karagiye",
            ru="Карагие (Батыр) — впадина на полуострове Мангышлак примерно в 50 км от Актау; самая глубокая сухая впадина Казахстана (132 м ниже уровня моря).",
            kk="Қарақия ойысы (Батыр) — Маңғыстау түбегіндегі ойыс, Ақтаудан шамамен 50 км; Қазақстандағы ең терең құрғақ ойыс (теңіз деңгейінен 132 м төмен).",
            en="Karagiye (Batyr) is a depression on the Mangyshlak peninsula about 50 km from Aktau, the deepest dry depression in Kazakhstan (132 m below sea level).",
            st={"ru": S}),
        "elevation_source": f("ru_karagiye", ru="Глубина впадины по источнику: 132 м ниже уровня моря.",
                              kk="Дереккөз бойынша ойыстың тереңдігі: теңіз деңгейінен 132 м төмен.",
                              en="Depth according to the source: 132 m below sea level.", st={"ru": S}, value=-132),
    }},
    "torysh": {"sources": ["ru_torysh"], "aliases": ["Долина шаров", "Torysh", "Торыш"], "fields": {
        "description": f("ru_torysh",
            ru="Торыш («Долина шаров») — урочище примерно в 150 км на север от Актау, в 17,5 км на восток от села Таучик. На поверхности лежат шаровидные конкреции диаметром от 10–15 см до 4 м возрастом 40—60 млн лет, образовавшиеся на дне древнего океана Тетис.",
            kk="Торыш («Шарлар алқабы») — Ақтаудан солтүстікке қарай шамамен 150 км, Таушық ауылынан шығысқа қарай 17,5 км жердегі шатқал. Бетінде диаметрі 10–15 см-ден 4 м-ге дейінгі, жасы 40—60 млн жыл шар тәрізді конкрециялар жатыр.",
            en="Torysh (“Valley of Balls”) is a tract about 150 km north of Aktau and 17.5 km east of Taushyk village, with spherical concretions from 10–15 cm up to 4 m across, 40–60 million years old, formed on the floor of the ancient Tethys Ocean.",
            st={"ru": S}),
    }},
    "bozzhyra": {"sources": ["kk_bozzhyra"], "aliases": ["Бозжира", "Боджира", "Bozzhyra", "Bozjyra", "Бозжыра шатқалы"], "fields": {
        "description": f("kk_bozzhyra",
            kk="Бозжыра шатқалы — Ақтау қаласынан 300 км жерде орналасқан табиғи нысан.",
            ru="Урочище Бозжыра — природный объект примерно в 300 км от Актау (по данным источника).",
            en="The Bozzhyra canyon is a natural site about 300 km from Aktau (per the source).",
            st={"kk": S}),
    }},
    "tuzbair": {"sources": ["kk_tuzbair"], "aliases": ["Тұзбайыр", "Tuzbair", "сор Тузбаир"], "fields": {
        "description": f("kk_tuzbair",
            kk="Тұзбайыр — Ақтау жотасының Батыс Үстіртпен шектесетін тұсындағы тұзды көл.",
            ru="Тузбаир — солёное озеро (сор) там, где хребет Актау граничит с Западным Устюртом.",
            en="Tuzbair is a salt lake (sor) where the Aktau ridge meets the Western Ustyurt.",
            st={"kk": S}),
    }},
    "ustyurt-reserve": {"sources": ["ru_ustyurt", "kk_ustyurt"], "aliases": ["Үстірт қорығы", "Устюртский заповедник", "Ustyurt reserve"], "fields": {
        "description": f("kk_ustyurt",
            kk="Үстірт мемлекеттік табиғи қорығы — 1984 жылы құрылған; Маңғыстау облысының Қарақия ауданындағы аумағы 223,3 мың га.",
            ru="Устюртский государственный природный заповедник находится в Каракиянском районе Мангистауской области; создан в 1984 году, площадь 223,3 тыс. га.",
            en="The Ustyurt State Nature Reserve is in Karakiya District of Mangystau Region; founded in 1984, area 223.3 thousand ha.",
            st={"kk": S, "ru": S}),
    }},
    "fort-shevchenko": {"sources": ["ru_fort"], "fields": {
        "description": f("ru_fort",
            ru="Форт-Шевченко — город на полуострове Мангышлак (мыс Тюб-Караган), административный центр Тупкараганского района; рядом порт Баутино.",
            kk="Форт-Шевченко — Маңғыстау түбегіндегі (Түпқараған мүйісі) қала, Түпқараған ауданының әкімшілік орталығы; жанында Баутино порты бар.",
            en="Fort-Shevchenko is a town on the Mangyshlak peninsula (Cape Tyub-Karagan), the centre of Tupkaragan District; the port of Bautino is nearby.",
            st={"ru": S}),
    }},
    "aktau": {"sources": ["ru_aktau"], "aliases": ["Ақтау", "Aqtau", "Шевченко"], "fields": {
        "description": f("ru_aktau",
            ru="Актау (с 1964 по 1991 год — Шевченко) — портовый город на берегу Каспийского моря, областной центр Мангистауской области.",
            kk="Ақтау (1964—1991 жылдары — Шевченко) — Каспий теңізі жағалауындағы порт қала, Маңғыстау облысының орталығы.",
            en="Aktau (named Shevchenko in 1964–1991) is a port city on the Caspian Sea and the centre of Mangystau Region.",
            st={"ru": S}),
    }},
    "zhetybai": {"sources": ["ru_zhetybai"], "aliases": ["Жетібай", "Zhetibay"], "fields": {
        "description": f("ru_zhetybai",
            ru="Жетыбай — село в Каракиянском районе, связано с нефтегазовым месторождением Жетыбай. Постоянных водотоков и водоёмов нет; климат резко континентальный, крайне засушливый.",
            kk="Жетібай — Қарақия ауданындағы ауыл, Жетібай мұнай-газ кен орнымен байланысты. Тұрақты су ағындары мен су қоймалары жоқ; климаты күрт континенттік, өте құрғақ.",
            en="Zhetybai is a village in Karakiya District linked to the Zhetybai oil and gas field. There are no permanent streams or ponds; the climate is sharply continental and extremely arid.",
            st={"ru": S}),
    }},
    "kuryk": {"sources": ["ru_kuryk"], "fields": {"description": f("ru_kuryk",
        ru="Курык (до 1993 года — Ералиев) — село на берегу Каспийского моря, административный центр Каракиянского района.",
        kk="Құрық (1993 жылға дейін — Ералиев) — Каспий жағасындағы ауыл, Қарақия ауданының орталығы.",
        en="Kuryk (Yeraliyev until 1993) is a village on the Caspian coast, the centre of Karakiya District.", st={"ru": S})}},
    "shetpe": {"sources": ["ru_shetpe"], "fields": {"description": f("ru_shetpe",
        ru="Шетпе — село, административный центр Мангистауского района.",
        kk="Шетпе — ауыл, Маңғыстау ауданының әкімшілік орталығы.",
        en="Shetpe is a village, the administrative centre of Mangystau District.", st={"ru": S})}},
    "beyneu": {"sources": ["ru_beyneu"], "fields": {"description": f("ru_beyneu",
        ru="Бейнеу — село, административный центр Бейнеуского района; по данным на 2017 год — самое большое по населению село Казахстана (свыше 50 000 человек).",
        kk="Бейнеу — ауыл, Бейнеу ауданының әкімшілік орталығы; 2017 жылғы деректер бойынша халқы ең көп ауыл (50 000-нан астам).",
        en="Beyneu is a village, the centre of Beyneu District; as of 2017 the most populous village in Kazakhstan (over 50,000 people).", st={"ru": S})}},
    "kaidak": {"sources": ["ru_kaidak"], "aliases": ["Қайдақ", "сор Кайдак"], "fields": {"description": f("ru_kaidak",
        ru="Кайдак — бывший мелководный залив Каспийского моря длиной около 135—160 км, ограничивающий с востока полуостров Бузачи; дно на 28—34 м ниже уровня Каспия.",
        kk="Қайдақ — Каспийдің бұрынғы таяз шығанағы, ұзындығы шамамен 135—160 км, Бозащы түбегін шығыстан шектейді.",
        en="Kaidak is a former shallow Caspian bay about 135–160 km long that bounds the Buzachi peninsula on the east; its floor lies 28–34 m below the Caspian level.", st={"ru": S})}},
    "dead-kultuk": {"sources": ["ru_kultuk"], "aliases": ["Өлі қолтық", "Мертвый Култук"], "fields": {"description": f("ru_kultuk",
        ru="Мёртвый Култук — залив у северо-восточного берега Каспия, частично периодически пересыхающий и превращающийся в сор (солончак).",
        kk="Өлі қолтық — Каспийдің солтүстік-шығыс жағалауындағы шығанақ, мезгіл-мезгіл ішінара кеуіп, сорға айналады.",
        en="Dead Kultuk is a bay on the north-eastern Caspian shore that periodically dries out in part and turns into a sor (salt flat).", st={"ru": S})}},
}

EMERGENCY_RU = ("Единый номер вызова экстренных служб — 112 (противопожарная служба, полиция, скорая медицинская помощь). "
                "Пожарная служба — 101.")
EXTRA = {
    "emergency-kz": {
        "names": {"ru": ["Экстренные службы Казахстана"], "kk": ["Қазақстанның шұғыл қызметтері"], "en": ["Kazakhstan emergency services"]},
        "aliases": ["112", "101", "скорая", "полиция", "МЧС", "ТЖМ", "emergency", "жедел жәрдем"],
        "coordinates": [51.1695, 43.6355], "type": "emergency_service", "osm_kind": None,
        "sources": ["mchs112"], "confidence": "high",
        "fields": {
            "contacts": f("mchs112", ru=EMERGENCY_RU,
                          kk="Шұғыл қызметтерді шақырудың бірыңғай нөмірі — 112 (өрт сөндіру қызметі, полиция, жедел медициналық жәрдем). Өрт сөндіру қызметі — 101.",
                          en="The single emergency number is 112 (fire service, police, ambulance). Fire service: 101.",
                          st={"ru": S}, value={"112": "единый номер: пожарные, полиция, скорая", "101": "противопожарная служба"}),
        },
    },
}


def main():
    out = {"sources": SOURCES, "places": PLACES, "extra_records": EXTRA}
    (ROOT / "data" / "raw" / "enrichments.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
