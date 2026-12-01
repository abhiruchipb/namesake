"""First-name counts from Delhi's EWS/DG/CWSN and freeship admission lotteries -> <raw>/dl_ews_first_names.csv.

Usage (from pipeline/): python scripts/dl_ews_names.py ../data/raw [out_dir]   (a few minutes)

Source: every "List of successful candidates" PDF on https://ewsadmissions.delhi.gov.in/circular
(Directorate of Education, GNCT Delhi): children selected by computerised draw of lots for private
unaided schools, Nursery to Class 9, session 2026-27. Rows read "Sr.No. APPLICATION-ID CHILD NAME
SCHOOL-ID SCHOOL NAME", the child's own name first. The PDFs are scans with an OCR text layer, so a
row's name can carry stray "|", "[" or "_" in front; those are stripped.

Privacy: every PDF is read in memory and never saved, and no name, application ID or other record
is ever written. Application IDs are held in memory (hashed) only for the run, to count a child
selected in two draws once. Output: counts per first name for names held by 5+ children, plus a "__total__" row
(all children), which gives the names under 5 their share. The lists carry no sex, so sex is "*".
"""
import collections
import hashlib
import io
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from namesake.normalize import parse  # noqa: E402

SITE = "https://ewsadmissions.delhi.gov.in"
LIST = re.compile(r'data-rowid="([^"]+)"[^>]*>\s*(List of successful candidates[^<]*)</a>', re.I)
ROW = re.compile(r"^\s*\d+\s+(20\d{9})\s*[|\[\]_\s]*([A-Za-z][A-Za-z .']*?)\s+\d{7}\b", re.M)
APP_ID = re.compile(r"\b20\d{9}\b")
MIN = 5  # names held by fewer children are only counted in the total


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (namesake research; aggregate counts)"})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=180).read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(10)


def main(out_dir: Path):
    page = fetch(f"{SITE}/circular").decode("utf-8", "replace")
    lists = LIST.findall(page)
    print(f"{len(lists)} lists", flush=True)
    names, seen, stats = collections.Counter(), set(), collections.Counter()
    for rowid, title in lists:
        pdf = PdfReader(io.BytesIO(fetch(f"{SITE}/ViewCircular.ashx?id={urllib.parse.quote(rowid)}")))
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        ids, rows = len(set(APP_ID.findall(text))), 0
        for app, name in ROW.findall(text):
            rows += 1
            h = hashlib.sha1(app.encode()).digest()
            if h in seen:
                stats["duplicates"] += 1
                continue
            seen.add(h)
            try:
                names[parse(name).key] += 1
            except ValueError:
                stats["no first name"] += 1
        stats["unparsed rows"] += ids - rows
        print(f"  {rows:>6,} of {ids:>6,} rows  {' '.join(title.split()[6:])[:90]}", flush=True)
        time.sleep(1)  # polite: one request a second
    total = sum(names.values())
    with open(out_dir / "dl_ews_first_names.csv", "w", newline="", encoding="utf-8") as fh:
        fh.write("first_name,sex,count\n")
        fh.write(f"__total__,*,{total}\n")
        fh.writelines(f"{k},*,{n}\n" for k, n in names.most_common() if n >= MIN)
    kept = sum(n for n in names.values() if n >= MIN)
    print(f"done: children {total:,}; names held by {MIN}+ {kept / total:.1%}; "
          + " ".join(f"{k} {v:,}" for k, v in stats.items()))
    print("top 25:", ", ".join(f"{k} {n}" for k, n in names.most_common(25)))


if __name__ == "__main__":
    main(Path(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]))
