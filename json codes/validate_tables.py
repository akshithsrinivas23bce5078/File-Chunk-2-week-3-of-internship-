import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-PhysicalEdu-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    table_count = 0
    for line in f:
        r = json.loads(line)
        if r.get('has_table'):
            table_count += 1
            print(f"Table in: {r['heading']} on pages {r['page.no']}")
    print('Total chunks with tables:', table_count)
