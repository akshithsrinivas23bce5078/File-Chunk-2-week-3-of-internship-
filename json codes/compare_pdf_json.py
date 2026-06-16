import json
import pdfplumber
import re

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\DCE-Library-Manual_State Audit Karnatak.pdf'
json_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-Library-Manual_State Audit Karnatak.jsonl'

# 1. Get all words from JSON
json_words = []
with open(json_path, 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        json_words.extend(re.findall(r'[A-Za-z0-9]{4,}', r['text']))
        # We'll skip table_html words for simplicity, or we can include them
        # Let's include table_html words but we have to strip html tags first
        table_html = r.get('table_html', '')
        if table_html:
            clean_html = re.sub(r'<[^>]+>', ' ', table_html)
            json_words.extend(re.findall(r'[A-Za-z0-9]{4,}', clean_html))

json_words_set = set(w.lower() for w in json_words)

# 2. Get all words from PDF body (pages 14 to end)
missing_lines = []
with pdfplumber.open(pdf_path) as pdf:
    for i in range(13, len(pdf.pages)):
        text = pdf.pages[i].extract_text()
        if text:
            lines = text.split('\n')
            for line in lines:
                words = re.findall(r'[A-Za-z0-9]{4,}', line)
                if not words: continue
                
                # Check if at least one significant word from this line is in the json
                # If a line has many words and NONE of them are in the JSON, the line was dropped.
                found_in_json = any(w.lower() in json_words_set for w in words)
                if not found_in_json:
                    missing_lines.append((i+1, line))

print(f"Total missing lines found: {len(missing_lines)}")
for pnum, line in missing_lines[:20]:
    print(f"Page {pnum}: {line}")
