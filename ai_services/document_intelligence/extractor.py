"""Extraction des champs d'un dossier de sinistre à partir du texte brut.

Approche : règles (regex + dictionnaires) -> rapide, gratuit, explicable.
Le LLM (llm.py) n'intervient qu'en secours pour les champs manquants.

Astuce technique : on travaille sur une version « pliée » du texte (minuscules, sans
accents) qui a EXACTEMENT la même longueur que le texte nettoyé. Les positions trouvées
dans l'une servent donc à découper l'autre.
"""
import re
import unicodedata
from datetime import date

# --------------------------------------------------------------------------- utilitaires
def clean_text(text):
    text = unicodedata.normalize("NFC", text or "")
    text = text.replace("\xa0", " ").replace("\u202f", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def fold(text):
    """minuscules + sans accents, longueur identique à `text` (NFC)."""
    out = []
    for ch in text:
        base = unicodedata.normalize("NFD", ch)[0]
        out.append(base.lower() if len(base.lower()) == 1 else base)
    return "".join(out).replace("’", "'").replace("`", "'")


MONTHS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_MONTH_RE = "|".join(MONTHS)

DATE_PATTERNS = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("num", re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\b")),
    ("txt", re.compile(rf"\b(\d{{1,2}})(?:er)?\s+({_MONTH_RE})\s+(\d{{4}})\b")),
]


def find_dates(folded):
    found = []
    for kind, pattern in DATE_PATTERNS:
        for m in pattern.finditer(folded):
            try:
                if kind == "iso":
                    d = date(int(m[1]), int(m[2]), int(m[3]))
                elif kind == "num":
                    d = date(int(m[3]), int(m[2]), int(m[1]))
                else:
                    d = date(int(m[3]), MONTHS[m[2]], int(m[1]))
            except ValueError:
                continue
            found.append((d, m.start(), m.end()))
    found.sort(key=lambda item: item[1])
    return found


# --------------------------------------------------------------------------- date
_POS = re.compile(
    r"accident|sinistre|survenu|collision|\bdeclare\b|constat|evenement|incident|"
    r"date of loss|date of accident"
)
_NEG = re.compile(
    r"naissance|\bnee? le\b|permis|delivr|validit|expire|echeance|\beffet\b|souscri|"
    r"fait le|fait a|signature|signe|imprime|edite|date de declaration"
)


def _date_score(folded, start):
    line_start = folded.rfind("\n", 0, start) + 1
    window = folded[max(line_start, start - 70):start]
    pos, neg = bool(_POS.search(window)), bool(_NEG.search(window))
    if not pos and not neg:  # libellé sur la ligne précédente ?
        window = folded[max(0, start - 70):start]
        pos, neg = bool(_POS.search(window)), bool(_NEG.search(window))
    return (2 if pos else 0) - (3 if neg else 0)


def extract_date(folded):
    best, best_score = None, None
    for d, start, _ in find_dates(folded):
        score = _date_score(folded, start)
        if best_score is None or score > best_score:
            best, best_score = d, score
    if best is None or best_score < 0:
        return None
    return best.isoformat()


# --------------------------------------------------------------------------- lieu
CITIES = [
    "Casablanca", "Rabat", "Marrakech", "Fès", "Tanger", "Agadir", "Meknès", "Oujda",
    "Kénitra", "Tétouan", "Safi", "Mohammedia", "El Jadida", "Nador", "Béni Mellal",
    "Taza", "Khouribga", "Settat", "Berrechid", "Salé", "Témara", "Laâyoune", "Dakhla",
    "Ouarzazate", "Essaouira", "Errachidia", "Larache", "Khémisset", "Guelmim",
    "Taroudant", "Al Hoceima", "Ifrane", "Benguerir", "Dar Bouazza", "Skhirat",
    "Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Lille", "Nantes", "Nice",
    "Strasbourg", "Rennes", "Montpellier", "Grenoble",
]
_CITY_BY_FOLD = {fold(c): c for c in CITIES}

_LOC_LABEL = re.compile(
    r"^[ \t]*(?:lieu(?: (?:de l'(?:accident|evenement|sinistre|incident)|du (?:sinistre|accident)))?"
    r"|localisation|endroit|ville|adresse de l'accident|location|place of accident)"
    r"[ \t]*[:\-][ \t]*(.+?)[ \t]*$",
    re.M,
)
_ACC_WORDS = re.compile(r"accident|sinistre|collision|choc|accrochage|survenu|declare|heurt")
_STOP_AFTER_A = {
    "monsieur", "madame", "mme", "mr", "mlle", "l", "la", "le", "les", "notre", "votre",
    "partir", "savoir", "titre", "compter", "cet", "cette", "ce", "son", "sa",
}
_GENERIC_LOC = re.compile(
    r"\bà\s+((?:[A-ZÀ-ÖØ-Þ][\w'’\-]+)"
    r"(?:\s+(?:(?:el|al|de|du|la|le|des|ben|ait|aït|sidi)\s+)?[A-ZÀ-ÖØ-Þ][\w'’\-]+){0,2})"
)


def _city_in(folded_value):
    for key, name in _CITY_BY_FOLD.items():
        if re.search(rf"\b{re.escape(key)}\b", folded_value):
            return name
    return None


def extract_location(text, folded):
    m = _LOC_LABEL.search(folded)  # 1) champ « Lieu : ... »
    if m:
        value = text[m.start(1):m.end(1)].strip(" .;,")
        if value:
            return _city_in(fold(value)) or value[:100]

    best, best_score, best_pos = None, 1, None  # 2) ville connue près d'un mot « accident »
    for key, name in _CITY_BY_FOLD.items():
        for cm in re.finditer(rf"\b{re.escape(key)}\b", folded):
            score = 2 if folded[max(0, cm.start() - 3):cm.start()].endswith("a ") else 0
            if _ACC_WORDS.search(folded[max(0, cm.start() - 150):cm.start()]):
                score += 2
            if score > best_score or (score == best_score and best_pos is not None and cm.start() < best_pos):
                best, best_score, best_pos = name, score, cm.start()
    if best:
        return best

    for gm in _GENERIC_LOC.finditer(text):  # 3) « à Xxxx » générique
        first = fold(gm.group(1).split()[0]).split("'")[0]
        if first not in _STOP_AFTER_A:
            return gm.group(1).strip()
    return None


# --------------------------------------------------------------------------- type d'accident
_TYPE_PATTERNS = {
    "collision": re.compile(
        r"\b(?:collision\w*|accrochage|accroche\w*|heurt\w*|percut\w*|tamponn\w*|carambolage|"
        r"telescop\w*|derapage|sortie de route)\b|(?<!pare-)(?<!pare )\bchoc\b"
    ),
    "theft": re.compile(r"\b(?:vol|vole[es]?|voleur\w*|cambriol\w*|effraction|theft|stolen)\b"),
    "fire": re.compile(r"\b(?:incendie|brule\w*|flammes|fire)\b"),
    "glass_breakage": re.compile(r"bris de glace|glass breakage"),
    "natural_event": re.compile(
        r"\b(?:inondation|grele|tempete|tremblement de terre|catastrophe naturelle|flood|hail)\b"
    ),
    "vandalism": re.compile(
        r"\b(?:vandalis\w*|acte de malveillance|degradation volontaire|raye volontairement)\b"
    ),
}
_TYPE_LABEL = re.compile(
    r"^[ \t]*(?:type|nature)\s+(?:du\s+|de\s+l')?(?:sinistre|accident|evenement|incident)\s*[:\-]\s*(.+)$",
    re.M,
)


def _earliest_type(folded):
    best, best_pos = None, None
    for name, pattern in _TYPE_PATTERNS.items():
        m = pattern.search(folded)
        if m and (best_pos is None or m.start() < best_pos):
            best, best_pos = name, m.start()
    return best


def extract_accident_type(folded):
    m = _TYPE_LABEL.search(folded)
    if m:
        found = _earliest_type(m.group(1))
        if found:
            return found
    return _earliest_type(folded)


# --------------------------------------------------------------------------- zones endommagées
_SIDE = r"(gauche|droite|droit|left|right)"
_POSN = r"(avant|arriere|front|rear)"
_SIDE_MAP = {"gauche": "left", "left": "left", "droite": "right", "droit": "right", "right": "right"}
_POS_MAP = {"avant": "front", "front": "front", "arriere": "rear", "rear": "rear"}


def _sided_patterns():
    for kind, nouns in (("door", r"(?:porte|portiere|door)s?"), ("fender", r"(?:aile|garde[\s\-]?boue|fender)s?")):
        yield kind, re.compile(rf"\b{nouns}\s+{_POSN}\s+{_SIDE}\b"), ("pos", "side")
        yield kind, re.compile(rf"\b{nouns}\s+{_SIDE}\s+{_POSN}\b"), ("side", "pos")
        yield kind, re.compile(rf"\b{nouns}\s+{_SIDE}\b"), ("side",)


_SIMPLE_ZONES = [
    ("front_bumper", r"pare[\s\-]?chocs?\s+(?:avant|front)|bumper avant|front bumper"),
    ("rear_bumper", r"pare[\s\-]?chocs?\s+(?:arriere|rear)|bumper arriere|rear bumper"),
    ("bumper", r"pare[\s\-]?chocs?|\bbumper\b"),
    ("hood", r"\bcapot\b|\bhood\b"),
    ("trunk", r"\bcoffre\b|\bhayon\b|\btrunk\b"),
    ("windshield", r"pare[\s\-]?brise|windshield"),
    ("rear_window", r"lunette arriere|vitre arriere|rear window"),
    ("headlight", r"\bphares?\b|\bheadlights?\b|\bfeux? avant\b|optique avant"),
    ("taillight", r"\bfeux? arriere\b|\btaillights?\b"),
    ("mirror", r"retroviseurs?|\bmirror\b"),
    ("roof", r"\btoit\b|\broof\b"),
    ("wheel", r"\broues?\b|\bjantes?\b|\bpneus?\b|\bwheel\b"),
    ("window", r"\bvitres?\b"),
]


def extract_damages(folded):
    work, hits = folded, []

    def consume(m, value):
        nonlocal work
        hits.append((m.start(), value))
        work = work[:m.start()] + " " * (m.end() - m.start()) + work[m.end():]

    for kind, pattern, order in _sided_patterns():
        for m in list(pattern.finditer(work)):
            parts = dict(zip(order, m.groups()))
            side = _SIDE_MAP[parts["side"]]
            pos = _POS_MAP.get(parts.get("pos", ""), "")
            consume(m, "_".join(p for p in (side, pos, kind) if p))
    for value, regex in _SIMPLE_ZONES:
        for m in list(re.finditer(regex, work)):
            consume(m, value)

    ordered = []
    for _, value in sorted(hits):
        if value not in ordered:
            ordered.append(value)
    return ordered


# --------------------------------------------------------------------------- contrat / véhicule
_POLICY_VALUE = r"((?=[a-z0-9\-/]*\d)[a-z0-9][a-z0-9\-/]{4,24})"
_POLICY_PATTERNS = [
    re.compile(rf"n°?\s*(?:de\s+)?(?:police|contrat)(?:\s+d'assurance)?\s*[:\-]?\s*{_POLICY_VALUE}"),
    re.compile(rf"\b(?:police|contrat|policy)\s*(?:d'assurance\s*)?(?:n°|no\.?|num(?:ero)?\.?|number|#)\s*[:\-]?\s*{_POLICY_VALUE}"),
    re.compile(rf"\b(?:police|policy)\s*[:\-]\s*{_POLICY_VALUE}"),

]
_PLATE_LABEL = re.compile(r"immatriculation|plaque|matricule|registration|plate")
_PLATE_MA = re.compile(r"(\d{1,5})\s*[-|/ ]\s*([A-Za-z\u0621-\u064A])\s*[-|/ ]\s*(\d{1,2})\b")
_PLATE_FR = re.compile(r"\b([A-Za-z]{2})[- ]?(\d{3})[- ]?([A-Za-z]{2})\b")


def extract_policy_number(text, folded):
    for pattern in _POLICY_PATTERNS:
        m = pattern.search(folded)
        if m:
            return text[m.start(1):m.end(1)].upper()
    return None


def extract_plate(text, folded):
    m = _PLATE_LABEL.search(folded)
    if not m:
        return None
    chunk = text[m.end():m.end() + 40]
    ma = _PLATE_MA.search(chunk)
    if ma:
        return f"{ma[1]}-{ma[2].upper()}-{ma[3]}"
    fr = _PLATE_FR.search(chunk)
    if fr:
        return f"{fr[1]}-{fr[2]}-{fr[3]}".upper()
    return None


# --------------------------------------------------------------------------- point d'entrée
def extract_fields(raw_text):
    text = clean_text(raw_text)
    folded = fold(text)
    damages = extract_damages(folded)
    return {
        "accident_date": extract_date(folded),
        "location": extract_location(text, folded),
        "accident_type": extract_accident_type(folded),
        "declared_damage": damages[0] if damages else None,
        "declared_damages": damages,
        "policy_number": extract_policy_number(text, folded),
        "vehicle_plate": extract_plate(text, folded),
    }
