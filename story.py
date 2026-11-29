"""The 'About' page (Spurgeon's life) and the 'His Story' slideshow.

Every quotation from Spurgeon is taken from the sermon texts in this repository and checked at build time; each one links
to the paragraph it comes from. Other facts are from his Autobiography and standard biographies (see the About page)."""
import collections
import html
import json
import os
import re

from bible import BOOKS, BY_ID
from sermon_text import read_text

E = html.escape
HERE = os.path.dirname(os.path.abspath(__file__))
TEXTS = os.path.join(HERE, "texts")
WEB = os.path.join(HERE, "web")

# (sermon id, paragraph, exact words) - checked against the text when the site is built
QUOTES = {
    "look": ("375", 29, "Young man, look! In God’s name, look and look now!” I did look, blessed be God!"),
    "miserable": ("375", 29, "Stooping down, he looked under the gallery and said—“Young man, you are very miserable.” So I was, but I had not been accustomed to be addressed in that way."),
    "snow": ("375", 28, "Now that day was so snowy that there were very few people there, and the minister did not come; I think he was snowed up. But they found out some poor man, a local preacher, and he was put into the pulpit."),
    "despond": ("375", 27, "I had been for years as a child in secret the prey of the most desponding feelings. One thought had crushed me. I was a sinner, and God was angry with the wicked every day."),
    "looked": ("60", 1, "I looked that moment! The grace of faith was vouchsafed to me in the same instant"),
    "never_forget": ("60", 1, "I shall never forget that day while memory holds its place"),
    "catastrophe": ("101", 1, "I had thought that the quiet and repose of the last fortnight had removed the effects of that terrible catastrophe. I feel somewhat of those same painful emotions which well-nigh prostrated me before."),
    "forgiveness": ("101", 1, "God forgive those who were the instigators of that horrid act! They have my forgiveness from the depths of my soul. It shall not stop us, however!"),
    "blessings": ("368", 20, "That frightful calamity, the impression of which can never be erased from my mind, turned out, in the providence of God, to be one of the most wonderful means of turning public attention to special services."),
    "slanderer": ("340", 23, "And now I would not stop a liar’s mouth if I could, nor would I stop a slanderer if it were in my power, except it were that he might not sin, for all these things tend to our profit"),
    "person_of_christ": ("369", 3, "I would propose that the subject of the ministry of this house, as long as this platform shall stand, and as long as this house shall be frequented by worshippers, shall be the person of Jesus Christ."),
    "depression": ("692", 25, "I am the subject of depressions of spirit so fearful that I hope none of you ever get to such extremes of wretchedness as I go through, but I always get back again by this—I know I trust Christ."),
    "spring": ("692", 25, "Because He lives, I shall live also—and I spring to my feet again and fight with my depressions of spirit, and get the victory through it"),
    "risca": ("349", 10, "if sinners will be damned, at least let them leap to hell over our bodies! And if they will perish, let them perish with our arms about their knees, imploring them to stay"),
    "new_theology": ("2067", 6, "But I hear now, according to the new theology, that the chief end of God is to glorify man and enjoy him forever. Yet this is the turning of things upside down!"),
    "captain": ("2208", 28, "He is the most magnanimous of captains! There never was His like among the choicest of princes! He is always to be found in the thickest part of the battle. When the wind blows cold, He always takes the bleak side of the hill."),
    "forty_years": ("2208", 28, "These 40 years and more have I served Him, blessed be His name! And I have had nothing but love from Him."),
    "service_is_life": ("2208", 28, "His service is life, peace, joy! Oh, that you would enter in it at once!"),
}


def _norm(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')).strip()


def check_quotes():
    bad = []
    for key, (sid, n, text) in QUOTES.items():
        paras = read_text(os.path.join(TEXTS, sid + ".txt"))["paras"]
        if n > len(paras) or _norm(text) not in _norm(paras[n - 1]):
            bad.append(f"{key} (No. {sid} ¶{n})")
    if bad:
        print("WARNING: quotations not found where expected: " + ", ".join(bad))


def qlink(key, root, label=None):
    sid, n, _ = QUOTES[key]
    return f'<a href="{root}sermons/{sid}/#p{n}">{E(label or "Read it in the sermon")} →</a>'


def qtext(key):
    return E(QUOTES[key][2])


def word_stats(meta):
    words = ["God", "Christ", "Jesus", "love", "grace", "heaven", "blood", "mercy", "sinner", "sinners", "cross"]
    wre = re.compile(r"\b(" + "|".join(words) + r")\b", re.I)
    cnt, mention, christ = collections.Counter(), collections.Counter(), 0
    for m in meta:
        t = "\n".join(read_text(os.path.join(TEXTS, m["id"] + ".txt"))["paras"])
        seen = set()
        for w in wre.findall(t):
            k = w.lower()
            cnt[k] += 1
            seen.add(k)
        for k in seen:
            mention[k] += 1
        if "christ" in seen or "jesus" in seen:
            christ += 1
    cnt["sinner(s)"] = cnt.pop("sinner", 0) + cnt.pop("sinners", 0)
    return cnt, christ


def credits():
    path = os.path.join(WEB, "img", "credits.json")
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []


# ------------------------------------------------------------------------------------------------
# About: Spurgeon's life
# ------------------------------------------------------------------------------------------------
TIMELINE = [
    ("1834", "Born 19 June at Kelvedon, Essex"),
    ("1844", "A visiting missionary, Richard Knill, predicts he will preach to multitudes"),
    ("1850", "Converted on 6 January in a Primitive Methodist chapel in Colchester; baptized 3 May"),
    ("1851", "Pastor of the village chapel at Waterbeach, aged 17"),
    ("1854", "Called to New Park Street Chapel, Southwark, aged 19"),
    ("1855", "His sermons begin to be printed every week"),
    ("1856", "Marries Susannah Thompson; twin sons born; seven die in the Surrey Gardens panic; Pastors’ College begun"),
    ("1857", "Preaches to 23,654 people at the Crystal Palace"),
    ("1861", "The Metropolitan Tabernacle opens"),
    ("1864", "The “Baptismal Regeneration” sermon"),
    ("1865", "Starts The Sword and the Trowel magazine"),
    ("1867", "Stockwell Orphanage opens"),
    ("1875", "Susannah starts the Book Fund for poor pastors"),
    ("1887", "The Downgrade Controversy; leaves the Baptist Union"),
    ("1891", "Last sermon at the Tabernacle, 7 June"),
    ("1892", "Dies at Mentone, France, 31 January, aged 57"),
    ("1917", "The last of his sermons is published, Volume 63"),
]


def life_page(page, meta, root="../"):
    by_id = {m["id"]: m for m in meta}
    posthumous = sum(1 for m in meta if m["number"] >= 2242)
    total_words = sum(m["words"] for m in meta)
    tl = "".join(f"<li><b>{y}</b><span>{E(t)}</span></li>" for y, t in TIMELINE)
    img = lambda f, alt, cap, cls="fig": (f'<figure class="{cls}"><img src="{root}assets/img/{f}" alt="{E(alt)}" loading="lazy">'  # noqa: E731
                                          f"<figcaption>{cap}</figcaption></figure>")
    s = lambda sid: f'<a href="{root}sermons/{sid}/">{E(by_id[sid]["title"])}</a>, No. {sid}'  # noqa: E731
    cred = "".join(f'<li><a href="{E(c["source"])}">{E(c["title"][5:])}</a> — {E(c["license"] or "")}</li>' for c in credits())
    body = f"""<div class="life">
<header class="life-hero">
<img src="{root}assets/img/portrait-1885.jpg" alt="Portrait of Charles Haddon Spurgeon by Alexander Melville, 1885">
<div>
<p class="kicker">About Spurgeon</p>
<h1>Charles Haddon Spurgeon, 1834–1892</h1>
<p class="lead">A country boy with no college degree who became the most famous preacher in Victorian London, preached to
millions, founded a college and an orphanage, wrote more than anyone could read, and fought depression and illness for most
of his life. These are the pages of his life, with his own words wherever he told the story himself.</p>
<p><a class="btn primary" href="{root}story/">▶ Watch his story in slides</a> <a class="btn" href="{root}sermons/">Read his sermons</a></p>
</div>
</header>

<div class="life-grid">
<article class="life-body">

<h2 id="childhood">A boy among the Puritans</h2>
<p>Spurgeon was born on 19 June 1834 at Kelvedon in Essex, the son and grandson of Independent (Congregational) ministers.
He spent much of his early childhood in his grandfather’s manse at Stambourne, where he read his way through the old Puritan
books and fell in love with John Bunyan’s <i>Pilgrim’s Progress</i>; he said later that he had read it more than a
hundred times. In 1844 a missionary, Richard Knill, stayed with the family and told them that the ten-year-old would one day
preach the gospel to great multitudes.</p>

<h2 id="conversion">“Look unto me”</h2>
<p>As a teenager he was miserable about his sin and could find no peace. In his own words: <q>{qtext('despond')}</q></p>
<p>On Sunday 6 January 1850, aged fifteen, a snowstorm stopped him on his way to church and he turned into a small
Primitive Methodist chapel in Artillery Street, Colchester. He told the story many times; this is how he told it in the first
week of the Metropolitan Tabernacle:</p>
<blockquote class="pull"><p>{qtext('snow')} … The text was, “Look unto Me, and be you saved, all the ends of the earth.” … {qtext('miserable')}
… “{qtext('look')}</p><cite>{s('375')}, 1861. {qlink('look', root)}</cite></blockquote>
<p>Six years later, on the anniversary, he preached on the same text, Isaiah 45:22, and told the story again:
<q>{qtext('looked')}.</q> <q>{qtext('never_forget')}.</q> ({s('60')})</p>

<h2 id="boy-preacher">The boy preacher</h2>
<p>He was baptized on 3 May 1850 in the River Lark at Isleham and moved to Cambridge, where he taught in a Sunday school. That
winter a friend asked him to walk out with him to a cottage meeting at Teversham, and only on the way did Spurgeon discover
that he was the one expected to preach. He was sixteen. Within a year he was pastor of the little Baptist chapel at
Waterbeach, a village of farm labourers, and the chapel filled.</p>
{img('young-pulpit.jpg', 'Young Spurgeon in the pulpit', 'Spurgeon as a young man in the pulpit of New Park Street Chapel.')}
<p>He never went to college. A meeting with the principal of Regent’s Park College was missed when a maid showed him into the
wrong room, and as he walked away afterwards the words came to him, “Seekest thou great things for thyself? Seek them not.”
He stayed with his villagers, and never had formal theological training.</p>

<h2 id="london">London at nineteen</h2>
{img('new-park-street.jpg', 'New Park Street Chapel, Southwark', 'New Park Street Chapel, Southwark, when he became its pastor.')}
<p>In December 1853 he was invited to preach at New Park Street Chapel in Southwark, a historic church (Benjamin Keach and John
Gill had been its pastors) with a large building and a small, dwindling congregation. In April 1854, aged nineteen, he became
its pastor. Within months people were queueing in the street. The chapel was enlarged; meanwhile the congregation moved to
Exeter Hall on the Strand and then to the Surrey Gardens Music Hall, the largest hall in London. At twenty-two he was the
most popular preacher of the day.</p>
<p>From 1855 a sermon was printed every week, taken down in shorthand as he preached, corrected by him the next day and sold
for a penny. They were read all over the world; when David Livingstone died in Africa in 1873, a worn copy of one was found
among his things, marked “Very good, D.L.”</p>
{img('caricature-1870.jpg', 'Caricature of Spurgeon in Vanity Fair, 1870', 'Fame had a price: a Vanity Fair caricature of 1870 by Carlo Pellegrini. The press attacked him from his first year in London.', 'fig right')}
<p>Fame brought ridicule. The first attack in print came in January 1855 and the newspapers mocked his youth, his Essex
manners and his popularity for years. His answer, in 1860: <q>{qtext('slanderer')}</q> ({s('340')})</p>

<h2 id="susannah">Susannah</h2>
{img('garden-1856.jpg', 'Charles and Susannah Spurgeon in their garden', 'Charles and Susannah soon after their marriage.')}
<p>On 8 January 1856 he married Susannah Thompson, who had first heard him preach at New Park Street. Their twin sons, Charles
and Thomas, were born on 20 September 1856. From 1869, after an operation, Susannah was largely an invalid and was often too ill
to hear her husband preach. From her room she started the Book Fund in 1875, which by her death had given some 200,000 books to
poor ministers, and after his death she edited his four-volume <i>Autobiography</i>.</p>

<h2 id="disaster">The Surrey Gardens disaster</h2>
{img('surrey-music-hall.jpg', 'Spurgeon preaching in the Surrey Gardens Music Hall', 'A service in the Surrey Gardens Music Hall (engraving, 1858).', 'fig wide')}
<p>On the evening of 19 October 1856 he preached in the Music Hall for the first time: 10,000 people inside and as many outside.
Someone shouted “Fire!” There was no fire, but in the crush to get out seven people were killed and many were
injured. Spurgeon, twenty-two years old, was overwhelmed; for years afterwards he would be moved to tears without knowing why.
Two weeks later he returned to his pulpit:</p>
<blockquote class="pull"><p>I almost regret, this morning, that I have ventured to occupy this pulpit because I feel utterly unable to preach to you for your profit.
{qtext('catastrophe')} … {qtext('forgiveness')}</p><cite>{s('101')}, 2 November 1856. {qlink('forgiveness', root)}</cite></blockquote>

<h2 id="crystal-palace">23,654 people</h2>
<p>On 7 October 1857, a national day of fasting and prayer after the Indian rebellion, he preached at the Crystal Palace to
23,654 people, the largest crowd of his life. A day or two before, testing the acoustics, he called out “Behold the Lamb of God,
which taketh away the sin of the world.” A workman in one of the galleries heard it, went home, and was converted. ({s('154')})</p>

<h2 id="tabernacle">The Metropolitan Tabernacle</h2>
{img('tabernacle.jpg', 'The Metropolitan Tabernacle', 'The Metropolitan Tabernacle at Elephant and Castle, opened in 1861.', 'fig wide')}
<p>The church built the Metropolitan Tabernacle at Elephant and Castle: the largest church building of its day, with 5,000 seats
and room for 1,000 more standing. It opened on 18 March 1861, paid for in full. Here he preached for thirty years, twice every
Sunday and on Thursday evenings; by 1891 the church had 5,311 members. In his first sermon there he set its course:</p>
<blockquote class="pull"><p>{qtext('person_of_christ')}</p><cite>{s('369')}, 25 March 1861. {qlink('person_of_christ', root)}</cite></blockquote>

<h2 id="work">Beyond the pulpit</h2>
<div class="figpair">{img('pastors-college.jpg', 'The Pastors’ College', 'The Pastors’ College.')}{img('stockwell-orphanage.jpg', 'Stockwell Orphanage', 'Stockwell Orphanage, 1876.')}</div>
<p>The Tabernacle became a hive. The <b>Pastors’ College</b> (begun in 1856 with a single student) trained hundreds of
preachers, many from poor homes. <b>Stockwell Orphanage</b> opened in 1867 for boys, and later for girls. Colporteurs carried
Bibles and books from door to door; there were almshouses, mission halls, Sunday schools and ragged schools; by his fiftieth
birthday in 1884 the church ran 69 societies and institutions. He opposed slavery outright and refused fellowship to
slaveholders, though it cost him readers and sales in the American South.</p>
<p>He also wrote constantly: the monthly magazine <i>The Sword and the Trowel</i> (from 1865); <i>The Treasury of David</i>, a
seven-volume commentary on the Psalms that took him some twenty years; the devotional <i>Morning and Evening</i>;
<i>John Ploughman’s Talk</i>; <i>Lectures to My Students</i>; <i>All of Grace</i>; and the hymn book <i>Our Own Hymn Book</i>
(1866). His heart for the lost shows in a sermon of 1860: <q>{qtext('risca')}</q> ({s('349')})</p>

<h2 id="struggles">What he struggled with</h2>
{img('portrait-1880.jpg', 'Spurgeon around 1880', 'Spurgeon around 1880.', 'fig right')}
<p><b>Depression.</b> All his life he suffered seasons of deep darkness of spirit, and he spoke about it openly:</p>
<blockquote class="pull"><p>{qtext('depression')} … {qtext('spring')}</p><cite>{s('692')}, 1866. {qlink('depression', root)}</cite></blockquote>
<p>He gave his students a lecture on “The Minister’s Fainting Fits,” so that they would not be surprised by it.</p>
<p><b>Illness and pain.</b> Gout attacked him from his early thirties, with rheumatism and later kidney disease. From the 1870s
his doctors sent him most winters to Mentone in the south of France, where he rested, wrote and still preached when he could.</p>
<p><b>A sick wife.</b> For most of their marriage Susannah was an invalid, and he often travelled and preached without her.</p>
<p><b>Criticism and controversy.</b> Besides the press, he fought hard battles in the church. His 1864 sermon “Baptismal
Regeneration” ({s('573')}) set him against the Church of England’s teaching. In 1887–88, in the “Downgrade Controversy,” he
warned that many Baptists were drifting from the authority of Scripture and the atonement, left the Baptist Union, and was
formally censured by it. It cost him old friendships and, many believed, his health. Preaching in February 1888 he said:
<q>{qtext('new_theology')}</q> ({s('2067')})</p>

<h2 id="death">The end</h2>
<p>He preached his last sermon in the Tabernacle on 7 June 1891, and ended it like this:</p>
<blockquote class="pull"><p>{qtext('captain')} … {qtext('forty_years')} … {qtext('service_is_life')}</p><cite>{s('2208')}, 7 June 1891. {qlink('captain', root)}</cite></blockquote>
{img('funeral-1892.jpg', 'The funeral procession entering Norwood Cemetery', 'The funeral procession entering Norwood Cemetery, 11 February 1892.', 'fig wide')}
<p>Gravely ill, he went to Mentone that autumn and died there on 31 January 1892, aged 57. His body was brought home and lay in
the Tabernacle; an estimated 100,000 people filed past or attended the services. On 11 February the procession to West Norwood
Cemetery stopped at the Stockwell Orphanage while the children sang “For ever with the Lord.” Two weeks after his death the
weekly sermon was one he had preached on Acts 13:36 (“David, after he had served his own generation by the will of God, fell on
sleep”); Susannah titled it {s('2243')}.</p>
<p>The weekly sermons went on: {posthumous:,} more were published after his death, until the last volume in 1917. His son Thomas
became pastor of the Tabernacle. All {len(meta):,} sermons, about {total_words / 1e6:.1f} million words, are on this site.</p>

<h2 id="sources">Sources</h2>
<p class="small">His own sermons, quoted from this site’s texts (every quotation links to its paragraph); <i>C. H. Spurgeon’s
Autobiography</i>, compiled by Susannah Spurgeon and Joseph Harrald (4 vols., 1897–1900); Arnold Dallimore, <i>Spurgeon: A New
Biography</i> (1985); Iain Murray, <i>The Forgotten Spurgeon</i> (1966); and the Wikipedia articles on Spurgeon, Susannah Spurgeon,
the Metropolitan Tabernacle and the Surrey Gardens Music Hall.</p>
<h3>Pictures</h3>
<p class="small">All pictures are in the public domain, from Wikimedia Commons:</p>
<ul class="small credits">{cred}</ul>
<p class="small"><a href="{root}about/site/">About this website</a> · how the texts were prepared and how to use the site.</p>
</article>

<aside class="life-side">
<div class="sticky">
<h3>Timeline</h3>
<ol class="timeline">{tl}</ol>
</div>
</aside>
</div>
</div>
"""
    page("about/index.html", "About Spurgeon: his life", body, root, active="about/",
         desc="The life of Charles Haddon Spurgeon (1834–1892): his conversion, his preaching, his struggles with depression and illness, and his death, with his own words from his sermons.")


# ------------------------------------------------------------------------------------------------
# His Story: the slideshow
# ------------------------------------------------------------------------------------------------
def story_page(site, meta, texts_by_chapter, daily, fonts, year_counts):
    root = "../"
    by_id = {m["id"]: m for m in meta}
    total_words = sum(m["words"] for m in meta)
    posthumous = sum(1 for m in meta if m["number"] >= 2242)
    cnt, christ = word_stats(meta)

    def sermon_link(sid, label=None):
        return f'<a class="slink" href="{root}sermons/{sid}/">{E(label or by_id[sid]["title"])} →</a>'

    def quote(key, cite=None, cls=""):
        sid, n, text = QUOTES[key]
        c = cite or f'{E(by_id[sid]["title"])}, No. {sid}'
        shown = E(text) if text.count("”") > text.count("“") else f"“{E(text)}”"
        return (f'<blockquote class="q r {cls}" style="--d:2"><p>{shown}</p>'
                f'<cite>{c} · <a href="{root}sermons/{sid}/#p{n}">read it in context →</a></cite></blockquote>')

    slides = []

    def add(chapter, title, html_, cls="", bg=None, bgpos="center"):
        slides.append((chapter, title, html_, cls, bg, bgpos))

    # 1 title
    add("", "The Prince of Preachers", f"""
<div class="hero-text">
<p class="kick r" style="--d:0">Spurgeon’s Sermons presents</p>
<h1 class="r" style="--d:1">The Prince<br>of Preachers</h1>
<p class="sub r" style="--d:2">Charles Haddon Spurgeon · 1834–1892</p>
<p class="lede r" style="--d:3">His life, his work, and the {len(meta):,} sermons he left behind.</p>
<p class="start r" style="--d:4"><button type="button" class="go" data-next>Begin <span aria-hidden="true">→</span></button>
<span class="keys">or press → · swipe on a phone</span></p>
</div>""", cls="s-title", bg="portrait-1885.jpg", bgpos="right top")

    # 2 numbers
    add("", "A sermon every week", f"""
<p class="kick r" style="--d:0">Every week for 63 years</p>
<div class="stats">
<div class="stat r" style="--d:1"><b class="countup" data-to="{len(meta)}">0</b><span>sermons</span></div>
<div class="stat r" style="--d:2"><b class="countup" data-to="63">0</b><span>volumes</span></div>
<div class="stat r" style="--d:3"><b><span class="countup" data-to="{total_words / 1e6:.1f}" data-dec="1">0</span> million</b><span>words</span></div>
</div>
<p class="lede r" style="--d:4">From 1855 a new sermon was printed every single week. After his death in 1892 the publishers kept
going from his manuscripts for 25 more years: {posthumous:,} more sermons, until 1917.</p>
<p class="note r" style="--d:5">Read aloud at preaching pace, they would take about {total_words / 140 / 60:,.0f} hours.</p>""", cls="s-center")

    # 3 childhood
    add("Beginnings", "A boy among the Puritans", """
<div class="split">
<div class="big-year r" style="--d:0">1834</div>
<div>
<p class="kick r" style="--d:1">Kelvedon · Colchester · Stambourne</p>
<h2 class="r" style="--d:2">A boy among the Puritans</h2>
<p class="r" style="--d:3">Born on 19 June 1834 in Essex, the son and grandson of Independent ministers. As a small boy he lived
in his grandfather’s manse at Stambourne among the old Puritan books. He read Bunyan’s
<i>Pilgrim’s Progress</i>, he said, more than a hundred times.</p>
<p class="r" style="--d:4">In 1844 a visiting missionary, Richard Knill, told the family that this ten-year-old would one day
preach the gospel to great multitudes.</p>
</div></div>""")

    # 4 conversion
    add("Beginnings", "Look", f"""
<div class="snow" aria-hidden="true"></div>
<p class="kick r" style="--d:0">Sunday 6 January 1850 · Colchester</p>
<h2 class="look r" style="--d:1">“Look unto me, and be ye saved, all the ends of the earth.”</h2>
<p class="r small-cap" style="--d:2">Isaiah 45:22</p>
<p class="r narrow" style="--d:3">Fifteen years old and in despair over his sin, he was turned by a snowstorm into a small Primitive
Methodist chapel. The minister never came. A lay preacher took the text, and then looked straight at him:</p>
{quote('look', cite='His own account, preached in the first week of the Metropolitan Tabernacle')}""", cls="s-center s-snow")

    # 5 boy preacher
    add("Beginnings", "The boy preacher", f"""
<div class="split">
<figure class="photo r" style="--d:0"><img src="{root}assets/img/young-pulpit.jpg" alt="Young Spurgeon in the pulpit"></figure>
<div>
<p class="kick r" style="--d:1">1850–1853</p>
<h2 class="r" style="--d:2">The boy preacher</h2>
<ul class="facts">
<li class="r" style="--d:3"><b>Baptized</b> on 3 May 1850 in the River Lark.</li>
<li class="r" style="--d:4"><b>First sermon</b> at 16, in a cottage at Teversham near Cambridge. He had been told he was only walking a friend there.</li>
<li class="r" style="--d:5"><b>Pastor at 17</b> of the village chapel at Waterbeach, which soon filled.</li>
<li class="r" style="--d:6"><b>No college.</b> A missed meeting with a college principal, and the words “Seekest thou great things for thyself? Seek them not.” He never had formal training.</li>
</ul>
</div></div>""")

    # 6 London
    add("London", "London at nineteen", f"""
<div class="split">
<div>
<p class="kick r" style="--d:0">1854 · Southwark</p>
<h2 class="r" style="--d:1">London at nineteen</h2>
<p class="r" style="--d:2">New Park Street Chapel had a famous past and an empty present: a big building, a small congregation.
In April 1854 it called a nineteen-year-old from the fens as its pastor.</p>
<p class="r" style="--d:3">Within months the street was blocked with people. The chapel was enlarged; the crowds moved to Exeter
Hall, then to the Surrey Gardens Music Hall, the largest hall in London. At 22 he was the most popular preacher of the day.</p>
<p class="r" style="--d:4">Each sermon was taken down in shorthand, corrected by him the next day, and sold for a penny.</p>
</div>
<figure class="photo r" style="--d:2"><img src="{root}assets/img/new-park-street.jpg" alt="New Park Street Chapel"><figcaption>New Park Street Chapel, Southwark</figcaption></figure>
</div>""")

    # 7 mocked
    add("London", "Loved and mocked", f"""
<div class="split">
<figure class="photo tall r" style="--d:0"><img src="{root}assets/img/caricature-1870.jpg" alt="Caricature of Spurgeon, Vanity Fair 1870"><figcaption>Vanity Fair, 1870</figcaption></figure>
<div>
<p class="kick r" style="--d:1">The price of fame</p>
<h2 class="r" style="--d:2">Loved and mocked</h2>
<p class="r" style="--d:3">The newspapers attacked him from his first year in London: too young, too loud, too common, too popular.
Cartoonists drew him for decades.</p>
{quote('slanderer')}
</div></div>""")

    # 8 Susannah
    add("London", "Susie", f"""
<div class="split">
<div class="pair r" style="--d:0"><img src="{root}assets/img/susannah-1856.jpg" alt="Susannah Thompson around 1856"><img src="{root}assets/img/garden-1856.jpg" alt="Charles and Susannah in their garden"></div>
<div>
<p class="kick r" style="--d:1">8 January 1856</p>
<h2 class="r" style="--d:2">Susie</h2>
<p class="r" style="--d:3">He married Susannah Thompson, who had first heard him preach at New Park Street. Twin sons, Charles and
Thomas, were born that September.</p>
<p class="r" style="--d:4">From 1869 she was largely an invalid and often could not hear him preach. From her room she started a
Book Fund that gave some <b>200,000 books</b> to poor pastors, and after his death she edited his <i>Autobiography</i>.</p>
</div></div>""")

    # 9 disaster
    add("London", "19 October 1856", f"""
<p class="kick r" style="--d:0">Surrey Gardens Music Hall · 19 October 1856</p>
<h2 class="r" style="--d:1">“Fire!”</h2>
<p class="r narrow" style="--d:2">His first night in the Music Hall: 10,000 inside, as many outside. Someone shouted “Fire!” There was no
fire, but in the crush to get out seven people were killed. He was 22. For years afterwards he was moved to tears without
knowing why. Two weeks later he went back to his pulpit:</p>
{quote('forgiveness')}""", cls="s-center s-dark", bg="surrey-music-hall.jpg")

    # 10 Crystal Palace
    add("London", "23,654", f"""
<p class="kick r" style="--d:0">The Crystal Palace · 7 October 1857</p>
<h2 class="huge r" style="--d:1"><span class="countup" data-to="23654">0</span></h2>
<p class="r narrow" style="--d:2">people heard him on a national day of fasting and prayer, the largest crowd of his life. Testing the
acoustics a day or two before, he called out, “Behold the Lamb of God, which taketh away the sin of the world.” A workman
up in a gallery heard it, put down his tools, went home, and was converted.</p>
<p class="r" style="--d:3">{sermon_link('154', 'Read the sermon he preached that day')}</p>""", cls="s-center s-dark", bg="crystal-palace-1857.jpg")

    # 11 crowds chart
    crowds = [("New Park Street Chapel", 1200, "about 1,200 seats"), ("Metropolitan Tabernacle", 6000, "5,000 seats and 1,000 standing, every Sunday"),
              ("Surrey Gardens Music Hall", 10000, "10,000 inside, October 1856"), ("Crystal Palace", 23654, "23,654, October 1857")]
    top = max(c[1] for c in crowds)
    bars = "".join(f'<div class="hb r" style="--d:{i + 1}"><span class="lab">{E(n)}</span><span class="track"><i style="--w:{v / top * 100:.1f}%" data-tip="<b>{E(n)}</b><br>{E(t)}"></i></span><span class="val">{v:,}</span></div>'
                   for i, (n, v, t) in enumerate(crowds))
    add("London", "How many heard him", f"""
<p class="kick r" style="--d:0">How many heard him</p>
<h2 class="r" style="--d:0">From a chapel to the Crystal Palace</h2>
<div class="hbars">{bars}</div>
<p class="note r" style="--d:6">People in one congregation. Over his life he is thought to have preached to some ten million people.</p>""")

    # 12 Tabernacle
    add("The Tabernacle", "The Metropolitan Tabernacle", f"""
<p class="kick r" style="--d:0">Elephant and Castle · 18 March 1861</p>
<h2 class="r" style="--d:1">The Metropolitan Tabernacle</h2>
<p class="r narrow" style="--d:2">The largest church building of its day: 5,000 seats and room for 1,000 standing, opened free of debt.
He preached there for thirty years. By 1891 the church had 5,311 members. His first sermon there set its course:</p>
{quote('person_of_christ')}""", cls="s-center s-dark", bg="tabernacle.jpg")

    # 13 years chart
    ys = sorted(year_counts)
    ymax = max(year_counts.values())
    events = {1856: "Surrey Gardens", 1861: "Tabernacle opens", 1887: "Downgrade", 1891: "Last sermon"}
    ybars = []
    for i, y in enumerate(range(ys[0], ys[-1] + 1)):
        n = year_counts.get(y, 0)
        ev = f'<em>{E(events[y])}</em>' if y in events else ""
        ybars.append(f'<a href="{root}sermons/?year={y}" style="--h:{n / ymax * 100:.1f}%;--i:{i}" data-tip="<b>{y}</b><br>{n} sermons{("<br>" + E(events[y])) if y in events else ""}" aria-label="{y}: {n} sermons">{ev}<i></i><span>{y if y % 5 == 0 else ""}</span></a>')
    add("The Tabernacle", "A sermon nearly every week", f"""
<p class="kick r" style="--d:0">{sum(year_counts.values()):,} dated sermons, {ys[0]}–{ys[-1]}</p>
<h2 class="r" style="--d:0">Year after year</h2>
<div class="ychart r" style="--d:1">{''.join(ybars)}</div>
<p class="note r" style="--d:2">Sermons in the collection by the year he preached them. Click a year to see its sermons.</p>""")

    # 14 Bible
    by_book = collections.Counter()
    for (b, ch), lst in texts_by_chapter.items():
        by_book[b] += len(lst)
    chapters = len(texts_by_chapter)
    topb = ", ".join(f"{E(BY_ID[b][1])} ({n})" for b, n in by_book.most_common(5))
    rows = []
    for i, (bid, name, short, nch) in enumerate(BOOKS):
        cells = "".join(f'<i class="l{_lvl(len(texts_by_chapter.get((bid, c), [])))}"></i>' for c in range(1, nch + 1))
        rows.append(f'<a class="brow2" href="{root}scripture/{_slug(name)}/" style="--i:{i}" data-tip="<b>{E(name)}</b><br>{by_book[bid]} sermons">{cells}</a>')
    add("The Tabernacle", "The whole Bible", f"""
<div class="split wide-left">
<div class="bgrid r" style="--d:1">{''.join(rows)}</div>
<div>
<p class="kick r" style="--d:0">Genesis to Revelation</p>
<h2 class="r" style="--d:1">The whole Bible</h2>
<p class="r" style="--d:2">He took his texts from <b>{chapters:,}</b> of the Bible’s 1,189 chapters, and from 64 of its 66 books.
Each row is a book; each square a chapter, darker for more sermons.</p>
<p class="r" style="--d:3">Most preached: {topb}.</p>
<p class="r" style="--d:4"><a class="slink" href="{root}scripture/">Find the sermons on any passage →</a></p>
</div></div>""")

    # 15 words
    wl = [("God", cnt["god"]), ("Christ", cnt["christ"]), ("Jesus", cnt["jesus"]), ("love", cnt["love"]), ("grace", cnt["grace"]),
          ("heaven", cnt["heaven"]), ("sinner(s)", cnt["sinner(s)"]), ("blood", cnt["blood"]), ("mercy", cnt["mercy"]), ("cross", cnt["cross"])]
    wmax = max(v for _, v in wl)
    wbars = "".join(f'<a class="hb r" style="--d:{i // 2 + 1}" href="{root}search/?q={E(w.replace("(s)", ""))}"><span class="lab">{E(w)}</span><span class="track"><i style="--w:{v / wmax * 100:.1f}%" data-tip="<b>{E(w)}</b><br>{v:,} times"></i></span><span class="val">{v:,}</span></a>'
                    for i, (w, v) in enumerate(wl))
    add("The Tabernacle", "Christ in every sermon", f"""
<div class="split">
<div>
<p class="kick r" style="--d:0">In {total_words / 1e6:.1f} million words</p>
<h2 class="r" style="--d:1">Christ in every sermon</h2>
<p class="r" style="--d:2">He names Christ or Jesus <b>{cnt['christ'] + cnt['jesus']:,}</b> times, in <b>{christ:,}</b> of the
{len(meta):,} sermons. On the Tabernacle’s first Sunday he said its subject would always be “the person of Jesus Christ.”</p>
<p class="note r" style="--d:3">Click a word to search for it.</p>
</div>
<div class="hbars">{wbars}</div>
</div>""")

    # 16 works
    add("The Work", "Beyond the pulpit", f"""
<p class="kick r" style="--d:0">69 societies by 1884</p>
<h2 class="r" style="--d:0">Beyond the pulpit</h2>
<div class="cards3">
<div class="wcard r" style="--d:1"><img src="{root}assets/img/pastors-college.jpg" alt="The Pastors’ College"><h3>The Pastors’ College</h3><p>Begun in 1856 with one student; it trained hundreds of preachers, many from poor homes.</p></div>
<div class="wcard r" style="--d:2"><img src="{root}assets/img/stockwell-orphanage.jpg" alt="Stockwell Orphanage"><h3>Stockwell Orphanage</h3><p>Opened in 1867 for boys, later for girls. He kept his birthday each year at its fair.</p></div>
<div class="wcard r" style="--d:3"><div class="glyph">✦</div><h3>And much more</h3><p>Colporteurs selling Bibles door to door, almshouses, mission halls, schools, a magazine, and Susannah’s Book Fund.</p></div>
</div>""")

    # 17 pen
    add("The Work", "The pen", f"""
<div class="split">
<div>
<p class="kick r" style="--d:0">Author</p>
<h2 class="r" style="--d:1">A river of books</h2>
<ul class="books">
<li class="r" style="--d:2"><b>The Treasury of David</b> · seven volumes on the Psalms, about twenty years’ work</li>
<li class="r" style="--d:3"><b>Morning and Evening</b> · daily readings, still in print</li>
<li class="r" style="--d:4"><b>Lectures to My Students</b> · on preaching, for his college</li>
<li class="r" style="--d:5"><b>John Ploughman’s Talk</b> · plain advice in plain words</li>
<li class="r" style="--d:6"><b>All of Grace</b> · for seekers after Christ</li>
<li class="r" style="--d:7"><b>The Sword and the Trowel</b> · his monthly magazine, from 1865</li>
</ul>
</div>
<div class="callout r" style="--d:5"><p>When the explorer David Livingstone died in Africa in 1873, a worn copy of one of Spurgeon’s printed
sermons was found among his few things. At the top he had written:</p><p class="hand">“Very good, D.L.”</p></div>
</div>""")

    # 18 depression
    add("The Struggle", "The darkness", f"""
<div class="split">
<figure class="photo tall r" style="--d:0"><img src="{root}assets/img/portrait-1880.jpg" alt="Spurgeon around 1880"></figure>
<div>
<p class="kick r" style="--d:1">What he struggled with</p>
<h2 class="r" style="--d:1">The darkness</h2>
{quote('depression')}
<ul class="facts">
<li class="r" style="--d:3"><b>Depression</b> all his life. He taught his students a lecture called “The Minister’s Fainting Fits.”</li>
<li class="r" style="--d:4"><b>Pain.</b> Gout from his early thirties, rheumatism, then kidney disease. Doctors sent him to Mentone most winters.</li>
<li class="r" style="--d:5"><b>A wife</b> who was an invalid for most of their marriage.</li>
</ul>
</div></div>""", cls="s-dark")

    # 19 standing firm
    add("The Struggle", "Standing firm", f"""
<p class="kick r" style="--d:0">Controversy</p>
<h2 class="r" style="--d:0">Standing firm</h2>
<div class="cards3">
<div class="wcard r" style="--d:1"><p class="yr">1860</p><h3>Against slavery</h3><p>He refused fellowship to slaveholders, and lost readers and sales in the American South.</p></div>
<div class="wcard r" style="--d:2"><p class="yr">1864</p><h3>“Baptismal Regeneration”</h3><p>A sermon against the Church of England’s teaching that caused a storm. {sermon_link('573', 'Read it')}</p></div>
<div class="wcard r" style="--d:3"><p class="yr">1887</p><h3>The Downgrade</h3><p>He warned that Baptists were drifting from Scripture and the atonement, left the Baptist Union, and was censured by it.</p></div>
</div>
{quote('new_theology', cite='The Spirit and the Wind, February 1888')}""")

    # 20 last sermon
    add("The Finish", "The last sermon", f"""
<p class="kick r" style="--d:0">7 June 1891 · his last sermon at the Tabernacle</p>
<h2 class="r" style="--d:1">“The most magnanimous of captains”</h2>
<blockquote class="q big r" style="--d:2"><p>“{qtext('forty_years')} … {qtext('service_is_life')}”</p>
<cite>The Statute of David for the Sharing of the Spoil, No. 2208 · <a href="{root}sermons/2208/#p28">read the end of it →</a></cite></blockquote>""", cls="s-center s-dark")

    # 21 death
    add("The Finish", "31 January 1892", f"""
<p class="kick r" style="--d:0">Mentone, France · 31 January 1892 · aged 57</p>
<h2 class="r" style="--d:1">“Nearer home”</h2>
<p class="r narrow" style="--d:2">His body lay in state at the Tabernacle; an estimated <b>100,000</b> people filed past or came to the
services. On 11 February the procession to West Norwood Cemetery stopped at the Stockwell Orphanage while the children sang
“For ever with the Lord.”</p>
<p class="r narrow" style="--d:3">Two weeks after he died, the weekly sermon was one he had preached on Acts 13:36: “David, after he had
served his own generation by the will of God, fell on sleep.” Susannah gave it a title: {sermon_link('2243', 'His Own Funeral Sermon')}</p>""",
        cls="s-center s-dark", bg="funeral-1892.jpg")

    # 22 legacy
    add("The Finish", "He being dead yet speaks", f"""
<div class="split">
<figure class="photo tall r" style="--d:0"><img src="{root}assets/img/tomb.jpg" alt="Spurgeon’s tomb at West Norwood Cemetery"><figcaption>West Norwood Cemetery</figcaption></figure>
<div>
<p class="kick r" style="--d:1">1892–1917</p>
<h2 class="r" style="--d:2">He being dead, yet speaks</h2>
<div class="stats left">
<div class="stat r" style="--d:3"><b class="countup" data-to="{posthumous}">0</b><span>sermons published after his death</span></div>
<div class="stat r" style="--d:4"><b class="countup" data-to="25">0</b><span>more years of weekly sermons</span></div>
</div>
<p class="r" style="--d:5">His son Thomas became pastor of the Tabernacle. The sermons kept coming every week until 1917, and they
have never gone out of print.</p>
</div></div>""")

    # 23 read
    d = daily[0] if daily else None
    add("", "Read him for yourself", f"""
<p class="kick r" style="--d:0">Now it’s your turn</p>
<h2 class="r" style="--d:1">Read him for yourself</h2>
<form class="sbar r" style="--d:2" action="{root}search/" method="get" role="search"><input type="search" name="q" placeholder="Search all {len(meta):,} sermons…" aria-label="Search the sermons"><button type="submit">Search</button></form>
<div class="ctas r" style="--d:3">
<a class="cta" href="{root}">A sermon for today</a>
<a class="cta" href="{root}scripture/">Sermons by Scripture</a>
<a class="cta" href="{root}about/">His life in more detail</a>
<a class="cta" href="{root}sermons/">All {len(meta):,} sermons</a>
</div>
<p class="note r" style="--d:4">Pictures: Wikimedia Commons, public domain (credits on the <a href="{root}about/#sources">About</a> page).
Quotations: his sermons, linked to the paragraph.</p>""", cls="s-center")

    # ---- assemble
    chapters = []
    for ch, *_ in slides:
        if ch and ch not in chapters:
            chapters.append(ch)
    sec = []
    for i, (ch, title, h, cls, bg, bgpos) in enumerate(slides):
        bg_html = (f'<div class="bg" style="background-image:url({root}assets/img/{bg});background-position:{bgpos}"></div><div class="shade"></div>'
                   if bg else "")
        sec.append(f'<section class="slide {cls}{" has-bg" if bg else ""}" id="s{i + 1}" data-chapter="{E(ch)}" data-title="{E(title)}" '
                   f'aria-roledescription="slide" aria-label="{i + 1} of {len(slides)}: {E(title)}">{bg_html}<div class="inner">{h}</div></section>')
    dots = "".join(f'<button type="button" data-go="{i + 1}" aria-label="Slide {i + 1}: {E(t)}" title="{E(t)}"{" class=chap" if (ch and (i == 0 or slides[i - 1][0] != ch)) else ""}></button>'
                   for i, (ch, t, *_) in enumerate(slides))
    page_html = f"""<!doctype html>
<html lang="en" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>His Story: the life of C. H. Spurgeon in {len(slides)} slides | Spurgeon's Sermons</title>
<meta name="description" content="The life and ministry of Charles Haddon Spurgeon (1834–1892) in an interactive slideshow: his conversion, his preaching, the Metropolitan Tabernacle, his struggles, and his 3,561 sermons.">
<meta property="og:title" content="His Story: the life of C. H. Spurgeon">
<meta property="og:image" content="https://jjordanak.github.io/spurgeons-sermons/assets/img/portrait-1885.jpg">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{fonts}">
<link rel="stylesheet" href="{root}assets/style.css">
<link rel="stylesheet" href="{root}assets/story.css">
</head>
<body class="story">
<header class="sbar-top">
<a class="home" href="{root}">← Spurgeon’s Sermons</a>
<span class="chapter" id="chapter" aria-hidden="true"></span>
<span class="ctrls">
<span class="counter" id="counter" aria-hidden="true"></span>
<button type="button" id="play" aria-label="Play slideshow" title="Play (P)">▶</button>
<button type="button" id="full" aria-label="Full screen" title="Full screen (F)">⤢</button>
</span>
<div class="progress"><i id="progress"></i></div>
</header>
<main class="deck" id="deck" aria-live="polite">
{''.join(sec)}
</main>
<nav class="sbar-bottom" aria-label="Slides">
<button type="button" class="arrow" id="prev" aria-label="Previous slide">←</button>
<div class="dots" id="dots">{dots}</div>
<button type="button" class="arrow" id="next" aria-label="Next slide">→</button>
</nav>
<noscript><style>.slide{{position:relative!important;opacity:1!important;visibility:visible!important;min-height:auto}}.r{{opacity:1!important;transform:none!important}}.sbar-bottom{{display:none}}</style></noscript>
<script src="{root}assets/app.js" defer></script>
<script src="{root}assets/story.js" defer></script>
</body>
</html>
"""
    os.makedirs(os.path.join(site, "story"), exist_ok=True)
    with open(os.path.join(site, "story", "index.html"), "w", encoding="utf-8") as f:
        f.write(page_html)
    return len(slides)


def _lvl(n):
    return 0 if n == 0 else 1 if n == 1 else 2 if n <= 3 else 3 if n <= 6 else 4 if n <= 11 else 5


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
