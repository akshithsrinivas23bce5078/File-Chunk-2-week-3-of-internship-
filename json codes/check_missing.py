"""
Compare PDF sections against JSONL chunks to find missing content.
"""
import pdfplumber
import re
import json

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\municipal-administration-in-telangana-with-ti_State Audit Telangan 1.pdf'
jsonl_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\municipal-administration-in-telangana-with-ti_State Audit Telangan 1.jsonl'

# 1. Extract ALL section-like patterns from the PDF
RE_SECTION = re.compile(r'(\d{1,2}\s*\.\s*\d+(?:\s*\.\s*\d+)*)\s*[.\s]')
RE_SECTION_STRICT = re.compile(r'^(\d{1,2}\.\d+(?:\.\d+)*)\.*\s')

pdf = pdfplumber.open(pdf_path)
pdf_sections = {}  # section_id -> (page, first_line)

for i in range(9, len(pdf.pages)):  # Start from page 10 (body)
    text = pdf.pages[i].extract_text() or ''
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            continue
        
        # Check standard format: "1.2.3 Some text"
        m = RE_SECTION_STRICT.match(line)
        if m:
            sec_id = m.group(1)
            if sec_id not in pdf_sections:
                pdf_sections[sec_id] = (i+1, line[:80])
        
        # Also check for sections with spaces like "1. 22.2" 
        # Look for patterns like "N. N.N" embedded in text
        for m2 in re.finditer(r'(\d{1,2})\.\s+(\d+\.\d+(?:\.\d+)*)', line):
            combined = m2.group(1) + '.' + m2.group(2)
            # Normalize: remove extra spaces
            parts = combined.replace(' ', '').split('.')
            if len(parts) >= 2 and all(p.isdigit() for p in parts):
                sec_id = '.'.join(parts)
                if sec_id not in pdf_sections:
                    pdf_sections[sec_id] = (i+1, line[:80])

# 2. Load JSONL chunks and extract section IDs from headings
jsonl_sections = set()
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for line in f:
        rec = json.loads(line.strip())
        heading = rec.get('heading', '')
        m = re.match(r'^(\d{1,2}\.\d+(?:\.\d+)*)', heading)
        if m:
            jsonl_sections.add(m.group(1))
        # Also check text for embedded section refs
        text = rec.get('text', '')

# 3. Find sections in PDF not in JSONL
print("="*80)
print("SECTIONS FOUND IN PDF:")
print("="*80)
for sec_id in sorted(pdf_sections.keys(), key=lambda x: [int(p) for p in x.split('.')]):
    pg, line = pdf_sections[sec_id]
    status = "[OK]" if sec_id in jsonl_sections else "[MISSING]"
    print(f"  {sec_id:<12} pg {pg:>3}  {status}  {line[:60]}")

print(f"\n{'='*80}")
print(f"PDF sections: {len(pdf_sections)}")
print(f"JSONL sections: {len(jsonl_sections)}")

missing = set(pdf_sections.keys()) - jsonl_sections
if missing:
    print(f"\nMISSING SECTIONS ({len(missing)}):")
    for sec_id in sorted(missing, key=lambda x: [int(p) for p in x.split('.')]):
        pg, line = pdf_sections[sec_id]
        print(f"  {sec_id:<12} pg {pg:>3}  {line[:70]}")
else:
    print("\nNo missing sections!")

# 4. Check if any sections in JSONL have very short text (might indicate truncation)
print(f"\n{'='*80}")
print("CHUNKS WITH VERY SHORT TEXT (<50 chars):")
print("="*80)
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for lineno, line in enumerate(f, 1):
        rec = json.loads(line.strip())
        if len(rec['text']) < 50:
            print(f"  Line {lineno}: {rec['heading'][:50]} -> text len={len(rec['text'])}: '{rec['text'][:50]}'")

# 5. Check for content embedded inside other chunks (like 1.22.2 inside 1.22.1)
print(f"\n{'='*80}")
print("SECTION REFS FOUND INSIDE TEXT OF OTHER CHUNKS:")
print("="*80)
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for lineno, line in enumerate(f, 1):
        rec = json.loads(line.strip())
        text = rec['text']
        heading_sec = re.match(r'^(\d{1,2}\.\d+(?:\.\d+)*)', rec['heading'])
        heading_id = heading_sec.group(1) if heading_sec else ''
        
        # Find section patterns embedded in text
        for m in re.finditer(r'(\d{1,2}\.\d+(?:\.\d+)*)\s', text):
            found_sec = m.group(1)
            parts = found_sec.split('.')
            if len(parts) >= 2 and all(p.isdigit() for p in parts):
                ch = parts[0]
                # Check if this looks like a section that should be its own chunk
                if found_sec != heading_id and found_sec in pdf_sections and found_sec not in jsonl_sections:
                    idx = m.start()
                    ctx = text[max(0,idx-20):idx+40]
                    print(f"  Line {lineno} ({rec['heading'][:30]}): section {found_sec} embedded -> ...{ctx}...")
