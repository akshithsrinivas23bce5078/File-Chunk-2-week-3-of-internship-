import pdfplumber

pdf_path = r'C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\municipal-administration-in-telangana-with-ti_State Audit Telangan 1.pdf'
pdf = pdfplumber.open(pdf_path)

# Show first 10 pages (TOC/preface) and last 5 pages
print("=== FIRST 10 PAGES ===")
for i in range(min(10, len(pdf.pages))):
    text = pdf.pages[i].extract_text() or ''
    print(f'\n--- Page {i+1} ---')
    print(text[:400])

print("\n\n=== LAST 5 PAGES ===")
for i in range(max(0, len(pdf.pages)-5), len(pdf.pages)):
    text = pdf.pages[i].extract_text() or ''
    print(f'\n--- Page {i+1} ---')
    print(text[:600])

# Also check what's between chapter headers - what's on pages like 68 (between ch13 and ch14), 90 (between ch14 and ch15)
print("\n\n=== CHECKING GAPS ===")
for pg_num in [60, 68, 88, 89, 90, 92, 105, 109, 110]:
    text = pdf.pages[pg_num-1].extract_text() or ''
    lines = text.strip().split('\n')
    print(f'\n--- Page {pg_num} ---')
    for l in lines[:6]:
        print(f'  {l}')
