import pdfplumber

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\NWPCode-2014_21May14_State Audit Uttarakh.pdf'
pdf = pdfplumber.open(pdf_path)

print("--- TOC Pages ---")
for p in range(1, 4): # TOC starts earlier
    text = pdf.pages[p].extract_text() or ''
    print(text)
