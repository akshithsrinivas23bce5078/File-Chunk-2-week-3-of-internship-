import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if 'Annexure' in r['chapter']:
            print(f"{r['heading']} | {r['text'][:50]}")
