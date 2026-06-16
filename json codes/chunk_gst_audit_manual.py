import os
import pdfplumber, json, re, os, uuid
from pathlib import Path

# -- paths --
INPUT_PDF_PATH = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'
OUTPUT_PATH    = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")

# -- regex patterns --
RE_CHAPTER = re.compile(r'^(?:CHAPTER|Chapter)\s*[-\s]*(\d+)', re.IGNORECASE)

# Only match ANNEXURE at the very start of a line when it's the real heading
# (ANNEXURE-1 on page 170), not a TOC reference
RE_ANNEXURE = re.compile(r'^ANNEXURE\s*[-\s]*(\d+.*)$', re.IGNORECASE)

# matches standard decimal subheadings: "1.1 Preamble:", "2.2 Analysis..."
RE_SUBHEADING = re.compile(r'^(\d+\.\d+[a-z]?)\s*(.*)')

# matches numbered items: "1. Registration (regular)" or "7. 'Commencement'..."
RE_NUMBERED_ITEM = re.compile(r'^(\d{1,3})(?:\.\s+|\s+)([\'"]?[A-Za-z].*)')

# matches lettered items: "A. GENERAL:", "B. DETAILS..."
RE_LETTERED_ITEM = re.compile(r'^([A-Z])\.\s+([A-Z].*)')

RE_NOISE = re.compile(r'^(?:\d+|KARNATAKA GST AUDIT MANUAL|Version-1|Dated:.*|Page \d+|Page No\.|Chapter No\.\s*CONTENT\s*Page No\.)$', re.IGNORECASE)

# Pages to skip entirely (TOC pages)
# Pages 1-6: Front matter / main TOC (handled separately)
# Pages 75-77: Chapter 10 internal TOC
# Page 145: "GUIDE TO GST ACT PROCEDURES" internal TOC
SKIP_PAGES = {75, 76, 77, 145}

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

def sort_key_for_chapter(chapter_str):
    """Generate a sort key for chapter ordering."""
    if chapter_str == 'Front Matter':
        return (0, 0, '')
    m = re.match(r'Chapter (\d+)', chapter_str)
    if m:
        return (1, int(m.group(1)), '')
    if 'Web-Links' in chapter_str or 'Web-links' in chapter_str:
        return (2, 0, '')
    m = re.match(r'Annexure (\d+)', chapter_str)
    if m:
        return (3, int(m.group(1)), '')
    return (4, 0, chapter_str)


class GSTAuditChunker:
    def __init__(self, pdf_path, out_path):
        self.pdf_path = pdf_path
        self.out_path = out_path
        stem = Path(pdf_path).stem
        self.doc_name = stem
        self.doc_id   = f"GST-{uuid.uuid4().hex[:10].upper()}"

    def _extract_pages(self):
        pages = []
        with pdfplumber.open(self.pdf_path) as pdf:
            for pg in pdf.pages:
                pnum = pg.page_number
                raw  = pg.extract_text() or ''
                tbls = pg.extract_tables() or []
                lines = [clean_text(l) for l in raw.split('\n') if clean_text(l)]
                
                tbl_data = []
                for t in tbls:
                    if t:
                        tbl_data.append({
                            'raw': t,
                            'html': tbl_html(t)
                        })
                
                pages.append({'pnum': pnum, 'lines': lines, 'tables': tbl_data})
        return pages

    def chunk(self):
        pages   = self._extract_pages()
        records = []
        buf_txt = []

        cur_section   = 'Front Matter'
        cur_title     = 'Title Page'
        cur_heading   = 'Title Page'
        
        cur_primary   = None
        cur_decimal   = None
        cur_item      = None
        
        sp            = 1
        
        body_started  = False
        in_toc        = False
        BODY_START    = 7  # Chapter 1 starts on page 7

        def flush(ep):
            nonlocal sp
            text = ' '.join(buf_txt).strip()
            if not text:
                return

            records.append({
                'DOC_NAME'  : self.doc_name,
                'doc_id'    : self.doc_id,
                'chapter'   : cur_section,
                'title'     : cur_title,
                'heading'   : cur_heading,
                'text'      : text,
                'page.no'   : f"({sp}-{ep})",
                '_pnum'     : sp,
                'tables_html': [],
            })
            buf_txt.clear()
            sp = ep

        for i, pg in enumerate(pages):
            pnum = pg['pnum']
            lines = pg['lines']
            tbls  = pg['tables']

            if pnum == BODY_START:
                flush(pnum)
                body_started = True

            # Skip TOC pages but set chapter context for Chapter 10
            if pnum in SKIP_PAGES:
                if pnum == 75:
                    flush(pnum)
                    cur_section = "Chapter 10"
                    cur_title = "GUIDE TO GST AUDIT"
                    cur_heading = cur_title
                    cur_primary = None
                    cur_decimal = None
                    cur_item = None
                # Page 145 is "GUIDE TO GST ACT PROCEDURES" TOC - skip it
                continue

            if pnum < BODY_START:
                # Handle TOC specifically to avoid creating chunks from TOC items
                for line in lines:
                    if RE_NOISE.match(line) or line.strip() == 'DISCLAIMER':
                        continue
                    if 'TABLE OF CONTENTS' in line.upper() or 'GUIDE TO GST ACT PROCEDURES' in line.upper():
                        in_toc = True
                    if not in_toc:
                        buf_txt.append(line)
                continue

            wait_for_title = False
            
            for line in lines:
                # Special bypass for Item 9 in 3.11 which is a standalone '9' line
                is_item_9 = (line.strip() == '9' and cur_decimal and '3.11' in cur_decimal)
                
                if not is_item_9 and RE_NOISE.match(line):
                    continue
                
                # Skip TOC-like lines that appear in the body
                if re.match(r'^(?:GUIDE TO GST ACT PROCEDURES|Guide To GST Act Procedures)', line, re.IGNORECASE):
                    continue
                if re.match(r'^Chapter\s+\d+\s+.+\s+\d+-\d+$', line):
                    continue  # TOC line like "Chapter 11 New in GST 140-143"
                if re.match(r'^Chapter\s*No\.\s*CONTENT\s*Page\s*No\.', line, re.IGNORECASE):
                    continue
                if re.match(r'^Web-links?\s*$', line, re.IGNORECASE):
                    # This is the "Web-links" section header on page 169
                    flush(pnum)
                    cur_section = "Web-Links"
                    cur_title = "Web-Links"
                    cur_heading = "Web-Links"
                    cur_primary = None
                    cur_decimal = None
                    cur_item = None
                    continue

                # Is it a Chapter?
                m_ch = RE_CHAPTER.match(line)
                if m_ch:
                    flush(pnum)
                    ch_num = m_ch.group(1)
                    cur_section = f"Chapter {ch_num}"
                    cur_title   = ""
                    cur_heading = ""
                    cur_primary = None
                    cur_decimal = None
                    cur_item    = None
                    wait_for_title = True
                    continue

                # Is it an Annexure heading? (only match "ANNEXURE-1" at the top of a page)
                m_ann = RE_ANNEXURE.match(line)
                if m_ann:
                    flush(pnum)
                    ann_num = m_ann.group(1).strip()
                    cur_section = f"Annexure {ann_num}"
                    cur_title   = ""
                    cur_heading = ""
                    cur_primary = None
                    cur_decimal = None
                    cur_item    = None
                    wait_for_title = True
                    continue

                if wait_for_title:
                    if not line.strip(): continue
                    cur_title = line.strip()
                    cur_heading = cur_title
                    wait_for_title = False
                    continue

                # Is it a Subheading? (e.g. 1.1)
                m_sub = RE_SUBHEADING.match(line)
                if m_sub:
                    flush(pnum)
                    dec_num = m_sub.group(1)
                    dec_text = m_sub.group(2).strip(' :')
                    cur_decimal = f"{dec_num} {dec_text}"
                    cur_item = None
                    
                    if cur_primary:
                        cur_heading = f"{cur_primary} - {cur_decimal}"
                    else:
                        cur_heading = f"{cur_decimal}"
                        
                    buf_txt.append(line)
                    continue

                # Is it a Numbered Item? (e.g. 1. Registration or 1. It is important)
                m_num = RE_NUMBERED_ITEM.match(line)
                
                # Special edge case for item 9 in 3.11 which is on a line by itself
                if not m_num and line.strip() == '9' and cur_decimal and '3.11' in cur_decimal:
                    m_num = re.match(r'^(9)$', line)
                    
                if m_num and not RE_SUBHEADING.match(line):
                    # Edge case: "15 days>>" is part of the notice text, not an item
                    if m_num.group(1) == '15' and 'days>>' in line:
                        buf_txt.append(line)
                        continue
                        
                    # Check if we are in Chapter 10, where these are Primary Headings
                    if cur_section == 'Chapter 10':
                        flush(pnum)
                        pri_num = m_num.group(1)
                        pri_text = m_num.group(2).strip(' :') if m_num.lastindex >= 2 else ''
                        cur_primary = f"{pri_num}. {pri_text}"
                        cur_decimal = None
                        cur_item = None
                        cur_heading = cur_primary
                        buf_txt.append(line)
                        continue
                    else:
                        # Otherwise it's a list item under the current heading
                        flush(pnum)
                        item_num = m_num.group(1)
                        cur_item = f"Item {item_num}"
                        
                        # Build heading
                        if cur_decimal:
                            cur_heading = f"{cur_decimal} - {cur_item}"
                        elif cur_title:
                            cur_heading = f"{cur_title} - {cur_item}"
                        else:
                            cur_heading = f"{cur_section} - {cur_item}"
                            
                        buf_txt.append(line)
                        continue

                # Is it a Lettered Item? (e.g. A. GENERAL)
                m_let = RE_LETTERED_ITEM.match(line)
                if m_let and not RE_SUBHEADING.match(line):
                    flush(pnum)
                    item_let = m_let.group(1)
                    cur_item = f"Item {item_let}"
                    
                    if cur_decimal:
                        cur_heading = f"{cur_decimal} - {cur_item}"
                    elif cur_title:
                        cur_heading = f"{cur_title} - {cur_item}"
                    else:
                        cur_heading = f"{cur_section} - {cur_item}"
                        
                    buf_txt.append(line)
                    continue

                # Normal line
                buf_txt.append(line)

        flush(pages[-1]['pnum'])

        # ========== ASSIGN TABLES TO RECORDS ==========
        for pg in pages:
            pnum = pg['pnum']
            tbl_data = pg['tables']
            if not tbl_data: continue
            
            page_records = [r for r in records if r['_pnum'] == pnum]
            if not page_records:
                # Fallback: add to the last record before this page
                prev = [r for r in records if r['_pnum'] < pnum]
                if prev:
                    for t in tbl_data:
                        prev[-1]['tables_html'].append(t['html'])
                continue
                
            for t in tbl_data:
                best_score = -1.0
                best_recs = [page_records[-1]] # Default to last on page
                
                table_words = []
                for row in t['raw']:
                    for cell in row:
                        if cell:
                            table_words.extend(re.findall(r'[A-Za-z0-9]{4,}', cell))
                            
                if table_words:
                    for r in page_records:
                        text_upper = r['text'].upper()
                        matches = sum(1 for w in table_words if w.upper() in text_upper)
                        score = matches / len(table_words)
                        
                        if score > best_score:
                            best_score = score
                            best_recs = [r]
                        elif score == best_score and score > 0:
                            best_recs.append(r)
                
                # Tie-breaker: pick the tied record with the fewest tables assigned so far
                best_rec = min(best_recs, key=lambda x: len(x['tables_html']))
                best_rec['tables_html'].append(t['html'])

        # Cleanup records
        for r in records:
            table_html_str = ' '.join(r['tables_html'])
            r['has_table'] = bool(table_html_str)
            r['table_html'] = table_html_str if r['has_table'] else {}
            if 'tables_html' in r: del r['tables_html']
            if '_pnum' in r: del r['_pnum']

        # ========== SORT records by chapter/section/item order ==========
        # Assign a sort key to each record based on its original PDF page order
        # but re-group so chapters appear in correct numeric order
        
        # Group records by chapter
        chapter_groups = {}
        for r in records:
            ch = r['chapter']
            if ch not in chapter_groups:
                chapter_groups[ch] = []
            chapter_groups[ch].append(r)
        
        # Sort the chapter keys
        sorted_chapters = sorted(chapter_groups.keys(), key=sort_key_for_chapter)
        
        # Rebuild the records list in sorted order
        sorted_records = []
        for ch in sorted_chapters:
            sorted_records.extend(chapter_groups[ch])

        with open(self.out_path, 'w', encoding='utf-8') as f:
            for rec in sorted_records:
                f.write(json.dumps(rec) + '\n')
        print(f"[OK] Wrote {len(sorted_records)} records to {self.out_path}")

if __name__ == '__main__':
    chunker = GSTAuditChunker(INPUT_PDF_PATH, OUTPUT_PATH)
    chunker.chunk()
