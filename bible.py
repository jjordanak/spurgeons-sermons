"""The 66 books (USFM codes, as used by the source edition), with chapter counts and short names."""
BOOKS = [
    ("GEN", "Genesis", "Gen", 50), ("EXO", "Exodus", "Exod", 40), ("LEV", "Leviticus", "Lev", 27),
    ("NUM", "Numbers", "Num", 36), ("DEU", "Deuteronomy", "Deut", 34), ("JOS", "Joshua", "Josh", 24),
    ("JDG", "Judges", "Judg", 21), ("RUT", "Ruth", "Ruth", 4), ("1SA", "1 Samuel", "1 Sam", 31),
    ("2SA", "2 Samuel", "2 Sam", 24), ("1KI", "1 Kings", "1 Kgs", 22), ("2KI", "2 Kings", "2 Kgs", 25),
    ("1CH", "1 Chronicles", "1 Chr", 29), ("2CH", "2 Chronicles", "2 Chr", 36), ("EZR", "Ezra", "Ezra", 10),
    ("NEH", "Nehemiah", "Neh", 13), ("EST", "Esther", "Esth", 10), ("JOB", "Job", "Job", 42),
    ("PSA", "Psalms", "Ps", 150), ("PRO", "Proverbs", "Prov", 31), ("ECC", "Ecclesiastes", "Eccl", 12),
    ("SNG", "Song of Solomon", "Song", 8), ("ISA", "Isaiah", "Isa", 66), ("JER", "Jeremiah", "Jer", 52),
    ("LAM", "Lamentations", "Lam", 5), ("EZK", "Ezekiel", "Ezek", 48), ("DAN", "Daniel", "Dan", 12),
    ("HOS", "Hosea", "Hos", 14), ("JOL", "Joel", "Joel", 3), ("AMO", "Amos", "Amos", 9),
    ("OBA", "Obadiah", "Obad", 1), ("JON", "Jonah", "Jonah", 4), ("MIC", "Micah", "Mic", 7),
    ("NAM", "Nahum", "Nah", 3), ("HAB", "Habakkuk", "Hab", 3), ("ZEP", "Zephaniah", "Zeph", 3),
    ("HAG", "Haggai", "Hag", 2), ("ZEC", "Zechariah", "Zech", 14), ("MAL", "Malachi", "Mal", 4),
    ("MAT", "Matthew", "Matt", 28), ("MRK", "Mark", "Mark", 16), ("LUK", "Luke", "Luke", 24),
    ("JHN", "John", "John", 21), ("ACT", "Acts", "Acts", 28), ("ROM", "Romans", "Rom", 16),
    ("1CO", "1 Corinthians", "1 Cor", 16), ("2CO", "2 Corinthians", "2 Cor", 13), ("GAL", "Galatians", "Gal", 6),
    ("EPH", "Ephesians", "Eph", 6), ("PHP", "Philippians", "Phil", 4), ("COL", "Colossians", "Col", 4),
    ("1TH", "1 Thessalonians", "1 Thess", 5), ("2TH", "2 Thessalonians", "2 Thess", 3),
    ("1TI", "1 Timothy", "1 Tim", 6), ("2TI", "2 Timothy", "2 Tim", 4), ("TIT", "Titus", "Titus", 3),
    ("PHM", "Philemon", "Phlm", 1), ("HEB", "Hebrews", "Heb", 13), ("JAS", "James", "Jas", 5),
    ("1PE", "1 Peter", "1 Pet", 5), ("2PE", "2 Peter", "2 Pet", 3), ("1JN", "1 John", "1 John", 5),
    ("2JN", "2 John", "2 John", 1), ("3JN", "3 John", "3 John", 1), ("JUD", "Jude", "Jude", 1),
    ("REV", "Revelation", "Rev", 22),
]
BY_ID = {b[0]: b for b in BOOKS}
ORDER = {b[0]: i for i, b in enumerate(BOOKS)}

# names and common abbreviations -> book id, for parsing references written by the AI study guides
_ALIASES = {}
for _id, _name, _short, _ in BOOKS:
    for a in {_name, _short, _name.replace(" ", ""), _short.replace(" ", "")}:
        _ALIASES[a.lower()] = _id
for a, _id in {
    "psalm": "PSA", "ps": "PSA", "pss": "PSA", "song of songs": "SNG", "canticles": "SNG", "song": "SNG",
    "ecclesiastes": "ECC", "qoheleth": "ECC", "revelations": "REV", "apocalypse": "REV",
    "1 kings": "1KI", "2 kings": "2KI", "first kings": "1KI", "second kings": "2KI", "i kings": "1KI",
    "philippians": "PHP", "philemon": "PHM", "jude": "JUD", "judges": "JDG", "john": "JHN",
    "1 john": "1JN", "2 john": "2JN", "3 john": "3JN", "mark": "MRK", "ezekiel": "EZK", "joel": "JOL",
    "nahum": "NAM", "song of solomon": "SNG", "deut": "DEU", "exod": "EXO", "matt": "MAT", "phil": "PHP",
}.items():
    _ALIASES[a] = _id

import re as _re

_REF_RE = _re.compile(
    r"^\s*((?:[1-3]|I{1,3})?\s*[A-Za-z][A-Za-z .]*?)\s+(\d{1,3})(?::(\d{1,3})(?:\s*[-–]\s*(?:(\d{1,3}):)?(\d{1,3}))?)?\s*$")


def parse_ref(s):
    """'Romans 8:28' -> ('ROM', 8, 28, 28); 'Psalm 23' -> ('PSA', 23, None, None);
    'John 3:16-18' -> ('JHN', 3, 16, 18); returns None if it can't be parsed."""
    s = s.replace("–", "-").strip().rstrip(".")
    m = _REF_RE.match(s)
    if not m:
        return None
    name = m.group(1).strip().rstrip(".").lower()
    name = _re.sub(r"^iii\s*", "3 ", _re.sub(r"^ii\s*", "2 ", _re.sub(r"^i\s+", "1 ", name)))
    name = _re.sub(r"^([1-3])(?=[a-z])", r"\1 ", name)
    bid = _ALIASES.get(name) or _ALIASES.get(name.replace(" ", ""))
    if not bid:
        return None
    ch = int(m.group(2))
    if ch < 1 or ch > BY_ID[bid][3]:
        return None
    vs = int(m.group(3)) if m.group(3) else None
    ve = int(m.group(5)) if m.group(5) else vs
    if m.group(4):                      # cross-chapter range: keep the first chapter only
        ve = None
    return bid, ch, vs, ve


def fmt_ref(bid, ch, vs=None, ve=None):
    name = BY_ID[bid][1]
    if bid == "PSA":
        name = "Psalm"
    if BY_ID[bid][3] == 1 and vs:
        return f"{name} {vs}" + (f"-{ve}" if ve and ve != vs else "")
    if not vs:
        return f"{name} {ch}"
    return f"{name} {ch}:{vs}" + (f"-{ve}" if ve and ve != vs else "")
