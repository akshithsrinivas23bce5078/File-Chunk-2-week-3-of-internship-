import os
import glob
import json
import re

input_dir = r"c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks"
output_dir = r"c:\Users\Akshith Srinivas\new-chunk-pdf\corrected json chunks"

os.makedirs(output_dir, exist_ok=True)

files = glob.glob(os.path.join(input_dir, "*.jsonl"))

for file_path in files:
    filename = os.path.basename(file_path)
    
    # Optional: also clean up the filename? Let's keep original filename so they map 1:1, 
    # but the instructions say "correct all the json chunks...". Let's use the same filename.
    out_path = os.path.join(output_dir, filename)
    
    with open(file_path, 'r', encoding='utf-8') as fin, \
         open(out_path, 'w', encoding='utf-8') as fout:
        for line in fin:
            if not line.strip():
                continue
            r = json.loads(line)
            doc_name = r.get('DOC_NAME', '')
            
            # Remove "_State Audit" and anything after it in the DOC_NAME
            corrected_doc_name = re.sub(r'_State Audit.*', '', doc_name)
            r['DOC_NAME'] = corrected_doc_name
            
            fout.write(json.dumps(r, ensure_ascii=False) + '\n')
            
    print(f"Processed {filename}")

print(f"\nAll corrected files have been saved to: {output_dir}")
