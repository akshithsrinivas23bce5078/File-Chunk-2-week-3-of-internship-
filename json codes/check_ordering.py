import pdfplumber

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'

with pdfplumber.open(pdf_path) as pdf:
    # Check pages around 145 (where "GUIDE TO GST ACT PROCEDURES" appears in the TOC)
    for pg_num in [145, 146, 147, 148]:
        pg = pdf.pages[pg_num - 1]
        txt = pg.extract_text()
        if not txt: continue
        print(f"===== PAGE {pg_num} =====")
        for line in txt.split('\n')[:8]:
            s = line.strip()
            if s:
                print(f"  {s[:100]}")
        print()
