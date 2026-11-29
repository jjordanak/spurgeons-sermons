"""Delivery and publication dates from a sermon's printed heading.

Later volumes print two dates: 'INTENDED FOR READING ON LORD'S-DAY, APRIL 24, 1892' or 'PUBLISHED ON THURSDAY,
OCTOBER 12, 1905' (when the sermon was issued) and 'DELIVERED ... ON THURSDAY EVENING, JULY 7, 1881' (when it was preached)."""
import re

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
DATE_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")\.?\s+(\d{1,2})(?:ST|ND|RD|TH)?[,.]?\s+(1[89]\d\d)\b")
OCC_RE = re.compile(r"(SABBATH|LORD[’'`]?S[- ]DAY|SUNDAY|MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|GOOD FRIDAY|CHRISTMAS)"
                    r"(?:[- ]?(MORNING|AFTERNOON|EVENING|NIGHT))?[,.]?\s*$")


def heading_dates(heading):
    """-> {'delivered': 'YYYY-MM-DD' or None, 'published': ... or None, 'occasion': 'Lord's-Day evening' or None}"""
    h = re.sub(r"\[[^\]]*\]?", " ", heading.upper())     # editors' notes in brackets carry other dates
    out = {"delivered": None, "published": None, "occasion": None}
    for m in DATE_RE.finditer(h):
        y, mo, d = int(m.group(3)), MONTHS.index(m.group(1)) + 1, int(m.group(2))
        if not (1850 <= y <= 1920 and 1 <= d <= 31):
            continue
        iso = f"{y:04d}-{mo:02d}-{d:02d}"
        before = h[max(0, m.start() - 90):m.start()]
        # the clause this date belongs to: text since the last "DELIVERED"/"INTENDED"/"PUBLISHED"
        last = max(((before.rfind(k), k) for k in ("DELIVERED", "PREACHED", "INTENDED", "PUBLISHED", "SERMON", "ADDRESS")), default=(-1, ""))
        kind = "published" if last[1] in ("INTENDED", "PUBLISHED") else "delivered"
        if out[kind] is None:
            out[kind] = iso
            if kind == "delivered":
                om = OCC_RE.search(before.rstrip(" ,"))
                if om:
                    day = om.group(1)
                    day = "Lord’s-Day" if day.startswith("LORD") else day.title()
                    out["occasion"] = day + (" " + om.group(2).lower() if om.group(2) else "")
    return out
