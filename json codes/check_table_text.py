import pdfplumber
import json

pdf_path = r'c:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\GST Audit manual-Karnataka_State Audit Karnatak.pdf'

with pdfplumber.open(pdf_path) as pdf:
    pg = pdf.pages[32] # Page 33 in 1-based, which has G, H, I
    tables = pg.extract_tables()
    text = pg.extract_text()
    
    print("--- TABLES ---")
    for t in tables:
        print(t[0]) # print first row
        
    print("\n--- TEXT LINES ---")
    for line in text.split('\n')[:15]:
        print(line)
