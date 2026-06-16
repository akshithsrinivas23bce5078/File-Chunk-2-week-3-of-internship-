import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if '2.5' in r['heading']:
            print(f"{r['heading']} | {r['text'][:50]}")

print("--------------------")
print("Chapter ordering check:")
prev_ch = None
with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if r['chapter'] != prev_ch:
            print(r['chapter'])
            prev_ch = r['chapter']
