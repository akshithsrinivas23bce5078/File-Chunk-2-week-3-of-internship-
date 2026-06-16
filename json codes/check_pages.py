import pdfplumber
import re

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\NWPCode-2014_21May14_State Audit Uttarakh.pdf'
pdf = pdfplumber.open(pdf_path)

print("--- Checking Pages for Abbreviations, Acknowledgements, Preamble ---")
for p in range(5, 15): 
    text = pdf.pages[p].extract_text() or ''
    if re.search(r'ABBREVIATIONS', text, re.IGNORECASE):
        print(f"Abbreviations on page {p+1}")
    if re.search(r'ACKNOWLEDGEMENTS?', text, re.IGNORECASE):
        print(f"Acknowledgements on page {p+1}")
    if re.search(r'PREAMBLE', text, re.IGNORECASE):
        print(f"Preamble on page {p+1}")
