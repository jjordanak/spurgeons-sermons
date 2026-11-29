"""Build the static site into site/ (then index it with Pagefind for full-text search)."""
import collections
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys

from bible import BOOKS, BY_ID, ORDER, fmt_ref, parse_ref
import quotes
import story
from sermon_text import read_text

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TEXTS = os.path.join(HERE, "texts")
STUDY = os.path.join(HERE, "study")
WEB = os.path.join(HERE, "web")
SITE_URL = "https://jjordanak.github.io/spurgeons-sermons/"
SITE_NAME = "Spurgeon's Sermons"
FONTS = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700"
         "&family=Spectral:ital,wght@0,400;0,500;0,600;1,400&display=swap")
E = html.escape
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
ROMAN = r"(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII)"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def fmt_date(d):
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{MONTHS[int(m) - 1]} {int(dd)}, {y}"


def occasion_code(o):
    o = (o or "").lower()
    if "lord" in o or "sabbath" in o or "sunday" in o:
        return "Sunday evening" if "evening" in o else "Sunday morning" if "morning" in o else "Sunday"
    if "thursday" in o and "evening" in o:
        return "Thursday evening"
    if o:
        return "Other weekday"
    return "Not recorded"


def occasion_text(o):
    return (o or "").replace("Lord's-Day", "Lord’s-Day")


def words_label(n):
    mins = max(1, round(n / 220))
    return f"{n:,} words · about {mins} min read"


# ------------------------------------------------------------------------------------------------
# page frame
# ------------------------------------------------------------------------------------------------
NAV = [("", "Home"), ("search/", "Search"), ("sermons/", "Sermons"), ("scripture/", "Scripture"), ("quotes/", "Quotes"), ("story/", "His Story"), ("about/", "About")]


def page(path, title, body, root, desc="", active="", slim=False, scripts=(), head_extra="", canonical=None):
    nav = "".join(f'<a href="{root}{href}"{" class=on" if active == href else ""}>{label}</a>' for href, label in NAV)
    full_title = f"{title} | {SITE_NAME}" if title != SITE_NAME else title
    can = SITE_URL + (canonical if canonical is not None else path.replace("index.html", ""))
    sc = "".join(f'<script src="{root}assets/{s}" defer></script>' for s in ("app.js",) + tuple(scripts))
    out = f"""<!doctype html>
<html lang="en" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(full_title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{E(can)}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{E(can)}">
<meta property="og:site_name" content="{SITE_NAME}">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{root}assets/style.css">
{head_extra}</head>
<body>
<header class="top{' slim' if slim else ''}"><div class="wrap">
<a class="brand" href="{root}">Spurgeon’s Sermons</a>
<p class="tagline">The complete published sermons of Charles Haddon Spurgeon, 1855–1917</p>
<nav class="tabs" aria-label="Main">{nav}</nav>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer class="site"><div class="wrap">
Sermon texts: the New Park Street Pulpit and Metropolitan Tabernacle Pulpit (public domain), from the
<a href="https://www.spurgeongems.org/">Spurgeon Gems</a> edition via
<a href="https://github.com/elcafe7/spurgeon-json">spurgeon-json</a>. <a href="{root}about/site/">About this website</a>.
</div></footer>
{sc}
</body>
</html>
"""
    dest = os.path.join(SITE, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(out)


# ------------------------------------------------------------------------------------------------
# sermon text -> HTML
# ------------------------------------------------------------------------------------------------
CAPS_RUN = re.compile(r"(?<![A-Za-z’'])(?:[A-Z][A-Z’'\-]+(?:[,;:!?.]?\s+|—))+[A-Z][A-Z’'\-]+(?![A-Za-z])")


class Linker:
    """Turns '[See No. 1026, ...]' style references into links to the referenced sermons."""

    def __init__(self, meta):
        self.ids = {m["id"] for m in meta}
        self.by_vol_title = {}
        for m in meta:
            self.by_vol_title[(m["volume"], self.key(m["title"]))] = m["id"]

    @staticmethod
    def key(t):
        return re.sub(r"[^a-z0-9]+", "", t.lower())

    def link_refs(self, h, root):
        def num(m):
            n = m.group(2).lower()
            return f'{m.group(1)}<a href="{root}sermons/{n}/">{m.group(2)}</a>' if n in self.ids else m.group(0)

        def bracket(m):
            inner = re.sub(r"((?:No\.|Nos\.|#)\s?)(\d{1,4}[A-Za-z]?)\b", num, m.group(0))
            if inner == m.group(0):
                vm = re.search(r"Volume (\d+)\s*[—-]\s*([^\]]+?)\s*\]", m.group(0))
                if vm:
                    sid = self.by_vol_title.get((int(vm.group(1)), self.key(vm.group(2))))
                    if sid:
                        inner = m.group(0).replace(vm.group(2), f'<a href="{root}sermons/{sid}/">{vm.group(2)}</a>', 1)
            return inner
        return re.sub(r"\[[^\[\]]{0,400}\]", bracket, h)


def small_caps(h):
    def rep(m):
        s = m.group(0)
        if len(re.findall(r"[A-Z]{2,}", s)) < 2:
            return s
        return f'<span class="sc">{s.lower()}</span>'
    return CAPS_RUN.sub(rep, h)


def render_para(text, root, linker, n=None, division=False, verse=False):
    h = E(text, quote=False)
    if "[" in h:
        h = linker.link_refs(h, root)
    lead = ""
    if division:
        m = re.match(rf"({ROMAN}\.)\s+", h)
        if m:
            lead = f'<span class="divno">{m.group(1)}</span>'
            h = h[m.end():]
    if verse:
        m = re.match(r"((?:Verses?\s+)?\d{1,3}(?:\s*[,\-–]\s*\d{1,3})*\.)\s+", h)
        if m:
            lead = f'<span class="vn">{m.group(1)}</span> '
            h = h[m.end():]
    h = small_caps(h)
    if n:
        return f'<p id="p{n}"{" class=div" if division else ""}><a class="pl" href="#p{n}" aria-label="Link to paragraph {n}"></a>{lead}{h}</p>'
    return f"<p>{lead}{h}</p>"


def division_title(text):
    """'I. First, there are CERTAIN MINOR LESSONS TO BE TAUGHT HERE.' -> 'Certain minor lessons to be taught here'"""
    m = CAPS_RUN.search(text[:500])
    if not m:
        return None
    t = m.group(0).strip(" ,;:.!?—")
    t = t.lower()
    t = re.sub(r"\b(god|lord|christ|jesus|holy spirit|spirit|i|israel|jerusalem|bible|scripture|gospel)\b",
               lambda w: w.group(0).title() if w.group(0) != "i" else "I", t)
    words = t.split()
    if len(words) > 14:
        t = " ".join(words[:14]) + "…"
    return t[:1].upper() + t[1:]


def is_division(p):
    return re.match(rf"{ROMAN}\.\s+\S", p) is not None and CAPS_RUN.search(p[:400]) is not None


# ------------------------------------------------------------------------------------------------
def load_studies():
    out = {}
    if os.path.isdir(STUDY):
        for fn in os.listdir(STUDY):
            if fn.endswith(".json"):
                d = json.load(open(os.path.join(STUDY, fn), encoding="utf-8"))
                out[d["id"]] = d
    return out


def ref_link(t, root):
    """A sermon text dict -> link to its chapter on the scripture page."""
    b = BY_ID.get(t["book"])
    if not b:
        return E(t.get("ref") or "")
    label = fmt_ref(t["book"], t["ch"], t.get("vs"), t.get("ve"))
    return f'<a href="{root}scripture/{slug(b[1])}/#c{t["ch"]}">{E(label)}</a>'


def scripture_text_html(doc_text_line):
    """Split '“quote” Reference.' into the quotation and the printed reference."""
    t = doc_text_line.strip()
    m = re.match(r"(.*[”\"’])\s*([^”\"]{2,80}?)\.?$", t)
    if m and re.search(r"\d", m.group(2)):
        return m.group(1).strip(), m.group(2).strip()
    return t, ""


def sermon_page(m, doc, study, prev_m, next_m, same_chapter, linker, vol):
    root = "../../"
    sid = m["id"]
    title = m["title"]
    series_short = "New Park Street Pulpit" if m["series"].startswith("New Park") else "Metropolitan Tabernacle Pulpit"
    texts_html = ", ".join(ref_link(t, root) for t in m["texts"])
    quote, printed_ref = scripture_text_html(doc["text_line"]) if doc["text_line"] else ("", "")
    first_ref = fmt_ref(m["texts"][0]["book"], m["texts"][0]["ch"], m["texts"][0].get("vs"), m["texts"][0].get("ve")) if m["texts"] else (printed_ref or "")
    when = ", ".join(x for x in (occasion_text(m.get("occasion")), fmt_date(m.get("date"))) if x)
    where = m.get("venue") or ""
    delivered = " · ".join(x for x in (when, where) if x)
    if not m.get("date"):
        pub = f"published {fmt_date(m['published'])}" if m.get("published") else f"published in Volume {m['volume']} ({vol['year']})"
        delivered = (delivered + " · " if delivered else "") + f"Date preached not recorded; {pub}"

    # outline from the printed divisions (I., II., ...) and, when present, the AI study guide
    divs = []
    for n, p in enumerate(doc["paras"], 1):
        if is_division(p):
            t = division_title(p)
            if t:
                divs.append((n, re.match(rf"({ROMAN})\.", p).group(1), t))
    toc = []
    if study:
        toc.append("<h4>Outline</h4><ol>")
        toc.append(f'<li><a href="#p{study["intro"]["para"]}">Introduction</a></li>')
        for i, pt in enumerate(study["points"], 1):
            toc.append(f'<li><a href="#p{pt["para"]}">{i}. {E(pt["title"])}</a></li>')
        toc.append(f'<li><a href="#p{study["conclusion"]["para"]}">Conclusion</a></li></ol>')
    elif len(divs) >= 2:
        toc.append("<h4>Divisions</h4><ol>")
        for n, num, t in divs:
            toc.append(f'<li><a href="#p{n}">{num}. {E(t)}</a></li>')
        toc.append("</ol>")
    secs = [s for s in doc["sections"] if s["paras"] and s["kind"] != "preface"]
    prefaces = [s for s in doc["sections"] if s["paras"] and s["kind"] == "preface"]
    if secs:
        toc.append("<h4>After the sermon</h4><ol>")
        for k, s in enumerate(secs):
            toc.append(f'<li><a href="#s{k + 1}">{E(s["title"])}</a></li>')
        toc.append("</ol>")
    toc.append('<h4>Reading</h4><div class="tools"><button id="t-smaller" type="button" aria-label="Smaller text">A−</button>'
               '<button id="t-bigger" type="button" aria-label="Larger text">A+</button><button id="t-print" type="button">Print</button></div>')

    paras_html = "\n".join(render_para(p, root, linker, n, division=is_division(p)) for n, p in enumerate(doc["paras"], 1))
    sec_html = []
    for k, s in enumerate(secs):
        verse = s["kind"] == "exposition"
        ps = "\n".join(render_para(p, root, linker, verse=verse) for p in s["paras"])
        sec_html.append(f'<section class="appendix" id="s{k + 1}"><h2>{E(s["title"])}</h2>\n{ps}</section>')

    svc = []
    for nt in doc["notes"]:
        label = "Scripture read" if nt["kind"] == "reading" else "Hymns"
        svc.append(f"<span><b>{label}:</b> {E(nt['text'])}</span>")

    filters = [("Series", series_short), ("Volume", f"Volume {m['volume']} ({vol['year']})"),
               ("Occasion", occasion_code(m.get("occasion")))]
    if m.get("year"):
        filters.append(("Year", str(m["year"])))
    for t in m["texts"][:1]:
        if t["book"] in BY_ID:
            filters.append(("Book", BY_ID[t["book"]][1]))
    filt_html = "".join(f'<span hidden data-pagefind-filter="{k}">{E(v)}</span>' for k, v in filters)
    sort_html = (f'<span hidden data-pagefind-sort="number">{m["number"]:05d}</span>'
                 + (f'<span hidden data-pagefind-sort="date">{m["date"]}</span>' if m.get("date") else ""))
    meta_html = (f'<span hidden data-pagefind-meta="label">{E(m["label"])}</span>'
                 + (f'<span hidden data-pagefind-meta="ref">{E(first_ref)}</span>' if first_ref else "")
                 + (f'<span hidden data-pagefind-meta="when">{E(fmt_date(m["date"]) or "")}</span>' if m.get("date") else ""))

    guide_html = study_html(study, root) if study else ""
    tabs_html = ('<div class="readtabs" role="tablist" data-pagefind-ignore><button type="button" role="tab" aria-selected="true" data-show="sermon">The sermon</button>'
                 '<button type="button" role="tab" aria-selected="false" data-show="guide">Study guide</button></div>') if study else ""

    nav = []
    if prev_m:
        nav.append(f'<a class="prev" href="{root}sermons/{prev_m["id"]}/"><span>← Previous · {E(prev_m["label"])}</span><b>{E(prev_m["title"])}</b></a>')
    else:
        nav.append("<span></span>")
    if next_m:
        nav.append(f'<a class="next" href="{root}sermons/{next_m["id"]}/"><span>Next · {E(next_m["label"])} →</span><b>{E(next_m["title"])}</b></a>')
    related = ""
    if same_chapter and m["texts"]:
        t0 = m["texts"][0]
        b = BY_ID.get(t0["book"])
        items = "".join(f'<li><a class="t" href="{root}sermons/{o["id"]}/">{E(o["title"])}</a>'
                        f'<div class="m">{E(fmt_ref(o["texts"][0]["book"], o["texts"][0]["ch"], o["texts"][0].get("vs"), o["texts"][0].get("ve")))}'
                        f'{" · " + E(o["date"][:4]) if o.get("date") else ""} · {E(o["label"])}</div></li>' for o in same_chapter[:8])
        more = f' <a href="{root}scripture/{slug(b[1])}/#c{t0["ch"]}">All sermons on {E(fmt_ref(t0["book"], t0["ch"]))} →</a>' if b else ""
        related = f'<section class="related" data-pagefind-ignore><h2>More sermons on {E(fmt_ref(t0["book"], t0["ch"]))}</h2><ul class="list">{items}</ul><p>{more}</p></section>'

    preacher = (f'<p class="notice">This piece in the collection is by <b>{E(m["preacher"])}</b>, not Spurgeon. '
                f'It was printed in the Metropolitan Tabernacle Pulpit with his sermons.</p>') if m.get("preacher") else ""
    source = (f'<p class="small muted">Source: {E(m["series"])}, Volume {m["volume"]}'
              + (f' (<a href="{E(vol["pdf"])}">Spurgeon Gems PDF</a>)' if vol.get("pdf") else "")
              + f'. Paragraph breaks in this edition are approximate. <a href="https://github.com/jjordanak/spurgeons-sermons/issues/new?title='
              + E(f"Text error in {m['label']}") + '">Report a text error</a>.</p>')
    body = f"""<article class="sermon" data-pagefind-body>
<nav class="crumbs" data-pagefind-ignore><a href="{root}">Home</a> › <a href="{root}volumes/{m['volume']}/">Volume {m['volume']} ({vol['year']})</a> › {E(m['label'])}</nav>
<p class="kicker">{E(series_short)} · Volume {m['volume']} · {E(m['label'])}</p>
<h1 data-pagefind-meta="title">{E(title)}</h1>
{f'<blockquote class="text">{E(quote)}<cite>{texts_html or E(printed_ref)}</cite></blockquote>' if quote else (f'<p>Text: {texts_html}</p>' if texts_html else '')}
<p class="delivered">{E(delivered)}</p>
<p class="metaline" data-pagefind-ignore>{words_label(m['words'])}</p>
{f'<p class="heading-printed" data-pagefind-ignore>{E(doc["heading"])}</p>' if doc["heading"] else ''}
{preacher}
{f'<p class="svc" data-pagefind-ignore>{"".join(svc)}</p>' if svc else ''}
{filt_html}{sort_html}{meta_html}
{tabs_html}
<div id="sermon-pane" class="reader">
<aside class="toc" data-pagefind-ignore>{''.join(toc)}</aside>
<div class="body">
{''.join(f'<aside class="preface" data-pagefind-ignore><h2>{E(pf["title"])}</h2>' + "".join(render_para(p, root, linker) for p in pf["paras"]) + '</aside>' for pf in prefaces)}
{paras_html}
{''.join(sec_html)}
<div data-pagefind-ignore>{source}</div>
</div>
</div>
{guide_html}
</article>
<nav class="endnav" aria-label="Previous and next sermon">{''.join(nav)}</nav>
{related}
"""
    desc = (study["one_sentence"] if study else
            f"{title} ({m['label']}), a sermon by C. H. Spurgeon" + (f" on {first_ref}" if first_ref else "")
            + (f", {fmt_date(m['date'])}" if m.get("date") else "") + ". Full text.")
    page(f"sermons/{sid}/index.html", f"{title} ({m['label']})", body, root, desc=desc, slim=True, active="sermons/")


def study_html(s, root):
    out = ['<section id="guide" class="guide" hidden data-pagefind-ignore>',
           f'<p class="ai-note">This study guide was written by AI (Claude, {E(s.get("generated", ""))}) from the sermon text. '
           'Quotations are checked word for word against the sermon; everything else should be checked against the sermon itself.</p>',
           f'<p class="one">{E(s["one_sentence"])}</p>', f'<p>{E(s["overview"])}</p>', "<h2>Outline</h2><ol class=\"outline\">",
           f'<li><a href="#p{s["intro"]["para"]}">Introduction</a><br>{E(s["intro"]["summary"])}</li>']
    for i, p in enumerate(s["points"], 1):
        refs = f'<span class="refs">Scripture: {E(", ".join(p["scripture"]))}</span>' if p.get("scripture") else ""
        out.append(f'<li><a href="#p{p["para"]}">{i}. {E(p["title"])}</a><br>{E(p["summary"])}{refs}</li>')
    out.append(f'<li><a href="#p{s["conclusion"]["para"]}">Conclusion</a><br>{E(s["conclusion"]["summary"])}</li></ol>')
    if s.get("quotes"):
        out.append('<h2>Memorable lines</h2><div class="quotes">')
        for q in s["quotes"]:
            out.append(f'<blockquote>{E(q["text"])} <a href="#p{q["para"]}">in context →</a></blockquote>')
        out.append("</div>")
    if s.get("illustrations"):
        out.append('<h2>Illustrations</h2><ul class="list">')
        for il in s["illustrations"]:
            out.append(f'<li><a class="t" href="#p{il["para"]}">{E(il["title"])}</a><div>{E(il["summary"])}</div></li>')
        out.append("</ul>")
    if s.get("application"):
        out.append("<h2>For you today</h2><ul>" + "".join(f"<li>{E(a)}</li>" for a in s["application"]) + "</ul>")
    if s.get("questions"):
        out.append("<h2>For discussion</h2><ol>" + "".join(f"<li>{E(q)}</li>" for q in s["questions"]) + "</ol>")
    if s.get("terms"):
        out.append('<h2>Names and terms</h2><dl class="terms">' + "".join(f"<dt>{E(t['term'])}</dt><dd>{E(t['note'])}</dd>" for t in s["terms"]) + "</dl>")
    if s.get("topics"):
        out.append('<h2>Topics</h2><ul class="chips">' + "".join(f"<li>{E(t)}</li>" for t in s["topics"]) + "</ul>")
    out.append("</section>")
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------
def chapter_counts(meta):
    texts = collections.defaultdict(list)   # (book, ch) -> [(m, text)]
    cites = collections.defaultdict(list)
    for m in meta:
        seen = set()
        for t in m["texts"]:
            if t["book"] in BY_ID:
                texts[(t["book"], t["ch"])].append((m, t))
                seen.add((t["book"], t["ch"]))
        for t in m.get("xrefs", []):
            k = (t["book"], t["ch"])
            if t["book"] in BY_ID and k not in seen:
                cites[k].append((m, t))
                seen.add(k)
    return texts, cites


def level(n):
    return 0 if n == 0 else 1 if n == 1 else 2 if n <= 3 else 3 if n <= 6 else 4 if n <= 11 else 5


def bible_grid(texts, cites, root):
    cols = []
    for testament, books in (("Old Testament", BOOKS[:39]), ("New Testament", BOOKS[39:])):
        rows = []
        for bid, name, short, nch in books:
            cells = []
            for ch in range(1, nch + 1):
                n = len(texts.get((bid, ch), []))
                label = f"{'Psalm' if bid == 'PSA' else name} {ch}"
                tipt = f"<b>{E(label)}</b><br>{n} sermon{'s' if n != 1 else ''}"
                if n or cites.get((bid, ch)):
                    cells.append(f'<a class="l{level(n)}" href="{root}scripture/{slug(name)}/#c{ch}" data-tip="{E(tipt)}" aria-label="{E(label)}: {n} sermons"></a>')
                else:
                    cells.append(f'<span class="l0" data-tip="{E(tipt)}" aria-label="{E(label)}: no sermons"></span>')
            total = sum(len(texts.get((bid, c), [])) for c in range(1, nch + 1))
            rows.append(f'<div class="brow"><a href="{root}scripture/{slug(name)}/" title="{E(name)}: {total} sermons">{E(short)}</a><div class="cells">{"".join(cells)}</div></div>')
        cols.append(f'<div><h3>{testament}</h3>{"".join(rows)}</div>')
    legend = ('<p class="legend"><span>Sermons preached on the chapter:</span> <i style="background:var(--seq-0)"></i> none '
              '<i style="background:var(--seq-1)"></i> 1 <i style="background:var(--seq-2)"></i> 2–3 '
              '<i style="background:var(--seq-3)"></i> 4–6 <i style="background:var(--seq-4)"></i> 7–11 '
              '<i style="background:var(--seq-5)"></i> 12 or more</p>')
    return f'<div class="bible">{"".join(cols)}</div>{legend}'


def year_chart(meta, root):
    years = collections.Counter(m["year"] for m in meta if m.get("year"))
    lo, hi = min(years), max(years)
    top = max(years.values())
    step = 20 if top <= 100 else 50
    grid = "".join(f'<div class="grid" style="bottom:{v / top * 100:.2f}%"><span>{v}</span></div>' for v in range(step, top + 1, step))
    bars, axis = [], []
    for y in range(lo, hi + 1):
        n = years.get(y, 0)
        bars.append(f'<a href="{root}sermons/?year={y}" data-tip="<b>{y}</b><br>{n} sermon{"s" if n != 1 else ""}" aria-label="{y}: {n} sermons">'
                    f'<i style="height:{n / top * 100:.2f}%"></i></a>')
        axis.append(f"<span>{y if y % 5 == 0 else ''}</span>")
    undated = sum(1 for m in meta if not m.get("year"))
    table_rows = "".join(f"<tr><td>{y}</td><td>{years.get(y, 0)}</td></tr>" for y in range(lo, hi + 1))
    return (f'<div class="chart"><h3>Sermons by the year they were preached</h3>'
            f'<p class="sub">{sum(years.values()):,} dated sermons, {lo}–{hi}; {undated} more have no recorded date. Click a year to list its sermons.</p>'
            f'<div class="years">{grid}{"".join(bars)}</div><div class="yearaxis">{"".join(axis)}</div>'
            f'<details class="small" style="margin-top:8px"><summary>Show as a table</summary><table class="sermons" style="max-width:260px;margin-top:6px">'
            f'<thead><tr><th>Year</th><th>Sermons</th></tr></thead><tbody>{table_rows}</tbody></table></details></div>')


def sermon_li(o, root, ref=True):
    r = ""
    if ref and o["texts"]:
        t = o["texts"][0]
        r = fmt_ref(t["book"], t["ch"], t.get("vs"), t.get("ve"))
    bits = [x for x in (r, fmt_date(o.get("date")), o["label"]) if x]
    pre = f" ({E(o['preacher'])})" if o.get("preacher") else ""
    return f'<li><a class="t" href="{root}sermons/{o["id"]}/">{E(o["title"])}</a>{pre}<div class="m">{" · ".join(E(b) for b in bits)}</div></li>'


def build(args):
    global SITE
    SITE = args.out
    meta = json.load(open(os.path.join(DATA, "sermons.json"), encoding="utf-8"))
    volumes = {v["volume"]: v for v in json.load(open(os.path.join(DATA, "volumes.json"), encoding="utf-8"))}
    studies = load_studies()
    if os.path.isdir(SITE):
        shutil.rmtree(SITE)
    os.makedirs(SITE)
    shutil.copytree(WEB, os.path.join(SITE, "assets"))
    linker = Linker(meta)
    texts, cites = chapter_counts(meta)
    only = set(args.only.split(",")) if args.only else None

    # sermon pages
    for i, m in enumerate(meta):
        if only and m["id"] not in only:
            continue
        doc = read_text(os.path.join(TEXTS, m["id"] + ".txt"))
        same = []
        if m["texts"]:
            t0 = m["texts"][0]
            same = [o for o, _ in texts.get((t0["book"], t0["ch"]), []) if o["id"] != m["id"]]
            same.sort(key=lambda o: (o["texts"][0].get("vs") or 0, o["number"]))
        sermon_page(m, doc, studies.get(m["id"]), meta[i - 1] if i else None, meta[i + 1] if i + 1 < len(meta) else None,
                    same, linker, volumes[m["volume"]])
        if (i + 1) % 500 == 0:
            print(f"  {i + 1} sermon pages", flush=True)

    # catalog for the list page and the home page
    cat = []
    for m in meta:
        t0 = m["texts"][0] if m["texts"] else None
        c = {"i": m["id"], "n": m["label"], "t": m["title"], "v": m["volume"], "w": m["words"]}
        if m.get("date"):
            c["d"] = m["date"]
        if m.get("year"):
            c["y"] = m["year"]
        if m.get("occasion"):
            c["o"] = occasion_text(m["occasion"])
        c["oc"] = occasion_code(m.get("occasion"))
        if t0 and t0["book"] in BY_ID:
            c["r"] = fmt_ref(t0["book"], t0["ch"], t0.get("vs"), t0.get("ve"))
            c["b"] = t0["book"]
            c["bo"] = ORDER[t0["book"]] * 1000000 + t0["ch"] * 1000 + (t0.get("vs") or 0)
        if m.get("preacher"):
            c["p"] = m["preacher"]
        cat.append(c)
    os.makedirs(os.path.join(SITE, "data"))
    with open(os.path.join(SITE, "data", "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, separators=(",", ":"))

    total_words = sum(m["words"] for m in meta)
    years = [m["year"] for m in meta if m.get("year")]
    daily = build_home(meta, volumes, total_words, years)
    build_list(meta, volumes)
    build_volumes(meta, volumes)
    build_scripture(meta, texts, cites)
    build_search()
    build_about(meta, volumes, total_words, studies)
    n_quotes = quotes.build(page, SITE, meta)
    print(f"  Quotes page ({n_quotes} quotations)")
    story.check_quotes()
    story.life_page(page, meta)
    n_slides = story.story_page(SITE, meta, texts, daily, FONTS, collections.Counter(m["year"] for m in meta if m.get("year")))
    print(f"  About page and His Story ({n_slides} slides)")
    build_misc(meta)
    print(f"Site written to {os.path.relpath(SITE, HERE)}/ ({len(meta)} sermons, {len(studies)} with study guides).")
    if not args.no_index:
        run_pagefind(SITE)


def run_pagefind(site):
    cmd = [sys.executable, "-m", "pagefind", "--site", site]
    print("Indexing for search: " + " ".join(cmd), flush=True)
    try:
        subprocess.run(cmd, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        sys.exit(f"Pagefind failed ({e}). Install it with: pip install 'pagefind[extended]', "
                 "or build without the search index: spurgeon.py build --no-index")


def build_home(meta, volumes, total_words, years):
    root = ""
    famous = [(i, None) for i in ("1", "7", "52", "60", "139", "181", "227", "228", "349", "408", "573", "2067")]
    by_id = {m["id"]: m for m in meta}
    fam = "".join(sermon_li(by_id[i], root) for i, _ in famous if i in by_id)
    daily = []
    for m in sorted(meta, key=lambda m: (hash_id(m["id"]))):
        if m.get("preacher") or m["words"] < 2500 or not m["texts"]:
            continue
        doc_line = read_text(os.path.join(TEXTS, m["id"] + ".txt"))["text_line"]
        quote, _ = scripture_text_html(doc_line) if doc_line else ("", "")
        if not quote or len(quote) > 230:
            continue
        t0 = m["texts"][0]
        daily.append([m["id"], m["label"], m["title"], fmt_ref(t0["book"], t0["ch"], t0.get("vs"), t0.get("ve")),
                      fmt_date(m.get("date")), quote, m["volume"]])
        if len(daily) == 366:
            break
    daily_js = "<script>window.DAILY = " + json.dumps(daily, ensure_ascii=False) + ";</script>"
    body = f"""<section class="hero">
<div>
<h1>Read and search all {len(meta):,} of Spurgeon’s sermons</h1>
<p class="lead">Charles Haddon Spurgeon (1834–1892) preached to thousands every week in London. His sermons were printed
week by week and fill 63 volumes. Every one of them is here, free to read and search.</p>
<form class="searchbar" action="search/" method="get" role="search">
<input type="search" name="q" placeholder="Search every sermon: a word, a phrase in “quotes”, a name…" aria-label="Search the sermons">
<button class="primary" type="submit">Search</button>
</form>
<p class="small muted" style="margin-top:8px">Or browse <a href="sermons/">the full list</a>, <a href="scripture/">sermons by Bible passage</a>,
or <a href="#" id="random">open one at random</a>.</p>
</div>
<div class="portrait" id="pick"><p class="muted">Loading today’s sermon…</p></div>
</section>
{daily_js}
<a class="banner" href="story/">
<img src="assets/img/portrait-1885.jpg" alt="">
<span><b>His Story</b> The life of the “Prince of Preachers” in 23 slides: the snowy morning he was converted, the crowds,
the disaster, the depression, the last sermon.</span><span class="banner-go">Watch ▶</span></a>
<a class="qstrip" id="qstrip" href="quotes/" hidden></a>
<div class="tiles">
<div class="tile"><b>{len(meta):,}</b><span>sermons</span></div>
<div class="tile"><b>63</b><span>volumes, 1855–1917</span></div>
<div class="tile"><b>{total_words / 1e6:.1f} million</b><span>words</span></div>
<div class="tile"><b>{min(years)}–{max(years)}</b><span>years preached</span></div>
</div>
<div class="cards">
<div class="card"><h3>Preached on <span id="today-date">this day</span></h3><ul class="list" id="today"><li class="m">Loading…</li></ul></div>
<div class="card"><h3>Well-known sermons</h3><ul class="list">{fam}</ul></div>
<div class="card"><h3>Ways to explore</h3><ul class="list">
<li><a class="t" href="quotes/">Quotes</a><div class="m">Hundreds of his sayings, each linked to the sermon it comes from.</div></li>
<li><a class="t" href="search/">Full-text search</a><div class="m">Every word of every sermon, with filters for volume, year and book of the Bible.</div></li>
<li><a class="t" href="scripture/">By Scripture</a><div class="m">See which chapters he preached from, then read every sermon on a passage.</div></li>
<li><a class="t" href="sermons/">All sermons</a><div class="m">Sort and filter by title, text, date, volume or length.</div></li>
<li><a class="t" href="sermons/#volumes">By volume</a><div class="m">The New Park Street Pulpit (1–6) and the Metropolitan Tabernacle Pulpit (7–63).</div></li>
</ul></div>
</div>
"""
    page("index.html", SITE_NAME, body, root, active="",
         desc=f"Read and search all {len(meta):,} sermons of C. H. Spurgeon: the New Park Street Pulpit and Metropolitan Tabernacle Pulpit, by Scripture, date and volume.")
    return daily


def hash_id(s):
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) % 4294967296
    return h


def build_list(meta, volumes):
    root = "../"
    years = sorted({m["year"] for m in meta if m.get("year")})
    vols = sorted(volumes)
    books_used = sorted({m["texts"][0]["book"] for m in meta if m["texts"] and m["texts"][0]["book"] in BY_ID}, key=lambda b: ORDER[b])
    occ = ["Sunday morning", "Sunday evening", "Thursday evening", "Other weekday", "Not recorded"]
    vol_cards = "".join(f'<a href="{root}volumes/{v}/"><b>Volume {v}</b><span>{volumes[v]["year"]} · {volumes[v]["count"]} sermons</span></a>' for v in vols)
    body = f"""<h1 style="margin-top:0">All sermons</h1>
<p class="muted">Every sermon in the New Park Street Pulpit and the Metropolitan Tabernacle Pulpit. Filter the list, or click a column to sort it.
To search inside the sermons, use <a href="{root}search/">Search</a>.</p>
{year_chart(meta, root)}
<div class="filters">
<input type="search" id="f-q" placeholder="Filter by title, text, number or year" aria-label="Filter sermons">
<select id="f-year" aria-label="Year"><option value="">All years</option>{''.join(f'<option>{y}</option>' for y in years)}</select>
<select id="f-vol" aria-label="Volume"><option value="">All volumes</option>{''.join(f'<option value="{v}">Volume {v} ({volumes[v]["year"]})</option>' for v in vols)}</select>
<select id="f-occ" aria-label="Occasion"><option value="">Any occasion</option>{''.join(f'<option>{o}</option>' for o in occ)}</select>
<select id="f-book" aria-label="Book of the Bible"><option value="">Any book</option>{''.join(f'<option value="{b}">{E(BY_ID[b][1])}</option>' for b in books_used)}</select>
<button type="button" id="f-clear">Clear</button>
</div>
<p class="count" id="count" aria-live="polite">Loading…</p>
<div class="tablewrap"><table class="sermons" id="sermon-table">
<thead><tr><th><button data-k="v" aria-sort="ascending">No. ▲</button></th><th><button data-k="t">Title</button></th><th class="re"><button data-k="r">Text</button></th><th class="da"><button data-k="d">Preached</button></th><th><button data-k="v">Vol.</button></th></tr></thead>
<tbody></tbody></table></div>
<noscript><p>The interactive list needs JavaScript. Browse by volume instead:</p></noscript>
<h2 id="volumes">Volumes</h2>
<div class="vols">{vol_cards}</div>
"""
    page("sermons/index.html", "All sermons", body, root, active="sermons/",
         desc="The complete list of C. H. Spurgeon's 3,561 sermons, sortable by title, text, date and volume.")


def build_volumes(meta, volumes):
    root = "../../"
    by_vol = collections.defaultdict(list)
    for m in meta:
        by_vol[m["volume"]].append(m)
    vs = sorted(volumes)
    for v in vs:
        vol = volumes[v]
        items = "".join(sermon_li(m, root) for m in by_vol[v])
        prev_l = f'<a href="{root}volumes/{v - 1}/">← Volume {v - 1}</a>' if v - 1 in volumes else ""
        next_l = f'<a href="{root}volumes/{v + 1}/">Volume {v + 1} →</a>' if v + 1 in volumes else ""
        series = vol["series"]
        body = f"""<nav class="crumbs"><a href="{root}">Home</a> › <a href="{root}sermons/#volumes">Volumes</a> › Volume {v}</nav>
<p class="kicker">{E(series)}</p>
<h1 style="margin:.3rem 0 .4rem">Volume {v} ({vol['year']})</h1>
<p class="muted">{E(vol['title'])}. {len(by_vol[v])} sermons{f', from the <a href="{E(vol["pdf"])}">Spurgeon Gems PDF</a>' if vol.get('pdf') else ''}.</p>
<p>{prev_l} {' · ' if prev_l and next_l else ''} {next_l}</p>
<ul class="list">{items}</ul>
"""
        page(f"volumes/{v}/index.html", f"Volume {v} ({vol['year']}), {series}", body, root, active="sermons/",
             desc=f"The {len(by_vol[v])} sermons of C. H. Spurgeon in {series} Volume {v} ({vol['year']}).")


def build_scripture(meta, texts, cites):
    root = "../"
    by_book = collections.Counter()
    for (b, ch), lst in texts.items():
        by_book[b] += len(lst)
    chapters = sum(1 for k in texts)
    top = sorted(texts.items(), key=lambda kv: -len(kv[1]))[:12]
    top_html = "".join(f'<li><a href="{root}scripture/{slug(BY_ID[b][1])}/#c{ch}">{E(fmt_ref(b, ch))}</a> <span class="muted small">{len(lst)} sermons</span></li>' for (b, ch), lst in top)
    books = "".join(f'<a href="{root}scripture/{slug(name)}/">{E(name)} <span>{by_book[bid]}</span></a>' for bid, name, _, _ in BOOKS)
    body = f"""<h1 style="margin-top:0">Sermons by Scripture</h1>
<p class="muted">Each square is a chapter of the Bible, shaded by how many of Spurgeon’s sermons take their text from it.
He preached from {chapters:,} of the Bible’s 1,189 chapters. Click a chapter or a book to see the sermons.</p>
<div class="chart">{bible_grid(texts, cites, root)}</div>
<div class="cards" style="grid-template-columns: 1fr 2fr">
<div class="card"><h3>Most-preached chapters</h3><ol style="padding-left:20px;margin:0">{top_html}</ol></div>
<div class="card"><h3>Books</h3><div class="booklist">{books}</div></div>
</div>
"""
    page("scripture/index.html", "Sermons by Scripture", body, root, active="scripture/",
         desc="Spurgeon's sermons arranged by Bible book and chapter: every text he preached from.")
    root = "../../"
    for bid, name, short, nch in BOOKS:
        secs, nav = [], []
        for ch in range(1, nch + 1):
            preached = texts.get((bid, ch), [])
            cited = cites.get((bid, ch), [])
            label = f"{'Psalm' if bid == 'PSA' else name} {ch}"
            if not preached and not cited:
                nav.append(f'<span class="none" title="No sermons">{ch}</span>')
                continue
            nav.append(f'<a href="#c{ch}"{"" if preached else " class=none"} title="{len(preached)} sermons">{ch}</a>')
            preached = sorted(preached, key=lambda mt: (mt[1].get("vs") or 0, mt[0]["number"]))
            items = "".join(sermon_li(o, root) for o, _ in preached)
            also = ""
            if cited:
                also = '<p class="also">Also cited in: ' + ", ".join(
                    f'<a href="{root}sermons/{o["id"]}/">{E(o["title"])}</a> ({E(fmt_ref(t["book"], t["ch"], t.get("vs"), t.get("ve")))})' for o, t in cited[:30]) + "</p>"
            secs.append(f'<section class="chapter" id="c{ch}"><h2><a class="anchor" href="#c{ch}">{E(label)}</a> '
                        f'<span class="muted small">{len(preached)} sermon{"s" if len(preached) != 1 else ""}</span></h2>'
                        f'{f"<ul class=list>{items}</ul>" if items else ""}{also}</section>')
        total = sum(len(texts.get((bid, c), [])) for c in range(1, nch + 1))
        i = ORDER[bid]
        prev_b = BOOKS[i - 1] if i else None
        next_b = BOOKS[i + 1] if i + 1 < len(BOOKS) else None
        pn = " · ".join(x for x in (
            f'<a href="{root}scripture/{slug(prev_b[1])}/">← {E(prev_b[1])}</a>' if prev_b else "",
            f'<a href="{root}scripture/{slug(next_b[1])}/">{E(next_b[1])} →</a>' if next_b else "") if x)
        body = f"""<nav class="crumbs"><a href="{root}">Home</a> › <a href="{root}scripture/">Scripture</a> › {E(name)}</nav>
<h1 style="margin:.3rem 0 .4rem">Spurgeon’s sermons on {E(name)}</h1>
<p class="muted">{total} sermon{'s' if total != 1 else ''} with a text from {E(name)}. {pn}</p>
<nav class="chapnav" aria-label="Chapters">{''.join(nav)}</nav>
{''.join(secs) or '<p>No sermon in the collection takes its text from this book.</p>'}
"""
        page(f"scripture/{slug(name)}/index.html", f"Sermons on {name}", body, root, active="scripture/",
             desc=f"C. H. Spurgeon's {total} sermons on {name}, chapter by chapter.")


def build_search():
    root = "../"
    order = {name: ORDER[bid] for bid, name, _, _ in BOOKS}
    body = f"""<h1 style="margin-top:0">Search the sermons</h1>
<form id="search-form" class="searchbar" role="search">
<input type="search" id="q" name="q" autocomplete="off" placeholder="A word, a name, or a phrase in “quotes”" aria-label="Search the sermons" autofocus>
<button class="primary" type="submit">Search</button>
</form>
<div class="filters">
<select id="f-series" data-all="Both series" aria-label="Series"><option value="">Both series</option></select>
<select id="f-volume" data-all="All volumes" aria-label="Volume"><option value="">All volumes</option></select>
<select id="f-year" data-all="All years" aria-label="Year preached"><option value="">All years</option></select>
<select id="f-book" data-all="Any book (text)" aria-label="Book of the sermon's text"><option value="">Any book (text)</option></select>
<select id="f-occasion" data-all="Any occasion" aria-label="Occasion"><option value="">Any occasion</option></select>
<select id="f-sort" aria-label="Sort"><option value="">Best match first</option><option value="date">Oldest first</option><option value="number">By sermon number</option></select>
</div>
<p class="count" id="status" aria-live="polite">Loading the search index…</p>
<ul class="results" id="results"></ul>
<p><button type="button" id="more" hidden>Show more</button></p>
<noscript><p>Search needs JavaScript. You can still browse <a href="{root}sermons/">all sermons</a> or <a href="{root}scripture/">by Scripture</a>.</p></noscript>
<script>window.BOOK_ORDER = {json.dumps(order)};</script>
"""
    page("search/index.html", "Search", body, root, active="search/", scripts=("search.js",),
         desc="Full-text search of every sermon by C. H. Spurgeon.")


def build_about(meta, volumes, total_words, studies):
    root = "../../"
    others = [m for m in meta if m.get("preacher")]
    body = f"""<div class="narrow">
<nav class="crumbs"><a href="{root}">Home</a> › <a href="{root}about/">About</a> › This website</nav>
<h1 style="margin-top:0">About this website</h1>
<p class="muted">For Spurgeon’s life, see <a href="{root}about/">About Spurgeon</a> or watch <a href="{root}story/">His Story</a>.</p>
<p>{SITE_NAME} gathers the complete published sermons of Charles Haddon Spurgeon (1834–1892), pastor of the
New Park Street Chapel and then the Metropolitan Tabernacle in London, so that anyone can read them, search them and find
what he preached on any passage of Scripture.</p>
<h2>What is here</h2>
<p>All {len(meta):,} sermons printed in the <i>New Park Street Pulpit</i> (Volumes 1–6, 1855–1860) and the
<i>Metropolitan Tabernacle Pulpit</i> (Volumes 7–63, 1861–1917), about {total_words / 1e6:.1f} million words.
Spurgeon revised a sermon each week for the press; after his death in 1892 the publishers kept printing sermons from his
manuscripts and shorthand reports until 1917, so the later volumes contain sermons preached years before they were published.
Where the printed volume records it, each sermon shows when and where it was preached, the Scripture read and the hymns sung,
and the exposition he gave of the reading.</p>
<p>A few pieces in the volumes are not sermons by Spurgeon: addresses at the opening of the Metropolitan Tabernacle in 1861
by other ministers ({', '.join(E(m['preacher']) for m in others)}) and reports of public meetings. They are included and marked.</p>
<h2>Where the text comes from</h2>
<p>The sermons are in the public domain. The text is the <a href="https://www.spurgeongems.org/">Spurgeon Gems</a>
edition (a re-typeset text of the original Passmore &amp; Alabaster volumes, lightly modernised in spelling and in forms such as
“you” for “thee”), as gathered, checked and tagged in the <a href="https://github.com/elcafe7/spurgeon-json">spurgeon-json</a> collection.</p>
<p><b>Scripture is in the King James Version.</b> Spurgeon preached from the Authorised (King James) Version, but the edition
modernised the wording of his Bible quotations too. On this site the KJV wording has been put back: about 98,000 passages in the
sermons and expositions, wherever the printed words line up with the KJV word for word apart from the modernisation
(“ye” for “you”, “believeth” for “believes”, “for ever” for “forever” and so on), and the text printed under each sermon’s title.
Where Spurgeon paraphrased or quoted loosely, his words are left as printed. The KJV text is the public-domain Authorised Version.
For this site the page breaks of that edition were removed and the text divided into paragraphs at sentence boundaries,
following his numbered divisions; the paragraph breaks are therefore approximate. In a few hundred places the source edition’s
own web links had been cut out of the text, leaving small gaps. If you find an error, please
<a href="https://github.com/jjordanak/spurgeons-sermons/issues">report it</a>.</p>
<h2>How to use it</h2>
<ul>
<li><b>Search</b> finds any word or name in every sermon; put a phrase in quotes to match it exactly. Results can be narrowed by volume, year, occasion or the book of the sermon’s text, and the words you searched for are highlighted on the sermon page.</li>
<li><b>Scripture</b> shows which chapters he preached from. Each book has a page listing every sermon on each chapter, with the other sermons that cite it.</li>
<li><b>Sermons</b> lists all of them; sort or filter by title, text, date, volume or occasion.</li>
<li>On a sermon page, the outline beside the text follows his own numbered divisions; every paragraph has a link (¶) you can share.</li>
</ul>
<h2>Study guides</h2>
<p>A few sermons ({len(studies)} so far) have a study guide written by AI (Claude): a summary, an outline linked to the text,
memorable lines checked word for word against the sermon, his illustrations, application and discussion questions.
They are marked as AI-written and should be read alongside the sermon itself.</p>
<p class="muted small">Built {dt.date.today():%B %-d, %Y}. Site source: <a href="https://github.com/jjordanak/spurgeons-sermons">github.com/jjordanak/spurgeons-sermons</a>.</p>
</div>
"""
    page("about/site/index.html", "About this website", body, root, active="about/",
         desc="About Spurgeon's Sermons: the sources and how the site was made.")


def build_misc(meta):
    body = """<h1 style="margin-top:0">Page not found</h1>
<p>That page isn’t here. Try the <a href="/spurgeons-sermons/">home page</a>, <a href="/spurgeons-sermons/search/">search</a>
or the <a href="/spurgeons-sermons/sermons/">list of sermons</a>.</p>"""
    page("404.html", "Page not found", body, "/spurgeons-sermons/", desc="")
    urls = [SITE_URL, SITE_URL + "search/", SITE_URL + "sermons/", SITE_URL + "scripture/", SITE_URL + "quotes/", SITE_URL + "story/", SITE_URL + "about/", SITE_URL + "about/site/"]
    urls += [f"{SITE_URL}sermons/{m['id']}/" for m in meta]
    urls += [f"{SITE_URL}volumes/{v}/" for v in sorted({m['volume'] for m in meta})]
    urls += [f"{SITE_URL}scripture/{slug(b[1])}/" for b in BOOKS]
    with open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write("".join(f"<url><loc>{E(u)}</loc></url>\n" for u in urls))
        f.write("</urlset>\n")
    with open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n")
    with open(os.path.join(SITE, ".nojekyll"), "w") as f:
        f.write("")


SITE = os.path.join(HERE, "site")


def add_commands(sub):
    p = sub.add_parser("build", help="write the static site to site/ and index it with Pagefind")
    p.add_argument("--out", default=os.path.join(HERE, "site"))
    p.add_argument("--only", help="comma-separated sermon ids (for a quick look at a few pages)")
    p.add_argument("--no-index", action="store_true", help="skip the Pagefind search index")
    p.set_defaults(func=build)
