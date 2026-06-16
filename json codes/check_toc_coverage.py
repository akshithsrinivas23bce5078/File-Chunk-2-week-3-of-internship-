import pdfplumber
import re
import json

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'
jsonl_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl'

toc_sections = set()
with pdfplumber.open(pdf_path) as pdf:
    for pg_num in range(3, 8):
        text = pdf.pages[pg_num].extract_text()
        if not text: continue
        for line in text.split('\n'):
            m = re.match(r'^(\d+\.\d+[a-z]?)\s+(.*?)(?:\s+\d+|\.+|)$', line.strip())
            if m:
                sec_num = m.group(1)
                toc_sections.add(sec_num)

chunk_sections = set()
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        heading = r.get('heading', '')
        
        # Check for pattern like "1.1 Preamble" or "1.1 Preamble - Item 1"
        m = re.search(r'(?:^| - )(\d+\.\d+[a-z]?)[\s\-]', heading + ' ')
        if m:
            chunk_sections.add(m.group(1))

missing_in_chunks = toc_sections - chunk_sections
print(f"Total TOC sections found: {len(toc_sections)}")
print(f"Total chunk sections found matching X.Y: {len(chunk_sections)}")

if missing_in_chunks:
    print("WARNING: These sections from the TOC are MISSING in the chunks:")
    for s in sorted(list(missing_in_chunks), key=lambda x: [int(p) if p.isdigit() else p for p in re.split(r'(\d+)', x)]):
        print(f"  - {s}")
else:
    print("SUCCESS: All TOC sections are present in the chunks!")
    
extra = sorted(list(chunk_sections - toc_sections), key=lambda x: [int(p) if p.isdigit() else p for p in re.split(r'(\d+)', x)])
if extra:
    print(f"\nNote: {len(extra)} extra section numbers found in chunks:")
    print(', '.join(extra[:30]) + ('...' if len(extra) > 30 else ''))

