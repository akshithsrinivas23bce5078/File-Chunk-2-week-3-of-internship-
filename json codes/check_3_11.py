import pdfplumber

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'

with pdfplumber.open(pdf_path) as pdf:
    # Pages 31-33
    for pg_num in [32, 33, 34]:
        pg = pdf.pages[pg_num - 1]
        txt = pg.extract_text()
        if not txt: continue
        print(f"===== PAGE {pg_num} =====")
        for line in txt.split('\n'):
            s = line.strip()
            if s:
                print(f"  {s}")
        print()
