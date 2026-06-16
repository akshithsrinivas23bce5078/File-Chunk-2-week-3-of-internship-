import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\GST Audit manual-Karnataka_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        r = json.loads(line)
        h = r.get('heading', '')
        if h in ['3.11 Verification Report - Item B', '3.11 Verification Report - Item C', '3.11 Verification Report - Item D', '3.11 Verification Report - Item E']:
            # Skip the Item C from OTHER PLACES OF BUSINESS
            if 'C. OTHER PLACES' in r.get('text', ''):
                continue
            print(f"{h} tables: {str(r.get('table_html', '')).count('<table')}")
