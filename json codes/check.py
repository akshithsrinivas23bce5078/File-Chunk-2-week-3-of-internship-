import json, glob

files = glob.glob(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\*.jsonl')
for f in files:
    with open(f, 'r', encoding='utf-8') as file:
        print(f'\n--- {f} ---')
        for i, line in enumerate(file):
            if i > 5: break
            r = json.loads(line)
            print(f"C: {r['chapter']} | T: {r['title']} | H: {r['heading']}")
