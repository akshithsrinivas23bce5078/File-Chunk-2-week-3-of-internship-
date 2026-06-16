import os
# ════════════════════════════════════════════
#  SET YOUR PATHS HERE
# ════════════════════════════════════════════
INPUT_PDF_PATH = r"C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\Accounts Code Volume I_State Audit Telangan.pdf"
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")
# ════════════════════════════════════════════

import re, json, uuid, os, sys
from pathlib import Path
from collections import OrderedDict
import pdfplumber


# ─────────────────────────────────────────────────────────────
#  REGEX PATTERNS  (adapted for Accounts Code structure)
# ─────────────────────────────────────────────────────────────

# "CHAPTER 1", "CHAPTER – 4", "CHAPTER‐6" (all-caps, various dash variants, and weird spaces/symbols)
RE_CHAPTER       = re.compile(r'^CHAPTER[^\d]*(\d{1,2})\s*$', re.IGNORECASE)

# "Article 1.", "Article 21.", "Article 7-A.", "Article 30-A.", "Article 37.A"
# Captures the full article number including optional suffix (7-A, 30-A, 37.A)
RE_ARTICLE       = re.compile(r'^Article\s+(\d+(?:[\-\.][A-Z])?)[.\s]+(.*)', re.IGNORECASE)

# "7.9", "7.10"  — numbered paragraph sub-headings (rare but present)
RE_PARA_NUM      = re.compile(r'^(\d{1,2}\.\d{1,2})\s+(.+)')

# Descriptive section heading immediately following a CHAPTER heading
# (a standalone non-empty, non-noisy all-or-mixed-caps title line)
RE_SECTION_HEAD  = re.compile(
    r'^[A-Z][A-Za-z\s\-\&/,\']+$'
)

# Noise lines — page numbers, headers, blanks
RE_NOISE         = re.compile(
    r'^(\d{1,3}|THE ANDHRA PRADESH ACCOUNT CODE|'
    r'ACCOUNTS CODE|VOLUME[\-\s]*I|Volume[\-\s]*I|'
    r'General Principles and Methods of Accounts|'
    r'\[?\d{1,3}\]?|page\s+\d+|For internal use.*)$',
    re.IGNORECASE
)

# Subject/Alphabetical index page detection — contains "Page" + number refs
RE_INDEX_LINE    = re.compile(r'Page[\-\s]*\d+|‐\d+|^\w[\w\s,\-]+\s+\d+[\-\d]*\s*$')


# ─────────────────────────────────────────────────────────────
#  TOC PARSER  (pages 9–15)
# ─────────────────────────────────────────────────────────────

def parse_toc(pdf):
    """
    Parse the TOC / Subject Index on pages 9-15.
    Returns:
      chapters : OrderedDict  "1" -> "Functions of the Comptroller..."
      sections : OrderedDict  (unused for this doc, kept for schema compat.)
    """
    chapters = OrderedDict()   # "1" -> chapter title
    sections = OrderedDict()   # kept empty / minimal for schema compat.

    TOC_PAGES = range(9, 16)   # pages 9-15 contain Subject Index

    for pnum in TOC_PAGES:
        if pnum > len(pdf.pages):
            break
        page = pdf.pages[pnum - 1]
        lines = (page.extract_text() or '').splitlines()

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # "Chapter I", "Chapter 2" in TOC
            m = re.match(r'^Chapter\s+(\d{1,2})\s*$', line, re.IGNORECASE)
            if m:
                ch_num = m.group(1)
                # Next non-empty line is the chapter title
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines):
                    title = lines[j].strip()
                    # Remove trailing page-number part (e.g. "... 3-6")
                    title = re.sub(r'\s+\d+[\-\d]*\s*$', '', title).strip()
                    if title:
                        chapters[ch_num] = title
                i = j + 1
                continue
            i += 1

    # Hard-coded fallback titles discovered from the PDF itself
    _fallback = {
        '1': 'Functions of the Comptroller and Auditor-General in relation to Accounts',
        '2': 'General Outlines of the System of Accounts',
        '3': 'General',
        '4': 'Directions Regulating Inter Departmental Transfers',
        '5': 'Directions Regulating the Exhibition of Recoveries of Expenditure in Government Accounts',
        '6': 'Directions Regulating the Exhibition of Losses in Government Accounts',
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


def is_index_page(lines):
    """
    Return True if this page looks like a TOC / Alphabetical Index page.
    Heuristic: many lines contain 'Page-' or trailing page numbers.
    """
    index_hits = sum(1 for l in lines if RE_INDEX_LINE.search(l.strip()))
    return index_hits >= max(3, len(lines) // 3)


def clean_text(s):
    """Strip non-breaking hyphens and other odd Unicode from extracted text."""
    return (s
            .replace('\u2010', '-')   # non-breaking hyphen
            .replace('\u2011', '-')   # non-breaking hyphen variant
            .replace('\u2019', "'")   # right single quotation mark
            .replace('\u2018', "'")   # left single quotation mark
            .replace('\u201c', '"')
            .replace('\u201d', '"')
            .strip())


# ─────────────────────────────────────────────────────────────
#  MAIN CHUNKER
# ─────────────────────────────────────────────────────────────

class Chunker:
    BODY_START = 17   # Body text starts at page 17 (after TOC / Preface)

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc_name = Path(pdf_path).stem
        self.doc_id   = f"ACV1-{uuid.uuid4().hex[:10].upper()}"

    def run(self):
        with pdfplumber.open(self.pdf_path) as pdf:
            chapters, sections = parse_toc(pdf)
            pages = self._collect_pages(pdf)

        self._print_toc(chapters, sections)

        records = self._build_records(pages, chapters, sections)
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

            # Skip TOC / index pages even if they appear inside body
            if is_index_page(raw):
                continue

            cleaned = []
            for line in raw:
                s = clean_text(line)
                cleaned.append(s)

            pages.append({'pnum': pnum, 'lines': cleaned, 'tables': tbls})
        return pages

    # ── state-machine builder ────────────────────────────────

    def _build_records(self, pages, chapters, sections):
        records = []

        cur_ch      = None   # e.g. "1"
        cur_art_num = None   # e.g. "21"
        cur_heading = ''     # full heading text for this chunk
        buf_txt     = []
        buf_tbl     = []
        sp = lp     = self.BODY_START
        stop        = False

        def flush(ep):
            if cur_ch is None:
                return
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return
            ch_title = chapters.get(cur_ch, '')
            records.append({
                'DOC_NAME'  : self.doc_name,
                'doc_id'    : self.doc_id,
                'chapter'   : f"Chapter {cur_ch}",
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
            pnum = pg['pnum']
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

                # ── CHAPTER heading ──────────────────────────
                m = RE_CHAPTER.match(s)
                if m:
                    flush(pnum)              # flush previous chunk ending on this page
                    cur_ch      = m.group(1)
                    cur_art_num = None
                    cur_heading = f"Chapter {cur_ch} {chapters.get(cur_ch, '').strip()}".strip()
                    sp          = pnum       # new chunk starts on this page
                    continue

                # ── Article heading ──────────────────────────
                m = RE_ARTICLE.match(s)
                if m:
                    art_num   = m.group(1)
                    art_rest  = m.group(2).strip()   # text after "Article N."

                    # If chapter hasn't been set yet, try to infer from article
                    if cur_ch is None:
                        cur_ch = '1'   # default to Chapter 1 for early articles

                    flush(pnum)              # flush previous chunk ending on this page
                    cur_art_num = art_num
                    cur_heading = f"Article {art_num}"
                    sp          = pnum       # new chunk starts on this page

                    # The rest of the line after "Article N." is body text
                    if art_rest:
                        buf_txt.append(art_rest)
                    continue

                # ── Section heading (inside Article) ─────────
                import re
                m_sec = re.match(r'^(Section\s*[-–—]?\s*(?:[IVX]+|\d+(?:\(\d+\))?)[.\s]*)(.*)', s, re.IGNORECASE)
                if m_sec and cur_art_num is not None:
                    flush(pnum)
                    sec_num = m_sec.group(1).strip()
                    sec_rest = m_sec.group(2).strip()
                    cur_heading = f"Article {cur_art_num} - {sec_num}"
                    sp = pnum
                    if sec_rest:
                        buf_txt.append(sec_rest)
                    continue

                # ── Numbered sub-paragraph (e.g. "7.9 ...") ──
                m = RE_PARA_NUM.match(s)
                if m:
                    # Treat as a sub-heading label merged into text
                    buf_txt.append(s)
                    continue

                # ── Regular body text ────────────────────────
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
        for k, v in sections.items():
            print(f"    [{k:<8}] {v}")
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
        tbl = rec.get('table_html', {})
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
    print(f"{'CHAPTER':<14} {'HEADING':<60} {'PAGES':<12} TEXT_LEN")
    print('-' * 100)
    for r in records:
        print(f"{r['chapter']:<14} {r['heading'][:59]:<60} "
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
        for e in errors[:20]:   # cap at first 20
            print(f"    - {e}")
        if len(errors) > 20:
            print(f"    ... and {len(errors) - 20} more.")
        print()


if __name__ == '__main__':
    main()
