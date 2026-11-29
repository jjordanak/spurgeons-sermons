"""Restore the King James wording of Scripture in the sermon texts.

Spurgeon preached from the Authorised (King James) Version, but the source edition modernised its wording ("you" for
"ye" and "thee", "believes" for "believeth", "whoever" for "whosoever", ...). This module finds every stretch of a
sermon (six words or more) that is a KJV passage modernised in that way, and puts the KJV words back. A stretch is
replaced only if every word lines up with the KJV word for word, allowing only those modernisations, so Spurgeon's own
paraphrases and loose quotations are left exactly as printed.
"""
import functools
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KJV_PATH = os.path.join(HERE, "data", "kjv.json")

# archaic form -> modern form (both sides are mapped through this before comparing)
ARCH = {
    "thee": "you", "thou": "you", "ye": "you", "thy": "your", "thine": "your", "mine": "my", "yours": "your",
    "hath": "has", "doth": "does", "art": "are", "wast": "were", "wert": "were", "hast": "have", "shalt": "shall",
    "wilt": "will", "canst": "can", "dost": "do", "didst": "did", "couldest": "could", "wouldest": "would",
    "shouldest": "should", "mightest": "might", "mayest": "may", "saith": "says", "sayest": "say", "spake": "spoke",
    "shew": "show", "shewed": "showed", "sheweth": "shows", "shewn": "shown", "shewing": "showing",
    "whoso": "whoever", "whosoever": "whoever", "whatsoever": "whatever", "wheresoever": "wherever",
    "whithersoever": "wherever", "goeth": "goes", "doeth": "does", "an": "a", "holpen": "helped", "wist": "knew",
    "wot": "know", "throughly": "thoroughly", "astonied": "astonished", "gat": "got", "brake": "broke",
    "bare": "bore", "sware": "swore", "clave": "clung", "builded": "built", "digged": "dug", "lade": "load",
    "hungred": "hungry", "aught": "anything", "naught": "nothing", "nought": "nothing", "yea": "yes", "nay": "no",
    "o": "oh", "begat": "begot", "loveth": "loves", "seeth": "sees",
}
# two-word modern forms of one KJV word (and KJV two-word forms of one modern word); both sides are merged the same way
MERGE = {("from", "there"): "thence", ("from", "where"): "whence", ("from", "here"): "hence", ("of", "it"): "thereof",
         ("in", "it"): "therein", ("with", "it"): "therewith", ("by", "it"): "thereby", ("from", "it"): "therefrom",
         ("every", "one"): "everyone", ("any", "one"): "anyone", ("for", "ever"): "forever", ("for", "evermore"): "forevermore",
         ("to", "where"): "whither", ("to", "there"): "thither"}
ARCH.update({v: v for v in MERGE.values()})
ARCH.update({"listeth": "wishes"})
SAME = [{"that", "who", "which", "whom"}]      # relative pronouns the edition often modernised
JOIN = {"and", "but", "or", "for", "nor", "yet", "so"}
END_WEAK = SAME[0] | JOIN
WORD = re.compile(r"[A-Za-z]+(?:[’'][A-Za-z]+)*")
MIN_RUN = 6            # words; shorter matches are too likely to be accidental
SKIP_SEED = 80         # word triples that occur more often than this in the Bible are not used to find matches
TAIL = 4               # a run may not end (or begin) with fewer words than this from another verse


@functools.lru_cache(maxsize=200000)
def _norm(w):
    w = w.lower().replace("’", "'")
    if " " in w:
        return MERGE.get(tuple(w.split()), w)
    if w.endswith("'s"):
        w = w[:-2]
    return ARCH.get(w, w)


@functools.lru_cache(maxsize=200000)
def _stem(w):
    for suf in ("eth", "est", "es", "st", "th", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def _seed(w):
    return _stem(_norm(w))[:5]


@functools.lru_cache(maxsize=400000)
def _compat(k, m):
    """Is the KJV word k the same word as the modern word m (allowing the modernisations)?"""
    a, b = _norm(k), _norm(m)
    if a == b:
        return True
    if any(a in g and b in g for g in SAME):
        return True
    sa, sb = _stem(a), _stem(b)
    if sa == sb:
        return True
    kl = k.lower()
    if kl.endswith(("eth", "est", "st", "th")) and min(len(sa), len(sb)) >= 2 and abs(len(sa) - len(sb)) <= 1 \
            and (sa.startswith(sb) or sb.startswith(sa)):
        return True
    return False


def tokenize(text):
    """Words of text as (start, end, word); a merged pair keeps its full span ('from there' -> one token)."""
    toks = [(m.start(), m.end(), m.group(0)) for m in WORD.finditer(text)]
    out, i = [], 0
    while i < len(toks):
        if i + 1 < len(toks) and (toks[i][2].lower(), toks[i + 1][2].lower()) in MERGE and text[toks[i][1]:toks[i + 1][0]] == " ":
            out.append((toks[i][0], toks[i + 1][1], toks[i][2] + " " + toks[i + 1][2]))
            i += 2
        else:
            out.append(toks[i])
            i += 1
    return out


class Restorer:
    def __init__(self, path=KJV_PATH):
        books = json.load(open(path, encoding="utf-8-sig"))
        self.chapters = []          # (book name, chapter number, text, tokens [(start, end, word)], verse starts)
        index = {}
        for b in books:
            for ci, verses in enumerate(b["chapters"], 1):
                parts, starts, pos = [], [], 0
                for v in verses:
                    v = re.sub(r"\s+([,;:.?!])", r"\1", v).strip()
                    v = re.sub(r"\s{2,}", " ", v)
                    starts.append(pos)
                    parts.append(v)
                    pos += len(v) + 1
                text = " ".join(parts)
                toks = tokenize(text)
                vno, k = [], 0
                for t in toks:
                    while k + 1 < len(starts) and starts[k + 1] <= t[0]:
                        k += 1
                    vno.append(k)
                cidx = len(self.chapters)
                self.chapters.append((b["name"], ci, text, toks, starts, vno))
                seeds = [_seed(t[2]) for t in toks]
                for i in range(len(seeds) - 2):
                    index.setdefault((seeds[i], seeds[i + 1], seeds[i + 2]), []).append((cidx, i))
        self.index = {k: v for k, v in index.items() if len(v) <= SKIP_SEED}

    def runs(self, text):
        """Find KJV runs in text: list of (start char, end char, kjv string, (book, chapter, verse))."""
        toks = tokenize(text)
        n = len(toks)
        if n < MIN_RUN:
            return []
        # a run may not cross a quotation mark or a bracket: Spurgeon's own words around a quotation stay his
        wall = [bool(re.search(r"[“”‘’\"'\[\]()]", text[toks[i][1]:toks[i + 1][0]])) for i in range(n - 1)] + [True]
        seeds = [_seed(t[2]) for t in toks]
        diag = {}
        for i in range(n - 2):
            for c, p in self.index.get((seeds[i], seeds[i + 1], seeds[i + 2]), ()):
                diag.setdefault((c, p - i), []).append(i)
        found, done = [], set()
        for (c, off), hits in diag.items():
            if len(hits) < 2:
                continue
            ktoks, vno = self.chapters[c][3], self.chapters[c][5]
            i = hits[0]
            if (c, off, i) in done:
                continue
            p = i + off
            if not (0 <= p < len(ktoks)) or not _compat(ktoks[p][2], toks[i][2]):
                continue

            def gap_ok(j, kj):
                """May the run continue from word j to word j+1 (KJV word kj to kj+1)?"""
                if wall[j]:
                    return False
                g1 = text[toks[j][1]:toks[j + 1][0]]
                if re.search(r"[.!?]", g1):
                    g2 = self.chapters[c][2][ktoks[kj][1]:ktoks[kj + 1][0]]
                    if not re.search(r"[.!?:;]", g2):
                        return False
                return True
            a = i
            while a > 0 and a + off > 0 and gap_ok(a - 1, a + off - 1) and _compat(ktoks[a + off - 1][2], toks[a - 1][2]):
                a -= 1
            z = i
            while z + 1 < n and z + 1 + off < len(ktoks) and gap_ok(z, z + off) and _compat(ktoks[z + 1 + off][2], toks[z + 1][2]):
                z += 1
            # do not end with a few words of the next verse, or begin with a few words of the previous one
            if vno[z + off] != vno[a + off]:
                last_v = vno[z + off]
                tail = sum(1 for j in range(a, z + 1) if vno[j + off] == last_v)
                if tail < TAIL:
                    z -= tail
                first_v = vno[a + off]
                head = sum(1 for j in range(a, z + 1) if vno[j + off] == first_v)
                if head < TAIL and vno[z + off] != first_v:
                    a += head
            # a run should not end on a joining word or a swapped relative pronoun ("that" for "who"): those are
            # usually the preacher's own words running on after the quotation
            while z > a and _norm(toks[z][2]) in END_WEAK and (toks[z][2].lower() != ktoks[z + off][2].lower() or _norm(toks[z][2]) in JOIN):
                z -= 1
            while a < z and _norm(toks[a][2]) in SAME[0] and toks[a][2].lower() != ktoks[a + off][2].lower():
                a += 1
            for h in hits:
                if a <= h <= z:
                    done.add((c, off, h))
            if z - a + 1 >= MIN_RUN:
                found.append((z - a + 1, a, z, c, off))
        # keep the longest non-overlapping runs
        found.sort(key=lambda r: -r[0])
        taken, out = [], []
        for length, a, z, c, off in found:
            if any(not (z < ta or a > tz) for ta, tz in taken):
                continue
            taken.append((a, z))
            name, ch, ktext, ktoks, starts, vno = self.chapters[c]
            ks, ke = ktoks[a + off][0], ktoks[z + off][1]
            piece = list(ktext[ks:ke])
            # the KJV capitalises the first word of every verse; inside a quotation running across verses, keep the
            # sermon's small letter ("that I may win Christ, and be found in him")
            for j in range(a + 1, z + 1):
                kt = ktoks[j + off]
                if vno[j + off] != vno[j + off - 1] and toks[j][2][:1].islower() and kt[2][:1].isupper() \
                        and not kt[2].isupper() and kt[2] not in ("God", "Lord", "Jesus", "Christ", "Israel"):
                    piece[kt[0] - ks] = piece[kt[0] - ks].lower()
            verse = sum(1 for s in starts if s <= ks)
            out.append((toks[a][0], toks[z][1], "".join(piece), (name, ch, verse)))
        out.sort()
        return out

    def restore(self, text):
        """Return (text with KJV wording restored, list of references restored)."""
        rs = self.runs(text)
        if not rs:
            return text, []
        pieces, last, refs = [], 0, []
        for s, e, kj, ref in rs:
            old = text[s:e]
            first = kj.split()[0] if kj.split() else ""
            # keep the printed capitalisation of the first letter (a quotation often starts mid-verse)
            if old[:1].isupper() and kj[:1].islower():
                kj = kj[:1].upper() + kj[1:]
            elif old[:1].islower() and kj[:1].isupper() and not (first.isupper() or first in ("I", "God", "Lord", "Jesus", "Christ", "Israel")):
                kj = kj[:1].lower() + kj[1:]
            pieces.append(text[last:s])
            pieces.append(kj)
            last = e
            if kj != old:
                refs.append(ref)
        pieces.append(text[last:])
        return "".join(pieces), refs


    # ------------------------------------------------------------------------------------------------
    # the sermon's text (the verse printed under the title), placed by its reference
    # ------------------------------------------------------------------------------------------------
    def passage(self, book, ch, vs=None, ve=None):
        """KJV text and tokens of book ch:vs-ve (whole chapter if vs is None)."""
        if not hasattr(self, "_by_name"):
            self._by_name = {(c[0], c[1]): c for c in self.chapters}
        c = self._by_name.get((book, ch))
        if not c:
            return None
        name, _, text, toks, starts, vno = c
        a = (vs or 1) - 1
        b = (ve or vs or len(starts)) - 1
        if a >= len(starts):
            return None
        b = min(b, len(starts) - 1)
        s = starts[a]
        e = starts[b + 1] - 1 if b + 1 < len(starts) else len(text)
        return text[s:e].strip(), [t for t in toks if s <= t[0] < e]

    def restore_text_line(self, line, book, ch, vs=None, ve=None):
        """'“The wind blows where it wishes, ...” John 3:8.' -> the KJV words of that verse, when the printed
        quotation is clearly that passage (at least half its words line up, in order)."""
        m = re.match(r"(\s*“)(.+?)(”[^“”]*)$", line, flags=re.S)
        got = self.passage(book, ch, vs, ve)
        if not m or not got:
            return line
        quote = m.group(2)
        ktext, ktoks = got
        qtoks = [(x.start(), x.end(), x.group(0)) for x in WORD.finditer(quote)]
        if len(qtoks) < 2 or not ktoks:
            return line
        import difflib
        qa = [_stem(_norm(t[2])) for t in qtoks]
        kb = [_stem(_norm(t[2])) for t in ktoks]
        sm = difflib.SequenceMatcher(None, qa, kb, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size]
        matched = sum(b.size for b in blocks)
        if not blocks or matched < max(2, 0.5 * len(qtoks)):
            return line
        k0, k1 = blocks[0].b, blocks[-1].b + blocks[-1].size - 1
        # a short quotation from a longer verse keeps its length; a near-whole verse becomes the whole verse
        if (k1 - k0 + 1) >= 0.75 * len(ktoks):
            k0, k1 = 0, len(ktoks) - 1
        base = ktoks[0][0]
        seg = ktext[ktoks[k0][0] - base: ktoks[k1][1] - base]
        if k1 == len(ktoks) - 1:
            seg = ktext[ktoks[k0][0] - base:].rstrip()       # keep the verse's own closing punctuation
        if quote[:1].isupper() and seg[:1].islower():
            seg = seg[:1].upper() + seg[1:]
        if seg[-1:].isalpha() and quote.rstrip()[-1:] in ".!?":
            seg += quote.rstrip()[-1]
        return m.group(1) + seg + m.group(3)
