import pdfplumber, re
RE_ANNEXURE_T = re.compile(r'^ANNEXURE\s*[-\u2013]?\s*([A-Z]\d*(?:-[IVXLCDM0-9]+)?)\s*[-:]?\s*(.*)', re.IGNORECASE)
with pdfplumber.open(r'pdf-content\BUDGET_MANUAL_State Audit Uttarakh.pdf') as pdf:
    for i in range(29, 36):
        text = pdf.pages[i].extract_text() or ''
        lines = text.split('\n')
        for j, line in enumerate(lines):
            s = line.strip().replace('\u2010', '-').replace('\u2013', '-').replace('\u2019', "'").replace('\u00a0', ' ')
            s = re.sub(r'\s+', ' ', s).strip()
            if RE_ANNEXURE_T.match(s):
                print(f'PAGE {i+1}, LINE {j}: MATCH: {s[:120]}')
