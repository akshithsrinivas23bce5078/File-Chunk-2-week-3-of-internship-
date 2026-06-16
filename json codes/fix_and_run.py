import os
import subprocess
import re

scripts = [
    'chunk_dce_library_manual.py',
    'chunk_dce_manual.py',
    'chunk_gst_audit_manual.py'
]

pattern = re.compile(
    r"for r in records:\s+r\['table_html'\] = ' '\.join\(r\['tables_html'\]\)\s+r\['has_table'\] = bool\(r\['table_html'\]\)\s+if not r\['has_table'\]:\s+r\['table_html'\] = \{\}\s+del r\['tables_html'\]\s+del r\['_pnum'\]"
)

new_block = """for r in records:
            table_html_str = ' '.join(r['tables_html'])
            r['has_table'] = bool(table_html_str)
            r['table_html'] = table_html_str if r['has_table'] else {}
            if 'tables_html' in r: del r['tables_html']
            if '_pnum' in r: del r['_pnum']"""

for script in scripts:
    with open(script, 'r', encoding='utf-8') as f:
        content = f.read()

    # Apply replacement
    if pattern.search(content):
        content = pattern.sub(new_block, content)
        with open(script, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Fixed {script}")
    else:
        print(f"Pattern not found in {script}, might already be fixed")
        
    print(f"Running {script}...")
    subprocess.run(["python", script], check=True)

print("Finished generating chunks!")
