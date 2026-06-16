"""Check Annexure V content for structure"""
import pdfplumber, re

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\NWPCode-2014_21May14_State Audit Uttarakh.pdf'
pdf = pdfplumber.open(pdf_path)

# Show Annexure V pages (81-90)
for i in range(80, min(90, len(pdf.pages))):
    text = pdf.pages[i].extract_text() or ''
    lines = text.strip().split('\n')
    print(f"\n--- Page {i+1} ---")
    for l in lines[:12]:
        print(f"  {l[:100]}")
