"""Turn the source edition's page-broken sermon text into clean, readable paragraphs.

The source text (Spurgeon Gems PDFs via the spurgeon-json edition) has a blank line at every printed page
break but no real paragraph breaks, so this module:
  * rejoins the page chunks into one stream,
  * splits off the printed heading and the text (scripture) line,
  * cuts the closing material into its own sections (Scripture read, hymns, exposition, letters, notes),
  * rebuilds paragraphs at sentence boundaries, starting new ones at the sermon's divisions (I., II., ...)
    and at natural turns in the argument,
  * restores the opening word that the printed volumes set in capitals ("IT has been said").

The result is written as a small plain-text format (see write_text / read_text).
"""
import re

# ------------------------------------------------------------------------------------------------
# closing sections
# ------------------------------------------------------------------------------------------------
SECTION_RES = [
    ("reading", r"PORTIONS? OF SCRIPTURE READ BEFORE (?:THE )?SERMONS?"),
    ("hymns", r"HYMNS? FROM [“\"]?OUR OWN HYMN[- ]BOOK[”\"]?"),
    ("exposition", r"EXPOSITIONS? BY (?:C\. ?H\. SPURGEON|MR\. SPURGEON|THE REV\. C\. ?H\. SPURGEON)"),
    ("letter", r"(?:A )?LETTER FROM (?:MR\. |C\. ?H\. |THE REV\. C\. ?H\. )?SPURGEON"),
    ("update", r"MR\. SPURGEON UPDATE:?"),
    ("end", r"END OF VOLUME\s*\d*\.?"),
]
SECTION_RE = re.compile("|".join(f"(?P<{k}>{p})" for k, p in SECTION_RES))
SECTION_TITLES = {
    "reading": "Scripture read before the sermon",
    "hymns": "Hymns from Our Own Hymn Book",
    "exposition": "Exposition by C. H. Spurgeon",
    "letter": "Letter from Mr. Spurgeon",
    "update": "News of Mr. Spurgeon",
}

ROMAN = r"(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII)"
KEEP_CAPS = {"I", "GOD", "LORD", "CHRIST", "JESUS", "HOLY", "SPIRIT", "O", "OH"}

# words that very often open a new paragraph in Spurgeon's printed sermons
TURN_WORDS = (
    "But", "Now", "Again", "Yet", "Beloved", "Brothers", "Brethren", "Dear", "My", "O", "Oh", "Remember",
    "Note", "Observe", "Mark", "Notice", "Let", "I", "Come", "Here", "There", "Then", "Once", "Besides",
    "Moreover", "Furthermore", "Further", "Still", "Well", "So", "And", "Next", "Lastly", "Finally", "Thus",
    "Think", "Take", "See", "Look", "Secondly", "Thirdly", "Fourthly", "Fifthly", "First", "In", "To",
    "Sinner", "Christian", "Believer", "Friends", "Ah", "Alas", "What", "Is", "Do", "Have", "Are", "Will",
    "Can", "Should", "Why", "How", "When", "This", "The", "Our", "We", "You",
)
STRONG_TURN = (
    "Secondly", "Thirdly", "Fourthly", "Fifthly", "Lastly", "Finally", "In the first place",
    "In the second place", "In the third place", "In the next place", "In the last place", "Once more",
    "And now", "Now, secondly", "Now, thirdly", "Now, lastly", "Now, in the", "But now", "Now, then",
    "Beloved", "Brothers and Sisters", "Brethren", "Dear Friends", "Dear friends", "My dear", "My Brothers",
    "Now, beloved", "Now, my", "And, lastly", "And, finally", "Further", "Furthermore", "Moreover",
    "Again", "Besides", "Next", "Note", "Observe", "Notice", "Mark", "Remember", "Sinner", "O sinner",
    "Come, then", "Come now", "Let us", "Let me", "I want", "I would", "Here", "There is", "Then",
)

ABBREV = re.compile(r"(?:\b(?:Mr|Mrs|Dr|St|Rev|No|Nos|Vol|vs|viz|ch|Ch|ver|vv|Messrs|Esq|Jr|Sr|Mt|Ps|Gen|Ex|Deut|Rom|Cor|Gal|Eph|Phil|Col|Thess|Tim|Heb|Pet|Rev|Matt|Isa|Jer|Ezek|Dan|cf|etc|e\.g|i\.e)|\b[A-Z])\.$")


def _join_pages(text):
    """Rejoin page chunks. A blank line in the source is a page break, almost never a paragraph break."""
    chunks = [c.strip() for c in text.split("\n\n") if c.strip()]
    out = ""
    for c in chunks:
        c = re.sub(r"\s*\n\s*", " ", c)
        if not out:
            out = c
        elif re.search(r"[a-z]-$", out) and c[:1].islower():
            out = out + c                      # a word hyphenated across the page break
        else:
            out = out + " " + c
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"—\s+(?=[a-z])", "—", out)    # "tonight— and" -> "tonight—and"
    return out.strip()


def _split_heading(stream, scripture, ref_only=False):
    """Return (heading, text_line, body). heading = printed title/number/delivery line;
    text_line = the scripture quotation with its reference."""
    head_zone = stream[:3000]
    end = -1
    if scripture:
        sc = scripture.strip().rstrip(".")
        cv = re.search(r"(\d+)\s*:\s*(\d+)(?:\s*[-–]\s*(\d+))?", sc)
        if cv:
            pat = r"(?:[1-3]\s?)?[A-Z][A-Za-z]+\.?\s+" + cv.group(1) + r"\s*:\s*" + cv.group(2)
            if cv.group(3):
                pat += r"\s*[-–]\s*" + cv.group(3)
            pat += r"(?:\s*[-–,]\s*\d+)*\.?\)?"
        else:
            pat = re.escape(sc).replace(r"\ ", r"\s*") + r"\.?\)?"
        m = re.search(pat, head_zone)
        if m:
            end = m.end()
    if end < 0 and ref_only:
        return None, None, None
    if end < 0:
        # fallback: the first opening quotation mark after the delivery line, to the reference after it
        m = re.search(r"\d{4}\.\s*", head_zone) or re.search(r"(?:NEWINGTON|SOUTHWARK|TABERNACLE|CHAPEL|HALL)\.?\s*", head_zone)
        start = m.end() if m else 0
        m2 = re.search(r"“[^”]{5,1500}”\s*[^.“]{0,60}?\d+\s*:\s*\d+[-–\d, ]*\.?", head_zone[start:])
        if m2:
            end = start + m2.end()
    if end < 0:
        # last resort: body starts at the first capitalized drop-cap word followed by lowercase text
        m = re.search(r"(?<=[.”] )(?=(?:[A-Z]{2,}|I|A) [a-z])", head_zone[40:])
        end = 40 + m.start() if m else 0
    head, body = stream[:end].strip(), stream[end:].strip()
    # the text line is the last quotation in the heading zone
    q = head.rfind("“")
    if q < 0:
        mq = re.search(r"(?:\d{4}|NEWINGTON|SOUTHWARK)\.\s+(?=[^.]*[a-z])", head)
        q = mq.end() if mq else -1
    heading, text_line = (head[:q].strip(), head[q:].strip()) if q > 0 else (head, "")
    return heading, text_line, body


_PROMO_WORDS = {"the", "entire", "sermon", "sermons", "both", "all", "free", "of", "charge", "at", "three", "these", "four",
                "63", "volumes", "two", "them", "each", "this", "http", "www", "spurgeongems", "org"}
_REAL_SER = ("sermon", "serv", "serious", "series", "serene", "serpent", "sere", "serf", "sergeant")


def _fix_see_refs(s):
    """The source cut its promo text ('Read/download the entire sermon, free of charge, at ...') out of the
    bracketed cross-references, leaving them unclosed and damaged:
      '[See #1026, Volume 17— JOY BORN AT BETHLEHEM—by the grace of God, for all 63 volumes of C. H. Spurgeon serthen'
    Rebuild them as '[See No. 1026, “Joy Born at Bethlehem.”] then'."""
    out, pos = [], 0
    for m in re.finditer(r"\[See (?:Sermons? )?(?=(?:No\.\s?|#)\s?\d)", s):
        if m.start() < pos:
            continue
        seg = s[m.end():m.end() + 500]
        pm = re.search(r"—\s*(?:Read/download|by the grace of God, for all 63)", seg)
        close = seg.find("]")
        if not pm or 0 <= close < pm.start():
            continue
        refs = []
        for num, title in re.findall(r"(?:No\.\s?|#)\s?(\d+[A-Z]?)(?:,\s*(?:Volume|Vol\.)\s*\d+)?\s*—?\s*(.*?)(?=\s*(?:;|,|,? and)\s*(?:No\.\s?|#)\s?\d|$)",
                                     seg[:pm.start()]):
            title = title.strip(" —-,;")
            if title.isupper():
                title = _title_caps(title)
                title = title[:1].upper() + title[1:]
            refs.append(f"No. {num}" + (f", “{title}”" if title else ""))
        k = pm.start()
        tm = re.match(r"—\s*(?:Read/download|by the grace of God, for all 63 volumes of C\. ?H\. Spurgeon)", seg[k:])
        k += tm.end() if tm else 0
        while True:
            wm = re.match(r"[\s,.:/]*([A-Za-z0-9]+)", seg[k:])
            if wm and wm.group(1) in _PROMO_WORDS:
                k += wm.end()
            else:
                break
        rest = seg[k:]
        sm = re.match(r"\s*ser(?=[a-z])", rest)
        if sm and not rest.lstrip().startswith(_REAL_SER):
            k += sm.end()
        k += len(re.match(r"[\s,.\]]*", seg[k:]).group(0))
        out.append(s[pos:m.start()] + "[See " + "; ".join(refs) + ".] ")
        pos = m.end() + k
    out.append(s[pos:])
    return "".join(out)


_PROMO_TAIL = re.compile(r"\s*—?\s*(?:Read/download|by the grace of God, for all 63 volumes of C\. ?H\. Spurgeon)"
                         r"(?:[\s,]+(?:the|entire|sermon|sermons|both|all|three|four|two|these|free|of|charge|at|it|them)\b)*"
                         r"(?:[\s,]*(?:at\s*)?https?://[\w./]+)?[.,]?\]?")


def _strip_promo_tails(s):
    """Remove what is left of the source's promo text after the cut; close the bracket it was in."""
    def fix(m):
        before = s[max(0, m.start() - 300):m.start()]
        unclosed = before.rfind("[") > before.rfind("]")
        return "] " if unclosed else " "
    return _PROMO_TAIL.sub(fix, s)


def _strip_furniture(s, title):
    """Remove running heads the source left inside the text ('8 The Peculiar Sleep of the Beloved Sermon #12',
    'Sermon #12 The Peculiar Sleep of the Beloved 11') and the AGES credit line, rejoining words split across them."""
    words = re.sub(r"[“”\"‘’']", "", title).split()
    T = r"[“\"]?" + r"[\s“”\"‘’',:;!?.\-—]*".join(re.escape(re.sub(r"[“”\"‘’']", "", w)) for w in words) + r"[”\"]?" if words else r"(?!)"
    G = r"[A-Z][A-Za-z’',:;!?—\- ]{2,80}?"
    num = r"(?<!See )Sermons?\s*#\s*\d+[A-Z]?(?:\s*[-–]\s*\d+)?"
    pats = [
        rf"(?:\b\d{{1,3}}\s+)?(?:{T}\s+)?{num}(?:\s+{T})?(?:\s+\d{{1,3}}\b)?",
        rf"\b\d{{1,3}}\s+{G}\s+{num}",
        rf"{num}\s+{G}\s+\d{{1,3}}\b",
        rf"{num}",
        r"—?\s*Adapted from [Tt]he C\. ?H\. Spurgeon Collection, Version 1\.0, Ages Software\.?",
    ]
    for pat in pats:
        s = re.sub(pat, "\x00", s, flags=re.I if pat is pats[0] else 0)
    s = re.sub(r"(\w)-\s*\x00\s*(?=[a-z])", r"\1", s)
    s = re.sub(r"\s*\x00\s*", " ", s)
    return s


def _heading_from_chunks(raw, scripture):
    """Split off the printed heading and the text line. First look for the sermon's scripture reference near
    the start of the joined text; failing that, use the first block when it looks like a heading."""
    stream = _join_pages(raw)
    if scripture:
        heading, text_line, body = _split_heading(stream, scripture, ref_only=True)
        if body is not None:
            return heading, text_line, body
    chunks = [c.strip() for c in raw.split("\n\n") if c.strip()]
    if chunks and len(chunks[0].split()) <= 90 and re.search(r"\bNOS?\.?\s*\d", chunks[0]):
        head = re.sub(r"\s*\n\s*", " ", chunks[0])
        rest = chunks[1:]
        q = head.find("“")
        if q > 0:
            heading, text_line = head[:q].strip(), head[q:].strip()
        else:
            heading, text_line = head, ""
            if rest and rest[0].startswith(("“", "\"")) and len(rest[0].split()) <= 160:
                text_line = re.sub(r"\s*\n\s*", " ", rest[0])
                rest = rest[1:]
        return heading, text_line, _join_pages("\n\n".join(rest))
    return _split_heading(stream, scripture)


def _fix_dropcap(body):
    """The printed volumes set the first word(s) in capitals: 'IT has been said' -> 'It has been said',
    'I DO not' -> 'I do not', 'THE Promises of God' -> 'The Promises of God'."""
    toks = body.split(" ", 8)
    run = 0
    for t in toks[:6]:
        core = re.sub(r"[^A-Za-z]", "", t)
        if core and core.isupper() and (len(core) > 1 or core in ("I", "A", "O")):
            run += 1
        else:
            break
    if run == 0 or run >= 6 or all(len(re.sub(r"[^A-Za-z]", "", t)) <= 1 for t in toks[:run]):
        return body
    fixed = []
    for i, t in enumerate(toks[:run]):
        core = re.sub(r"[^A-Za-z]", "", t)
        j = next((k for k, ch in enumerate(t) if ch.isalpha()), 0)
        if core in ("I", "O"):
            fixed.append(t)
        elif i == 0 or core in KEEP_CAPS:
            fixed.append(t[:j + 1] + t[j + 1:].lower())
        else:
            fixed.append(t.lower())
    return " ".join(fixed + toks[run:])


def preacher_of(heading):
    """Name of the preacher when the printed heading names someone other than C. H. Spurgeon, else None."""
    h = heading.upper()
    if re.search(r"C\.?\s*H[.,]?\s*SPURGE[O0]N|SPURGEON\s+NO\.|BY (?:THE )?(?:REV\.? )?SPURGEON", h):
        return None
    m = re.search(r"\bBY (?:THE )?(?:REV\.? |PASTOR |MR\.? )*([A-Z][A-Z.’' ]+?)(?:, [A-Z]\.[A-Z]\.|, ESQ\.)?,? (?:AT|OF|IN)\b", h + " AT")
    if not m:
        return None
    name = " ".join(w if len(w) <= 2 or w.endswith(".") else w.capitalize() for w in m.group(1).strip().split())
    return name


def split_sentences(text):
    """Sentence split that respects abbreviations and closing quotes."""
    out, start = [], 0
    for m in re.finditer(r"[.!?][”’\"')\]]*\s+(?=[“‘\"'(\[]?[A-Z0-9])", text):
        cand = text[start:m.start() + 1]
        if ABBREV.search(cand.rstrip("”’\"')]")[-14:]):
            continue
        out.append(text[start:m.end()].strip())
        start = m.end()
    if text[start:].strip():
        out.append(text[start:].strip())
    return out


def _caps_run(s):
    """True if the sentence has a run of 3+ ALL-CAPS words (the printed small-caps division heading)."""
    return re.search(r"(?:\b[A-Z][A-Z’'\-]+\b[,;:]?\s+){2,}\b[A-Z][A-Z’'\-]+\b", s) is not None


def _is_division(s):
    return re.match(rf"{ROMAN}\.\s+\S", s) is not None and _caps_run(s[:400])


_TURN_RE = re.compile(r"[“‘\"'(]*(?:" + "|".join(re.escape(w) for w in TURN_WORDS) + r")[ ,]")
_STRONG_RE = re.compile(r"[“‘\"'(]*(?:" + "|".join(re.escape(w) for w in STRONG_TURN) + r")[ ,]")


def _starts_turn(s, strong=False):
    return (_STRONG_RE if strong else _TURN_RE).match(s) is not None


def paragraphs(body, target=170, soft_max=230, hard_max=320):
    """Group sentences into paragraphs. Divisions (I., II., ...) always start a new paragraph."""
    sents = split_sentences(body)
    paras, cur, n = [], [], 0
    for s in sents:
        w = len(s.split())
        div = _is_division(s)
        if cur and (
            div
            or (n >= 60 and _starts_turn(s, strong=True) and re.match(r"(?:Secondly|Thirdly|Fourthly|Lastly|Finally|In the (?:first|second|third|next|last) place|Now, (?:secondly|thirdly|lastly))", s.lstrip("“")))
            or (n >= target and _starts_turn(s, strong=True))
            or (n >= soft_max and _starts_turn(s))
            or n + w > hard_max
        ):
            paras.append(" ".join(cur))
            cur, n = [], 0
        cur.append(s)
        n += w
    if cur:
        paras.append(" ".join(cur))
    # fold a very short trailing paragraph back into the one before it
    if len(paras) > 1 and len(paras[-1].split()) < 25 and not _is_division(paras[-1]):
        last = paras.pop()
        paras[-1] += " " + last
    return paras


def _exposition_paras(text):
    """Expositions run verse by verse: 'Verse 1. text comment 2. text comment'. One paragraph per verse."""
    parts = re.split(r"(?<=[.!?”’—)\]])\s+(?=(?:Verses?\s+)?\d{1,3}(?:\s*[,\-–]\s*\d{1,3})*\.\s+[“‘A-Z])", text)
    if parts and parts[0].startswith("[") and "] " in parts[0]:
        note, _, rest = parts[0].partition("] ")
        parts[0:1] = [note + "]", rest]
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if out and len(p.split()) < 6:
            out[-1] += " " + p
        elif len(p.split()) > 320:
            out.extend(paragraphs(p))
        else:
            out.append(p)
    return out


_SECTION_KEYS = ("PORTION", "HYMN", "EXPOSITION", "LETTER FROM", "MR. SPURGEON UPDATE", "END OF VOLUME")


def _cut_sections(body):
    """Split the closing material (Scripture read, hymns, exposition, letters, notes) off the sermon body."""
    starts = set()
    for key in _SECTION_KEYS:
        i = body.find(key)
        while i >= 0:
            starts.add(i)
            if key == "LETTER FROM" and body[max(0, i - 2):i] == "A ":
                starts.add(i - 2)
            i = body.find(key, i + 1)
    marks = []
    for i in sorted(starts):
        if marks and i < marks[-1].end():
            continue
        m = SECTION_RE.match(body, i)
        if m:
            marks.append(m)
    if not marks:
        return body, []
    main = body[:marks[0].start()].strip()
    sections = []
    for i, m in enumerate(marks):
        kind = m.lastgroup
        seg = body[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(body)].strip(" —-:.\n")
        sections.append((kind, m.group(0), seg))
    return main, sections


def title_from_heading(heading):
    """'AN APPEAL TO SINNERS NO. 219 A SERMON ...' -> 'An Appeal to Sinners'; for the series preamble of Nos. 1882-1884,
    keep the last part ('RETROSPECT—“THE LORD HAS BLESSED”')."""
    m = re.match(r"(.+?)\s+NOS?\.?\s*\d", heading)
    if not m:
        return None
    t = m.group(1).strip()
    if "]" in t:
        t = re.split(r"\]\.?\s+", t)[-1]
    words = []
    for i, w in enumerate(t.split()):
        core = re.sub(r"[^A-Za-z]", "", w)
        if core.isupper() and len(core) > 0:
            lw = w.lower()
            if i == 0 or core not in {"AND", "OF", "THE", "TO", "IN", "A", "AN", "FOR", "OR", "BY", "AT", "ON", "WITH", "FROM", "UPON", "BUT", "NOR", "AS"}:
                j = next((k for k, ch in enumerate(lw) if ch.isalpha()), 0)
                lw = lw[:j] + lw[j].upper() + lw[j + 1:]
                lw = re.sub(r"([—\-“‘])([a-z])", lambda x: x.group(1) + x.group(2).upper(), lw)
            words.append(lw)
        else:
            words.append(w)
    return " ".join(words)


def _title_caps(s):
    """'1 JOHN 5 AND PSALM 23' -> '1 John 5 and Psalm 23' (only words printed in capitals change)."""
    small = {"AND", "OF", "THE", "TO", "IN", "WITH", "FROM", "ON", "A", "AT", "BY", "FOR", "OR", "AS", "BUT", "NOR", "AN", "UPON"}
    words = s.split(" ")
    out = []
    for i, w in enumerate(words):
        core = re.sub(r"[^A-Za-z]", "", w)
        if (len(core) > 1 or (core in small and i > 0)) and core.isupper() and not re.fullmatch(r"[IVXLC]+", core):
            w = w.lower() if (core in small and i > 0) else w[:1] + w[1:].lower() if w[:1].isalpha() else w
            if not w[:1].isalpha():
                j = next((k for k, ch in enumerate(w) if ch.isalpha()), None)
                if j is not None:
                    w = w[:j] + w[j].upper() + w[j + 1:]
        out.append(w)
    return " ".join(out)


def _sentence_case_heading(s):
    s = s.strip(" —-:.")
    return s[:1].upper() + s[1:].lower() if s.isupper() else s


def clean_sermon(rec):
    """Return a dict: heading, text_line, paras (list of str), sections (list of dicts)."""
    raw = rec["text"]
    preface = None
    pm = re.search(r"_{8,}", raw[:15000])
    if pm and re.search(r"\bNOS?\.?\s*\d", raw[pm.end():pm.end() + 400]):
        preface, raw = raw[:pm.start()].strip(), raw[pm.end():].strip()      # a letter printed before the sermon
    if "[See" in raw:
        raw = _fix_see_refs(raw)
    if "Read/download" in raw or "for all 63 volumes" in raw:
        raw = _strip_promo_tails(raw)
    if "#" in raw or "Adapted from" in raw:
        raw = "\n\n".join(_strip_furniture(c, rec.get("title") or "") for c in raw.split("\n\n"))
    heading, text_line, body = _heading_from_chunks(raw, rec.get("scripture"))
    body = _fix_dropcap(body)
    main, raw_sections = _cut_sections(body)
    paras = paragraphs(main)
    sections, notes = [], []
    for kind, marker, seg in raw_sections:
        if kind == "end":
            continue
        if kind in ("reading", "hymns"):
            # one-line service notes, e.g. "— MATTHEW 15:21-39." / "—560, 599, 550."
            line = seg.split("  ")[0].strip(" —-:.")
            if len(line.split()) <= 25:
                notes.append({"kind": kind, "title": SECTION_TITLES[kind], "text": _title_caps(line)})
                continue
        title = SECTION_TITLES.get(kind, marker.title())
        if kind == "exposition":
            m = re.match(r"[:.\s]*((?:[1-3] )?[A-Z][A-Z ]+?\s*\d[\d:,\-–; ]*(?:\s*AND\s*\d[\d:,\-–; ]*)?)(?=\s|$)", seg)
            if m:
                ref = m.group(1).strip()
                title += ": " + _title_caps(ref)
                seg = seg[m.end():].strip()
            ps = _exposition_paras(seg)
        else:
            ps = paragraphs(seg, target=120)
        if ps:
            sections.append({"kind": kind, "title": title, "paras": ps})
    if preface:
        sections.insert(0, {"kind": "preface", "title": "A letter from Mr. Spurgeon, printed with this sermon",
                            "paras": paragraphs(_join_pages(preface), target=120)})
    return {"heading": heading, "text_line": text_line, "paras": paras, "notes": notes, "sections": sections,
            "preacher": preacher_of(heading)}


# ------------------------------------------------------------------------------------------------
# on-disk format: texts/<id>.txt
#   =heading <printed heading>
#   =text <scripture line>
#   =note reading|hymns <text>
#   (blank line)
#   paragraph
#   (blank line)
#   =section <kind> <title>
#   paragraph ...
# ------------------------------------------------------------------------------------------------
def write_text(path, doc):
    lines = [f"=heading {doc['heading']}", f"=text {doc['text_line']}"]
    for n in doc["notes"]:
        lines.append(f"=note {n['kind']} {n['text']}")
    out = "\n".join(lines) + "\n\n" + "\n\n".join(doc["paras"]) + "\n"
    for s in doc["sections"]:
        out += f"\n=section {s['kind']} {s['title']}\n\n" + "\n\n".join(s["paras"]) + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)


def read_text(path):
    doc = {"heading": "", "text_line": "", "notes": [], "paras": [], "sections": []}
    target = doc["paras"]
    for block in open(path, encoding="utf-8").read().split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("=heading") or block.startswith("=text") or block.startswith("=note"):
            for line in block.split("\n"):
                if line.startswith("=heading"):
                    doc["heading"] = line[9:].strip()
                elif line.startswith("=text"):
                    doc["text_line"] = line[6:].strip()
                elif line.startswith("=note"):
                    kind, _, text = line[6:].partition(" ")
                    doc["notes"].append({"kind": kind, "title": SECTION_TITLES.get(kind, kind), "text": text})
            continue
        if block.startswith("=section"):
            kind, _, title = block[9:].partition(" ")
            sec = {"kind": kind, "title": title.strip(), "paras": []}
            doc["sections"].append(sec)
            target = sec["paras"]
            continue
        target.append(block.replace("\n", " "))
    return doc
