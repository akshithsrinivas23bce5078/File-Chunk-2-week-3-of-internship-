import os
import glob
import json

dir_path = r"c:\Users\Akshith Srinivas\new-chunk-pdf\corrected json chunks"
files = glob.glob(os.path.join(dir_path, "*.jsonl"))

for file_path in files:
    doc_name = None
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                try:
                    doc_name = json.loads(line).get('DOC_NAME')
                except Exception as e:
                    print(f"Error parsing JSON in {file_path}: {e}")
                break
                
    if doc_name:
        # Clean doc_name just in case it has invalid characters for filenames
        safe_doc_name = "".join([c for c in doc_name if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).rstrip()
        new_file_name = f"{safe_doc_name}.jsonl"
        new_file_path = os.path.join(dir_path, new_file_name)
        
        if new_file_path != file_path:
            if os.path.exists(new_file_path):
                os.remove(new_file_path)
            os.rename(file_path, new_file_path)
            print(f"Renamed: {os.path.basename(file_path)} -> {new_file_name}")
