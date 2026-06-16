import json
import glob
import re
import os

def normalize_heading_string(text):
    text = re.sub(r'\s*-\s*Item.*$', '', text, flags=re.IGNORECASE)
    parts = text.split(' - ')
    new_parts = []
    for part in parts:
        part = part.strip()
        m = re.match(r'^((?:Chapter|Para|Article)\s+)?([IVXLC]+|\d+)(\.\d+)((?:\.\d+)+)([\.\s]*)(.*)', part, re.IGNORECASE)
        if m:
            prefix = m.group(1) or ''
            main = m.group(2)
            sub = m.group(3) or ''
            rest = m.group(6) or ''
            new_part = f'{prefix}{main}{sub} {rest}'.strip()
            new_parts.append(new_part)
        else:
            new_parts.append(part)
    return ' - '.join(new_parts)

def get_prefix_key(text):
    parts = text.split(" - ")
    for part in reversed(parts):
        part = part.strip()
        m = re.match(r'^((?:Chapter|Para|Article)\s+)?([IVXLC]+|\d+)(\.\d+)?', part, re.IGNORECASE)
        if m:
            prefix = m.group(1) or ''
            main = m.group(2)
            sub = m.group(3) or ''
            return f"{prefix.strip()} {main}{sub}".strip()
    return text.strip()

def get_pages(pstr):
    m = re.findall(r'\d+', pstr)
    return [int(x) for x in m] if m else []

def merge_chunks(files_pattern):
    files = glob.glob(files_pattern)
    for f in files:
        with open(f, 'r', encoding='utf-8') as file:
            lines = file.readlines()
            
        records = [json.loads(line) for line in lines if line.strip()]
        merged_records = []
        current_group = None
        current_key = None
        
        for chunk in records:
            norm_h = normalize_heading_string(chunk['heading'])
            norm_t = normalize_heading_string(chunk['title'])
            key = get_prefix_key(norm_h)
            
            chapter_key = chunk.get('chapter', '')
            full_key = f"{chapter_key}||{key}"
            
            if current_group is None:
                chunk['heading'] = norm_h
                chunk['title'] = norm_t
                current_group = chunk
                current_key = full_key
            else:
                if current_key == full_key:
                    # Merge
                    current_group['text'] += " " + chunk['text']
                    
                    if chunk.get('has_table'):
                        current_group['has_table'] = True
                        if 'table_html' in current_group and isinstance(current_group['table_html'], str) and current_group['table_html']:
                            current_group['table_html'] += " " + chunk['table_html']
                        else:
                            current_group['table_html'] = chunk['table_html']
                    
                    p1 = get_pages(current_group['page.no'])
                    p2 = get_pages(chunk['page.no'])
                    if p1 and p2:
                        current_group['page.no'] = f"({min(p1 + p2)}-{max(p1 + p2)})"
                else:
                    merged_records.append(current_group)
                    chunk['heading'] = norm_h
                    chunk['title'] = norm_t
                    current_group = chunk
                    current_key = full_key
                    
        if current_group:
            merged_records.append(current_group)
            
        with open(f, 'w', encoding='utf-8') as file:
            for r in merged_records:
                # Ensure correct key order for schema
                ordered_r = {
                    'DOC_NAME': r['DOC_NAME'],
                    'doc_id': r['doc_id'],
                    'chapter': r['chapter'],
                    'title': r['title'],
                    'heading': r['heading'],
                    'text': r['text'],
                    'page.no': r['page.no'],
                    'has_table': r['has_table'],
                    'table_html': r['table_html']
                }
                file.write(json.dumps(ordered_r, ensure_ascii=False) + '\n')
                
        print(f"{os.path.basename(f)}: {len(records)} -> {len(merged_records)} chunks")

if __name__ == '__main__':
    merge_chunks(r'c:\Users\Akshith Srinivas\new-chunk-pdf\final json chunks\*.jsonl')
