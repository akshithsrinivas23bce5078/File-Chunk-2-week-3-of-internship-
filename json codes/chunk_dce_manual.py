import os
from pathlib import Path
import os
import re
import json
import pdfplumber

class DCEPhysicalEduChunker:
    def __init__(self, pdf_path, out_jsonl):
        self.pdf_path = pdf_path
        self.out_jsonl = out_jsonl
        self.doc_name = "DCE-PhysicalEdu-Manual_State Audit Karnatak"
        self.doc_id = "DCE_PHY_EDU_001"

    def _clean_text(self, text):
        text = str(text)
        # Replace smart quotes and other common unicode artifacts
        text = text.replace('\u2018', "'").replace('\u2019', "'")
        text = text.replace('\u201c', '"').replace('\u201d', '"')
        text = text.replace('\u2013', '-').replace('\u2014', '--')
        text = text.replace('\u2026', '...')
        return re.sub(r'\s+', ' ', text).strip()

    def _extract_pages(self):
        pages = []
        with pdfplumber.open(self.pdf_path) as pdf:
            for pg in pdf.pages:
                pnum = pg.page_number
                raw = pg.extract_text() or ''
                tbls = pg.extract_tables() or []
                
                # Split lines and clean
                lines = [self._clean_text(l) for l in raw.split('\n') if self._clean_text(l)]
                
                tbl_data = []
                for t in tbls:
                    if t:
                        tbl_data.append({
                            'raw': t,
                            'html': self._tbl_html(t)
                        })
                
                pages.append({'pnum': pnum, 'lines': lines, 'tables': tbl_data})
        return pages

    def _tbl_html(self, table):
        if not table: return ""
        html = ["<table border='1'>"]
        for row in table:
            html.append("<tr>")
            for cell in row:
                html.append(f"<td>{self._clean_text(cell or '')}</td>")
            html.append("</tr>")
        html.append("</table>")
        return "".join(html)

    def chunk(self):
        pages = self._extract_pages()
        records = []
        buf_txt = []
        
        cur_chapter = "Front Matter"
        cur_title = "Title Page"
        cur_subheading = ""
        cur_heading = "Front Matter"
        cur_item = ""
        
        sp = 1 # start page
        
        RE_NOISE = re.compile(r'^(?:Department of Collegiate Education|The College Physical Education Manual|\d+\s*\|\s*P\s*a\s*g\s*e|P\s*a\s*g\s*e\s*\d+|.*Government of Karnataka.*)$', re.IGNORECASE)
        RE_CHAPTER = [
            ("Chapter 1", re.compile(r'^DUTIES AND RESPONSIBILIT', re.IGNORECASE)),
            ("Chapter 2", re.compile(r'^SERVICES PROVIDED IN THE COLLEGE', re.IGNORECASE)),
            ("Chapter 3", re.compile(r'^REQUIREMENTS (OF|IN) (DEPARTMENT OF )?PHYSICAL', re.IGNORECASE)),
            ("Chapter 4", re.compile(r'^FORMATION OF (PHYSICAL EDUCATION|COLLEGE SPORTS) COMMITTEE', re.IGNORECASE)),
            ("Chapter 5", re.compile(r'^SPORTS GOODS.*PURCHASE POLICY', re.IGNORECASE)),
            ("Chapter 6", re.compile(r'^STOCK VERIFICATION', re.IGNORECASE)),
            ("Chapter 7", re.compile(r'^(PROFESSIONAL DEVELOPMENT|GUIDELINES FOR PROFESSIONAL)', re.IGNORECASE)),
            ("Chapter 8", re.compile(r'^(ORGANIZATION OF WORKSHOPS|ORGANISING SEMINARS, WORKSHOPS)', re.IGNORECASE)),
            ("Chapter 9", re.compile(r'^USE OF TECHNOLOGY', re.IGNORECASE)),
            ("Chapter 10", re.compile(r'^RESOURCE MANAGEMENT', re.IGNORECASE)),
            ("Chapter 11", re.compile(r'^COLLABORATION WITH INDUSTRY', re.IGNORECASE)),
            ("Chapter 12", re.compile(r'^(STAFFING PATTERN|PHYSICAL EDUCATION STAFF PATTERN)', re.IGNORECASE))
        ]
        
        # Matches "1. Text" or "a) Text" or "A. Text"
        RE_LIST_ITEM = re.compile(r'^(\d{1,2}|[A-Za-z])[\.\)]\s+(.*)')

        def flush(ep):
            nonlocal sp
            text = ' '.join(buf_txt).strip()
            if not text:
                return
            
            records.append({
                'DOC_NAME': self.doc_name,
                'doc_id': self.doc_id,
                'chapter': cur_chapter,
                'title': cur_title,
                'heading': cur_heading,
                'text': text,
                'page.no': f"({sp}-{ep})",
                '_pnum': sp,
                'tables_html': []
            })
            buf_txt.clear()
            sp = ep

        for pg in pages:
            pnum = pg['pnum']
            lines = pg['lines']
            
            # Skip TOC explicitly
            if pnum == 10:
                continue

            for line in lines:
                if RE_NOISE.match(line):
                    continue
                
                if line.strip() in ["CONTENTS", "ACKNOWLEDGEMENT", "Preface"]:
                    flush(pnum)
                    cur_chapter = "Front Matter"
                    cur_title = line.strip()
                    cur_subheading = ""
                    cur_heading = line.strip()
                    cur_item = ""
                    buf_txt.append(line)
                    continue
                
                matched_chapter = False
                for chap_id, chap_re in RE_CHAPTER:
                    if chap_re.match(line) and pnum >= 11:
                        flush(pnum)
                        cur_chapter = chap_id
                        cur_title = line.strip()
                        cur_subheading = ""
                        cur_heading = f"{cur_chapter} - {cur_title}"
                        cur_item = ""
                        matched_chapter = True
                        buf_txt.append(line)
                        break
                
                if matched_chapter:
                    continue
                
                # Check for subheadings (ALL CAPS lines)
                if line.isupper() and len(line) > 5 and cur_chapter != "Front Matter":
                    # If it's a completely uppercase line, treat as subheading
                    # (Ensure it's not just a Roman numeral or a very short word)
                    if not re.match(r'^[IVXLCDM\W\d]+$', line):
                        flush(pnum)
                        cur_subheading = line.strip()
                        cur_heading = f"{cur_chapter} - {cur_title} - {cur_subheading}"
                        cur_item = ""
                        buf_txt.append(line)
                        continue

                # Check for list items if we are in a chapter
                list_match = RE_LIST_ITEM.match(line)
                if list_match and cur_chapter != "Front Matter":
                    # Only flush if the line doesn't just happen to be a random a) in the middle of a sentence
                    # Usually lists start at the beginning of the line
                    flush(pnum)
                    item_num = list_match.group(1)
                    item_text = list_match.group(2)
                    cur_item = item_num
                    
                    if cur_subheading:
                        cur_heading = f"{cur_chapter} - {cur_title} - {cur_subheading} - Item {cur_item}"
                    else:
                        cur_heading = f"{cur_chapter} - {cur_title} - Item {cur_item}"
                        
                    buf_txt.append(line)
                    continue
                
                # Normal text
                buf_txt.append(line)

        flush(pages[-1]['pnum'])

        # ========== TABLE ASSIGNMENT ==========
        for pg in pages:
            pnum = pg['pnum']
            tbl_data = pg['tables']
            if not tbl_data: continue
            
            page_records = [r for r in records if r['_pnum'] == pnum]
            if not page_records:
                prev = [r for r in records if r['_pnum'] < pnum]
                if prev:
                    for t in tbl_data:
                        prev[-1]['tables_html'].append(t['html'])
                continue
                
            for t in tbl_data:
                best_score = -1.0
                best_recs = [page_records[-1]]
                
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
                
                best_rec = min(best_recs, key=lambda x: len(x['tables_html']))
                best_rec['tables_html'].append(t['html'])

        # Cleanup
        for r in records:
            table_html_str = ' '.join(r['tables_html'])
            r['has_table'] = bool(table_html_str)
            r['table_html'] = table_html_str if r['has_table'] else {}
            if 'tables_html' in r: del r['tables_html']
            if '_pnum' in r: del r['_pnum']
            
        print(f"Generated {len(records)} chunks.")
        
        with open(self.out_jsonl, 'w', encoding='utf-8') as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')

if __name__ == '__main__':
    pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\DCE-PhysicalEdu-Manual_State Audit Karnatak.pdf'
    out_jsonl = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(pdf_path).stem + ".jsonl")
    
    chunker = DCEPhysicalEduChunker(pdf_path, out_jsonl)
    chunker.chunk()
    print(f"Done. Saved to {out_jsonl}")
