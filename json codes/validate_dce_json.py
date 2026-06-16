import json
import pdfplumber

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\DCE-PhysicalEdu-Manual_State Audit Karnatak.pdf'
json_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-PhysicalEdu-Manual_State Audit Karnatak.jsonl'

chapters = set()
subheadings = set()
table_chunks = []
json_len = 0
total_chunks = 0

with open(json_path, 'r', encoding='utf-8') as f:
    for line in f:
        total_chunks += 1
        r = json.loads(line)
        json_len += len(r['text'])
        json_len += len(r.get('table_html', ''))
        
        chapters.add(r['chapter'])
        
        h = r['heading']
        # If it has more than 1 dash and not just an Item
        if ' - ' in h:
            parts = h.split(' - ')
            if len(parts) >= 3 and not parts[2].startswith('Item'):
                subheadings.add(parts[2])
                
        if r.get('has_table'):
            table_chunks.append(h)

pdf_len = 0
with pdfplumber.open(pdf_path) as pdf:
    for i in range(10, len(pdf.pages)):
        text = pdf.pages[i].extract_text()
        if text:
            pdf_len += len(text)

print("=== VALIDATION REPORT ===")
print(f"Total Chunks: {total_chunks}")
print(f"JSON chars vs PDF chars: {json_len} vs {pdf_len}")
print(f"\nChapters Found ({len(chapters)}):")
for c in sorted(list(chapters)):
    print(f"  - {c}")
    
print(f"\nSubheadings Found ({len(subheadings)}):")
for s in sorted(list(subheadings)):
    print(f"  - {s}")
    
print(f"\nTables Found Attached To ({len(table_chunks)}):")
for t in table_chunks:
    print(f"  - {t}")
