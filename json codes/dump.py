import pdfplumber

pdf_path = r"C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\Handbook on Financial accountability_State Audit Telangan.pdf"

with open('dump.txt', 'w', encoding='utf-8') as f:
    with pdfplumber.open(pdf_path) as pdf:
        for i in range(300, len(pdf.pages)):
            text = pdf.pages[i].extract_text()
            if text:
                f.write(f"--- PAGE {i+1} ---\n")
                f.write(text + "\n")
