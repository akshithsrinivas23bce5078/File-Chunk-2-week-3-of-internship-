import json
with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-Library-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for i, line in enumerate(f):
        if i > 2: break
        c = json.loads(line)
        print("HEADING:", c["heading"])
        print("KEYS:", list(c.keys()))
