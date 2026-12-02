"""First-name counts from a state's NEET-UG counselling merit lists -> <raw>/neet_<state>_first_names.csv.

Usage (from pipeline/): python scripts/neet_names.py <state> ../data/raw [out_dir]   (states: up, mp, jh, tn, rj, gj, pb, hr, ap, tg)

Each state's medical counselling body publishes the candidates registered for its MBBS/BDS rounds,
one row per candidate with the NEET roll number and the candidate's own name first. Every round's
list is read and a candidate on several is counted once. Only the name is read: category and other
columns are never looked at, except sex, state domicile and birth date where a list has them: girls
and boys are then counted apart (MP, Jharkhand), other states' candidates left out (MP), and a
candidate on several years' lists counted once by first name and birth date (Jharkhand).

Privacy: every PDF is read in memory and never saved, and no full name, roll number or other record
is ever written or printed. Roll numbers are held in memory (hashed) only for the run. Output: counts per first
name and sex for names held by 5+ candidates, plus "__total__" rows per sex. A list without sex is
split by name (split_by_sex); `resplit <file> <raw>` does the same to an existing file, e.g. Delhi's.
"""
import collections
import csv
import hashlib
import html
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from namesake.fold import fold  # noqa: E402
from namesake.normalize import key, parse  # noqa: E402

MIN = 5  # names held by fewer candidates are only counted in the total
UA = "Mozilla/5.0 (namesake research; aggregate counts)"
SEX = {"male": "M", "female": "F", "m": "M", "f": "F"}


def opener():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    op.addheaders = [("User-Agent", UA)]
    return op


def text_of(pdf: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)


def up() -> list[tuple[str, str]]:
    """UP DGME (upneet.gov.in): every "UP STATE MERIT LIST OF NEET-UG" notice, fetched by ASP.NET postback.
    Rows: SrNo, 10-digit roll number, name, father's name, category, sub-category, marks, rank."""
    op, site = opener(), "https://upneet.gov.in/"
    page = op.open(site, timeout=60).read().decode("utf-8", "replace")
    form = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', page))
    out = []
    for target, title in re.findall(r"__doPostBack\(&#39;(NRepeater1\$ctl\d+\$lnkViewPdfL)&#39;[^>]*>([^<]*)", page):
        if "MERIT LIST OF NEET-UG" in title.upper():
            body = urllib.parse.urlencode({**form, "__EVENTTARGET": target, "__EVENTARGUMENT": ""}).encode()
            out.append((title.strip(), text_of(op.open(site, body, timeout=600).read())))
            time.sleep(1)
    return out


def mp() -> list[tuple[str, str]]:
    """MP DME (dme.mponline.gov.in): every UG merit-list PDF on the notifications page.
    Rows: SrNo, merit rank, state rank (MP domicile only), NEET rank, 10-digit roll, name, gender,
    MP domicile, category, ..."""
    op, site = opener(), "https://dme.mponline.gov.in"
    page = op.open(f"{site}/Portal/Services/DMEMP/DMEUG/NotificationPage.aspx", timeout=60).read().decode("utf-8", "replace")
    out = []
    for path in dict.fromkeys(re.findall(r'href="(/ql_dme/DMECounselling_Public/DMEUG/[^"]*merit[^"]*\.pdf)"', page, re.I)):
        out.append((path.rsplit("/", 1)[1], text_of(op.open(site + urllib.parse.quote(path), timeout=600).read())))
        time.sleep(1)
    return out


def jh() -> list[tuple[str, str]]:
    """Jharkhand JCECEB (jceceb.jharkhand.gov.in/Links/download.aspx): every NEET (UG) list for state
    quota seats, 2021 on; All India/NRI lists (open to other states) are skipped. Rows: SlNo, 8-digit
    application no, 12-digit NEET application no, roll, name, gender, date of birth, category, ..."""
    op, site = opener(), "https://jceceb.jharkhand.gov.in/"
    page = op.open(site + "Links/download.aspx", timeout=120).read().decode("utf-8", "replace")
    out, last = [], 0
    for m in re.finditer(r'href="\.\./(download/\d+\.pdf)"', page):
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page[last:m.start()].rsplit("<a", 1)[0])).split())[-220:]
        last = m.end()
        if re.search(r"NEET ?\(?UG\)?", title) and not re.search(r"All India|NRI", title, re.I):
            out.append((title[-90:], text_of(op.open(site + m.group(1), timeout=600).read())))
            time.sleep(1)
    return out


def tn() -> list[tuple[str, str]]:
    """Tamil Nadu DME (tnmedicalselection.net): the MBBS/BDS provisional rank lists and addenda for
    government quota and the 7.5% government-school reservation (Tamil Nadu candidates); management
    quota (open to other states) is skipped. Rows: rank, application no, roll, name, community, marks,
    community rank. Names often carry initials ("S PRIYA", "PRIYA S"), which parse() skips."""
    op, site = opener(), "https://tnmedicalselection.net/"
    page = op.open(site, timeout=120).read().decode("utf-8", "replace")
    out = []
    for block in page.split('cssUG001">')[1:]:
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", block.split("cssNLink")[0])).split())
        href = re.search(r"href='(news/[^']+\.pdf)'", block)
        if href and re.search(r"RANK LIST FOR MBBS/BDS", title) and re.search(r"GOVERNMENT QUOTA|7\.5%", title):
            out.append((title[:90], text_of(op.open(site + href.group(1), timeout=900).read())))
            time.sleep(1)
    return out


def rj() -> list[tuple[str, str]]:
    """Rajasthan (ug.neetrajasthan.com): every merit list in the site's public notifications feed, the
    same JSON its home page reads. Rows: SNo, reg ID, roll, name, father's name, gender, domicile, ..."""
    op, site = opener(), "https://ug.neetrajasthan.com"
    notes = json.loads(op.open(f"{site}/api/v1/user/getAllNotifications", timeout=120).read())["data"]
    out = []
    for n in notes:
        if "merit list" in n["title"].lower() and n["attachment"].endswith(".pdf"):
            out.append((n["title"][:90], text_of(op.open(f"{site}/notifications/{n['attachment']}", timeout=600).read())))
            time.sleep(1)
    return out


def gj() -> list[tuple[str, str]]:
    """Gujarat ACPUGMEC (medadmgujarat.org): the "General Merit List" of each 2026 MBBS/BDS round, which
    ranks every candidate (the per-category lists are subsets and are never opened; NRI lists skipped)."""
    op = opener()
    page = op.open("https://medadmgujarat.org/ug/home.aspx", timeout=120).read().decode("utf-8", "replace")
    out = []
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        if " ".join(re.sub(r"<[^>]+>", " ", text).split()) == "General Merit List" and "/UG2026/MERIT/" in href:
            out.append((href.rsplit("/", 1)[1], text_of(op.open(urllib.parse.quote(href, safe=":/?=&"), timeout=600).read())))
            time.sleep(1)
    return out


def pb() -> list[tuple[str, str]]:
    """Punjab BFUHS (admission.bfuhsonline.ac.in/mbbs_bds/mbbsbds.asp): every 2026 MBBS/BDS merit list but NRI's."""
    op, page_url = opener(), "https://admission.bfuhsonline.ac.in/mbbs_bds/mbbsbds.asp"
    page = op.open(page_url, timeout=120).read().decode("utf-8", "replace")
    out = []
    for href, text in re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', page, re.S | re.I):
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
        if re.search(r"merit", title, re.I) and not re.search(r"NRI", title + href) and "MBBS2026" in href:
            url = urllib.parse.urljoin(page_url, urllib.parse.quote(href, safe="/.:"))
            out.append((title[:90], text_of(op.open(url, timeout=600).read())))
            time.sleep(1)
    return out


def ap() -> list[tuple[str, str]]:
    """Andhra Pradesh, Dr NTR UHS (drntr.uhsap.in/index/Notifications): the 2026-27 MBBS/BDS merit lists for
    the competent-authority quota (CQ), the state's own seats; management quota and NRI lists are skipped."""
    op, base = opener(), "https://drntr.uhsap.in/index/"
    page = op.open(base + "Notifications", timeout=180).read().decode("utf-8", "replace")
    out = []
    for href, text in dict.fromkeys(re.findall(r'<a[^>]+href="(notification/[^"]+\.pdf)"[^>]*>(.*?)</a>', page, re.S | re.I)):
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
        if "MBBS" in title and re.search(r"\bCQ\b", title) and re.search(r"merit", title, re.I) and "2026" in title:
            out.append((title[:90], text_of(op.open(base + href, timeout=900).read())))
            time.sleep(1)
    return out


def tg() -> list[tuple[str, str]]:
    """Telangana KNRUHS: the 2026-27 MBBS/BDS merit lists (final, addenda, corrigenda) for the competent-
    authority quota, the state's own seats, found through the notifications page's search, page by page."""
    op, base = opener(), "https://www.knruhs.telangana.gov.in/admission-notification/"
    out, seen = [], set()
    for p in range(1, 21):
        page = op.open(f"{base}?results_page={p}&search=MBBS", timeout=180).read().decode("utf-8", "replace")
        rows = re.findall(r"<tr>(.*?)</tr>", page, re.S)
        if not rows:
            break
        for tr in rows:
            title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", tr)).split())
            href = re.search(r'href="([^"]+\.pdf)"', tr)
            if (href and href.group(1) not in seen and "COMPETENT AUTH" in title.upper()
                    and "MERIT LIST" in title.upper() and "2026-27" in title):
                seen.add(href.group(1))
                out.append((title[:90], text_of(op.open(href.group(1), timeout=900).read())))
        time.sleep(1)
    return out


def hr() -> list[tuple[str, str]]:
    """Haryana UHSR (uhsrugcounselling.com/Notice): each round's "Provisional Merit List cum Allotment"."""
    op, site = opener(), "https://uhsrugcounselling.com"
    page = op.open(f"{site}/Notice", timeout=120).read().decode("utf-8", "replace")
    out = []
    for href, text in re.findall(r"""href=['"]([^'"]*Notifications/\d+\.PDF)[^'"]*['"][^>]*>(.*?)</a>""", page, re.S | re.I):
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
        if re.search(r"Merit List", title, re.I):
            out.append((title[:90], text_of(op.open(urllib.parse.urljoin(site + "/", href), timeout=600).read())))
            time.sleep(1)
    return out


# Per state: the fetcher, and a row pattern with groups roll, name and, where the list has them, sex,
# dom (state domicile) and dob. With dob, a candidate is known by name and birth date, so a repeater
# on several years' lists (a new roll number each year) is counted once.
STATES = {
    "up": (up, re.compile(r"^\s*\d+\s+(?P<roll>\d{10})\s+(?P<name>[A-Za-z].*?)\s+\d{1,3}\s+\d+\s*$", re.M)),
    "mp": (mp, re.compile(r"^\s*(?:\d+\s+){2,3}(?P<roll>\d{10})\s+(?P<name>[A-Za-z].*?)\s+(?P<sex>(?i:male|female|transgender))"
                          r"\s+(?P<dom>(?i:yes|no))\b", re.M)),
    # 2025-26: ... name, gender, dob; 2021-24: ... name with father's and mother's names, dob, gender.
    "jh": (jh, re.compile(r"^\s*\d+\s+\d{6,8}\s+\d{12}\s+(?P<roll>\d{10})\s+(?P<name>[A-Za-z][A-Za-z .']*?)\s+"
                          r"(?:(?P<sex>(?i:male|female|transgender))\s+(?P<dob>\d\d[-/]\d\d[-/]\d{4})"
                          r"|(?P<dob2>\d\d[-/]\d\d[-/]\d{4})\s+(?P<sex2>(?i:male|female|transgender)))\b", re.M)),
    # The token after the name (community) only marks where the name ends; it is never read.
    "tn": (tn, re.compile(r"^\s*\d+\s+\d\d[A-Z]{2}\d+\s+(?P<roll>\d{10})\s+(?P<name>[A-Za-z][A-Za-z .']*?)\s+\S+"
                          r"\s+\d{1,3}\s+\d+\s*$", re.M)),
    "rj": (rj, re.compile(r"^\s*\d+\s+[A-Z]{2}\d+\s+(?P<roll>\d{10})\s+(?P<name>[A-Za-z][A-Za-z .']*?)\s+"
                          r"(?P<sex>(?i:male|female|transgender))\s+(?P<dom>\S+)", re.M)),
    # ID, roll, merit no, [category rank: only skipped, never read], AIR, score, percentile, name, [remark],
    # then "F" glued on for a girl (nothing for a boy); a last word that is a boy's name ending in F (ASHRAF) keeps it.
    "gj": (gj, re.compile(r"^\s*\d+\s+(?P<roll>\d{10})\s+[\d.]+\s+(?:[A-Z]{2}-[\d.]+\s+)?\d+\s+\d+\s+[\d.]+\s+"
                          r"(?P<name>[A-Za-z][A-Za-z .']*?)(?:(?P<girl>F)|\s+(?:-?\d+)+(?P<girl2>F)?)?\s*$", re.M)),
    # Merit no, registration, roll, marks, rank, name, gender, father's name, category (skipped), and
    # "eligible for 85% state quota" Yes/No: Punjab's own candidates. Later lists wrap the row after gender.
    "pb": (pb, re.compile(r"^\s*\d+\s+\d{5,7}\s+(?P<roll>\d{10})\s+\d+\s+\d+\s+(?P<name>[A-Za-z][A-Za-z .']*?)\s+"
                          r"(?P<sex>(?i:male|female|transgender))(?:.*\n(?!\s*\d+\s+\d{5,7}\s+\d{10}\b)){0,2}?.*?"
                          r"\b(?P<dom>(?i:yes|no))\s*$", re.M)),
    # SNo, AIR, score, 7-digit registration (the "roll" here), then the name; only its first two words
    # are taken (what follows, category, course and college, is never read). Lists carry no sex.
    "hr": (hr, re.compile(r"^\s*\d+\s+\d+\s+\d+\s+(?P<roll>26\d{5})\s+(?P<name>[A-Za-z][A-Za-z.']*(?:\s+[A-Za-z][A-Za-z.']*)?)", re.M),
           re.compile(r"\b26\d{5}\b")),
    # Registration ID, roll, rank, score, name (surname first), gender, category (only a separator, never
    # read), local area.
    "ap": (ap, re.compile(r"^\s*\d+\s+\S+\s+(?P<roll>\d{10})\s+\d+\s+\d+\s+(?P<name>[A-Za-z][A-Za-z .']*?)\s+"
                          r"(?P<sex>(?i:male|female|transgender))\s+\S+\s+(?P<dom>\S+)", re.M)),
    # SNo, roll, rank, score, normalised score, name (surname first), sex as F/M, category codes (never
    # read). The name is greedy: the last standalone F/M is the sex, since a middle initial can be F or M.
    "tg": (tg, re.compile(r"^\s*\d+\s+(?P<roll>\d{10})\s+\d+\s+[\d.]+\s+[\d.]+\s+(?P<name>[A-Za-z][A-Za-z .']*)\s+"
                          r"(?P<sex>[FM])\s+\S.*$", re.M)),
}
MIXED_ORDER = ("gj",)  # rows read SURNAME OWN FATHER or OWN FATHER SURNAME: pick the own name (own_index)
SURNAME_FIRST = ("ap", "tg")  # Telugu order, SURNAME OWN [...]: the own name is the first full word after the surname


def after_surname(name: str) -> str:
    """"GORANTLA SAI DEEPAK" -> "SAI DEEPAK"; "K SRAVANI" (an initial for the surname) stays, parse() skips the K."""
    words = name.split()
    if len(words) == 2 and key(words[1]) in HONORIFIC_SUFFIXES:  # "FATIMA BEGUM": own name first
        return words[0]
    return " ".join(words[1:]) if len(words) > 1 and len(key(words[0])) > 1 else name


HONORIFIC_SUFFIXES = frozenset("begum bee bi khatoon khatun khanam unnisa".split())  # women's, never the own name here


def own_index(words: list[str], sex: str, given: dict[str, str]) -> int:
    """cet_names.own_name, plus two-word names: "MAHI CHAUDHARI" (a given name, then not one) is own-name first."""
    from cet_names import own_name
    if len(words) == 2 and given.get(fold(key(words[0]))) and not given.get(fold(key(words[1]))):
        return 0
    return own_name(words, sex, given)


def even_names(names: collections.Counter) -> set[str]:
    """Names held about evenly by girls and boys (20+ holders, 25-75% girls): surnames or fathers' names."""
    by = collections.defaultdict(collections.Counter)
    for (k, s), n in names.items():
        by[k][s] += n
    return {k for k, c in by.items() if c.total() >= 20 and 0.25 <= c["F"] / c.total() <= 0.75}


def pick_own(rows: list[tuple[list[str], str]], given: dict[str, str]) -> collections.Counter:
    """Mixed-order lists, in two passes: words the first pass finds shared evenly by girls and boys are
    surnames (Chaudhary is also a given name on the rolls), so they leave `given` and the own name is picked again."""
    def count(g):
        out = collections.Counter()
        for words, sex in rows:
            try:
                out[(parse(words[own_index(words, sex, g)]).key, sex)] += 1
            except ValueError:
                pass
        return out
    surnames = {fold(k) for k in even_names(count(given))}
    return count({k: s for k, s in given.items() if k not in surnames})


# Domicile values meaning the list's own state: MP and Punjab yes/no; Rajasthan the home state; Andhra
# Pradesh its local areas (AU, SVU, zones G-I to G-III; APNL, non-local, is left out).
HOME = ("yes", "rajasthan", "au", "svu", "g-i", "g-ii", "g-iii")
ROLL = re.compile(r"\b\d{10}\b")
SEXED = ("mh_cet", "neet_mp", "neet_jh", "neet_rj", "neet_gj", "neet_pb", "neet_ap", "neet_tg")  # lists with their own sex column


def name_sexes(raw: Path, skip: str = "") -> dict[str, str]:
    """Sounds-alike name -> "F"/"M": clear given names on the voter rolls, then names 85%+ one sex
    among 10+ holders on the lists that carry sex themselves (never a file split by name: circular)."""
    from cet_names import given_names
    known = given_names(raw)
    by = collections.defaultdict(collections.Counter)
    for path in (raw / f"{src}_first_names.csv" for src in SEXED if src != skip):  # never the list being built
        for r in csv.DictReader(open(path, encoding="utf-8")) if path.exists() else ():
            if r["first_name"] != "__total__" and r["sex"] in ("F", "M"):
                by[fold(r["first_name"])][r["sex"]] += float(r["count"])
    for k, c in by.items():
        if k not in known and c.total() >= 10 and max(c.values()) >= 0.85 * c.total():
            known[k] = c.most_common(1)[0][0]
    return known


def split_by_sex(names: collections.Counter, raw: Path) -> collections.Counter:
    """An unsexed list ("*") -> girls' and boys' counts, so a list that leans to one sex (NEET lists
    lean female) doesn't overcount that sex's names. A name of known sex goes to that sex; the rest are
    split in the list's own ratio among known names, which leaves their share of all candidates as it was."""
    sexes = name_sexes(raw)
    known = collections.Counter()
    for (k, _), n in names.items():
        if k in sexes or fold(k) in sexes:
            known[sexes.get(k) or sexes[fold(k)]] += n
    girls = known["F"] / known.total()
    out = collections.Counter()
    for (k, _), n in names.items():
        if s := sexes.get(k) or sexes.get(fold(k)):
            out[(k, s)] += n
        else:
            out[(k, "F")] += n * girls
            out[(k, "M")] += n * (1 - girls)
    print(f"sex from names: {known.total() / names.total():.1%} of candidates; girls among them {girls:.1%}")
    return out


def num(n: float) -> str:
    return f"{n:.2f}".rstrip("0").rstrip(".")


def write(names: collections.Counter, path: Path):
    total = collections.Counter()
    for (_, sex), n in names.items():
        total[sex] += n
    with open(path, "w", newline="", encoding="utf-8") as fh:
        fh.write("first_name,sex,count\n")
        fh.writelines(f"__total__,{s},{num(n)}\n" for s, n in sorted(total.items()))
        by_name = collections.Counter()
        for (k, _), n in names.items():
            by_name[k] += n
        fh.writelines(f"{k},{s},{num(n)}\n" for (k, s), n in names.most_common() if k and by_name[k] >= MIN)


def resplit(path: Path, raw: Path):
    """Split an existing unsexed file by sex in place (names under MIN stay in the totals, of unknown sex)."""
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    if any(r["sex"] != "*" for r in rows):
        sys.exit(f"{path.name} is already split by sex")
    total = sum(float(r["count"]) for r in rows if r["first_name"] == "__total__")
    names = collections.Counter({(r["first_name"], "*"): float(r["count"]) for r in rows if r["first_name"] != "__total__"})
    names[("", "*")] = total - names.total()  # the names under MIN: never written, only counted
    write(split_by_sex(names, raw), path)


def main(state: str, raw: Path, out_dir: Path):
    fetch, row, ids = (*STATES[state], ROLL)[:3]  # ids: what a row's ID looks like, for the unparsed count
    names, seen, stats, pending = collections.Counter(), set(), collections.Counter(), []
    if state in MIXED_ORDER:
        given = name_sexes(raw, skip=f"neet_{state}")
    for title, text in fetch():
        rows = list(row.finditer(text))
        stats["unparsed rows"] += len(set(ids.findall(text)) - {m["roll"] for m in rows})
        new = 0
        for m in rows:
            d = m.groupdict()
            d["sex"], d["dob"] = d.get("sex") or d.get("sex2"), d.get("dob") or d.get("dob2")
            if "girl" in d:
                # No remark: the F may be a boy's own last letter (ASHRAF): a known boy's name keeps it.
                if d["girl"] and given.get(fold(key(d["name"].split()[-1] + "F"))) == "M":
                    d["name"], d["girl"] = d["name"] + "F", None
                d["sex"] = "female" if d["girl"] or d["girl2"] else "male"
            try:
                first = (None if state in MIXED_ORDER  # mixed: picked after the loop
                         else parse(after_surname(d["name"]) if state in SURNAME_FIRST else d["name"]).key)
            except ValueError:
                stats["no first name"] += 1
                continue
            # With a birth date: first name + birth date, the same whichever layout the year's list uses.
            who = f"{first}|{d['dob'].replace('/', '-')}" if d["dob"] else d["roll"]
            h = hashlib.sha1(who.encode()).digest()
            if h in seen:
                continue
            seen.add(h)
            new += 1
            if (d.get("dom") or "yes").lower() not in HOME:
                stats["other state"] += 1
                continue
            sex = SEX.get(d["sex"].lower()) if d.get("sex") else "*"
            if not sex:
                stats["sex not F/M"] += 1  # too few to give their own shares
                continue
            if first is None:
                pending.append((d["name"].split(), sex))
            else:
                names[(first, sex)] += 1
        print(f"  {len(rows):>7,} rows, {new:>7,} new  {title}", flush=True)
    if pending:
        names = pick_own(pending, given)
    if not names:
        sys.exit("no rows parsed: the list layout may have changed")
    print(f"done: candidates {names.total():,}; " + " ".join(f"{k} {v:,}" for k, v in stats.items()))
    print("top 25:", ", ".join(f"{k}/{s} {n}" for (k, s), n in names.most_common(25)))
    if all(s in ("F", "M") for _, s in names):  # check: surnames or fathers' names counted as own names
        even = sum(n for (k, _), n in names.items() if k in even_names(names))
        print(f"names shared evenly by girls and boys: {even / names.total():.1%} of candidates (want ~3%)")
    if any(s == "*" for _, s in names):
        names = split_by_sex(names, raw)
    write(names, out_dir / f"neet_{state}_first_names.csv")


if __name__ == "__main__":
    if sys.argv[1] == "resplit":  # resplit <file> <raw>
        resplit(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3] if len(sys.argv) > 3 else sys.argv[2]))
