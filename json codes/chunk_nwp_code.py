import os
"""
Chunker for: NWPCode-2014_21May14_State Audit Uttarakh.pdf
National Working Plan Code 2014.

Structure:
- Roman numeral chapters (I-X + Miscellaneous)
- Numbered paragraphs (1-135) as primary content units
- Annexures I-V at the end
- Body starts at page 12

Output file name matches input file name (without .pdf) + .jsonl
"""

import pdfplumber, json, re, os, uuid
from pathlib import Path

# -- paths --
INPUT_PDF_PATH = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\NWPCode-2014_21May14_State Audit Uttarakh.pdf'
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")

# -- regex patterns --
RE_CHAPTER   = re.compile(r'^CHAPTER\s+([IVXLCDM]+)\s*$', re.IGNORECASE)
RE_CHAPTER_T = re.compile(r'^CHAPTER\s+([IVXLCDM]+)\s+(.*)', re.IGNORECASE)  # Chapter with title on same line
RE_PARAGRAPH = re.compile(r'^(\d{1,3})\.\s+(.*)')
RE_NOISE     = re.compile(r'^(?:National\s+Working\s+Plan\s+Code.*?\d{4}|\d+)$', re.IGNORECASE)
RE_ANNEXURE  = re.compile(r'^(?:Annexure|ANNEXURE)\s+([IVXLCDM]+)\s*[-:]?\s*(.*)', re.IGNORECASE)
RE_APPENDIX  = re.compile(r'^Appendix\s+([IVXLCDM]+)\s*[-:]?\s*(.*)', re.IGNORECASE)
RE_WORKING_SCHEMES = re.compile(r'^WORKING\s+SCHEMES\s*$', re.IGNORECASE)
RE_PREAMBLE  = re.compile(r'^PREAMBLE\s*$', re.IGNORECASE)
RE_ABBREV    = re.compile(r'^ABBREVIATIONS?\s*$', re.IGNORECASE)
RE_ACKNOWL   = re.compile(r'^ACKNOWLEDGEMENTS?\s*$', re.IGNORECASE)

# -- Roman numeral to Arabic conversion --
def roman_to_int(s):
    vals = {'I':1,'V':5,'X':10,'L':50,'C':100,'D':500,'M':1000}
    s = s.upper()
    total = 0
    for i in range(len(s)):
        if i+1 < len(s) and vals.get(s[i],0) < vals.get(s[i+1],0):
            total -= vals.get(s[i],0)
        else:
            total += vals.get(s[i],0)
    return total

# -- chapter titles from TOC --
chapter_titles = {
    'I':   'General',
    'II':  'Objectives and Other Essentials of Forest Management Planning',
    'III': 'Organizational Structure',
    'IV':  'Inputs to WPO',
    'V':   'Standing Consultative Committee and Preparation of Working Plan',
    'VI':  'Survey and Assessment of Forest Resources',
    'VII': 'Writing Up the Plan',
    'VIII':'Preparation of Maps',
    'IX':  'Compartment History',
    'X':   'Monitoring, Assessment and Reporting',
}

annexure_titles = {
    'I':   'Spatial Database in GIS',
    'II':  'Forest Resource Assessment Methodology',
    'III': 'Signs, Symbols and Colours Used in Stock Mapping',
    'IV':  'Preparation of Micro Plans and Eco-Development Plans',
    'V':   'Suggested Reporting Formats for Sustainable Management of Forests',
}

# -- helpers --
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
          .replace('\u2022', '-').strip())
    return s

BODY_START = 6   # Page 6 is Abbreviations, body chapters start at page 12


class Chunker:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc_name = Path(pdf_path).stem
        self.doc_id   = f"NWP-{uuid.uuid4().hex[:10].upper()}"

    def run(self):
        with pdfplumber.open(self.pdf_path) as pdf:
            pages = self._collect_pages(pdf)
        records = self._build_records(pages)
        return records

    def _collect_pages(self, pdf):
        pages = []
        for pnum, page in enumerate(pdf.pages, 1):
            if pnum < BODY_START:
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
        cur_ch_label  = ''
        cur_ch_title  = ''
        cur_sec_type  = None    # 'paragraph', 'annexure', 'preamble', etc.
        cur_heading   = ''
        cur_para_num  = None
        flushed_paras = set()
        buf_txt       = []
        buf_tbl       = []
        sp            = BODY_START
        lp            = BODY_START
        in_annexure   = False
        cur_annex_id  = None
        skip_title    = False

        def flush(ep):
            nonlocal cur_ch, cur_heading, sp, cur_para_num
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return

            ch_label = cur_ch_label or 'Preamble'
            ch_title = cur_ch_title or ''

            if cur_para_num:
                flushed_paras.add(cur_para_num)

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

                # -- ABBREVIATIONS --
                if RE_ABBREV.match(s):
                    flush(pnum)
                    cur_ch_label = 'Abbreviations'
                    cur_ch_title = 'Abbreviations'
                    cur_heading  = 'Abbreviations'
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = False
                    sp = pnum
                    continue

                # -- ACKNOWLEDGEMENTS --
                if RE_ACKNOWL.match(s):
                    flush(pnum)
                    cur_ch_label = 'Acknowledgements'
                    cur_ch_title = 'Acknowledgements'
                    cur_heading  = 'Acknowledgements'
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = False
                    sp = pnum
                    continue

                # -- PREAMBLE --
                if RE_PREAMBLE.match(s):
                    flush(pnum)
                    cur_ch_label = 'Preamble'
                    cur_ch_title = 'Preamble'
                    cur_heading  = 'Preamble'
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = False
                    sp = pnum
                    continue

                # -- CHAPTER heading --
                m = RE_CHAPTER.match(s)
                if m:
                    flush(pnum)
                    ch_roman = m.group(1).upper()
                    cur_ch       = ch_roman
                    cur_ch_label = f"Chapter {ch_roman}"
                    cur_ch_title = chapter_titles.get(ch_roman, '')
                    cur_heading  = f"Chapter {ch_roman} {cur_ch_title}".strip()
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = False
                    sp = pnum
                    skip_title = True  # Next line(s) may be the chapter title
                    continue

                # Chapter with title on same line
                m = RE_CHAPTER_T.match(s)
                if m and not RE_CHAPTER.match(s):
                    flush(pnum)
                    ch_roman = m.group(1).upper()
                    title_part = m.group(2).strip()
                    cur_ch       = ch_roman
                    cur_ch_label = f"Chapter {ch_roman}"
                    cur_ch_title = chapter_titles.get(ch_roman, title_part)
                    cur_heading  = f"Chapter {ch_roman} {cur_ch_title}".strip()
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = False
                    sp = pnum
                    skip_title = True
                    continue

                # Skip chapter title line(s) after chapter heading
                if skip_title:
                    # If this line looks like the known chapter title, skip it
                    if cur_ch_title and s.upper().startswith(cur_ch_title[:15].upper()):
                        skip_title = False
                        continue
                    # If it's all caps and not a paragraph number, it's likely the title
                    if s.isupper() and not RE_PARAGRAPH.match(s):
                        skip_title = False
                        continue
                    skip_title = False

                # -- ANNEXURE heading --
                m = RE_ANNEXURE.match(s)
                if m:
                    flush(pnum)
                    ann_roman = m.group(1).upper()
                    ann_title = m.group(2).strip()
                    cur_annex_id = ann_roman
                    cur_ch_label = f"Annexure {ann_roman}"
                    cur_ch_title = annexure_titles.get(ann_roman, ann_title)
                    cur_heading  = f"Annexure {ann_roman} {cur_ch_title}".strip()
                    buf_txt.append(cur_heading)
                    cur_para_num = None
                    in_annexure  = True
                    sp = pnum
                    continue

                # -- Sub-sections within annexures --
                if in_annexure:
                    is_sub = False
                    sub_heading = ''

                    # ALL-CAPS headings in Annexure II (e.g. "LAYING OUT GRIDS...")
                    if (cur_annex_id == 'II' and
                        s.isupper() and len(s) > 15 and
                        len(s.split()) >= 3 and
                        not RE_NOISE.match(s) and
                        not s.startswith('CHAPTER') and
                        not s.startswith('ANNEXURE') and
                        'NATIONAL WORKING' not in s.upper()):
                        is_sub = True
                        sub_heading = s.title()

                    # Form headers (Form I, Form II, Form III)
                    elif re.match(r'^Form\s+[IVXLCDM]+\s*$', s, re.IGNORECASE):
                        is_sub = True
                        sub_heading = s

                    # Numbered sub-sections in Annexure IV (1.1.1, 1.2, 2.1., etc.)
                    elif re.match(r'^(\d+\.\d+(?:\.\d+)*)\.?\s+(.*)', s):
                        m_sub = re.match(r'^(\d+\.\d+(?:\.\d+)*)\.?\s+(.*)', s)
                        sub_id = m_sub.group(1)
                        sub_rest = m_sub.group(2).strip()
                        parts = sub_id.split('.')
                        # Filter: first part should be 1-20, parts must be ints < 100,
                        # and the remaining text must start with an uppercase letter (heading)
                        if (all(p.isdigit() and int(p) < 100 for p in parts) and
                            int(parts[0]) <= 20 and
                            sub_rest and sub_rest[0].isupper()):
                            is_sub = True
                            sub_heading = f"{sub_id} {sub_rest}"

                    # Letter-prefixed sections (A., B., C.)
                    elif re.match(r'^([A-G])\.\s+(.*)', s):
                        m_let = re.match(r'^([A-G])\.\s+(.*)', s)
                        is_sub = True
                        sub_heading = f"{m_let.group(1)}. {m_let.group(2).strip()}"

                    if is_sub and sub_heading:
                        flush(pnum)
                        cur_heading = sub_heading
                        cur_para_num = None
                        sp = pnum
                        buf_txt.append(sub_heading)
                        continue

                # -- WORKING SCHEMES (special section in Ch VII) --
                if RE_WORKING_SCHEMES.match(s):
                    # Don't flush - just add as text
                    buf_txt.append(s)
                    continue

                # -- Numbered paragraph --
                m = RE_PARAGRAPH.match(s)
                if m:
                    para_num = m.group(1)
                    para_rest = m.group(2).strip()
                    para_int = int(para_num)

                    # Filter false positives: numbers in tables/annexure content
                    # Only treat as paragraph if the number is sequential-ish
                    # (within the expected range 1-135 for main content)
                    if in_annexure and para_int > 135:
                        buf_txt.append(s)
                        continue

                    # Ignore numbered lists in non-chapter sections (like Acknowledgements)
                    if cur_ch_label in ['Abbreviations', 'Acknowledgements', 'Preamble']:
                        buf_txt.append(s)
                        continue

                    # Avoid false positives from table data (like "31.62 m")
                    if para_num in flushed_paras:
                        buf_txt.append(s)
                        continue

                    flush(pnum)
                    cur_para_num = para_num
                    cur_heading  = f"Para {para_num}. {para_rest}".strip()
                    sp = pnum
                    if para_rest:
                        buf_txt.append(para_rest)
                    continue

                buf_txt.append(s)

            for tbl in pg['tables']:
                h = tbl_html(tbl)
                if h:
                    buf_tbl.append(h)
            lp = pnum

        flush(lp)
        return records


# -- validation --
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


# -- main --
if __name__ == '__main__':
    records = Chunker(INPUT_PDF_PATH).run()
    os.makedirs(Path(OUTPUT_PATH).parent, exist_ok=True)
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f"\n  {len(records)} chunks written -> {OUTPUT_PATH}\n")

    print(f"{'CHAPTER':<18} {'HEADING':<55} {'PAGES':<12} TEXT_LEN")
    print('-' * 105)
    for r in records:
        print(f"{r['chapter']:<18} {r['heading'][:54]:<55} {r['page.no']:<12} {len(r['text'])}")

    ok, errors = validate_jsonl(OUTPUT_PATH)
    if ok:
        print(f"\n  [OK]  All {len(records)} records passed validation.\n")
    else:
        print(f"\n  [ERROR]  {len(errors)} validation error(s) found:\n")
        for e in errors[:20]:
            print(f"    - {e}")
