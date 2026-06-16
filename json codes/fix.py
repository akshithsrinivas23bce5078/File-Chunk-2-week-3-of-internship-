with open('chunk_budget_manual.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the section regex to handle multiple trailing dots like "17.12.."
content = content.replace("RE_SECTION = re.compile(r'^(\\d{1,2}\\.\\d+(?:\\.\\d+)*)\\.?\\s+(.*)')", "RE_SECTION = re.compile(r'^(\\d{1,2}\\.\\d+(?:\\.\\d+)*)\\.*\\s+(.*)')")

with open('chunk_budget_manual.py', 'w', encoding='utf-8') as f:
    f.write(content)
