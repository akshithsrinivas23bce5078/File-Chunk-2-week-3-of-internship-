import json
with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-Library-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if '3.1. Formation of a Library Advisory Committee' in r['heading'] and 'Item' in r['heading']:
            print(f"{r['heading']} -> {r['text'][:50]}...")
