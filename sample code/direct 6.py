# ════════════════════════════════════════════
#  SET YOUR PATHS HERE
# ════════════════════════════════════════════
INPUT_PDF_PATH = r"C:\Users\VAISHNAVI\OneDrive\Desktop\chunking\chunking\direct tax manual\Direct_Tax_Manual.pdf"
OUTPUT_PATH    = r"C:\Users\VAISHNAVI\OneDrive\Desktop\chunking\chunking\direct tax manual\Direct_Tax_Manual.jsonl"
# ════════════════════════════════════════════

import re, json, uuid, os, sys
from pathlib import Path
from collections import OrderedDict
import pdfplumber


# ─────────────────────────────────────────────────────────────
#  REGEX
# ─────────────────────────────────────────────────────────────

RE_SEC           = re.compile(r'^(\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)\s+(.+)')
RE_CH_INLINE     = re.compile(r'^Chapter\s+(\d{1,2})\s+(.+)', re.IGNORECASE)
RE_CH_NUM        = re.compile(r'^\d{1,2}$')
RE_CH_WORD       = re.compile(r'^Chapter\s+(.+)', re.IGNORECASE)
RE_APPENDIX_STOP = re.compile(r'^(appendices|appendix\s+\d+|annexure\s+\d+)\s*$', re.IGNORECASE)
RE_NOISE         = re.compile(
    r'^(revenue audit manual.*|for internal use.*|\d{1,3}|page \d+|'
    r'table of contents|preface|foreword|list of appendices|'
    r'section [ab]:.*|\(c&ag hq\)|chart \d+.*)$',
    re.IGNORECASE
)
# Real prose: contains sentence punctuation, is long, or uses body-text verbs.
# Index-page lines are short bare noun phrases — none of these match.
RE_REAL_PROSE    = re.compile(
    r'.*[,\.].*'
    r'|.{55,}'
    r'|.*\b(consist|involves|emanating|emphasised|deals|provides|describes|'
    r'shall|must|may|includes|referred|conducted|issued|prepared|submitted)\b.*',
    re.IGNORECASE
)


# ─────────────────────────────────────────────────────────────
#  TOC PARSER  (pages 3 and 4 only)
# ─────────────────────────────────────────────────────────────

def parse_toc(pdf):
    chapters = OrderedDict()   # "1" -> "Introduction"
    sections = OrderedDict()   # "1.1" -> "History of Receipt Audit"

    for pnum in [3, 4]:
        page = pdf.pages[pnum - 1]

        # 4-column table rows: [ch_num|'', sec_num|'', title, page]
        for table in (page.extract_tables() or []):
            for row in table:
                if not row or len(row) < 3:
                    continue
                cells = [str(c).replace('\n', ' ').strip() if c else '' for c in row]
                if len(cells) == 4:
                    ch, sec, title = cells[0], cells[1], cells[2]
                    if re.match(r'^\d{1,2}$', ch) and not sec and title:
                        chapters[ch] = title
                    elif not ch and re.match(r'^\d{1,2}\.\d{1,2}$', sec) and title:
                        sections[sec] = title

        # Text fallback for sections missing from tables (1.x, 3.x, 5.x, 7.x)
        lines = (page.extract_text() or '').splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            m = re.match(
                r'^(\d{1,2}\.\d{1,2})\s+(.+?)\s+\d{1,3}(?:\s*[-]\s*\d{1,3})?\s*$',
                line
            )
            if m:
                num, title = m.group(1), m.group(2).strip()
                if i + 1 < len(lines):
                    nxt = lines[i + 1].strip()
                    if (nxt
                            and not re.match(r'^\d', nxt)
                            and not re.match(r'^For\s+internal', nxt, re.I)):
                        title = title + ' ' + nxt
                        i += 1
                sections.setdefault(num, title)
            i += 1

    return chapters, sections


# ─────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────

def tbl_html(table):
    if not table:
        return ''
    rows = []
    for i, row in enumerate(table):
        tag   = 'th' if i == 0 else 'td'
        cells = ''.join(
            f'<{tag}>{str(c).strip() if c else ""}</{tag}>' for c in row
        )
        rows.append(f'<tr>{cells}</tr>')
    return "<table border='1'>" + ''.join(rows) + '</table>'


def is_index_page(raw_lines):
    has_ch  = any(RE_CH_INLINE.match(l.strip()) for l in raw_lines)
    has_sec = any(RE_SEC.match(l.strip()) for l in raw_lines)

    if not has_ch or has_sec:
        return False

    # If any non-noise, non-chapter line looks like real prose → NOT an index page
    for line in raw_lines:
        s = line.strip()
        if not s or RE_NOISE.match(s) or RE_CH_INLINE.match(s):
            continue
        if RE_REAL_PROSE.match(s):
            return False

    return True


def parse_pages_str(p):
    nums = re.findall(r'\d+', p)
    return int(nums[0]), int(nums[1])


def extend_pages(p1, p2):
    s1, e1 = parse_pages_str(p1)
    s2, e2 = parse_pages_str(p2)
    return f"({min(s1, s2)}-{max(e1, e2)})"


def sec_depth(num):
    return len(num.split('.')) if num else 0


def parent_of(num):
    parts = num.split('.')
    return f"{parts[0]}.{parts[1]}" if len(parts) == 3 else None


# ─────────────────────────────────────────────────────────────
#  MERGE: collapse X.Y.Z into X.Y
#         keep chapter intro text as its own "N Title" chunk
# ─────────────────────────────────────────────────────────────

def merge_subsections(raw_records, chapters, sections):
    result     = []
    num_to_idx = {}   # "1.3" -> index in result

    for rec in raw_records:
        heading = rec['heading']
        num     = heading.split()[0] if heading else None
        depth   = sec_depth(num) if num else 0

        # ── Chapter intro text (blank heading) ──────────────
        if not heading:
            ch_num   = rec['chapter'].split()[-1]   # "Chapter 7" -> "7"
            ch_title = chapters.get(ch_num, '')
            rec['heading'] = f"{ch_num} {ch_title}".strip()
            result.append(rec)
            continue

        # ── Normal X.Y section ──────────────────────────────
        if depth < 3:
            result.append(rec)
            if num:
                num_to_idx[num] = len(result) - 1

        # ── X.Y.Z sub-section → merge into parent X.Y ───────
        else:
            par_num   = parent_of(num)
            sub_rest  = heading[len(num):].strip()
            sub_block = f"\n\n{num} {sub_rest}\n{rec['text']}" if rec['text'] else ''

            if par_num in num_to_idx:
                pidx = num_to_idx[par_num]
                result[pidx]['text']    += sub_block
                result[pidx]['page.no']  = extend_pages(result[pidx]['page.no'], rec['page.no'])
                if rec['has_table']:
                    existing = result[pidx]['table_html'] if isinstance(result[pidx]['table_html'], str) else ''
                    result[pidx]['table_html'] = existing + rec['table_html']
                    result[pidx]['has_table']  = True
            else:
                # Parent X.Y missing — promote this sub-section as parent
                promoted            = dict(rec)
                toc_title           = sections.get(par_num, sub_rest)
                promoted['heading'] = f"{par_num} {toc_title}"
                promoted['text']    = rec['text']
                result.append(promoted)
                num_to_idx[par_num] = len(result) - 1

    return result


# ─────────────────────────────────────────────────────────────
#  MAIN CHUNKER
# ─────────────────────────────────────────────────────────────

class Chunker:
    BODY_START = 11   # skip TOC (p3-4), maps (p2), preface (p7-8)

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc_name = Path(pdf_path).stem
        self.doc_id   = f"DTM-{uuid.uuid4().hex[:10].upper()}"

    def run(self):
        with pdfplumber.open(self.pdf_path) as pdf:
            chapters, sections = parse_toc(pdf)
            pages = self._collect_pages(pdf)

        self._print_toc(chapters, sections)

        raw_records = self._build_raw(pages, chapters, sections)
        records     = merge_subsections(raw_records, chapters, sections)

        return records

    # ── page collection ──────────────────────────────────────

    def _collect_pages(self, pdf):
        pages = []
        for pnum, page in enumerate(pdf.pages, 1):
            if pnum < self.BODY_START:
                continue
            text = page.extract_text() or ''
            tbls = page.extract_tables() or []
            raw  = text.splitlines()

            # Skip chapter index/divider pages
            if is_index_page(raw):
                continue

            # Merge split "bare digit \n Chapter Title" into one line
            cleaned = []
            i = 0
            while i < len(raw):
                line = raw[i].strip()
                if RE_CH_NUM.match(line) and i + 1 < len(raw):
                    nxt = raw[i + 1].strip()
                    mw  = RE_CH_WORD.match(nxt)
                    if mw:
                        cleaned.append(f"Chapter {line} {mw.group(1)}")
                        i += 2
                        continue
                cleaned.append(line)
                i += 1

            pages.append({'pnum': pnum, 'lines': cleaned, 'tables': tbls})
        return pages

    # ── raw extraction state machine ─────────────────────────

    def _build_raw(self, pages, chapters, sections):
        max_ch  = max(int(k) for k in chapters) if chapters else 99
        records = []

        cur_ch  = None
        cur_sec = None
        buf_txt = []
        buf_tbl = []
        sp = lp = self.BODY_START
        stop    = False

        def flush(ep):
            if cur_ch is None:
                return
            text = ' '.join(buf_txt).strip()
            html = ' '.join(buf_tbl).strip()
            if not text and not html:
                return
            ch_title = chapters.get(cur_ch, '')
            if cur_sec:
                toc_t   = sections.get(cur_sec, '')
                heading = f"{cur_sec} {toc_t}" if toc_t else cur_sec
            else:
                heading = ''   # chapter intro — gets proper heading in merge step
            records.append({
                'DOC_NAME'  : self.doc_name,
                'doc_id'    : self.doc_id,
                'chapter'   : f"Chapter {cur_ch}",
                'title'     : ch_title,
                'heading'   : heading,
                'text'      : text,
                'page.no'   : f"({sp}-{ep})",
                'has_table' : bool(html),
                'table_html': html or {},
            })
            buf_txt.clear()
            buf_tbl.clear()

        for pg in pages:
            if stop:
                break
            pnum = pg['pnum']

            for line in pg['lines']:
                s = line.strip()
                if not s:
                    continue
                if RE_APPENDIX_STOP.match(s):
                    stop = True; break
                if RE_NOISE.match(s):
                    continue

                # Chapter heading
                m = RE_CH_INLINE.match(s)
                if m:
                    num = m.group(1)
                    if int(num) > max_ch:
                        stop = True; break
                    flush(lp)
                    cur_ch  = num
                    cur_sec = None
                    sp      = pnum
                    continue

                # Section heading (X.Y or X.Y.Z)
                m = RE_SEC.match(s)
                if m:
                    num     = m.group(1)
                    raw_ttl = m.group(2).strip()
                    ch_from = num.split('.')[0]
                    if ch_from != cur_ch:
                        flush(lp)
                        cur_ch  = ch_from
                        cur_sec = None
                        sp      = pnum
                    flush(lp)
                    cur_sec = num
                    sp      = pnum
                    sections.setdefault(num, raw_ttl)
                    continue

                buf_txt.append(s)

            if not stop:
                for tbl in pg['tables']:
                    h = tbl_html(tbl)
                    if h:
                        buf_tbl.append(h)
            lp = pnum

        flush(lp)
        return records

    @staticmethod
    def _print_toc(chapters, sections):
        print(f"\n{'='*64}")
        print(f"  CHAPTERS  ({len(chapters)})")
        for k, v in chapters.items():
            print(f"    [{k:>2}] {v}")
        print(f"\n  SECTIONS from TOC  ({len(sections)})")
        for k, v in sections.items():
            print(f"    [{k:<8}] {v}")
        print(f"{'='*64}\n")


# ─────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────

def main():
    if not os.path.exists(INPUT_PDF_PATH):
        print(f"\nERROR: PDF not found:\n  {INPUT_PDF_PATH}", file=sys.stderr)
        sys.exit(1)

    print(f"INPUT  : {INPUT_PDF_PATH}")
    print(f"OUTPUT : {OUTPUT_PATH}")

    records = Chunker(INPUT_PDF_PATH).run()

    os.makedirs(Path(OUTPUT_PATH).parent, exist_ok=True)
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    print(f"\n  {len(records)} chunks written -> {OUTPUT_PATH}\n")

    print(f"{'CHAPTER':<14} {'HEADING':<60} {'PAGES':<12} TEXT_LEN")
    print('-' * 100)
    for r in records:
        print(f"{r['chapter']:<14} {r['heading'][:59]:<60} "
              f"{r['page.no']:<12} {len(r['text'])}")

    print(f"\n{'='*64}")
    print("FIRST 3 CHUNKS - DETAIL")
    print(f"{'='*64}")
    for r in records[:3]:
        print(f"\n  chapter   : {r['chapter']}")
        print(f"  title     : {r['title']}")
        print(f"  heading   : {r['heading']}")
        print(f"  page.no   : {r['page.no']}")
        print(f"  text[:200]: {r['text'][:200]}")
        print(f"  has_table : {r['has_table']}")


if __name__ == '__main__':
    main()