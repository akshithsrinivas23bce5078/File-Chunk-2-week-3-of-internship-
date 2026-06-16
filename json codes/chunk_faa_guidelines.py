import os
"""
Chunker for: FAA-Guidelines-20200914185204_State Audit Uttarakh.pdf
"""

import pdfplumber, json, re, os, uuid
from pathlib import Path

# -- paths --
INPUT_PDF_PATH = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\FAA-Guidelines-20200914185204_State Audit Uttarakh.pdf'
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")

# -- regex patterns --
FAA_CHAPTERS = {
    '1': ['Introduction'],
    '2': ['Audit Planning'],
    '3': ['Audit Execution', 'Audit Implementation'],
    '4': ['Audit Reporting and Documentation', 'Documentation and Reporting'],
}

def get_chapter(s):
    m = re.match(r'^(\d+)\.\s+(.*)$', s)
    if m:
        ch_num = m.group(1)
        ch_title = m.group(2).strip()
        if ch_num in FAA_CHAPTERS:
            for valid_title in FAA_CHAPTERS[ch_num]:
                if ch_title.lower() == valid_title.lower():
                    return ch_num, valid_title
    return None, None

RE_PARAGRAPH = re.compile(r'^(\d+\.\d+)\.?\s*(.*)$')
RE_LIST_ITEM = re.compile(r'^(\d{1,3})(?:\.\s+|\s+(?:\d+\s+)?)([A-Z].*)$')

RE_NOISE = re.compile(r'^(?:\d+|Guidelines\s+for\s+Financial\s+Attest\s+Audit\s+of\s+State\s+Government\s+Accounts.*|Page\s+\d+|`Guidelines\s+for\s+Financial\s+Attest\s+Audit\s+of\s+State\s+Government\s+Accounts.*)$', re.IGNORECASE)
RE_TOC = re.compile(r'^CONTENT\s*$', re.IGNORECASE)

ANNEXURE_LABELS = r'(A|B|C|D|E|F|G|H|I|J|K|L\s*1|L\s*2)'
RE_ANNEXURE = re.compile(r'^Annexure[^a-zA-Z0-9]*' + ANNEXURE_LABELS + r'\s*$', re.IGNORECASE)
RE_ANNEXURE_T = re.compile(r'^Annexure[^a-zA-Z0-9]*' + ANNEXURE_LABELS + r'\s*[-:]?\s*([A-Za-z].*)', re.IGNORECASE)

RE_MATRIX = re.compile(r'^Audit Matrix.*', re.IGNORECASE)
RE_ASSERTION = re.compile(r'^(?:Assertion:|Assertions?\s*on\s+).*', re.IGNORECASE)
RE_PAREN_NUM    = re.compile(r'^\(\w+\)\s+') # (i), (a), (1)
RE_AUDIT_CHECKS = re.compile(r'^Audit\s+Checks', re.IGNORECASE)
RE_STATEMENT    = re.compile(r'^Statement[s]?\s*[-:]?\s*\d+(?:\s*to\s*\d+)?(?:,\s*and\s+remaining\s+Appendices)?\s*[:]?$', re.IGNORECASE)
RE_CATEGORY     = re.compile(r'^Category\s*[-\s]*\d+.*', re.IGNORECASE)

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
          .replace('\u201d', '"').replace('\u00a0', ' ').replace('\u2014', '-'))
    return re.sub(r'\s+', ' ', s).strip()

class FAAGuidelinesChunker:

    def __init__(self, pdf_path, out_path):
        self.pdf_path = pdf_path
        self.out_path = out_path
        stem = Path(pdf_path).stem
        self.doc_name = stem
        self.doc_id   = f"FAA-{uuid.uuid4().hex[:10].upper()}"

    def _extract_pages(self):
        pages = []
        with pdfplumber.open(self.pdf_path) as pdf:
            for pg in pdf.pages:
                pnum = pg.page_number
                raw  = pg.extract_text() or ''
                tbls = pg.extract_tables() or []
                lines = [clean_text(l) for l in raw.split('\n') if clean_text(l)]
                pages.append({'pnum': pnum, 'lines': lines,
                              'tables': [tbl_html(t) for t in tbls if t]})
        return pages

    def chunk(self):
        pages   = self._extract_pages()
        records = []
        buf_txt = []
        buf_tbl = []

        cur_section   = 'Front Matter'
        cur_title     = 'Title Page'
        cur_heading   = 'Title Page'
        cur_para_num  = None
        sp            = 1
        
        in_annexure   = False
        body_started  = False

        BODY_START = 3  # Chapter 1 starts on page 3

        def flush(ep):
            nonlocal cur_heading, sp, cur_para_num
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return

            records.append({
                'DOC_NAME'  : self.doc_name,
                'doc_id'    : self.doc_id,
                'chapter'   : cur_section,
                'title'     : cur_title,
                'heading'   : cur_heading,
                'text'      : text,
                'page.no'   : f"({sp}-{ep})",
                'has_table' : bool(html),
                'table_html': html or {},
            })
            buf_txt.clear()
            buf_tbl.clear()

        cur_category = None
        cur_assertion = None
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

                if pnum < BODY_START:
                    if RE_TOC.match(s):
                        flush(pnum)
                        cur_section  = 'Front Matter'
                        cur_title    = 'Table of Contents'
                        cur_heading  = 'Table of Contents'
                        cur_para_num = None
                        sp = pnum
                        buf_txt.append(s)
                        continue
                    
                    buf_txt.append(s)
                    continue

                # Check Chapters
                ch_num, ch_title = get_chapter(s)
                if ch_num and not in_annexure:
                    flush(pnum)
                    cur_section  = f'Chapter {ch_num}'
                    cur_title    = ch_title
                    cur_heading  = f'Chapter {ch_num} {cur_title}'
                    cur_category = None
                    cur_assertion = None
                    cur_para_num = None
                    in_annexure = False
                    body_started = True
                    sp = pnum
                    buf_txt.append(cur_heading)
                    continue

                # Check Annexures (Annexures only start on page 31 in the PDF)
                if pnum >= 30:
                    m = RE_ANNEXURE.match(s)
                    if m:
                        flush(pnum)
                        ann_id = m.group(1).upper()
                        cur_section  = f'Annexure {ann_id}'
                        cur_title    = f'Annexure {ann_id}'
                        cur_heading  = f'Annexure {ann_id}'
                        cur_category = None
                        cur_assertion = None
                        cur_para_num = None
                        in_annexure  = True
                        body_started = True
                        sp = pnum
                        buf_txt.append(cur_heading)
                        continue

                    m = RE_ANNEXURE_T.match(s)
                    if m and not RE_ANNEXURE.match(s):
                        flush(pnum)
                        ann_id = m.group(1).upper()
                        ann_title = m.group(2).strip()
                        cur_section  = f'Annexure {ann_id}'
                        cur_title    = ann_title or f'Annexure {ann_id}'
                        cur_heading  = f'Annexure {ann_id} {ann_title}'.strip()
                        cur_para_num = None
                        in_annexure  = True
                        body_started = True
                        sp = pnum
                        buf_txt.append(cur_heading)
                        continue

                if body_started:
                    # Paragraphs like 1.1, 1.2
                    m = RE_PARAGRAPH.match(s)
                    if m and not in_annexure:
                        para_num_str = m.group(1)
                        para_rest    = m.group(2).strip()
                        flush(pnum)
                        cur_para_num = para_num_str
                        heading_text = f"Para {para_num_str}. {para_rest[:80]}" if para_rest else f"Para {para_num_str}."
                        cur_heading  = heading_text
                        sp = pnum
                        buf_txt.append(f"{para_num_str}. {para_rest}" if para_rest else f"{para_num_str}.")
                        continue
                    
                    # Numbered items in Annexures
                    if in_annexure:
                        m_list = RE_LIST_ITEM.match(s)
                        if m_list:
                            list_num = m_list.group(1)
                            list_rest = m_list.group(2).strip()
                            flush(pnum)
                            cur_para_num = list_num
                            heading_text = f"Item {list_num}. {list_rest[:80]}" if list_rest else f"Item {list_num}."
                            
                            cat_str = f" - {cur_category}" if cur_category else ""
                            as_str  = f" - {cur_assertion}" if cur_assertion else ""
                            cur_heading  = f"{cur_section}{cat_str}{as_str} - {heading_text}".strip()
                            
                            sp = pnum
                            buf_txt.append(f"{list_num}. {list_rest}" if list_rest else f"{list_num}.")
                            continue
                            
                        # Add missing sub-headings in Annexure B (Audit Matrix, Assertion, (1) lists) and other annexures
                        if RE_CATEGORY.match(s):
                            flush(pnum)
                            cur_category = s[:80].strip()
                            cur_heading = f"{cur_section} - {cur_category}"
                            sp = pnum
                            buf_txt.append(s)
                            continue

                        if RE_ASSERTION.match(s):
                            flush(pnum)
                            cur_assertion = s[:80].strip()
                            cat_str = f" - {cur_category}" if cur_category else ""
                            cur_heading = f"{cur_section}{cat_str} - {cur_assertion}"
                            sp = pnum
                            buf_txt.append(s)
                            continue

                        if RE_MATRIX.match(s) or RE_PAREN_NUM.match(s) or RE_AUDIT_CHECKS.match(s) or RE_STATEMENT.match(s):
                            flush(pnum)
                            if cur_category and (RE_STATEMENT.match(s) or RE_AUDIT_CHECKS.match(s) or RE_PAREN_NUM.match(s)):
                                cur_heading = f"{cur_section} - {cur_category} - {s[:80]}".strip()
                            else:
                                cur_heading = f"{cur_section} - {s[:80]}".strip()
                            sp = pnum
                            buf_txt.append(s)
                            continue

                buf_txt.append(s)

            for th in pg['tables']:
                if th:
                    buf_tbl.append(th)

        flush(pages[-1]['pnum'] if pages else 1)
        return records

    def write(self, records):
        os.makedirs(os.path.dirname(self.out_path), exist_ok=True)
        with open(self.out_path, 'w', encoding='utf-8') as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')

    def validate(self, records):
        ok = True
        for idx, r in enumerate(records):
            for key in ('DOC_NAME','doc_id','chapter','title','heading','text','page.no','has_table','table_html'):
                if key not in r:
                    print(f'  [FAIL] Record {idx}: missing key "{key}"')
                    ok = False

        print(f'\n{"Chapter/Section":<40} {"Heading":<55} {"Pages":<12} {"Chars":>6}')
        print('-'*120)
        for r in records[:20]:
            ch  = r['chapter'][:38]
            hd  = r['heading'][:53]
            pg  = r['page.no']
            sz  = len(r.get('text',''))
            print(f'{ch:<40} {hd:<55} {pg:<12} {sz:>6}')
        if len(records) > 20:
            print(f'... and {len(records) - 20} more records ...')

        print(f'\n  [OK]  All {len(records)} records passed validation.' if ok
              else f'\n  [FAIL] Validation errors found.')
        return ok

if __name__ == '__main__':
    chunker = FAAGuidelinesChunker(INPUT_PDF_PATH, OUTPUT_PATH)
    records = chunker.chunk()
    chunker.write(records)
    chunker.validate(records)
