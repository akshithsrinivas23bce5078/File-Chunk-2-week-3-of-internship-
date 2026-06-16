import re
import pdfplumber

pdf_path = r"C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\Handbook on Financial accountability_State Audit Telangan.pdf"

RE_SECTION = re.compile(r'^(\d{1,2}\.\d+(?:\.\d+)?)\s+(.*)')

with pdfplumber.open(pdf_path) as pdf:
    for pnum, page in enumerate(pdf.pages, 1):
        if pnum < 300: continue
        text = page.extract_text()
        if not text: continue
        for line in text.splitlines():
            s = line.strip()
            if '8.3' in s:
                print(f"Found 8.3 on page {pnum}: {repr(s)}")
                m = RE_SECTION.match(s)
                if m:
                    print("  -> Matches RE_SECTION!")
                    print(f"  -> sec_id={m.group(1)}, sec_rest={m.group(2)}")
                else:
                    print("  -> Does NOT match RE_SECTION!")
