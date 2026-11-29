#!/usr/bin/env python3
"""Spurgeon's Sermons: build the study site for C. H. Spurgeon's 3,561 published sermons.

  python spurgeon.py import --source ../spurgeon-json   # source edition -> data/sermons.json + texts/
  python spurgeon.py study --dry-run                    # AI study guides (Claude Batch API) -> study/
  python spurgeon.py build                              # static site -> site/  (then: pagefind --site site)

See README.md for details.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from dates import heading_dates  # noqa: E402
from sermon_text import clean_sermon, title_from_heading, write_text  # noqa: E402

DATA = os.path.join(HERE, "data")
TEXTS = os.path.join(HERE, "texts")
STUDY = os.path.join(HERE, "study")
SITE = os.path.join(HERE, "site")


def load_overrides():
    path = os.path.join(HERE, "overrides.json")
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def clean_title(t):
    t = t.strip()
    t = re.sub(r"\s+N[oO0]\.?\s*\d+[A-Z]?\s*$", "", t)            # 'The Tabernacle of the Most High No 267'
    t = re.sub(r"\s+\d+[A-Z]\s+Written at .*$", "", t)          # 'The Numbered People 1457B Written at Mentone,'
    t = re.sub(r"\*+$", "", t.strip())                          # 'His Own Funeral Sermon*' (a footnote mark)
    t = re.sub(r"—\s+", "—", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip(" ,")


def sermon_ids(records):
    """Stable ids: the sermon number, with a/b for lettered sub-numbers (1451A -> '1451a')."""
    out = []
    for s in records:
        n = s["sermon_number"]
        m = re.search(r"Printed as No\. (\d+)([A-Z])", s.get("notes") or "")
        out.append(f"{n}{m.group(2).lower()}" if m else str(n))
    return out


def number_label(s, sid):
    m = re.search(r"Nos?\. (\d+)\s*[–-]\s*(\d+) combined|Sermons No\. (\d+) and (\d+) combined", s.get("notes") or "")
    if m:
        a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        return f"Nos. {a}–{b}"
    return "No. " + sid.upper()


_RESTORER = None


def _restore_doc(doc, texts_taken=()):
    """Put back the King James wording of Scripture in a cleaned sermon (see kjv.py)."""
    n = 0
    tt = [t for t in texts_taken if t.get("book") and t.get("chapter")]
    if doc["text_line"] and len(tt) == 1 and doc["text_line"].count("“") == 1:
        t = tt[0]
        new = _RESTORER.restore_text_line(doc["text_line"], t["book"], t["chapter"], t.get("verse_start"), t.get("verse_end"))
        if new != doc["text_line"]:
            doc["text_line"] = new
            n += 1
    for k, p in enumerate(doc["paras"]):
        doc["paras"][k], refs = _RESTORER.restore(p)
        n += len(refs)
    if doc["text_line"]:
        doc["text_line"], refs = _RESTORER.restore(doc["text_line"])
        n += len(refs)
    for sec in doc["sections"]:
        for k, p in enumerate(sec["paras"]):
            sec["paras"][k], refs = _RESTORER.restore(p)
            n += len(refs)
    return n


def _init_worker(use_kjv):
    global _RESTORER
    if use_kjv:
        from kjv import Restorer
        _RESTORER = Restorer()


def _import_one(item):
    s, sid = item
    doc = clean_sermon(s)
    kjv = _restore_doc(doc, s.get("texts_taken") or []) if _RESTORER else 0
    write_text(os.path.join(TEXTS, sid + ".txt"), doc)
    return {"heading": doc["heading"], "preacher": doc.get("preacher"), "kjv": kjv,
            "words": sum(len(p.split()) for p in doc["paras"]), "paras": len(doc["paras"])}


def cmd_import(args):
    src = args.source
    files = sorted(glob.glob(os.path.join(src, "new-park-street-pulpit", "*.json"))) + \
        sorted(glob.glob(os.path.join(src, "metropolitan-tabernacle-pulpit", "*.json")))
    if not files:
        sys.exit(f"No volume files found under {src} (expected new-park-street-pulpit/ and metropolitan-tabernacle-pulpit/).")
    overrides = load_overrides()
    os.makedirs(TEXTS, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    meta, volumes, items = [], [], []
    for f in files:
        v = json.load(open(f, encoding="utf-8"))
        recs = v["sermons"]
        volumes.append({"volume": v["volume"], "series": v["series"], "label": v["volume_label"],
                        "year": v["preaching_year"], "title": v["title"], "count": len(recs),
                        "pdf": (v.get("source") or {}).get("pdf_url")})
        for s, sid in zip(recs, sermon_ids(recs)):
            items.append((s, sid, v))
    import multiprocessing as mp
    use_kjv = not args.no_kjv
    with mp.Pool(args.workers, initializer=_init_worker, initargs=(use_kjv,)) as pool:
        docs = pool.map(_import_one, [(s, sid) for s, sid, _ in items], chunksize=16)
    kjv_total = 0
    for (s, sid, v), doc in zip(items, docs):
        ov = overrides.get(sid, {})
        kjv_total += doc["kjv"]
        d = dict(s.get("delivered") or {})
        hd = heading_dates(doc["heading"])
        src_date = d.get("date_iso")
        if src_date and (hd["delivered"] or hd["published"] or not 1853 <= int(src_date[:4]) <= 1892):
            src_date = None                      # trust the printed heading; the source sometimes took the publication date
        date = hd["delivered"] or src_date
        if date and not 1853 <= int(date[:4]) <= 1892:
            date = None
        occasion = hd["occasion"] if hd["delivered"] else (d.get("occasion") if src_date else None)
        texts = []
        for t in s.get("texts_taken") or []:
            if t.get("book_id") and t.get("chapter"):
                texts.append({"ref": t.get("reference_display"), "book": t["book_id"], "ch": t["chapter"],
                              "vs": t.get("verse_start"), "ve": t.get("verse_end")})
        xrefs = []
        for t in s.get("cross_references") or []:
            if t.get("book_id") and t.get("chapter"):
                xrefs.append({"ref": t.get("reference_display"), "book": t["book_id"], "ch": t["chapter"],
                              "vs": t.get("verse_start"), "ve": t.get("verse_end")})
        m = {
            "id": sid,
            "number": s["sermon_number"],
            "label": number_label(s, sid),
            "series": v["series"],
            "volume": v["volume"],
            "title": ov.get("title") or (clean_title(s["title"]) if 0 < len(clean_title(s["title"])) <= 100
                                         else title_from_heading(doc["heading"]) or clean_title(s["title"])[:100]),
            "scripture": s.get("scripture"),
            "date": date,
            "year": int(date[:4]) if date else None,
            "published": hd["published"],
            "occasion": occasion or (d.get("occasion") if date and date == d.get("date_iso") else None),
            "venue": d.get("venue"),
            "texts": texts,
            "xrefs": xrefs,
            "words": doc["words"],
            "paras": doc["paras"],
            "notes": s.get("notes"),
            "preacher": doc.get("preacher"),
        }
        m.update({k: v2 for k, v2 in ov.items() if k not in ("title",)})
        meta.append(m)
    with open(os.path.join(DATA, "sermons.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=0)
    with open(os.path.join(DATA, "volumes.json"), "w", encoding="utf-8") as f:
        json.dump(volumes, f, ensure_ascii=False, indent=1)
    words = sum(m["words"] for m in meta)
    print(f"Imported {len(meta)} sermons from {len(files)} volumes ({words:,} words in sermon bodies)"
          + (f"; restored the KJV wording of {kjv_total:,} Scripture passages." if use_kjv else "."))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("import", help="convert the source edition into data/sermons.json and texts/")
    p.add_argument("--source", required=True, help="path to a checkout of github.com/elcafe7/spurgeon-json")
    p.add_argument("--no-kjv", action="store_true", help="keep the source edition's modernised Scripture wording")
    p.add_argument("--workers", type=int, default=max(1, os.cpu_count() or 1), help="processes to use")
    p.set_defaults(func=cmd_import)

    import study
    study.add_commands(sub)
    if os.path.exists(os.path.join(HERE, "site_build.py")):
        import site_build
        site_build.add_commands(sub)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
