import json
import pdfplumber
import re

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\DCE-Library-Manual_State Audit Karnatak.pdf'
json_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-Library-Manual_State Audit Karnatak.jsonl'

def extract_alnum(text):
    return re.sub(r'[^a-zA-Z0-9]', '', text).lower()

# 1. Build the full alphanumeric string of the JSON
json_alnum = ""
with open(json_path, 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        json_alnum += extract_alnum(r['text'])
        table_html = r.get('table_html', '')
        if table_html:
            clean_html = re.sub(r'<[^>]+>', ' ', table_html)
            json_alnum += extract_alnum(clean_html)

# 2. Iterate through PDF lines and check if their alnum representation is in json_alnum
missing_lines = []
with pdfplumber.open(pdf_path) as pdf:
    for i in range(13, len(pdf.pages)):
        text = pdf.pages[i].extract_text()
        if text:
            for line in text.split('\n'):
                line_alnum = extract_alnum(line)
                # Ignore very short lines or known headers/footers
                if len(line_alnum) < 15:
                    continue
                if "thecollegelibrarymanual" in line_alnum:
                    continue
                
                # Check if the line is in the json
                if line_alnum not in json_alnum:
                    missing_lines.append((i+1, line))

print(f"Total missing lines found: {len(missing_lines)}")
for pnum, line in missing_lines[:50]:
    print(f"Page {pnum}: {line}")
