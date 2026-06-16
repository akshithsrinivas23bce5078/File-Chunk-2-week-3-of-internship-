"""
Verify NWP Code JSONL: check for missing paragraphs, large chunks, etc.
"""
import json, re

jsonl_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\NWPCode-2014_21May14_State Audit Uttarakh.jsonl'

# Load all records
records = []
with open(jsonl_path, 'r', encoding='utf-8') as f:
    for line in f:
        records.append(json.loads(line.strip()))

print(f"Total records: {len(records)}")

# Extract paragraph numbers from headings
para_nums = set()
for r in records:
    m = re.match(r'^Para (\d+)\.', r['heading'])
    if m:
        para_nums.add(int(m.group(1)))

# Check for missing paragraphs in range 1-135
expected = set(range(1, 136))
missing = expected - para_nums
extra = para_nums - expected

print(f"\nParagraphs found: {len(para_nums)} (expected 135)")
if missing:
    print(f"MISSING paragraphs ({len(missing)}): {sorted(missing)}")
else:
    print("No missing paragraphs!")

if extra:
    print(f"Extra paragraphs: {sorted(extra)}")

# Check chapter distribution
print("\n=== CHAPTER DISTRIBUTION ===")
from collections import Counter
ch_counts = Counter(r['chapter'] for r in records)
for ch, cnt in sorted(ch_counts.items(), key=lambda x: x[0]):
    print(f"  {ch:<20} {cnt} chunks")

# Check for very large chunks
print("\n=== CHUNKS > 5000 chars ===")
for i, r in enumerate(records, 1):
    tlen = len(r['text'])
    if tlen > 5000:
        print(f"  Line {i}: {r['heading'][:50]} -> {tlen} chars")

# Check if Preamble is captured
print("\n=== NON-PARAGRAPH CHUNKS ===")
for i, r in enumerate(records, 1):
    if not re.match(r'^Para \d+\.', r['heading']):
        print(f"  Line {i}: [{r['chapter']}] {r['heading'][:60]} ({len(r['text'])} chars)")

# Verify sequential order of paragraphs
print("\n=== PARAGRAPH ORDER ===")
prev_para = 0
for r in records:
    m = re.match(r'^Para (\d+)\.', r['heading'])
    if m:
        p = int(m.group(1))
        if p < prev_para:
            print(f"  OUT OF ORDER: Para {p} after Para {prev_para}")
        prev_para = p
print("  Order check complete.")
