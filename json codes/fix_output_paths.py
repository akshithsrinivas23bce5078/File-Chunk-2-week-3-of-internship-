import os, re
from pathlib import Path

dir_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\json codes'

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Match INPUT_PDF_PATH ... OUTPUT_PATH ...
    pattern1 = r"(INPUT_PDF_PATH\s*=\s*(r?['\"].+?['\"]))\n(OUTPUT_PATH\s*=\s*r?['\"].+?['\"])"
    
    def repl1(m):
        input_line = m.group(1)
        # add a line using pathlib
        out_line = 'OUTPUT_PATH    = os.path.join(r"C:\\Users\\Akshith Srinivas\\new-chunk-pdf\\final json chunks", Path(INPUT_PDF_PATH).stem + ".jsonl")'
        return f"{input_line}\n{out_line}"

    new_content, count = re.subn(pattern1, repl1, content)

    # Match pdf_path ... out_jsonl ...
    pattern2 = r"(pdf_path\s*=\s*(r?['\"].+?['\"]))\n(\s*out_jsonl\s*=\s*r?['\"].+?['\"])"
    
    def repl2(m):
        input_line = m.group(1)
        indent = m.group(3)[:len(m.group(3)) - len(m.group(3).lstrip())]
        out_line = indent + 'out_jsonl = os.path.join(r"C:\\Users\\Akshith Srinivas\\new-chunk-pdf\\final json chunks", Path(pdf_path).stem + ".jsonl")'
        return f"{input_line}\n{out_line}"

    new_content, count2 = re.subn(pattern2, repl2, new_content)

    if count > 0 or count2 > 0:
        # Also need to make sure `os` and `Path` are imported
        if "from pathlib import Path" not in new_content:
            new_content = "import os\nfrom pathlib import Path\n" + new_content
        elif "import os" not in new_content:
            new_content = "import os\n" + new_content

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f'Updated {os.path.basename(filepath)}')

for f in os.listdir(dir_path):
    if f.startswith('chunk_') and f.endswith('.py'):
        process_file(os.path.join(dir_path, f))
