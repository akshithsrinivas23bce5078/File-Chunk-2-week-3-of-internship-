import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        h = r.get('heading', '')
        if 'Annexure J' in h or 'Annexure K' in h or 'Annexure L' in h:
            print(f"{h} | {r['text'][:60]}")
