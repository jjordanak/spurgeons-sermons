"""AI study guides for each sermon, written by Claude through the Anthropic API (Message Batches, half price).

  python spurgeon.py study --dry-run          # what would run and the estimated cost
  python spurgeon.py study --max-new 5 --sync # try a few, one request at a time
  python spurgeon.py study                    # everything that has no study guide yet (asks first)
  python spurgeon.py study --collect          # pick up batches submitted earlier

Each guide is saved as study/<id>.json. Only sermons without a guide are sent.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata

from bible import fmt_ref, parse_ref
from sermon_text import read_text

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TEXTS = os.path.join(HERE, "texts")
STUDY = os.environ.get("SPURGEON_STUDY_DIR") or os.path.join(HERE, "study")
STATE = os.path.join(DATA, "study_batches.json")

PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
OUT_GUESS = 2600          # output tokens per sermon including thinking, for the estimate only
CHUNK = 400               # requests per batch


def topics():
    groups = json.load(open(os.path.join(HERE, "topics.json"), encoding="utf-8"))
    return [t for g in groups for t in g["topics"]]


def schema():
    s = lambda: {"type": "string"}  # noqa: E731
    i = lambda: {"type": "integer"}  # noqa: E731
    obj = lambda props: {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}  # noqa: E731
    arr = lambda item: {"type": "array", "items": item}  # noqa: E731
    return obj({
        "one_sentence": s(),
        "overview": s(),
        "intro": obj({"para": i(), "summary": s()}),
        "points": arr(obj({"para": i(), "title": s(), "summary": s(), "scripture": arr(s())})),
        "conclusion": obj({"para": i(), "summary": s()}),
        "quotes": arr(obj({"para": i(), "text": s()})),
        "illustrations": arr(obj({"para": i(), "title": s(), "summary": s()})),
        "application": arr(s()),
        "questions": arr(s()),
        "terms": arr(obj({"term": s(), "note": s()})),
        "topics": arr({"type": "string", "enum": topics()}),
    })


def system_prompt():
    base = open(os.path.join(HERE, "prompt.md"), encoding="utf-8").read().strip()
    return base + "\n\nAllowed topics: " + "; ".join(topics()) + "."


def sermon_prompt(meta, doc):
    head = [f"Title: {meta['title']}", f"Number: {meta['label']} ({meta['series']}, Volume {meta['volume']})"]
    when = ", ".join(x for x in (meta.get("occasion"), meta.get("date") or (f"date not recorded, published {meta['published']}" if meta.get("published") else None)) if x)
    if when:
        head.append(f"Delivered: {when}" + (f", {meta['venue']}" if meta.get("venue") else ""))
    if meta.get("preacher"):
        head.append(f"Preacher: {meta['preacher']} (not Spurgeon)")
    head.append(f"Printed heading: {doc['heading']}")
    if doc["text_line"]:
        head.append(f"Text: {doc['text_line']}")
    body = "\n\n".join(f"[{n}] {p}" for n, p in enumerate(doc["paras"], 1))
    return "\n".join(head) + "\n\nSermon:\n\n" + body


def params(meta, doc, model, effort):
    return {
        "model": model,
        "max_tokens": 16000,
        "system": [{"type": "text", "text": system_prompt(), "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": sermon_prompt(meta, doc)}],
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema()}},
    }


# ----------------------------------------------------------------------------------------------
# checking and tidying what comes back
# ----------------------------------------------------------------------------------------------
def _norm(x):
    x = unicodedata.normalize("NFKC", x).lower()
    x = x.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("—", " ").replace("–", " ")
    return re.sub(r"[^a-z0-9' ]+", " ", x).split()


def locate(text, paras, hint):
    """Paragraph number (1-based) containing `text` word for word (ignoring punctuation), preferring `hint`."""
    q = " ".join(_norm(text))
    if not q:
        return None
    order = [hint] + [n for n in range(1, len(paras) + 1) if n != hint] if 1 <= (hint or 0) <= len(paras) else range(1, len(paras) + 1)
    for n in order:
        if q in " ".join(_norm(paras[n - 1])):
            return n
    return None


def tidy(data, doc):
    """Clamp paragraph numbers, keep sections in order, check quotes against the text, normalize scripture."""
    n = len(doc["paras"])
    clamp = lambda v: max(1, min(int(v or 1), n))  # noqa: E731
    data["intro"]["para"] = clamp(data["intro"].get("para"))
    for p in data["points"]:
        p["para"] = clamp(p.get("para"))
        refs = []
        for r in p.get("scripture", []):
            pr = parse_ref(r)
            if pr:
                f = fmt_ref(*pr)
                if f not in refs:
                    refs.append(f)
        p["scripture"] = refs
    data["points"].sort(key=lambda p: p["para"])
    data["conclusion"]["para"] = clamp(data["conclusion"].get("para"))
    kept, dropped = [], 0
    for q in data.get("quotes", []):
        q["text"] = q["text"].strip().strip('"“”').strip()
        where = locate(q["text"], doc["paras"], q.get("para"))
        if where:
            q["para"] = where
            kept.append(q)
        else:
            dropped += 1
    data["quotes"] = kept
    if dropped:
        data["quotes_dropped"] = dropped
    for il in data.get("illustrations", []):
        il["para"] = clamp(il.get("para"))
    data["topics"] = list(dict.fromkeys(data.get("topics", [])))[:4]
    return data


# ----------------------------------------------------------------------------------------------
def client():
    try:
        import anthropic  # type: ignore
    except ImportError:
        sys.exit("The Anthropic SDK is not installed: pip install anthropic")
    if os.environ.get("ANTHROPIC_API_KEY"):
        return anthropic, anthropic.Anthropic()
    path = os.path.expanduser("~/.config/anthropic/api_key")
    if os.path.exists(path):
        return anthropic, anthropic.Anthropic(api_key=open(path, encoding="utf-8").read().strip())
    sys.exit("No Anthropic API key: export ANTHROPIC_API_KEY=... or save it alone in ~/.config/anthropic/api_key")


def load_meta():
    return json.load(open(os.path.join(DATA, "sermons.json"), encoding="utf-8"))


def save(sid, data, msg, doc):
    os.makedirs(STUDY, exist_ok=True)
    data = tidy(data, doc)
    u = msg.usage
    data.update({"id": sid, "model": msg.model, "generated": dt.date.today().isoformat(),
                 "usage": {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                           "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
                           "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0}})
    tmp = os.path.join(STUDY, sid + ".json.part")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(STUDY, sid + ".json"))
    return data


def message_json(msg):
    if msg.stop_reason == "refusal":
        raise RuntimeError("the model declined (refusal)")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("output hit max_tokens")
    return json.loads(next(b.text for b in msg.content if b.type == "text"))


def cost_of(usage_list, model, batch):
    pin, pout = PRICES.get(model, (0, 0))
    k = 0.5 if batch else 1.0
    total = 0.0
    for u in usage_list:
        total += (u["input_tokens"] * pin + u.get("cache_creation_input_tokens", 0) * pin * 1.25
                  + u.get("cache_read_input_tokens", 0) * pin * 0.1 + u["output_tokens"] * pout) / 1e6 * k
    return total


def run(args):
    if args.collect:
        return collect(args)
    meta = load_meta()
    if args.ids:
        want = set(args.ids.split(","))
        meta = [m for m in meta if m["id"] in want]
    if args.volumes:
        lo, _, hi = args.volumes.partition("-")
        meta = [m for m in meta if int(lo) <= m["volume"] <= int(hi or lo)]
    pending = set()
    if os.path.exists(STATE):
        for b in json.load(open(STATE, encoding="utf-8")):
            pending.update(b["ids"])
    todo = [m for m in meta if (args.refresh or not os.path.exists(os.path.join(STUDY, m["id"] + ".json")))
            and m["id"] not in pending]
    if args.max_new:
        todo = todo[:args.max_new]
    if not todo:
        print("Every selected sermon already has a study guide" + (" or is in a pending batch (run --collect)." if pending else "."))
        return
    pin, pout = PRICES.get(args.model, (0, 0))
    sys_tok = len(system_prompt()) / 4.2
    in_tok = sum(sum(len(p) for p in read_text(os.path.join(TEXTS, m["id"] + ".txt"))["paras"]) / 4.2 + 150 for m in todo)
    in_tok += sys_tok * len(todo)
    out_tok = OUT_GUESS * len(todo)
    k = 1 if args.sync else 0.5
    cost = (in_tok * pin + out_tok * pout) / 1e6 * k
    print(f"{len(todo)} sermons with {args.model} (effort {args.effort}, "
          f"{'one request at a time' if args.sync else 'Batch API, half price'}): about {in_tok / 1e6:.1f}M input "
          f"and {out_tok / 1e6:.1f}M output tokens, estimated ${cost:,.2f}")
    if args.dry_run:
        return
    if not args.yes and input("Go ahead? [y/N] ").strip().lower() not in ("y", "yes"):
        return
    anthropic, cl = client()
    if args.sync:
        return run_sync(anthropic, cl, todo, args)
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming  # type: ignore
    from anthropic.types.messages.batch_create_params import Request  # type: ignore
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else []
    for i in range(0, len(todo), args.chunk):
        part = todo[i:i + args.chunk]
        reqs = []
        for m in part:
            doc = read_text(os.path.join(TEXTS, m["id"] + ".txt"))
            reqs.append(Request(custom_id=m["id"], params=MessageCreateParamsNonStreaming(**params(m, doc, args.model, args.effort))))
        try:
            batch = cl.messages.batches.create(requests=reqs)
        except anthropic.APIStatusError as e:
            print(f"Batch submission failed ({e.status_code}): {e.message}")
            break
        state.append({"batch_id": batch.id, "model": args.model, "created": dt.datetime.now().isoformat(timespec="seconds"),
                      "ids": [m["id"] for m in part]})
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
        print(f"Submitted batch {batch.id}: {len(reqs)} sermons ({part[0]['label']} to {part[-1]['label']})", flush=True)
    print("Batches usually finish within an hour. Waiting for results (Ctrl-C is safe; run `study --collect` later).")
    collect(args)


def run_sync(anthropic, cl, todo, args):
    usages = []
    for n, m in enumerate(todo, 1):
        doc = read_text(os.path.join(TEXTS, m["id"] + ".txt"))
        p = params(m, doc, args.model, args.effort)
        try:
            if args.model in ("claude-opus-5-5", "claude-sonnet-5-5"):
                msg = cl.beta.messages.create(**p, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            else:
                msg = cl.messages.create(**p)
            data = save(m["id"], message_json(msg), msg, doc)
            usages.append(data["usage"])
            print(f"[{n}/{len(todo)}] {m['label']} {m['title']}: {msg.usage.input_tokens:,} in, {msg.usage.output_tokens:,} out"
                  + (f", {data['quotes_dropped']} quote(s) dropped" if data.get("quotes_dropped") else ""), flush=True)
        except anthropic.APIStatusError as e:
            print(f"[{n}/{len(todo)}] {m['label']}: API error {e.status_code}: {e.message}")
            if e.status_code in (400, 401, 403) and "credit" in str(e.message).lower():
                break
        except (anthropic.APIConnectionError, RuntimeError, json.JSONDecodeError, StopIteration, KeyError) as e:
            print(f"[{n}/{len(todo)}] {m['label']}: failed ({type(e).__name__}: {e})")
    print(f"\n{len(usages)} study guides written; cost about ${cost_of(usages, args.model, batch=False):.2f}")


def collect(args):
    if not os.path.exists(STATE):
        print("No batches pending.")
        return
    anthropic, cl = client()
    meta = {m["id"]: m for m in load_meta()}
    state = json.load(open(STATE, encoding="utf-8"))
    while True:
        done = True
        for b in state:
            batch = cl.messages.batches.retrieve(b["batch_id"])
            c = batch.request_counts
            b["status"] = batch.processing_status
            print(f"{dt.datetime.now():%H:%M} {b['batch_id'][-8:]} {batch.processing_status}: {c.succeeded} done, "
                  f"{c.processing} processing, {c.errored} errored", flush=True)
            if batch.processing_status != "ended":
                done = False
        ended = [b for b in state if b.get("status") == "ended"]
        for b in ended:
            ok, failed, usages = 0, [], []
            for r in cl.messages.batches.results(b["batch_id"]):
                sid = r.custom_id
                if r.result.type != "succeeded":
                    err = getattr(getattr(r.result, "error", None), "error", None)
                    failed.append(f"{sid}: {r.result.type} {getattr(err, 'message', '')}")
                    continue
                msg = r.result.message
                try:
                    doc = read_text(os.path.join(TEXTS, sid + ".txt"))
                    data = save(sid, message_json(msg), msg, doc)
                    usages.append(data["usage"])
                    ok += 1
                except (RuntimeError, json.JSONDecodeError, StopIteration, KeyError) as e:
                    failed.append(f"{sid}: {type(e).__name__}: {e}")
            print(f"Batch {b['batch_id']}: {ok} saved, {len(failed)} failed, about ${cost_of(usages, b['model'], batch=True):.2f}")
            for f_ in failed[:20]:
                print("   ", f_)
            with open(os.path.join(DATA, "study_log.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"batch_id": b["batch_id"], "model": b["model"], "ended": dt.datetime.now().isoformat(timespec="seconds"),
                                    "saved": ok, "failed": failed, "cost": round(cost_of(usages, b["model"], batch=True), 2)}) + "\n")
        state = [b for b in state if b.get("status") != "ended"]
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
        if not state:
            os.remove(STATE)
            print("All batches collected. Run `python spurgeon.py build` to rebuild the site.")
            return
        if done:
            continue
        time.sleep(120)


def add_commands(sub):
    p = sub.add_parser("study", help="AI study guides with Claude (Batch API)")
    p.add_argument("--model", default="claude-opus-5-5", choices=sorted(PRICES))
    p.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    p.add_argument("--ids", help="comma-separated sermon ids")
    p.add_argument("--volumes", help="volume or range, e.g. 1-6")
    p.add_argument("--max-new", type=int, default=0)
    p.add_argument("--chunk", type=int, default=CHUNK, help="requests per batch")
    p.add_argument("--sync", action="store_true", help="one request at a time (full price) instead of the Batch API")
    p.add_argument("--refresh", action="store_true", help="redo sermons that already have a guide")
    p.add_argument("--collect", action="store_true", help="wait for and save results of submitted batches")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", action="store_true", help="don't ask before spending")
    p.set_defaults(func=run)
