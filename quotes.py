"""The Quotes page: quotations from Spurgeon's sermons, each checked word for word against the text at build time.

quotes.json holds the list: {"sermon": id, "para": paragraph number, "text": exact words, "topic": ..., "known": true if it
is one of his well-known sayings}. Edit it by hand; a quotation that no longer matches its paragraph is left out with a warning.
"""
import html
import json
import os
import re

from sermon_text import read_text

E = html.escape
HERE = os.path.dirname(os.path.abspath(__file__))
TOPICS = ["Christ", "The Cross", "Grace and Salvation", "Faith", "Prayer", "The Bible", "The Holy Spirit", "Sin and Repentance",
          "Trials and Suffering", "Comfort and Hope", "Joy and Praise", "Heaven, Death and Eternity", "God",
          "Holiness and Humility", "Serving Christ", "The Church and Preaching", "Warnings and Invitations", "Wisdom for Life"]


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def load(meta):
    path = os.path.join(HERE, "quotes.json")
    if not os.path.exists(path):
        return []
    by_id = {m["id"]: m for m in meta}
    out, bad = [], []
    for q in json.load(open(path, encoding="utf-8")):
        m = by_id.get(q["sermon"])
        paras = read_text(os.path.join(HERE, "texts", q["sermon"] + ".txt"))["paras"] if m else []
        n = q["para"]
        if not m or n > len(paras) or _norm(q["text"]) not in _norm(paras[n - 1]):
            hit = next((k for k, p in enumerate(paras, 1) if _norm(q["text"]) in _norm(p)), None)
            if not hit:
                bad.append(f"{q['sermon']} ¶{n}: {q['text'][:50]}")
                continue
            q = dict(q, para=hit)
        if q["topic"] not in TOPICS:
            bad.append(f"{q['sermon']}: unknown topic {q['topic']}")
            continue
        out.append(dict(q, title=m["title"], label=m["label"], year=m.get("year")))
    if bad:
        print(f"WARNING: {len(bad)} quotation(s) left out (not found in the text): " + "; ".join(bad[:10]))
    return out


def display(text):
    t = text.strip()
    if t[:1].islower():
        t = "…" + t
    if t[-1:] not in ".!?”’":
        t += "…"
    return t


def build(page, site, meta):
    quotes = load(meta)
    if not quotes:
        return 0
    root = "../"
    counts = {t: sum(1 for q in quotes if q["topic"] == t) for t in TOPICS}
    known = sum(1 for q in quotes if q.get("known"))
    order = {t: i for i, t in enumerate(TOPICS)}
    quotes.sort(key=lambda q: (not q.get("known"), order[q["topic"]]))
    cards = []
    for i, q in enumerate(quotes):
        when = f", {q['year']}" if q.get("year") else ""
        url = f"{root}sermons/{q['sermon']}/#p{q['para']}"
        cards.append(
            f'<figure class="qcard" data-topic="{E(q["topic"])}"{" data-known" if q.get("known") else ""} id="q{i + 1}">'
            f'<blockquote>{E(display(q["text"]))}</blockquote>'
            f'<figcaption><a href="{url}">{E(q["title"])}</a> <span>{E(q["label"])}{when}</span>'
            f'<span class="qtools"><span class="chip">{E(q["topic"])}</span>'
            f'<button type="button" class="qcopy" aria-label="Copy this quotation">Copy</button>'
            f'<a class="qlink" href="#q{i + 1}" aria-label="Link to this quotation">#</a></span></figcaption></figure>')
    chips = (f'<button type="button" class="qchip on" data-t="">All <span>{len(quotes)}</span></button>'
             f'<button type="button" class="qchip" data-t="__known">Well known <span>{known}</span></button>'
             + "".join(f'<button type="button" class="qchip" data-t="{E(t)}">{E(t)} <span>{counts[t]}</span></button>' for t in TOPICS if counts[t]))
    body = f"""<h1 style="margin-top:0">Quotes</h1>
<p class="muted">{len(quotes)} quotations from Spurgeon’s sermons, from his best-known sayings to lines worth knowing better.
Every one is word for word from a sermon on this site and links to the paragraph it comes from, so you can read it in context.</p>
<section class="qday" id="qday" aria-label="Quotation of the day"></section>
<div class="filters">
<input type="search" id="qsearch" placeholder="Search the quotations" aria-label="Search the quotations">
<button type="button" id="qshuffle">Shuffle</button>
</div>
<div class="qchips" role="group" aria-label="Topics">{chips}</div>
<p class="count" id="qcount" aria-live="polite">{len(quotes)} quotations</p>
<div class="qgrid" id="qgrid">
{''.join(cards)}
</div>
<p class="small muted">Many sayings attributed to Spurgeon online cannot be found in his sermons; those are not included here.
Some well-known lines come from his books rather than his sermons and are not included either.</p>
"""
    page("quotes/index.html", "Quotes", body, root, active="quotes/", scripts=("quotes.js",),
         desc=f"{len(quotes)} quotations from C. H. Spurgeon’s sermons, each linked to the sermon it comes from.")
    os.makedirs(os.path.join(site, "data"), exist_ok=True)
    with open(os.path.join(site, "data", "quotes.json"), "w", encoding="utf-8") as f:
        json.dump([{"t": display(q["text"]), "s": q["sermon"], "p": q["para"], "n": q["title"], "l": q["label"], "k": 1 if q.get("known") else 0}
                   for q in quotes], f, ensure_ascii=False, separators=(",", ":"))
    return len(quotes)
