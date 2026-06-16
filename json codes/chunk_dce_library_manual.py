import os
from pathlib import Path
import os
import re
import json
import pdfplumber

class DCELibraryManualChunker:
    def __init__(self, pdf_path, out_jsonl):
        self.pdf_path = pdf_path
        self.out_jsonl = out_jsonl
        self.doc_name = "DCE-Library-Manual_State Audit Karnatak"
        self.doc_id = "DCE_LIB_001"

    def _clean_text(self, text):
        text = str(text)
        text = text.replace('\u2018', "'").replace('\u2019', "'")
        text = text.replace('\u201c', '"').replace('\u201d', '"').replace('\u201f', '"')
        text = text.replace('\u2013', '-').replace('\u2014', '--')
        text = text.replace('\u2026', '...')
        # Fix missing spaces after list items in 8.4
        text = text.replace('b.Accession', 'b. Accession').replace('d.Total', 'd. Total')
        # Fix missing spaces after list items on Page 110 and 112
        text = text.replace('1.This borrower', '1. This borrower')
        text = text.replace('2.Only one', '2. Only one')
        text = text.replace('3.If the card', '3. If the card')
        text = text.replace('4.Duplicate card', '4. Duplicate card')
        text = text.replace('5.Book lost', '5. Book lost')
        text = text.replace('6.The borrower', '6. The borrower')
        text = text.replace('4.Employers ID', '4. Employers ID')
        text = text.replace('5.Permanent Address', '5. Permanent Address')
        return re.sub(r'\s+', ' ', text).strip()

    def _extract_pages(self):
        pages = []
        with pdfplumber.open(self.pdf_path) as pdf:
            for pg in pdf.pages:
                pnum = pg.page_number
                raw = pg.extract_text() or ''
                tbls = pg.extract_tables() or []
                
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
        
        sp = 1
        
        # We want to match exact standalone numbers as footers, but we must be careful not to drop actual content lines that are just numbers (rare).
        # We'll match common header strings.
        RE_NOISE = re.compile(r'^(?:The College|LIBRARY MANUAL|A Guide for LIS Professionals|DEPARTEMENT OF COLLEGIATE EDUCATION|Department of Collegiate Education|Government of Karnataka|^[ivxlcdm]+\s*$|^\d+\s*$|^\s*Page\s*\d+\s*|^\s*\d+\s*\|\s*P\s*a\s*g\s*e\s*)$', re.IGNORECASE)
        
        RE_CHAPTER = [
            ("Chapter 1", re.compile(r'^1\.?\s+Library:\s*An introduction', re.IGNORECASE)),
            ("Chapter 2", re.compile(r'^2\.?\s+Library Personnel', re.IGNORECASE)),
            ("Chapter 3", re.compile(r'^3\.?\s+Library Advisory Committee', re.IGNORECASE)),
            ("Chapter 4", re.compile(r'^4\.?\s+Library Budget', re.IGNORECASE)),
            ("Chapter 5", re.compile(r'^5\.?\s+Library Space and Building', re.IGNORECASE)),
            ("Chapter 6", re.compile(r'^6\.?\s+Library Furniture and Equipment', re.IGNORECASE)),
            ("Chapter 7", re.compile(r'^7\.?\s+Library Collection Development', re.IGNORECASE)),
            ("Chapter 8", re.compile(r'^8\.?\s+Acquisition Procedure', re.IGNORECASE)),
            ("Chapter 9", re.compile(r'^9\.?\s+Stock Verification and Shelf Rectification', re.IGNORECASE)),
            ("Chapter 10", re.compile(r'^10\.?\s+Library and Information Services', re.IGNORECASE)),
            ("Chapter 11", re.compile(r'^11\.?\s+Library Rules and Regulations', re.IGNORECASE)),
            ("Chapter 12", re.compile(r'^12\.?\s+Automation and Networking', re.IGNORECASE)),
            ("Chapter 13", re.compile(r'^13\.?\s+Creation of e-Libraries', re.IGNORECASE)),
            ("Chapter 14", re.compile(r'^14\.?\s+Innovative.*?Best practices', re.IGNORECASE)),
            ("Chapter 15", re.compile(r'^15\.?\s+User Education', re.IGNORECASE)),
            ("Chapter 16", re.compile(r'^16\.?\s+Library Annual Report', re.IGNORECASE)),
            ("Chapter 17", re.compile(r'^17\.?\s+Library Reading Room', re.IGNORECASE)),
            ("Chapter 18", re.compile(r'^18\.?\s+Book Bank', re.IGNORECASE)),
            ("Chapter 19", re.compile(r'^19\.?\s+Bifurcation of Libraries', re.IGNORECASE)),
            ("Chapter 20", re.compile(r'^20\.?\s+Observation of CDC', re.IGNORECASE)),
            ("Chapter 21", re.compile(r'^21\.?\s+NAAC/IQAC', re.IGNORECASE)),
            ("Chapter 22", re.compile(r'^22\.?\s+Common Standards', re.IGNORECASE))
        ]
        
        # Matches X.Y or X.Y.Z
        RE_SUBHEADING = re.compile(r'^(\d{1,2}\.\d+(?:\.\d+)?)\.?\s+(.*)')
        
        # Matches "1. Text" or "a) Text" or "A. Text" or "ii. Text" or just "2."
        RE_LIST_ITEM = re.compile(r'^(\d{1,2}|[A-Za-z]{1,4})[\.\)](?:\s+(.*))?$')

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
            
            # TOC is pages 10-13, we can skip actual parsing of them to avoid them being captured as subheadings
            if 10 <= pnum <= 13:
                continue

            for line in lines:
                if RE_NOISE.match(line):
                    continue
                
                if line.strip() in ["CONTENTS", "ACKNOWLEDGEMENT", "Preface", "EDITORIAL COMMITTEE"]:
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
                    if chap_re.match(line) and pnum >= 14:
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
                
                # Subheadings (like 1.1 or 12.1.2)
                sub_match = RE_SUBHEADING.match(line)
                if sub_match and cur_chapter != "Front Matter":
                    flush(pnum)
                    cur_subheading = line.strip()
                    cur_heading = f"{cur_chapter} - {cur_title} - {cur_subheading}"
                    cur_item = ""
                    buf_txt.append(line)
                    continue

                # List items
                list_match = RE_LIST_ITEM.match(line)
                if list_match and cur_chapter != "Front Matter":
                    flush(pnum)
                    item_num = list_match.group(1)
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
    pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\DCE-Library-Manual_State Audit Karnatak.pdf'
    out_jsonl = os.path.join(r"C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks", Path(pdf_path).stem + ".jsonl")
    
    chunker = DCELibraryManualChunker(pdf_path, out_jsonl)
    chunker.chunk()
    print(f"Done. Saved to {out_jsonl}")
