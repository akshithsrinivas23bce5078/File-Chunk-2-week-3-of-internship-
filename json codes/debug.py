import pdfplumber
from chunk_handbook_financial import Chunker, parse_toc, RE_SECTION

c = Chunker(r"C:\Users\Akshith Srinivas\new-chunk-pdf\pdf-content\Handbook on Financial accountability_State Audit Telangan.pdf")
with pdfplumber.open(c.pdf_path) as pdf:
    chapters, sections = parse_toc(pdf)
    pages = c._collect_pages(pdf)
    
    cur_ch = '8'
    cur_sec_id = '8.2'
    flushed_secs = set()
    
    for pg in pages:
        pnum = pg['pnum']
        lines = pg['lines']
        if pnum == 310:
            for s in lines:
                s = s.strip()
                if '8.3' in s:
                    print("Processing:", s)
                    m = RE_SECTION.match(s)
                    if m:
                        sec_id = m.group(1)
                        sec_rest = m.group(2).strip()
                        parts_sec = sec_id.split('.')
                        ch_of_sec = parts_sec[0]
                        print("sec_id:", sec_id)
                        print("ch_of_sec:", ch_of_sec, "cur_ch:", cur_ch)
                        if ch_of_sec != cur_ch:
                            print("SKIPPED: ch_of_sec != cur_ch")
                        else:
                            if len(parts_sec) == 2:
                                if sec_id in flushed_secs or sec_id == cur_sec_id:
                                    print("SKIPPED: already flushed or active")
                                else:
                                    print("SHOULD FLUSH AND ACCEPT!")
                            else:
                                print("SKIPPED: len(parts_sec) != 2")
                    else:
                        print("NO MATCH")
