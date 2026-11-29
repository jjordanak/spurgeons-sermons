# Spurgeon's Sermons

A free study site for the complete published sermons of Charles Haddon Spurgeon: all 3,561 sermons of the
*New Park Street Pulpit* (Vols. 1–6) and the *Metropolitan Tabernacle Pulpit* (Vols. 7–63), text only.

Live site: https://jjordanak.github.io/spurgeons-sermons/

* **Search**: every word of every sermon (Pagefind), exact phrases in quotes, filters for series, volume, year,
  book of the text and occasion; matches are highlighted on the sermon page.
* **Scripture**: a map of the Bible's chapters shaded by how many sermons take their text from each, and a page per
  book listing every sermon chapter by chapter (plus sermons that cite the chapter).
* **Sermons**: the whole list, sortable and filterable, a chart of sermons by year, and a page per volume.
* **Sermon pages**: the text with his numbered divisions as an outline, a link on every paragraph, Scripture read and
  hymns sung, his exposition of the reading, previous/next, and other sermons on the same chapter.
* **Home**: a sermon for each day of the year, sermons preached on today's date, and well-known sermons.
* **Quotes** (`/quotes/`): 336 quotations, from his best-known sayings to lines chosen from across the sermons, by topic,
  searchable, with a quotation of the day; each links to its paragraph. The list is `quotes.json` (sermon, paragraph, exact
  words, topic); the build leaves out, with a warning, any quotation that no longer matches the text.
* **His Story** (`/story/`): his life in 23 full-screen slides: animated numbers and charts drawn from the sermons
  themselves, period pictures, and his own words linked to the paragraph they come from. Arrow keys, swipe, dots, autoplay (P),
  full screen (F); every slide has its own link (`/story/#10`).
* **About** (`/about/`): an illustrated biography with a timeline, including what he struggled with (depression, illness,
  criticism, controversy). Information about the website itself is at `/about/site/`.

## Layout

| Path | What it is |
|---|---|
| `data/sermons.json` | One record per sermon: number, title, volume, date preached, occasion, place, texts, cross-references |
| `data/volumes.json` | The 63 volumes |
| `texts/<id>.txt` | The cleaned text of each sermon (plain text; see the format in `sermon_text.py`). Can be corrected by hand |
| `study/<id>.json` | AI study guides (only a few so far, see below) |
| `overrides.json` | Hand fixes to titles and other fields, by sermon id |
| `web/` | Stylesheets, scripts, icon and pictures (`web/img/`, public domain, sources in `web/img/credits.json`) copied into the site |
| `story.py` | The About page and the His Story slideshow. Every quotation of Spurgeon is listed in `QUOTES` with its sermon and paragraph, and the build warns if one no longer matches the text |
| `spurgeon.py` | The command line: `import`, `study`, `build` |

Sermon ids are the sermon numbers; the lettered half-numbers printed in Vol. 25 and 27 are `1451a`, `1451b`, and so on.

## Publishing

Every push to `main` runs the **Build and publish the site** workflow (`.github/workflows/pages.yml`): it builds all the
pages, builds the search index, and publishes to GitHub Pages. It takes about 5–10 minutes. Nothing else is needed.

## Building locally

```bash
python3 -m venv .venv && .venv/bin/pip install "pagefind[extended]" anthropic
.venv/bin/python spurgeon.py build              # pages + search index -> site/
.venv/bin/python spurgeon.py build --no-index   # pages only (the full search index needs about 6 GB of memory)
python3 -m http.server 8000 --directory site    # then open http://localhost:8000
```

## Where the text comes from

The sermons are public domain. The text is the Spurgeon Gems edition as collected, checked and tagged in
[elcafe7/spurgeon-json](https://github.com/elcafe7/spurgeon-json) (CC0). `import` turns that collection into `data/` and
`texts/`: it removes the page breaks and rebuilds paragraphs at sentence boundaries (the source has no paragraph breaks),
starting a new paragraph at each of his divisions (I., II., ...); separates the printed heading, the text, the Scripture
reading, the hymns, the exposition and the editors' notes; strips leftover running heads; repairs the cross-references whose
promotional text the source had cut out; and takes the date preached from the printed heading (the source sometimes gives
the publication date instead).

It also puts back the **King James wording of Scripture** (`kjv.py`, using the public-domain KJV in `data/kjv.json`). The
source edition modernised Bible quotations ("you" for "ye", "believes" for "believeth"). Any stretch of six or more words that
lines up with a KJV passage word for word, apart from those modernisations, is replaced with the KJV words; stretches never
cross a quotation mark or the end of a sentence, so Spurgeon's own words and loose paraphrases stay as printed. The text under
each sermon's title is matched against its reference. About 98,000 passages are restored. `import --no-kjv` keeps the
modernised wording. To re-import after the source is updated:

```bash
git clone https://github.com/elcafe7/spurgeon-json ../spurgeon-json
.venv/bin/python spurgeon.py import --source ../spurgeon-json    # rewrites data/ and texts/ (hand edits to texts/ are lost)
```

## AI study guides (optional)

A study guide adds to a sermon page: the sermon in one sentence, an overview, an outline linked to the paragraphs,
5 memorable lines (each checked word for word against the text), his illustrations, application for today, discussion
questions, notes on old names and terms, and topics. Four sermons have one so far (Nos. 1, 1153, 2067 and 3006), as samples.
They are written by Claude through the Anthropic API; the instructions are in `prompt.md` and the topic list in `topics.json`.

```bash
# API key: export ANTHROPIC_API_KEY=... or save it alone in ~/.config/anthropic/api_key
.venv/bin/python spurgeon.py study --dry-run                 # how many and the estimated cost
.venv/bin/python spurgeon.py study --volumes 1-6             # a part (Batch API, half price; asks before spending)
.venv/bin/python spurgeon.py study                           # everything without a guide
.venv/bin/python spurgeon.py study --collect                 # pick up batches if the script was stopped
git add study && git commit -m "Study guides" && git push    # the site rebuilds itself
```

Measured cost for all 3,561 sermons at Batch API prices: about $140 with Claude Opus 5.5 (the default), $70 with
`--model claude-sonnet-5-5`, $4 with `--model claude-haiku-5-5` (Haiku picked weaker quotes and some wrong topics in a test).
Only sermons without a guide are sent, so it can be done a few volumes at a time.
