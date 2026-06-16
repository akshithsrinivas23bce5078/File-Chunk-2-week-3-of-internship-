import json

with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-PhysicalEdu-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    for i, line in enumerate(f):
        if i in [10, 50, 100, 150]:
            r = json.loads(line)
            print(f"Chunk {i}: {r['heading']}")
            print(f"Text preview: {r['text'][:100]}...")
            print('-'*40)
