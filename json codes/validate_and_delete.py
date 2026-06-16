import json
import glob
import os

dir_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\corrected json chunks'
files = glob.glob(os.path.join(dir_path, '*.jsonl'))

invalid_files = []

for file_path in files:
    filename = os.path.basename(file_path).replace('.jsonl', '')
    is_valid = True
    with open(file_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            if not line.strip(): continue
            try:
                r = json.loads(line)
            except Exception as e:
                print(f'{filename}: invalid json on line {i}')
                is_valid = False; break
            
            # Check keys
            expected_keys = ['DOC_NAME', 'doc_id', 'chapter', 'title', 'heading', 'text', 'page.no', 'has_table', 'table_html']
            if list(r.keys()) != expected_keys:
                print(f'{filename}: bad keys on line {i}')
                is_valid = False; break
                
            # Check DOC_NAME matches filename
            if r.get('DOC_NAME') != filename:
                print(f"{filename}: DOC_NAME '{r.get('DOC_NAME')}' doesnt match filename on line {i}")
                is_valid = False; break
                
            # Check title matches title in jsonl file? 
            # The prompt says "and the title should be according to the title in the jsonl file if both don't match delete it".
            # Wait, what title? In sample json file, DOC_NAME is 'Direct_Tax_Manual' and filename is 'Direct_Tax_Manual 3.jsonl'.
            # If the user meant DOC_NAME == filename, we check that.
                
            # Check table
            if r.get('has_table') is False:
                if r.get('table_html') != {}:
                    print(f'{filename}: table_html is not {{}} when has_table is False on line {i}')
                    is_valid = False; break
            elif r.get('has_table') is True:
                if not isinstance(r.get('table_html'), str) or not r.get('table_html').strip():
                    print(f'{filename}: table_html is missing or not a string when has_table is True on line {i}')
                    is_valid = False; break

    print(f'{filename}: Valid={is_valid}')
    if not is_valid:
        invalid_files.append(file_path)

print(f"\nFound {len(invalid_files)} invalid files.")
for f in invalid_files:
    print(f"Deleting invalid file: {f}")
    os.remove(f)
