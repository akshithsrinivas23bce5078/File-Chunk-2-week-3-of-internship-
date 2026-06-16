import os
# ════════════════════════════════════════════
#  SET YOUR PATHS HERE
# ════════════════════════════════════════════
INPUT_PDF_PATH = r"C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\Handbook on Financial accountability_State Audit Telangan.pdf"
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")
# ════════════════════════════════════════════

import re, json, uuid, os, sys
from pathlib import Path
from collections import OrderedDict
import pdfplumber


# ─────────────────────────────────────────────────────────────
#  REGEX PATTERNS
# ─────────────────────────────────────────────────────────────

# Top-level section headings — only the 9 known chapter titles from the TOC.
# We anchor on specific keywords so numbered list items ("23. The CE has...") are NOT matched.
_CH_KEYWORDS = (
    r'Financial Accountability\s+of',
    r'Financial Accountability\s+for',
    r'Financial Accountability\s+in',
    r'Internal\s+[Cc]ontrols?',
    r'Government\s+Orders',
    r'Important\s+Government',
    r'Registers\s+and\s+Returns',
)
RE_CHAPTER = re.compile(
    r'^([1-9])\.\s+(' + '|'.join(_CH_KEYWORDS) + r')',
    re.IGNORECASE
)

# Sub-section: "1.1 ...", "2.3 ...", "3.13 ...", "3.13.1 ..."
RE_SECTION = re.compile(r'^(\d{1,2}\.\d+(?:\.\d+)?)\s+(.*)')

# "Part I", "Part II", "Part-I", "Part-II"  — Part headings
RE_PART = re.compile(r'^Part[\s\-]*(I{1,3}|IV|V?I{0,3}|\d+)\s*$', re.IGNORECASE)

# "Introduction" standalone
RE_INTRO = re.compile(r'^Introduction\s*$', re.IGNORECASE)

# Stop signals — none, parse to end of document

# Noise lines — page headers/footers, page numbers, document title lines
RE_NOISE = re.compile(
    r'^(\d{1,3}|Financial Accountability|Handbook on Financial Accountability|'
    r'Hand\s*Book on Financial Accountability|'
    r'Chief Controlling Officers|Subordinate Controlling Officers|'
    r'Drawing\s*&?\s*Disbursing Officers|'
    r'For\s+Chief|For\s+DDOs|Page\s+\d+|\[?\d{1,3}\]?)$',
    re.IGNORECASE
)

# Table-of-contents line detector (has trailing page numbers)
RE_TOC_LINE = re.compile(r'\s+\d+\s*$')


# ─────────────────────────────────────────────────────────────
#  TOC PARSER  (pages 9–14)
# ─────────────────────────────────────────────────────────────

def parse_toc(pdf):
    """
    Parse the Contents pages (approx pages 9-14) to extract:
      chapters : OrderedDict  "1" -> "Financial Accountability of CCOs"
      sections : OrderedDict  "1.1" -> "Financial Accountability at CCO level against Revenue"
    """
    chapters = OrderedDict()
    sections = OrderedDict()

    TOC_PAGES = range(9, 15)

    for pnum in TOC_PAGES:
        if pnum > len(pdf.pages):
            break
        page = pdf.pages[pnum - 1]
        lines = (page.extract_text() or '').splitlines()

        for line in lines:
            s = line.strip()
            if not s:
                continue
            # Remove trailing page number
            s_clean = re.sub(r'\s+\d+\s*$', '', s).strip()
            if not s_clean:
                continue

            # Sub-section: "1.1 - Financial Accountability against Revenue"
            m = re.match(r'^(\d{1,2}\.\d+(?:\.\d+)?)\s*[-–]\s*(.+)', s_clean)
            if m:
                sec_id   = m.group(1).strip()
                sec_title = m.group(2).strip()
                sections[sec_id] = sec_title
                continue

            # Sub-section without dash: "1.1 Financial Accountability..."
            m = re.match(r'^(\d{1,2}\.\d+(?:\.\d+)?)\s+(.+)', s_clean)
            if m:
                sec_id    = m.group(1).strip()
                sec_title = m.group(2).strip()
                sections[sec_id] = sec_title
                continue

            # Top-level: "1. Financial Accountability of Chief Controlling Officer:"
            m = re.match(r'^(\d{1,2})\.\s+(.+)', s_clean)
            if m:
                ch_num   = m.group(1)
                ch_title = m.group(2).rstrip(':').strip()
                chapters[ch_num] = ch_title
                continue

    # ── Fallback hard-coded chapter titles (from TOC pages 9-14) ──
    _fallback = {
        '1': 'Financial Accountability of Chief Controlling Officer',
        '2': 'Financial Accountability of Subordinate Controlling Officer',
        '3': 'Financial Accountability of Drawing and Disbursing Officer',
        '4': 'Internal controls and their significance in ensuring financial accountability',
        '5': 'Important Government Orders on Financial Accountability',
        '6': 'Financial Accountability of PAO Organization (W&P)',
        '7': 'Financial Accountability of CCOs, SCOs and DDOs (W&P)',
        '8': 'Financial Accountability of SCOs and CCOs of works and projects',
        '9': 'Registers and Returns',
    }
    for k, v in _fallback.items():
        chapters.setdefault(k, v)

    return chapters, sections


# ─────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────

def tbl_html(table):
    if not table:
        return ''
    rows = []
    for i, row in enumerate(table):
        tag   = 'th' if i == 0 else 'td'
        cells = ''.join(
            f'<{tag}>{str(c).strip() if c else ""}</{tag}>' for c in row
        )
        rows.append(f'<tr>{cells}</tr>')
    return "<table border='1'>" + ''.join(rows) + '</table>'


def clean_text(s):
    """Normalise common Unicode artifacts from pdfplumber extraction."""
    return (s
            .replace('\u2010', '-')
            .replace('\u2011', '-')
            .replace('\u2013', '-')
            .replace('\u2019', "'")
            .replace('\u2018', "'")
            .replace('\u201c', '"')
            .replace('\u201d', '"')
            .replace('\u00a0', ' ')
            .strip())


def is_toc_page(lines):
    """Return True if this page looks like a TOC / contents page."""
    toc_hits = sum(1 for l in lines if RE_TOC_LINE.search(l.strip()))
    return toc_hits >= max(3, len(lines) // 3)


def section_chapter(sec_id):
    """Return the chapter number from a section id like '3.13' -> '3'."""
    return sec_id.split('.')[0]


# ─────────────────────────────────────────────────────────────
#  MAIN CHUNKER
# ─────────────────────────────────────────────────────────────

class Chunker:
    BODY_START = 17   # body text begins ~page 17 (after TOC/Preface)

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc_name = Path(pdf_path).stem
        self.doc_id   = f"HFA-{uuid.uuid4().hex[:10].upper()}"

    def run(self):
        with pdfplumber.open(self.pdf_path) as pdf:
            chapters, sections = parse_toc(pdf)
            pages = self._collect_pages(pdf)

        self._print_toc(chapters, sections)

        def section_sort_key(record):
            import re
            heading = record['heading']
            # Match 3, 3.1, 3.1.2 etc.
            m = re.match(r'^(\d+(?:\.\d+)*)', heading)
            if m:
                return [int(p) for p in m.group(1).split('.')]
            elif heading.startswith('Introduction'):
                return [0]
            else:
                ch_str = record['chapter'].replace('Chapter ', '')
                if ch_str.isdigit():
                    return [int(ch_str), 0]
                return [9999]

        records = self._build_records(pages, chapters, sections)
        records.sort(key=section_sort_key)
        return records

    # ── page collection ──────────────────────────────────────

    def _collect_pages(self, pdf):
        pages = []
        for pnum, page in enumerate(pdf.pages, 1):
            if pnum < self.BODY_START:
                continue
            text = page.extract_text() or ''
            tbls = page.extract_tables() or []
            raw  = text.splitlines()

            if pnum < 50 and is_toc_page(raw):
                continue

            cleaned = [clean_text(l) for l in raw]
            pages.append({'pnum': pnum, 'lines': cleaned, 'tables': tbls})
        return pages

    # ── state-machine builder ────────────────────────────────

    def _build_records(self, pages, chapters, sections):
        records = []

        cur_ch        = None   # chapter number string e.g. "1"
        cur_sec_id    = None   # section id e.g. "1.1" or "Introduction"
        cur_heading   = ''     # display heading for current chunk
        cur_part      = ''     # "Part I" / "Part II" etc.
        flushed_secs  = set()  # section IDs already written (first-flush wins)
        buf_txt       = []
        buf_tbl       = []
        sp            = self.BODY_START
        lp            = self.BODY_START
        stop          = False

        def flush(ep):
            nonlocal cur_ch, cur_sec_id, cur_heading, sp
            if cur_ch is None and cur_sec_id is None:
                return
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return
            if cur_sec_id == 'Intro':
                ch_label = 'Introduction'
                ch_title = 'Introduction'
            else:
                ch_num   = cur_ch or '0'
                ch_label = f"Chapter {ch_num}" if ch_num != '0' else (cur_part or 'Introduction')
                ch_title = chapters.get(ch_num, cur_part or '')
            # Register this section as flushed (first-flush wins)
            if cur_sec_id and cur_sec_id != 'Intro':
                flushed_secs.add(cur_sec_id)
            records.append({
                'DOC_NAME'  : self.doc_name,
                'doc_id'    : self.doc_id,
                'chapter'   : ch_label,
                'title'     : ch_title,
                'heading'   : cur_heading,
                'text'      : text,
                'page.no'   : f"({sp}-{ep})",
                'has_table' : bool(html),
                'table_html': html or {},
            })
            buf_txt.clear()
            buf_tbl.clear()

        for pg in pages:
            if stop:
                break
            pnum  = pg['pnum']
            lines = pg['lines']

            i = 0
            while i < len(lines):
                s = lines[i].strip()
                i += 1

                if not s:
                    continue

                # Noise filter
                if RE_NOISE.match(s):
                    continue

                # ── Part heading ──────────────────────────────
                m = RE_PART.match(s)
                if m:
                    flush(pnum)
                    cur_part    = s
                    cur_ch      = None
                    cur_sec_id  = None
                    cur_heading = s
                    sp          = pnum
                    continue

                # ── Top-level Chapter heading ─────────────────
                m = RE_CHAPTER.match(s)
                if m:
                    flush(pnum)
                    cur_ch      = m.group(1)
                    cur_sec_id  = None
                    ch_title    = chapters.get(cur_ch, m.group(2).strip())
                    cur_heading = f"{cur_ch}. {ch_title}"
                    sp          = pnum
                    continue

                # ── Wrapped chapter heading ───────────────────
                # e.g. "8. Financial Accountability" alone on one line (PDF wrap)
                mw = re.match(r'^([1-9])\. Financial Accountability\s*$', s, re.IGNORECASE)
                if mw and mw.group(1) in chapters:
                    flush(pnum)
                    cur_ch      = mw.group(1)
                    cur_sec_id  = None
                    ch_title    = chapters.get(cur_ch, '')
                    cur_heading = f"{cur_ch}. {ch_title}"
                    sp          = pnum
                    continue

                # ── Sub-section heading ───────────────────────
                m = RE_SECTION.match(s)
                if m:
                    sec_id    = m.group(1)
                    sec_rest  = m.group(2).strip()
                    parts_sec = sec_id.split('.')
                    ch_of_sec = parts_sec[0]

                    # Infer chapter from section if not yet set
                    if cur_ch is None:
                        cur_ch = ch_of_sec

                    # CRITICAL: only treat as section heading if the chapter
                    # prefix matches the CURRENT chapter. This prevents numbered
                    # list items like "1.1 The audit..." inside a GO section
                    # from resetting the chapter context back to 1.
                    if ch_of_sec != cur_ch:
                        buf_txt.append(s)   # treat as regular body text
                        continue

                    if len(parts_sec) == 2:
                        # First-flush-wins: accept a section the first time it
                        # appears regardless of order (handles ch-3 out-of-order);
                        # reject it on any subsequent occurrence (handles ch-5
                        # cross-references like "5.1 GO Ms..." inside 5.6 text).
                        # Also reject if it equals the CURRENT active section
                        # (handles mid-section repetition before first flush).
                        if sec_id in flushed_secs or sec_id == cur_sec_id:
                            buf_txt.append(s)  # already written / active, treat as body
                            continue

                        # Primary sub-section N.M: flush and start new chunk
                        flush(pnum)
                        cur_sec_id  = sec_id
                        cur_ch      = ch_of_sec
                        sec_title   = sections.get(sec_id, sec_rest)
                        cur_heading = f"{sec_id} {sec_title}"
                        sp          = pnum
                        if sec_rest:
                            buf_txt.append(sec_rest)
                    else:
                        # Deep sub-section (N.M.P): append as body text
                        buf_txt.append(s)
                    continue

                # ── Introduction standalone ───────────────────
                if RE_INTRO.match(s):
                    flush(pnum)
                    cur_sec_id  = 'Intro'
                    cur_heading = 'Introduction'
                    sp          = pnum
                    continue

                # ── Regular body text ─────────────────────────
                buf_txt.append(s)

            # Collect tables from this page
            if not stop:
                for tbl in pg['tables']:
                    h = tbl_html(tbl)
                    if h:
                        buf_tbl.append(h)
            lp = pnum

        flush(lp)
        return records

    @staticmethod
    def _print_toc(chapters, sections):
        print(f"\n{'='*64}")
        print(f"  CHAPTERS  ({len(chapters)})")
        for k, v in chapters.items():
            print(f"    [{k:>2}] {v}")
        print(f"\n  SECTIONS from TOC  ({len(sections)})")
        for k, v in list(sections.items())[:20]:
            print(f"    [{k:<8}] {v}")
        if len(sections) > 20:
            print(f"    ... and {len(sections)-20} more")
        print(f"{'='*64}\n")


# ─────────────────────────────────────────────────────────────
#  JSON VALIDATION
# ─────────────────────────────────────────────────────────────

REQUIRED_FIELDS = {'DOC_NAME', 'doc_id', 'chapter', 'title', 'heading',
                   'text', 'page.no', 'has_table', 'table_html'}

def validate_jsonl(path):
    """
    Validates the produced JSONL file:
      1. Every line must be valid JSON.
      2. Every record must contain all required fields.
      3. Field types must match the schema.
      4. page.no must be in format (N-M).
      5. has_table (bool) must match whether table_html is non-empty.
    Returns (ok: bool, errors: list[str])
    """
    errors = []
    if not os.path.exists(path):
        return False, [f"File not found: {path}"]

    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    if not lines:
        return False, ["Output file is empty"]

    for lineno, raw in enumerate(lines, 1):
        raw = raw.strip()
        if not raw:
            continue

        # 1. Valid JSON
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError as e:
            errors.append(f"Line {lineno}: JSON parse error — {e}")
            continue

        # 2. Required fields
        missing = REQUIRED_FIELDS - set(rec.keys())
        if missing:
            errors.append(f"Line {lineno}: Missing fields: {missing}")

        # 3. Type checks
        if not isinstance(rec.get('DOC_NAME', ''), str):
            errors.append(f"Line {lineno}: 'DOC_NAME' must be a string")
        if not isinstance(rec.get('doc_id', ''), str):
            errors.append(f"Line {lineno}: 'doc_id' must be a string")
        if not isinstance(rec.get('has_table', None), bool):
            errors.append(f"Line {lineno}: 'has_table' must be a boolean")
        if not isinstance(rec.get('text', ''), str):
            errors.append(f"Line {lineno}: 'text' must be a string")

        # 4. page.no format check
        pno = rec.get('page.no', '')
        if not re.match(r'^\(\d+-\d+\)$', pno):
            errors.append(f"Line {lineno}: 'page.no' format invalid: {pno!r}")

        # 5. has_table / table_html consistency
        tbl     = rec.get('table_html', {})
        has_tbl = rec.get('has_table', False)
        tbl_nonempty = bool(tbl) and tbl != {} and tbl != ''
        if has_tbl and not tbl_nonempty:
            errors.append(f"Line {lineno}: has_table=True but table_html is empty")
        if not has_tbl and tbl_nonempty:
            errors.append(f"Line {lineno}: has_table=False but table_html is non-empty")

    return (len(errors) == 0), errors


# ─────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────

def main():
    if not os.path.exists(INPUT_PDF_PATH):
        print(f"\nERROR: PDF not found:\n  {INPUT_PDF_PATH}", file=sys.stderr)
        sys.exit(1)

    print(f"INPUT  : {INPUT_PDF_PATH}")
    print(f"OUTPUT : {OUTPUT_PATH}")

    records = Chunker(INPUT_PDF_PATH).run()

    os.makedirs(Path(OUTPUT_PATH).parent, exist_ok=True)
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    print(f"\n  {len(records)} chunks written -> {OUTPUT_PATH}\n")

    # ── Summary table ────────────────────────────────────────
    print(f"{'CHAPTER':<14} {'HEADING':<55} {'PAGES':<12} TEXT_LEN")
    print('-' * 100)
    for r in records:
        print(f"{r['chapter']:<14} {r['heading'][:54]:<55} "
              f"{r['page.no']:<12} {len(r['text'])}")

    # ── First 3 chunks detail ────────────────────────────────
    print(f"\n{'='*64}")
    print("FIRST 3 CHUNKS - DETAIL")
    print(f"{'='*64}")
    for r in records[:3]:
        print(f"\n  chapter   : {r['chapter']}")
        print(f"  title     : {r['title']}")
        print(f"  heading   : {r['heading']}")
        print(f"  page.no   : {r['page.no']}")
        print(f"  text[:200]: {r['text'][:200]}")
        print(f"  has_table : {r['has_table']}")

    # ── JSONL validation ─────────────────────────────────────
    print(f"\n{'='*64}")
    print("JSONL VALIDATION")
    print(f"{'='*64}")
    ok, errors = validate_jsonl(OUTPUT_PATH)
    if ok:
        print(f"  [OK]  All {len(records)} records passed validation.\n")
    else:
        print(f"  [ERROR]  {len(errors)} validation error(s) found:\n")
        for e in errors[:20]:
            print(f"    - {e}")
        if len(errors) > 20:
            print(f"    ... and {len(errors) - 20} more.")
        print()


if __name__ == '__main__':
    main()
