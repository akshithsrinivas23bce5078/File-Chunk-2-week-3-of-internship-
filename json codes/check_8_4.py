import json
with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-Library-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if '8.4. Accession Register and Invoice/Bills Processing' in r['heading']:
            if 'Item b' in r['heading'] or 'Item d' in r['heading']:
                print(f"{r['heading']} -> {r['text'][:50]}...")
