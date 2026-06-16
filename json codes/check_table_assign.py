import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        if '3.11 Verification Report - Item' in r['heading']:
            if r['has_table']:
                print(f"Has table: {r['heading']}")
