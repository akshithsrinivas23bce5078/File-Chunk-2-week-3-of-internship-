import os
"""
Chunker for: BUDGET_MANUAL_State Audit Uttarakh.pdf
──────────────────────────────────────────────────
Budget Manual Uttarakhand (First Edition, 2012)

Structure
---------
Pages 1-2   : Title page, publication info
Page 3      : Foreword
Pages 4-5   : Table of Contents
Page 6      : List of Budget Manual Forms
Page 7      : List of changed paragraphs
Pages 8-62  : Chapters I-XVII  (paras 1-182, including 38-A, 38-B, 15.(1)-(43))
Pages 62-91 : Annexures A, A1-I, A1-II, A2-I, A2-II, A2-III, A2-IV, A3, B
Pages 92-188: Appendices I-VII (including III(A))
Pages 189-219: Budget Manual Forms BM-1 through BM-15
Pages 220-225: Index
"""

import pdfplumber, json, re, os, uuid
from pathlib import Path

# -- paths --
INPUT_PDF_PATH = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\BUDGET_MANUAL_State Audit Uttarakh.pdf'
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")

# -- regex patterns --
RE_CHAPTER   = re.compile(r'^CHAPTER\s+([IVXLCDM]+)\s*$', re.IGNORECASE)
RE_CHAPTER_T = re.compile(r'^CHAPTER\s+([IVXLCDM]+)\s*[-:]?\s+([A-Za-z].*)', re.IGNORECASE)

# Paragraphs: "2. ...", "38-A. ...", "38-B. ...", "15. Unless..."
RE_PARAGRAPH = re.compile(r'^(\d{1,3}(?:-[A-Z])?)[\.\s]\s*(.*)')
RE_ROMAN_PARA = re.compile(r'^\(([ivxlcdm]+)\)\s+(.*)', re.IGNORECASE)

# Noise: page numbers and running header
RE_NOISE = re.compile(r'^(?:\d+|Budget\s+Uttarakhand\s+Manual)$', re.IGNORECASE)

# Foreword
RE_FOREWORD = re.compile(r'^F\s*O\s*R\s*E\s*W\s*O\s*R\s*D\s*$', re.IGNORECASE)

# TOC
RE_TOC = re.compile(r'^TABLE\s+OF\s+CONTENTS\s*$', re.IGNORECASE)

# Appendix: "APPENDIX - I", "APPENDIX - II", "Appendix III(A)"
RE_APPENDIX = re.compile(r'^APPENDIX\s*[-\u2013]?\s*([IVXLCDM]+(?:-[A-Z])?)\s*$', re.IGNORECASE)
RE_APPENDIX_T = re.compile(r'^APPENDIX\s*[-\u2013]?\s*([IVXLCDM]+(?:\([A-Z]\))?)\s*[-:]?\s*(.*)', re.IGNORECASE)

# Annexure: "ANNEXURE - A", "Annexure A1-I", "Annexure-A3", "ANNEXURE - B"
RE_ANNEXURE = re.compile(r'^ANNEXURE\s*[-\u2013]?\s*([A-Z]\d*(?:-[IVXLCDM0-9]+)?)\s*$', re.IGNORECASE)
RE_ANNEXURE_T = re.compile(r'^ANNEXURE\s*[-\u2013]?\s*([A-Z]\d*(?:-[IVXLCDM0-9]+)?)\s*[-:]?\s*(.*)', re.IGNORECASE)

# BM Forms: "Form B.M. - 1 (Part - I )", "Form B.M. 14"
RE_BM_FORM = re.compile(r'^Form\s+B\.?M\.?\s*[-\u2013]?\s*(\d+\s*[A-Z]?(?:\s*\(Part\s*[-\u2013]?\s*[IV]+\s*\))?)', re.IGNORECASE)

# Index
RE_INDEX = re.compile(r'^I\s*N\s*D\s*E\s*X\s*$', re.IGNORECASE)

# List of Budget Manual Forms
RE_FORMS_LIST = re.compile(r'^LIST\s+OF\s+BUDGET\s+MANUAL\s+FORMS\s*$', re.IGNORECASE)

# List of changed paragraphs
RE_CHANGED_PARAS = re.compile(r'^List\s+of\s+changed\s+Paragraphs', re.IGNORECASE)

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


# -- Chapter titles --
chapter_titles = {
    'I':     'Introductory',
    'II':    'Definitions and General Explanations',
    'III':   'Preparation and Submission of Departmental Estimates - General Rules and Directions',
    'IV':    'Instructions for Preparing Departmental Estimates of Revenue and Receipts',
    'V':     'Instructions for Preparing Estimates of Ordinary Expenditure',
    'VI':    'Revised Estimates',
    'VII':   'New Expenditure',
    'VIII':  'Preparation of the Estimates and Budget by the Finance Department',
    'IX':    'Presentation of the Budget and its Disposal by the Legislature',
    'X':     'Subsequent Action in Respect of the Budget - Communication and Distribution of Grants',
    'XI':    'Watching the Progress of Revenue and Receipts',
    'XII':   'Watching of Actual and Control Over Expenditure',
    'XIII':  'Savings in Appropriations, Expenditure Not Provided for in the Budget - Re-Appropriations, Supplementary Estimates and Excess Grants',
    'XIV':   'Financial Irregularities',
    'XV':    'Appropriation Accounts, Finance Accounts and Audit Reports Thereon',
    'XVI':   'Public Account of the State',
    'XVII':  'Miscellaneous',
}

appendix_titles = {
    'I':      'Extracts from the Constitution of India',
    'II':     'Statutory Provisions Relating to Budget Procedure',
    'III':    "The Comptroller and Auditor-General's (Duties, Powers and Conditions of Service) Act, 1971, and Rules",
    'III(A)': 'The Regulations on Audit and Accounts, 2007',
    'IV':     'The Uttarakhand Contingency Fund Act, 2000 and the Rules Framed Thereunder',
    'V':      'The Uttarakhand Fiscal Responsibility and Budget Management Act, 2005 and the Rules Framed Thereunder',
    'VI':     'Budget Calendar',
    'VII':    'Standard Objects of Expenditure',
}


class BudgetManualChunker:

    def __init__(self, pdf_path, out_path):
        self.pdf_path = pdf_path
        self.out_path = out_path
        stem = Path(pdf_path).stem
        self.doc_name = stem
        self.doc_id   = f"BM-{uuid.uuid4().hex[:10].upper()}"

    # ------------------------------------------------------------------ #
    # Extract raw pages
    # ------------------------------------------------------------------ #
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

    # ------------------------------------------------------------------ #
    # Chunk logic
    # ------------------------------------------------------------------ #
    def chunk(self):
        pages   = self._extract_pages()
        records = []
        buf_txt = []
        buf_tbl = []
        seen_chapter_one = False

        cur_section   = 'Front Matter'
        cur_title     = 'Title Page'
        cur_heading   = 'Title Page'
        cur_para_num  = None
        sp            = 1
        skip_title    = False
        in_appendix   = False
        in_annexure   = False
        in_form       = False
        in_index      = False
        body_started  = False
        flushed_paras = set()

        BODY_START = 8  # Chapter I starts on PDF page 8

        def flush(ep):
            nonlocal cur_heading, sp, cur_para_num
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return

            if cur_para_num:
                flushed_paras.add(cur_para_num)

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

        for pg in pages:
            pnum  = pg['pnum']
            lines = pg['lines']

            # Accumulate tables from this page
            for th in pg['tables']:
                if th:
                    buf_tbl.append(th)

            i = 0
            while i < len(lines):
                s = lines[i].strip()
                i += 1

                if not s:
                    continue

                # -- Noise filter --
                if RE_NOISE.match(s):
                    continue

                # ============================================================
                # FRONT MATTER (before BODY_START)
                # ============================================================
                if pnum < BODY_START:
                    # -- FOREWORD --
                    if RE_FOREWORD.match(s):
                        flush(pnum)
                        cur_section  = 'Front Matter'
                        cur_title    = 'Foreword'
                        cur_heading  = 'Foreword'
                        cur_para_num = None
                        in_appendix = in_annexure = in_form = in_index = False
                        sp = pnum
                        buf_txt.append('Foreword')
                        continue

                    # -- TABLE OF CONTENTS --
                    if RE_TOC.match(s):
                        flush(pnum)
                        cur_section  = 'Front Matter'
                        cur_title    = 'Table of Contents'
                        cur_heading  = 'Table of Contents'
                        cur_para_num = None
                        sp = pnum
                        buf_txt.append('Table of Contents')
                        continue

                    # -- LIST OF BUDGET MANUAL FORMS --
                    if RE_FORMS_LIST.match(s):
                        flush(pnum)
                        cur_section  = 'Front Matter'
                        cur_title    = 'List of Budget Manual Forms'
                        cur_heading  = 'List of Budget Manual Forms'
                        cur_para_num = None
                        sp = pnum
                        buf_txt.append(s)
                        continue

                    # -- CHANGED PARAGRAPHS LIST --
                    if RE_CHANGED_PARAS.match(s):
                        flush(pnum)
                        cur_section  = 'Front Matter'
                        cur_title    = 'List of Changed Paragraphs'
                        cur_heading  = 'List of Changed Paragraphs'
                        cur_para_num = None
                        sp = pnum
                        buf_txt.append(s)
                        continue

                    # Default: add to current front-matter chunk
                    buf_txt.append(s)
                    continue

                # ============================================================
                # MAIN BODY
                # ============================================================

                # -- INDEX --
                if RE_INDEX.match(s):
                    flush(pnum)
                    cur_section   = 'Index'
                    cur_title     = 'Index'
                    cur_heading   = 'Index'
                    cur_para_num  = None
                    in_appendix = in_annexure = in_form = False
                    in_index = True
                    sp = pnum
                    buf_txt.append('Index')
                    continue

                if in_index:
                    buf_txt.append(s)
                    continue

                # -- BM FORMS --
                m = RE_BM_FORM.match(s)
                if m:
                    flush(pnum)
                    form_id = m.group(1).strip()
                    form_id = re.sub(r'\s+', ' ', form_id)
                    cur_section  = 'Budget Manual Forms'
                    cur_title    = f'Form BM-{form_id}'
                    cur_heading  = f'Form BM-{form_id}'
                    cur_para_num = None
                    in_appendix = in_annexure = False
                    in_form = True
                    sp = pnum
                    buf_txt.append(s)
                    continue

                # If currently in a form, keep accumulating unless a new section header appears
                if in_form:
                    # Check if a new major section starts
                    if (RE_BM_FORM.match(s) or RE_APPENDIX.match(s) or
                        RE_APPENDIX_T.match(s) or RE_ANNEXURE.match(s) or
                        RE_ANNEXURE_T.match(s) or RE_INDEX.match(s) or
                        RE_CHAPTER.match(s)):
                        # Will be handled in the next iteration
                        i -= 1
                        in_form = False
                        continue
                    buf_txt.append(s)
                    continue

                # -- APPENDIX heading (exact match first) --
                if seen_chapter_one:
                    m = RE_APPENDIX.match(s)
                    if m:
                        flush(pnum)
                        app_id = m.group(1).upper()
                        cur_section  = f'Appendix {app_id}'
                        cur_title    = appendix_titles.get(app_id, '')
                        cur_heading  = f'Appendix {app_id} {cur_title}'.strip()
                        cur_para_num = None
                        in_appendix  = True
                        in_annexure  = False
                        in_form      = False
                        sp = pnum
                        buf_txt.append(cur_heading)
                        skip_title = True
                        continue

                    # -- APPENDIX heading with title on same line --
                    m = RE_APPENDIX_T.match(s)
                    if m and not RE_APPENDIX.match(s):
                        flush(pnum)
                        app_id = m.group(1).upper()
                        app_title_part = m.group(2).strip()
                        cur_section  = f'Appendix {app_id}'
                        cur_title    = appendix_titles.get(app_id, app_title_part)
                        cur_heading  = f'Appendix {app_id} {cur_title}'.strip()
                        cur_para_num = None
                        in_appendix  = True
                        in_annexure  = False
                        in_form      = False
                        sp = pnum
                        buf_txt.append(cur_heading)
                        skip_title = True
                        continue

                # -- ANNEXURE heading (exact match) --
                if seen_chapter_one:
                    m = RE_ANNEXURE.match(s)
                    if m:
                        flush(pnum)
                        ann_id = m.group(1).upper()
                        cur_section  = f'Annexure {ann_id}'
                        cur_title    = f'Annexure {ann_id}'
                        cur_heading  = f'Annexure {ann_id}'
                        cur_para_num = None
                        in_annexure  = True
                        in_appendix  = False
                        in_form      = False
                        sp = pnum
                        buf_txt.append(cur_heading)
                        continue

                    # -- ANNEXURE heading with title --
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
                        in_appendix  = False
                        in_form      = False
                        sp = pnum
                        buf_txt.append(cur_heading)
                        continue

                # -- If inside form, accumulate text --
                if in_form:
                    buf_txt.append(s)
                    continue

                # -- CHAPTER heading (main body only) --
                m = RE_CHAPTER.match(s)
                if m and not in_appendix and not in_annexure and not in_form:
                    ch_roman = m.group(1).upper()
                    if ch_roman == 'I':
                        seen_chapter_one = True
                    if seen_chapter_one:
                        flush(pnum)
                        cur_section  = f'Chapter {ch_roman}'
                        cur_title    = chapter_titles.get(ch_roman, '')
                        cur_heading  = f'Chapter {ch_roman} {cur_title}'.strip()
                        cur_para_num = None
                        in_appendix = in_annexure = in_form = False
                        body_started = True
                        sp = pnum
                        buf_txt.append(cur_heading)
                        skip_title = True
                        continue

                # Chapter with title on same line
                m = RE_CHAPTER_T.match(s)
                if m and not RE_CHAPTER.match(s) and not in_appendix and not in_annexure and not in_form:
                    ch_roman = m.group(1).upper()
                    if ch_roman == 'I':
                        seen_chapter_one = True
                    if seen_chapter_one:
                        flush(pnum)
                        title_part = m.group(2).strip()
                        cur_section  = f'Chapter {ch_roman}'
                        cur_title    = chapter_titles.get(ch_roman, title_part)
                        cur_heading  = f'Chapter {ch_roman} {cur_title}'.strip()
                        cur_para_num = None
                        in_appendix = in_annexure = in_form = False
                        body_started = True
                        sp = pnum
                        buf_txt.append(cur_heading)
                        skip_title = True
                        continue

                # Skip chapter title lines after chapter heading
                if skip_title:
                    if cur_title and len(cur_title) > 10 and s.upper().startswith(cur_title[:15].upper()):
                        skip_title = False
                        continue
                    if len(s) > 5 and s.isupper() and not RE_PARAGRAPH.match(s):
                        buf_txt.append(s)
                        continue
                    skip_title = False

                # -- NUMBERED PARAGRAPH (in chapters, appendices, annexures) --
                if body_started and not in_form:
                    m = RE_PARAGRAPH.match(s)
                    if m:
                        para_num_str = m.group(1)
                        para_rest    = m.group(2).strip()

                        # Validate: base number should be 1-1000
                        base_num = int(re.match(r'^(\d+)', para_num_str).group(1))
                        if 1 <= base_num <= 1000:
                            flush(pnum)
                            cur_para_num = para_num_str
                            heading_text = f"Para {para_num_str}. {para_rest[:80]}" if para_rest else f"Para {para_num_str}."
                            if in_appendix or in_annexure:
                                cur_heading = f"{cur_section} - {heading_text}".strip()
                            else:
                                cur_heading = heading_text
                            sp = pnum
                            buf_txt.append(f"{para_num_str}. {para_rest}" if para_rest else f"{para_num_str}.")
                            continue

                    m_roman = RE_ROMAN_PARA.match(s)
                    if m_roman and (in_appendix or in_annexure):
                        para_num_str = m_roman.group(1).lower()
                        para_rest    = m_roman.group(2).strip()
                        flush(pnum)
                        cur_para_num = f"({para_num_str})"
                        heading_text = f"Para ({para_num_str}). {para_rest[:80]}" if para_rest else f"Para ({para_num_str})."
                        cur_heading = f"{cur_section} - {heading_text}".strip()
                        sp = pnum
                        buf_txt.append(f"({para_num_str}) {para_rest}" if para_rest else f"({para_num_str})")
                        continue

                # -- Default: accumulate text --
                buf_txt.append(s)

        # Final flush
        flush(pages[-1]['pnum'] if pages else 1)
        return records

    # ------------------------------------------------------------------ #
    # Write JSONL
    # ------------------------------------------------------------------ #
    def write(self, records):
        os.makedirs(os.path.dirname(self.out_path), exist_ok=True)
        with open(self.out_path, 'w', encoding='utf-8') as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')

    # ------------------------------------------------------------------ #
    # Validate
    # ------------------------------------------------------------------ #
    def validate(self, records):
        ok = True
        for idx, r in enumerate(records):
            for key in ('DOC_NAME','doc_id','chapter','title','heading','text','page.no','has_table','table_html'):
                if key not in r:
                    print(f'  [FAIL] Record {idx}: missing key "{key}"')
                    ok = False
            if not r.get('text','').strip() and not r.get('table_html'):
                print(f'  [WARN] Record {idx}: empty text  (heading={r.get("heading","")[:50]})')

        # Print summary
        print(f'\n{"Chapter/Section":<40} {"Heading":<55} {"Pages":<12} {"Chars":>6}')
        print('-'*120)
        for r in records:
            ch  = r['chapter'][:38]
            hd  = r['heading'][:53]
            pg  = r['page.no']
            sz  = len(r.get('text',''))
            print(f'{ch:<40} {hd:<55} {pg:<12} {sz:>6}')

        print(f'\n  [OK]  All {len(records)} records passed validation.' if ok
              else f'\n  [FAIL] Validation errors found.')
        return ok


# ====================================================================== #
if __name__ == '__main__':
    chunker = BudgetManualChunker(INPUT_PDF_PATH, OUTPUT_PATH)
    records = chunker.chunk()
    chunker.write(records)
    chunker.validate(records)
