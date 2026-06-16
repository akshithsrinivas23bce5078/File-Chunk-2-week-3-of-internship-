import pdfplumber
import re

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'

def table_matches_text(table, text):
    table_words = []
    for row in table:
        for cell in row:
            if cell:
                table_words.extend(re.findall(r'[A-Za-z0-9]{4,}', cell))
    
    if not table_words: return False
    text_upper = text.upper()
    matches = sum(1 for w in table_words if w.upper() in text_upper)
    return matches / len(table_words)

with pdfplumber.open(pdf_path) as pdf:
    pg = pdf.pages[32] # Page 33
    tables = pg.extract_tables()
    text = pg.extract_text()
    
    # Let's split text roughly how our chunker would
    chunks = text.split('\n\n') if '\n\n' in text else re.split(r'\n(?=[A-Z]\.)', text)
    
    print(f"Found {len(tables)} tables and {len(chunks)} text chunks.")
    
    for i, t in enumerate(tables):
        print(f"\n--- Table {i} ---")
        for j, c in enumerate(chunks):
            score = table_matches_text(t, c)
            if score > 0.3:
                print(f" Matches chunk {j} (score {score:.2f}): {c[:50].strip()}...")
