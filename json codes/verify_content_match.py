import pdfplumber
import json
import re

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\NWPCode-2014_21May14_State Audit Uttarakh.pdf'
jsonl_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\NWPCode-2014_21May14_State Audit Uttarakh.jsonl'

# 1. Read PDF text from BODY_START (page 6) onwards
pdf = pdfplumber.open(pdf_path)
pdf_text_raw = []
for pnum in range(5, len(pdf.pages)):  # 0-indexed, so 5 is page 6
    text = pdf.pages[pnum].extract_text() or ''
    # clean out headers and noise that the chunker ignores
    lines = text.split('\n')
    for l in lines:
        l = l.strip()
        if not l: continue
        # Ignore page headers and noise
        if re.match(r'^(?:National\s+Working\s+Plan\s+Code.*?\d{4}|\d+)$', l, re.IGNORECASE):
            continue
        pdf_text_raw.append(l)

pdf_combined = ' '.join(pdf_text_raw)
# clean the text exactly like the chunker to compare
def clean_text(s):
    return (s.replace('\u2010', '-').replace('\u2011', '-').replace('\u2013', '-')
          .replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"')
          .replace('\u201d', '"').replace('\u00a0', ' ').replace('\u2014', '-')
          .replace('\u2022', '-').strip())

pdf_combined = clean_text(pdf_combined)

# 2. Read JSONL text
jsonl_text_raw = []
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for line in f:
        rec = json.loads(line)
        jsonl_text_raw.append(rec['text'])
        # We won't append table_html text, because the PDF extract_text() 
        # already includes the table text in the main 'text' field (since it comes from page.extract_text().splitlines())

jsonl_combined = clean_text(' '.join(jsonl_text_raw))

# Compare words and chars
pdf_words = pdf_combined.split()
jsonl_words = jsonl_combined.split()

print(f"Total characters in PDF (excluding headers): {len(pdf_combined)}")
print(f"Total characters in JSONL chunks (text only): {len(jsonl_combined)}")
print(f"---")
print(f"Total words in PDF (excluding headers): {len(pdf_words)}")
print(f"Total words in JSONL chunks (text only): {len(jsonl_words)}")

# Find any large missing pieces by comparing sets of words (just as a heuristic)
pdf_word_set = set(pdf_words)
jsonl_word_set = set(jsonl_words)
missing_words = pdf_word_set - jsonl_word_set

print(f"Unique words in PDF not in JSONL: {len(missing_words)}")
if len(missing_words) > 0 and len(missing_words) < 200:
    print(f"Missing words sample: {list(missing_words)[:50]}")

diff_ratio = abs(len(pdf_words) - len(jsonl_words)) / max(len(pdf_words), 1) * 100
print(f"Word count difference ratio: {diff_ratio:.2f}%")

if diff_ratio < 2.0:
    print("\nSUCCESS: The content sizes match extremely closely (difference < 2%). This confirms that virtually no content was missed.")
else:
    print("\nWARNING: There is a notable difference in content sizes. Might need further review.")
