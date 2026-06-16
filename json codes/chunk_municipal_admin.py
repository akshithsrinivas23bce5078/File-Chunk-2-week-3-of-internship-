import os
"""
Chunker for: municipal-administration-in-telangana-with-ti_State Audit Telangan 1.pdf
Produces one JSONL record per numbered section (e.g. 1.1, 1.2.3, 14.3.10).
Output file name matches the input file name (without .pdf) + .jsonl
"""

import pdfplumber, json, re, os, uuid
from pathlib import Path

# ── paths ──────────────────────────────────────────────────────────────
INPUT_PDF_PATH  = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\municipal-administration-in-telangana-with-ti_State Audit Telangan 1.pdf'
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")

# ── regex patterns ─────────────────────────────────────────────────────
RE_CHAPTER  = re.compile(r'^Chapter\s+(\d+)\s*$', re.IGNORECASE)
RE_SECTION  = re.compile(r'^(\d{1,2}\.\d+(?:\.\d+)*)\.*\s+(.*)')
RE_NOISE    = re.compile(r'^(?:Manual\s+Administration\s+in\s+Telangana|\d+)$', re.IGNORECASE)

# ── chapter titles from TOC ────────────────────────────────────────────
chapters = {
    '1':  'Legal Framework',
    '2':  'Constitution of Council',
    '3':  'Powers and Functions of Council',
    '4':  'Meetings of Municipal Council',
    '5':  'Election, Powers and Functions of Chairperson',
    '6':  'Role of Ward Member in Municipalities',
    '7':  'Powers and Functions of Commissioner',
    '8':  'Constitution, Powers and Functions of Ward Committee',
    '9':  'Municipal Personnel Management',
    '10': 'Government Control over Municipalities',
    '11': 'Municipal Corporation - Constitution and Composition',
    '12': 'Meetings of the Municipal Corporation',
    '13': 'Standing Committee Constitution and Meetings',
    '14': 'Powers and Functions of Municipal Authorities in Municipal Corporation',
    '15': 'Mayor and Deputy Mayor',
    '16': 'Role of Ward Member (Municipal Corporator) in Municipal Corporation',
    '17': 'Ward Committees and Area Sabhas in Municipal Corporations',
    '18': 'Municipal Personnel Management',
    '19': 'Government Control over Municipal Corporations',
}

# ── helpers ────────────────────────────────────────────────────────────
def tbl_html(table):
    if not table:
        return ''
    rows = []
    for row in table:
        cells = ''.join(f'<td>{(c or "").strip()}</td>' for c in row)
        rows.append(f'<tr>{cells}</tr>')
    return "<table border='1'>" + ''.join(rows) + '</table>'

def clean_text(s):
    s = (s.replace('\u2010', '-').replace('\u2011', '-').replace('\u2013', '-')
          .replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"')
          .replace('\u201d', '"').replace('\u00a0', ' ').replace('\u2014', '-')
          .strip())
    # Fix section numbers with spurious spaces, e.g. "1. 22.2" -> "1.22.2"
    s = re.sub(r'^(\d{1,2})\.\s+(\d+(?:\.\d+)*)', r'\1.\2', s)
    return s


class Chunker:
    BODY_START = 10   # Page 10 is where Chapter 1 begins

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc_name = Path(pdf_path).stem
        self.doc_id   = f"MA-{uuid.uuid4().hex[:10].upper()}"

    def run(self):
        with pdfplumber.open(self.pdf_path) as pdf:
            pages = self._collect_pages(pdf)
        records = self._build_records(pages)
        return records

    def _collect_pages(self, pdf):
        pages = []
        for pnum, page in enumerate(pdf.pages, 1):
            if pnum < self.BODY_START:
                continue
            text = page.extract_text() or ''
            tbls = page.extract_tables() or []
            raw  = text.splitlines()
            cleaned = [clean_text(l) for l in raw]
            pages.append({'pnum': pnum, 'lines': cleaned, 'tables': tbls})
        return pages

    def _build_records(self, pages):
        records = []
        cur_ch        = None
        cur_ch_title  = ''
        cur_sec_id    = None
        cur_heading   = ''
        flushed_secs  = set()
        buf_txt       = []
        buf_tbl       = []
        sp            = self.BODY_START
        lp            = self.BODY_START
        pending_ch_title_line = False  # Flag: next non-empty line after chapter is title

        def flush(ep):
            nonlocal cur_ch, cur_sec_id, cur_heading, sp
            if cur_ch is None and cur_sec_id is None:
                return
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return

            ch_num   = cur_ch or '0'
            ch_label = f"Chapter {ch_num}" if ch_num != '0' else 'Introduction'
            ch_title = chapters.get(ch_num, cur_ch_title or '')

            if cur_sec_id:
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
            pnum  = pg['pnum']
            lines = pg['lines']

            i = 0
            while i < len(lines):
                s = lines[i].strip()
                i += 1

                if not s:
                    continue

                if RE_NOISE.match(s):
                    continue

                # ── Chapter heading ──
                m = RE_CHAPTER.match(s)
                if m:
                    flush(pnum)
                    cur_ch = m.group(1)
                    cur_sec_id = None
                    cur_ch_title = chapters.get(cur_ch, '')
                    cur_heading = f"Chapter {cur_ch} {cur_ch_title}".strip()
                    sp = pnum
                    pending_ch_title_line = True  # next meaningful line is chapter title
                    continue

                # If we just saw a chapter header, the next line(s) may be the
                # chapter title (which we already know from TOC). Skip that line
                # so it doesn't land in the text buffer twice.
                if pending_ch_title_line:
                    # Check if this line matches our known chapter title
                    if cur_ch_title and s.lower().startswith(cur_ch_title[:20].lower()):
                        pending_ch_title_line = False
                        continue
                    # Sometimes the title spans multiple lines - if it doesn't
                    # look like a section number, treat it as title continuation
                    if not RE_SECTION.match(s):
                        pending_ch_title_line = False
                        continue
                    pending_ch_title_line = False

                # ── Section heading ──
                m = RE_SECTION.match(s)
                if m:
                    sec_id   = m.group(1)
                    sec_rest = m.group(2).strip()
                    parts    = sec_id.split('.')
                    ch_of    = parts[0]

                    # Only treat as a section if the chapter prefix matches
                    if cur_ch is None:
                        cur_ch = ch_of

                    if ch_of != cur_ch:
                        buf_txt.append(s)
                        continue

                    if len(parts) >= 2:
                        if sec_id in flushed_secs or sec_id == cur_sec_id:
                            buf_txt.append(s)
                            continue

                        flush(pnum)
                        cur_sec_id = sec_id
                        cur_ch     = ch_of
                        cur_heading = f"{sec_id} {sec_rest}".strip()
                        sp = pnum
                        if sec_rest:
                            buf_txt.append(sec_rest)
                    else:
                        buf_txt.append(s)
                    continue

                buf_txt.append(s)

            for tbl in pg['tables']:
                h = tbl_html(tbl)
                if h:
                    buf_tbl.append(h)
            lp = pnum

        flush(lp)
        return records


# ── validation ─────────────────────────────────────────────────────────
REQUIRED_FIELDS = {'DOC_NAME', 'doc_id', 'chapter', 'title', 'heading',
                   'text', 'page.no', 'has_table', 'table_html'}

def validate_jsonl(path):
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
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError as e:
            errors.append(f"Line {lineno}: JSON parse error - {e}")
            continue
        missing = REQUIRED_FIELDS - set(rec.keys())
        if missing:
            errors.append(f"Line {lineno}: Missing fields: {missing}")
        if not isinstance(rec.get('DOC_NAME', ''), str):
            errors.append(f"Line {lineno}: 'DOC_NAME' must be a string")
        if not isinstance(rec.get('doc_id', ''), str):
            errors.append(f"Line {lineno}: 'doc_id' must be a string")
        if not isinstance(rec.get('has_table', None), bool):
            errors.append(f"Line {lineno}: 'has_table' must be a boolean")
        if not isinstance(rec.get('text', ''), str):
            errors.append(f"Line {lineno}: 'text' must be a string")
        pno = rec.get('page.no', '')
        if not re.match(r'^\(\d+-\d+\)$', pno):
            errors.append(f"Line {lineno}: 'page.no' format invalid: {pno!r}")
        tbl = rec.get('table_html', {})
        has_tbl = rec.get('has_table', False)
        tbl_nonempty = bool(tbl) and tbl != {} and tbl != ''
        if has_tbl and not tbl_nonempty:
            errors.append(f"Line {lineno}: has_table=True but table_html is empty")
        if not has_tbl and tbl_nonempty:
            errors.append(f"Line {lineno}: has_table=False but table_html is non-empty")
    return (len(errors) == 0), errors


# ── main ───────────────────────────────────────────────────────────────
if __name__ == '__main__':
    records = Chunker(INPUT_PDF_PATH).run()
    os.makedirs(Path(OUTPUT_PATH).parent, exist_ok=True)
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f"\n  {len(records)} chunks written -> {OUTPUT_PATH}\n")

    print(f"{'CHAPTER':<14} {'HEADING':<55} {'PAGES':<12} TEXT_LEN")
    print('-' * 100)
    for r in records:
        print(f"{r['chapter']:<14} {r['heading'][:54]:<55} {r['page.no']:<12} {len(r['text'])}")

    ok, errors = validate_jsonl(OUTPUT_PATH)
    if ok:
        print(f"\n  [OK]  All {len(records)} records passed validation.\n")
    else:
        print(f"\n  [ERROR]  {len(errors)} validation error(s) found:\n")
        for e in errors[:20]:
            print(f"    - {e}")
