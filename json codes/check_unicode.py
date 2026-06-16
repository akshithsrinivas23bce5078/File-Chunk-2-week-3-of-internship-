with open(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\DCE-PhysicalEdu-Manual_State Audit Karnatak.jsonl', 'r', encoding='utf-8') as f:
    content = f.read()
    print(f"Count of \u2019: {content.count('\u2019')}")
    print(f"Count of ’: {content.count('’')}")
