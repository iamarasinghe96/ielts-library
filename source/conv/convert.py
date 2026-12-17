#!/usr/bin/env python3
"""Convert practicepteonline text dumps into GT Mock pack JSON.
usage: convert.py <srcdir L|R> <keysdir> <outdir> [ids...]"""
import re, sys, os, json, base64, io, glob
from PIL import Image

TFNG = {'true': 'TRUE', 't': 'TRUE', 'false': 'FALSE', 'f': 'FALSE', 'fasle': 'FALSE', 'not given': 'NOT GIVEN', 'ng': 'NOT GIVEN',
        'notgiven': 'NOT GIVEN', 'not-given': 'NOT GIVEN', 'yes': 'YES', 'y': 'YES', 'no': 'NO', 'n': 'NO'}
ROMAN = ['i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x', 'xi', 'xii', 'xiii', 'xiv', 'xv']
HEAD = re.compile(r'^(?:(?:part|section)\s*\d+\s*[:\-–]?\s*)?questions?\s+(\d+)(?:\s*(?:[-–—]|to|and|&)\s*(\d+))?\b(.*)$', re.I)
PARTMARK = re.compile(r'^(?:section|reading passage|passage|part)\s*[-–:]?\s*\d+\b|^you (?:should|are advised to) spend', re.I)
BL = r'[…\._]{3,}|…+'  # a blank run
OPT = re.compile(r'^([A-Z]|[ivx]{1,5}|[A-Z]{2,3})[\.\):]?\s+(\S.*)$')
INSTR = re.compile(r'^(choose|complete|write|answer|label|match|look at|read|do the|classify|which|list of|select|in boxes|you may|use (?:only|no|one|the information)|reading passage|the (?:text|passage|reading)|nb\b|true\b|false\b|not given\b|yes\b|no\b|if the statement|for questions|identify|according to|from the list|there are more|note:|the list below|questions \d|example\b|the first one|which (?:paragraph|section))', re.I)


CYR = str.maketrans('АВСЕНКМОРТХ', 'ABCEHKMOPTX')


def clean(s):
    s = s.replace('\u00a0', ' ').replace('\u00ad', '').replace('\r', '').replace('\u200b', '')
    s = re.sub(r'(?m)^(\s*)([АВСЕНКМОРТХ])(?=[\s\.\)])', lambda m: m.group(1) + m.group(2).translate(CYR), s)
    return re.sub(r'(?<=[.?!])[ \t]+((?:Part \d+:\s*)?Questions?\s+\d+\s*(?:[-–—]|to|and|&)\s*\d+)', r'\n\1', s)


def parse_key(txt):
    txt = clean(txt)
    key = {}
    lines = [l.strip() for l in txt.split('\n') if l.strip()]
    bl = [l for l in lines if re.match(r'^[•●▪◦]\s*', l)]
    if len(bl) >= 30 and len(bl) >= len(lines) - 2:
        return {i + 1: re.sub(r'^[•●▪◦]\s*', '', l).strip() for i, l in enumerate(bl)}
    joined = ' \n '.join(lines)
    k, pos = 1, 0
    while k <= 45:
        m = re.compile(r'(?:^|\s)' + str(k) + r'\s*[\.\):]\s*').search(joined, pos)
        rng = re.compile(r'(?:^|\s)' + str(k) + r'\s*(?:[-–&]|and)\s*(\d+)\s*[\.\):]?\s*').search(joined, pos)
        if rng and (not m or rng.start() <= m.start()):
            e = int(rng.group(1))
            nxt = re.compile(r'(?:^|\s)' + str(e + 1) + r'\s*[\.\):]').search(joined, rng.end())
            val = joined[rng.end(): nxt.start() if nxt else len(joined)]
            for j in range(k, e + 1):
                key[j] = val
            pos = rng.end(); k = e + 1; continue
        if not m:
            k += 1; continue
        nxt = None
        for k2 in range(k + 1, k + 4):
            nxt = re.compile(r'(?:^|\s)' + str(k2) + r'\s*(?:[\.\):]|(?:[-–&]|and)\s*\d+\b)\s*').search(joined, m.end())
            if nxt: break
        val = joined[m.end(): nxt.start() if nxt else len(joined)]
        key[k] = val; pos = m.end(); k += 1
    out = {}
    for n, v in key.items():
        v = re.sub(r'\s*\n\s*', ' ', v).strip().strip(',;')
        v = re.sub(r'\([^)]*\border\b[^)]*\)', '', v, flags=re.I).strip()
        v = re.sub(r'^\s*in (?:any|either) order\s*[-–:]?\s*', '', v, flags=re.I).strip()
        if v: out[n] = v
    return out


def kind(a):
    s = a.strip().lower().rstrip('.')
    if re.fullmatch(r'[a-z]', s): return 'L'
    if s in TFNG: return 'tf'
    if s in ROMAN: return 'R'
    if re.fullmatch(r'[a-z](\s*(,|and|or|&)\s*[a-z])+', s): return 'M'
    if re.fullmatch(r'[A-Z]{2,3}', a.strip()): return 'C'
    return 'T'


def textkey(a):
    """Answer text -> app key with | alternatives."""
    a = a.strip()
    a = re.sub(r'\s*/\s*', '/', a)
    parts = [p.strip() for p in re.split(r'/| OR | or (?=[A-Za-z0-9(])', a) if p.strip()]
    # "Color/ colour" -> alternatives; but keep things like "hh:mm"
    alts = []
    for p in parts:
        p = re.sub(r'\s+', ' ', p)
        alts.append(p)
        if re.fullmatch(r'[£$€]?\d{1,3}(,\d{3})+', p): alts.append(p.replace(',', ''))
    num = {'1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten', '12': 'twelve', '15': 'fifteen', '20': 'twenty'}
    extra = []
    for p in alts:
        m = re.fullmatch(r'(\d+)(\s.*)?', p)
        if m and m.group(1) in num: extra.append(num[m.group(1)] + (m.group(2) or ''))
        m = re.fullmatch(r'(\d+)\s*(am|pm|a\.m\.|p\.m\.)', p, re.I)
        if m: extra.append(m.group(1) + ' ' + m.group(2)); extra.append(m.group(1) + m.group(2))
    seen = []
    for p in alts + extra:
        if p.lower() not in [s.lower() for s in seen]: seen.append(p)
    return '|'.join(seen)


def img_uri(path):
    im = Image.open(path)
    if im.mode in ('P', 'LA'): im = im.convert('RGBA')
    w = im.width
    if w > 900:
        im = im.resize((900, round(im.height * 900 / w)), Image.LANCZOS)
    buf = io.BytesIO()
    if im.mode == 'RGBA':
        bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[3]); im = bg
    im = im.convert('RGB')
    # png for line art, jpeg if photo-ish & big
    im.save(buf, 'PNG', optimize=False)
    data = buf.getvalue(); mt = 'image/png'
    if len(data) > 160000:
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=82); data = buf.getvalue(); mt = 'image/jpeg'
    return f'data:{mt};base64,' + base64.b64encode(data).decode(), im.width


def stitch(paths):
    ims = []
    for p in paths:
        im = Image.open(p)
        if im.mode in ('P', 'LA', 'RGBA'):
            im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[3]); im = bg
        ims.append(im.convert('RGB'))
    W = max(i.width for i in ims); H = sum(i.height for i in ims) + 16 * (len(ims) - 1)
    out = Image.new('RGB', (W, H), 'white'); y = 0
    for i in ims:
        out.paste(i, (0, y)); y += i.height + 16
    tmp = '/tmp/_stitch.png'; out.save(tmp); return tmp


# ---------------- blank / slot handling ----------------
def is_answer_line(l):
    return re.fullmatch(r'(\s*\(\d+\)\s*(?:[£$€]\s*)?_{3,}(\s*(?:and|-|to)\s*_{3,})?\s*)+', l) is not None


def nums_in_answer_line(l):
    return [int(x) for x in re.findall(r'\((\d+)\)', l)]


def slotify(line, n):
    """Insert {{n}} for question n into line if a marker exists. Returns (line, found)."""
    s = str(n)
    pats = [
        (r'\(' + s + r'\)(\s*[£$€]?)\s*(?:' + BL + r')', lambda m: m.group(1).strip() + '{{' + s + '}}'),
        (r'(?:' + BL + r')\s*\(' + s + r'\)', lambda m: '{{' + s + '}}'),
        (r'\(' + s + r'\)', lambda m: '{{' + s + '}}'),
        (r'(?<![\d(.,£$])\b' + s + r'\s*[\.\)]?\s*(?:' + BL + r')', lambda m: '{{' + s + '}}'),
        (r'(?:' + BL + r')\s*' + s + r'\b(?![\d.,])', lambda m: '{{' + s + '}}'),
    ]
    for p, r in pats:
        new, k = re.subn(p, r, line, count=1)
        if k: return new, True
    mm = re.search(r'(?<![\d£$.,])\b' + s + r'\.\s+([^{}]*?)(' + BL + r')', line)
    if mm and not re.match(r'^\s*' + s + r'\s*[\.\):]', line):
        return line[:mm.start()] + '\n' + s + '  ' + mm.group(1) + '{{' + s + '}}' + line[mm.end():], True
    m = re.match(r'^\s*' + s + r'\s*[\.\):]\s*(.*)$', line) or re.match(r'^\s*' + s + r'\s+(?=[A-Z(“"‘\'])(.*)$', line)
    if m:
        rest = m.group(1)
        if re.search(BL, rest):
            rest = re.sub(BL, '{{' + s + '}}', rest, count=1)
            return s + '  ' + rest, True
        return s + '  ' + rest.rstrip() + ' {{' + s + '}}', True
    return line, False


def tidy(line):
    line = re.sub(r'(?:' + BL + r')', '______', line)
    line = re.sub(r'(?<=[A-Za-z0-9,;:])(\{\{\d+\}\})', r' \1', line)
    line = re.sub(r'(\{\{\d+\}\})(?=[A-Za-z0-9(])', r'\1 ', line)
    line = re.sub(r'(\{\{\d+\}\})\s*(?:\.+|…+)', r'\1', line)
    return line


def lines_to_body(lines):
    """Lines -> app markup (tables for tab lines, bullets)."""
    out = []; i = 0
    while i < len(lines):
        l = lines[i]
        if '\t' in l:
            rows = []
            while i < len(lines) and ('\t' in lines[i]):
                rows.append([c.strip() for c in lines[i].split('\t')]); i += 1
            w = max(len(r) for r in rows)
            rows = [r + [''] * (w - len(r)) for r in rows]
            out.append('\n'.join('| ' + ' | '.join(c.replace('|', '/') for c in r) + ' |' for r in rows))
            continue
        s = l.strip()
        if not s: i += 1; continue
        if re.match(r'^[•●▪◦\-–]\s+', s): s = '- ' + re.sub(r'^[•●▪◦\-–]\s+', '', s)
        out.append(s); i += 1
    # merge consecutive bullets into one block
    res = []
    for b in out:
        if b.startswith('- ') and res and all(x.startswith('- ') for x in res[-1].split('\n')):
            res[-1] += '\n' + b
        else:
            res.append(b)
    return '\n\n'.join(res)


# ---------------- main conversion ----------------
class Fail(Exception):
    pass


def section_items(lines, N):
    """find line index for each question number at line start."""
    pos = {}
    for i, l in enumerate(lines):
        for n in N:
            if n in pos: continue
            mm = re.match(r'^\s*\(?' + str(n) + r'\)?(?:\s*[\.\):]\s*|\s+)(\S.*)$', l)
            if mm and not re.fullmatch(r'(?:[£$€]?\s*(?:' + BL + r')\s*)+', mm.group(1)) and not re.match(r'^\s*' + str(n) + r'\s*(%|am|pm|minutes|years|km|kg|metres|meters)\b', l, re.I):
                pos[n] = i; break
    return pos


def option_run(lines, start, letters=None):
    """read consecutive option lines from start (skipping blanks). returns list of (k,text), end index"""
    opts = []; i = start
    while i < len(lines):
        s = lines[i].strip()
        if not s: i += 1; continue
        m = OPT.match(s)
        if not m: break
        k = m.group(1)
        exp = None
        if opts:
            pk = opts[-1][0]
            if pk in ROMAN and k in ROMAN and ROMAN.index(k) == ROMAN.index(pk) + 1: exp = k
            elif len(pk) == 1 and len(k) == 1 and pk.isupper() and ord(k) == ord(pk) + 1: exp = k
            elif pk.isupper() and k.isupper() and (len(pk) > 1 or len(k) > 1): exp = k
            if exp is None: break
        else:
            if k not in ('A', 'i') and not (len(k) > 1 and k.isupper()): break
        opts.append((k, m.group(2).strip())); i += 1
    return opts, i


def loose_run(lines, start):
    opts = []; i = start
    while i < len(lines):
        s = lines[i].strip()
        if not s: i += 1; continue
        m = OPT.match(s)
        if not m or len(s) > 160: break
        k = m.group(1)
        if opts and (k in ROMAN) != (opts[0][0] in ROMAN): break
        if k in [x for x, _ in opts]: break
        opts.append((k, m.group(2).strip())); i += 1
    return opts, i


def find_box(lines, want):
    """find an options box containing all codes in want; returns (opts, start, end)"""
    best = None
    for i in range(len(lines)):
        s = lines[i].strip()
        m = OPT.match(s)
        if not m: continue
        opts, e = option_run(lines, i)
        if not all(w in [k for k, _ in opts] for w in want):
            opts, e = loose_run(lines, i)
        ks = [k for k, _ in opts]
        if len(opts) >= 2 and all(w in ks for w in want):
            if not best or len(opts) > len(best[0]): best = (opts, i, e)
    return best


def letter_range(text):
    m = re.search(r'\b(?:letters?|paragraphs?|sections?|options?)\s*,?\s*([A-Z])\s*[-–—]\s*([A-Z])\b', text) or re.search(r'\b([A-Z])\s*[-–—]\s*([A-Z])\b', text)
    if m and m.group(1) == 'A' and m.group(2) > 'A': return [chr(c) for c in range(ord('A'), ord(m.group(2)) + 1)]
    m = re.search(r'\b(i)\s*[-–—]\s*([ivx]{1,5})\b', text)
    if m and m.group(2) in ROMAN: return ROMAN[:ROMAN.index(m.group(2)) + 1]
    return None


def split_instr(lines):
    ins = []; i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s: i += 1; continue
        if INSTR.match(s) and len(s) < 400 and not re.match(r'^\(?\d+\)?[\.\)]?\s', s):
            ins.append(s); i += 1; continue
        break
    return ins, lines[i:]


def md_instr(ins):
    t = ' '.join(ins)
    t = re.sub(r'\b(ONE|TWO|THREE|FOUR|FIVE|NO MORE THAN [A-Z ]+?(?:WORDS?|NUMBERS?)(?: AND/OR A NUMBER| OR A NUMBER| AND/ OR A NUMBER)?|ONE WORD(?: ONLY| AND/OR A NUMBER| OR A NUMBER)?|TRUE|FALSE|NOT GIVEN|YES|NO)\b', r'**\1**', t)
    t = t.replace('****', '')
    return t


def build_group(sec_lines, N, key, report, ctx):
    """returns (group dict, passage_lines_after)"""
    title = f'Questions {N[0]}–{N[-1]}' if len(N) > 1 else f'Question {N[0]}'
    if len(N) > 1 and N != list(range(N[0], N[-1] + 1)): title = 'Questions ' + ', '.join(map(str, N))
    ins, rest = split_instr(sec_lines)
    A = {n: key.get(n) for n in N}
    missing = [n for n in N if not A[n]]
    if missing: raise Fail(f'no answer for {missing}')
    kinds = {n: kind(A[n]) for n in N}
    ks = set(kinds.values())
    instext = ' '.join(ins) + ' ' + ' '.join(x for x in sec_lines[:6] if not re.match(r'^\s*example', x, re.I))
    def trailing(i, ls):
        return not any(re.match(r'^\s*\(?' + str(n) + r'\)?[\s\.\):]', x) or re.search(r'\(' + str(n) + r'\)', x) for x in ls[i + 1:] for n in N)
    images = []
    keep = []
    for i, l in enumerate(rest):
        m = re.match(r'^\s*\[IMAGE:\s*(.+?)\]\s*$', l)
        if m and not (ctx.startswith('R') and trailing(i, rest)):
            images.append(m.group(1)); continue
        keep.append(l)
    rest = keep
    images = [re.match(r'^\s*\[IMAGE:\s*(.+?)\]\s*$', l).group(1) for l in ins if re.match(r'^\s*\[IMAGE:', l)] + images
    g = {'title': title}
    before = []
    if ctx.startswith('R'):
        pos0 = section_items(rest, N)
        first = min(pos0.values()) if pos0 else None
        if first is None:
            for i, l in enumerate(rest):
                if any(re.search(r'\(' + str(n) + r'\)|(?<![\d(])\b' + str(n) + r'\s*[\.\)]?\s*(?:' + BL + r')', l) for n in N): first = i; break
        if first:
            L = None
            for i in range(first - 1, -1, -1):
                st = rest[i].strip()
                if st and INSTR.match(st) and not re.match(r'^(true|false|not given|yes|no)\b', st, re.I) and len(st) < 400:
                    L = i; break
            boxy = lambda ls: any(OPT.match(ls[k].strip() or '-') and OPT.match((ls[k + 1].strip() if k + 1 < len(ls) else '') or (ls[k + 2].strip() if k + 2 < len(ls) else '') or '-') for k in range(len(ls)))
            if L is not None and re.match(r'^example', rest[L].strip(), re.I): L = None
            if L is not None and any(len(x.strip()) > 150 for x in rest[:L]) and not boxy(rest[:L]):
                b0 = L
                while b0 - 1 >= 0 and (not rest[b0 - 1].strip() or (INSTR.match(rest[b0 - 1].strip()) and len(rest[b0 - 1].strip()) < 400)): b0 -= 1
                before = rest[:b0]
                ins = ins + [x.strip() for x in rest[b0:L + 1] if x.strip()]
                # TFNG legends right after
                rest = rest[L + 1:]
                more, rest = split_instr(rest)
                ins += more
        # long prose still sitting before the first question belongs to the passage
        pos0 = section_items(rest, N)
        first = min(pos0.values()) if pos0 else None
        if first is None:
            for i, l in enumerate(rest):
                if any(re.search(r'\(' + str(n) + r'\)|(?<![\d(])\b' + str(n) + r'\s*[\.\)]?\s*(?:' + BL + r')', l) for n in N): first = i; break
        if first:
            longs = [i for i in range(first) if len(rest[i].strip()) > 180 and '{{' not in rest[i] and not re.search(BL, rest[i])]
            if longs:
                cut = longs[-1] + 1
                before = before + rest[:cut]
                rest = rest[cut:]
                more, rest = split_instr(rest)
                ins += more
    if ins: g['instructions'] = md_instr(ins)
    if before: g['_before'] = before
    after = []

    # ---- TRUE/FALSE/NOT GIVEN ----
    if all(A[n].strip().lower().rstrip('.') in TFNG for n in N) and (ks == {'tf'} or re.search(r'NOT GIVEN|\bTRUE\b|\bYES\b', instext)):
        pos = section_items(rest, N)
        if len(pos) < len(N): raise Fail(f'tfng items not found {sorted(set(N)-set(pos))}')
        yn = any(TFNG[A[n].strip().lower().rstrip('.')] in ('YES', 'NO') for n in N) or re.search(r'\bYES\b', instext)
        items = []
        for n in N:
            l = rest[pos[n]]
            q = re.sub(r'^\s*\(?' + str(n) + r'\)?\s*[\.\):]?\s*', '', l).strip()
            q = re.sub(r'\s*(?:' + BL + r')\s*$', '', q)
            a = TFNG[A[n].strip().lower().rstrip('.')]
            if yn: a = {'TRUE': 'YES', 'FALSE': 'NO'}.get(a, a)
            items.append({'n': n, 'q': q, 'a': a})
        g.update(type='tfng', items=items)
        if yn: g['options'] = ['YES', 'NO', 'NOT GIVEN']
        last = max(pos.values())
        after = rest[last + 1:]
        return g, after, images

    # ---- single numbers that need several letters (e.g. "6. B and D") ----
    NM = [n for n in N if kinds[n] == 'M']
    if NM and (len(NM) < len(N) or len(N) == 1) and ks <= {'L', 'M'}:
        pos = section_items(rest, NM)
        mg = []; drop = set()
        for n in NM:
            letters = [x.upper() for x in re.findall(r'\b([A-Za-z])\b', A[n])]
            opts = None; stem = f'Question {n}'
            if n in pos:
                j = pos[n] + 1
                while j < len(rest) and rest[j].strip() and not OPT.match(rest[j].strip()) and j - pos[n] < 3: j += 1
                o, e = option_run(rest, j)
                if len(o) >= 3:
                    opts = o; drop.update(range(pos[n], e))
                    stem = re.sub(r'^\s*\(?' + str(n) + r'\)?\s*[\.\):]?\s*', '', ' '.join(x.strip() for x in rest[pos[n]:j] if x.strip()))
                else:
                    drop.add(pos[n]); stem = re.sub(r'^\s*\(?' + str(n) + r'\)?\s*[\.\):]?\s*', '', rest[pos[n]].strip())
                    stem = re.sub(BL, '', stem).strip()
            if not opts:
                b = find_box(rest, letters)
                if b: opts = b[0]
                else:
                    rg = letter_range(instext) or [chr(c) for c in range(65, max(ord(x) for x in letters) + 1)]
                    opts = [(k, k) for k in rg]
            mg.append({'type': 'multi', 'title': f'Question {n}', 'instructions': f'Choose **{["", "ONE", "TWO", "THREE", "FOUR", "FIVE"][len(letters)]}** letters.',
                       'n': [n], 'pick': len(letters), 'q': stem or 'Choose the correct letters.', 'options': [t if t != k else k for k, t in opts], 'a': letters})
            if any(t == k for k, t in opts): mg[-1]['options'] = [f'{k}' if t == k else t for k, t in opts]
        NL = [n for n in N if n not in NM]
        if not NL:
            return mg, [], images
        sub = [l for i, l in enumerate(sec_lines) if not (i - (len(sec_lines) - len(rest)) in drop)]
        r = build_group(sub, NL, key, report, ctx)
        gl = r[0] if isinstance(r[0], list) else [r[0]]
        return gl + mg, r[1], r[2] + images

    # ---- multiple answers (choose TWO/THREE) ----
    stems = section_items([l for l in rest if not is_answer_line(l)], N)
    matching_words = re.search(r'next to|each of the|for each|classify', instext, re.I)
    if re.search(r'from the box|complete the|label the|flow.?chart|from the list below', instext, re.I) and not ks <= {'M'}:
        matching_words = True; stems = {n: 0 for n in N}
    multi_hint = (not (matching_words and len(stems) >= max(1, len(N) - 1))) and bool(re.search(r'(?:choose|which|select|identify|tick|circle)\s+(?:the\s+)?(TWO|THREE|FOUR|FIVE)\b', instext, re.I) or re.search(r'\b(TWO|THREE|FOUR|FIVE)\s+(?:letters|answers|correct)', instext))
    if multi_hint and len(stems) == len(N) and len(N) > 1 and not ks <= {'M'}:
        multi_hint = False
    if (ks == {'M'} or (multi_hint and ks <= {'L', 'M'})) and len(N) > 1:
        # option blocks
        blocks_ = []; i = 0
        while i < len(rest):
            s = rest[i].strip()
            if OPT.match(s) and OPT.match(s).group(1) == 'A':
                opts, e = option_run(rest, i)
                if len(opts) >= 3:
                    # stem = previous non-empty line(s)
                    j = i - 1
                    while j >= 0 and not rest[j].strip(): j -= 1
                    if j >= 0 and re.match(r'^(possible endings|list of|options|endings|box)\b', rest[j].strip(), re.I):
                        j -= 1
                        while j >= 0 and not rest[j].strip(): j -= 1
                    stem = rest[j].strip() if j >= 0 else ''
                    blocks_.append((stem, opts, i, e)); i = e; continue
            i += 1
        if not blocks_:
            want = []
            for n in N:
                for x in re.split(r'\s*(?:,|and|or|&)\s*|\s+', A[n].strip()):
                    if re.fullmatch(r'[A-Za-z]', x.strip()): want.append(x.strip().upper())
            b = find_box(DOC[0], want) if want else None
            if not b: raise Fail('multi: no options')
            stem = next((x.strip() for x in rest if x.strip()), '')
            blocks_ = [(stem, b[0], 0, len(rest))]
        if len(N) % len(blocks_): raise Fail(f'multi: {len(N)} nums vs {len(blocks_)} blocks')
        k = len(N) // len(blocks_); groups = []
        for b, (stem, opts, s0, e0) in enumerate(blocks_):
            ns = N[b * k:(b + 1) * k]
            letters = []
            for n in ns:
                for x in re.split(r'\s*(?:,|and|or|&)\s*|\s+', A[n].strip()):
                    x = x.strip().upper()
                    if re.fullmatch(r'[A-Z]', x) and x not in letters: letters.append(x)
            if len(letters) < k: raise Fail(f'multi: answers {letters} for {ns}')
            if k == 1 and len(letters) > 1:
                groups.append({'type': 'multi', 'title': f'Question {ns[0]}', 'instructions': f'Choose **{["", "ONE", "TWO", "THREE", "FOUR", "FIVE"][len(letters)]}** letters.',
                               'n': ns, 'pick': len(letters), 'q': re.sub(r'^\(?\d+\)?\s*[\.\):]?\s*', '', stem) or 'Choose the correct letters.', 'options': [t for _, t in opts], 'a': letters})
                continue
            if len(letters) > k: report.append(f'{ctx}: Q{ns[0]}-{ns[-1]} key lists {len(letters)} letters for {k} answers ({",".join(letters)}) – any of them accepted')
            stem = re.sub(r'^\(?\d+\)?\s*(?:[-–&]|and)?\s*\d*\s*[\.\):]?\s*', '', stem)
            groups.append({'type': 'multi', 'title': f'Questions {ns[0]}–{ns[-1]}' if len(ns) > 1 else f'Question {ns[0]}', 'instructions': g.get('instructions', f'Choose **{["", "ONE", "TWO", "THREE", "FOUR", "FIVE"][k]}** letters.'),
                           'n': ns, 'q': stem or 'Choose the correct letters.', 'options': [t for _, t in opts], 'a': letters})
        after = rest[blocks_[-1][3]:]
        return groups, after, images

    # ---- letters / roman / codes ----
    if ks <= {'L', 'R', 'C'}:
        want = [A[n].strip() for n in N]
        roman = ('R' in ks) or all(w in ROMAN for w in want)
        if roman and not all(w.lower() in ROMAN for w in want): raise Fail('mixed roman/letters')
        normw = [w.lower() for w in want] if roman else [w.upper() for w in want]
        if roman: ks = {'R'}
        pos = section_items(rest, N)
        # MCQ: each item followed by option run
        mcq = []
        if len(pos) == len(N) and ks == {'L'}:
            for n in N:
                j = pos[n] + 1
                # stem may continue onto following line(s) before options
                while j < len(rest) and rest[j].strip() and not OPT.match(rest[j].strip()) and j - pos[n] < 3: j += 1
                opts, e = option_run(rest, j)
                if len(opts) >= 2 and normw[N.index(n)] in [k for k, _ in opts]:
                    stem = ' '.join(x.strip() for x in rest[pos[n]:j] if x.strip())
                    mcq.append((n, re.sub(r'^\s*\(?' + str(n) + r'\)?\s*[\.\):]?\s*', '', stem), opts, e))
                else:
                    mcq = None; break
        if mcq:
            items = [{'n': n, 'q': q, 'options': [t for _, t in opts], 'a': A[n].strip().upper()} for n, q, opts, e in mcq]
            g.update(type='mcq', items=items)
            after = rest[mcq[-1][3]:]
            return g, after, images
        # matching -> select
        box = find_box(rest, normw)
        if box:
            opts, b0, b1 = box
            codes = [k for k, _ in opts]
            texts = [f'{k}  {t}' for k, t in opts]
        else:
            codes = letter_range(instext)
            if not codes or not all(w in codes for w in normw):
                if ks == {'L'}:
                    mx = max(ord(w) for w in normw); codes = [chr(c) for c in range(65, max(mx, 65 + 3) + 1)]
                elif ks == {'R'}:
                    mx = max(ROMAN.index(w) for w in normw); codes = ROMAN[:max(mx + 1, 5)]
                else:
                    raise Fail('codes without box')
            texts = list(codes)
        if len(codes) > 26: raise Fail(f"too many options {codes[:30]} box={bool(box)}")
        idx = {c: chr(65 + i) for i, c in enumerate(codes)}
        # body: lines up to last item (+box) with slots
        body_lines = []
        found = set()
        last_item = max(pos.values()) if pos else -1
        if not pos:
            for i, l in enumerate(rest):
                if box and box[1] <= i < box[2]: continue
                if any(slotify(l, n)[1] for n in N): last_item = i
            pos = {}
        end = max(last_item + 1, (box[2] if box else 0))
        if last_item < 0:
            end = len(rest)
        gapmid = []
        if box and last_item >= 0 and box[1] > last_item + 1:
            mid = rest[last_item + 1:box[1]]
            if any(len(x.strip()) > 180 for x in mid):
                gapmid = list(range(last_item + 1, box[1]))
        for i, l in enumerate(rest[:end]):
            if box and box[1] <= i < box[2]:
                continue
            if i in gapmid:
                continue
            if is_answer_line(l) and all(x in found for x in nums_in_answer_line(l)):
                continue
            nl = l
            for n in N:
                if n in found: continue
                nl2, ok = slotify(nl, n)
                if ok: nl = nl2; found.add(n)
            body_lines.append(tidy(nl))
        for n in N:
            if n not in found: body_lines.append(f'{n}  {{{{{n}}}}}')
        bodytxt = lines_to_body(body_lines)
        if box:
            bodytxt = (('\n\n' + bodytxt) if bodytxt else '')
            boxmd = '\n'.join(f'- **{k}**\u00a0\u00a0{t}' for k, t in opts)
            # put the box first when it came first
            if pos and box[1] < min(pos.values()):
                bodytxt = boxmd + bodytxt
            else:
                bodytxt = bodytxt.lstrip('\n') + '\n\n' + boxmd
        g.update(type='select', body=bodytxt, options=texts, answers={str(n): idx[normw[N.index(n)]] for n in N})
        after = [rest[i] for i in gapmid] + [''] + rest[end:]
        return g, after, images

    # ---- text answers -> gap (fallback for mixed too) ----
    if not ks <= {'T'}:
        report.append(f'{ctx}: Q{N[0]}-{N[-1]} mixed answer types – typed boxes used')
    # remove duplicate answer-only lines whose numbers appear elsewhere
    occ = {n: [] for n in N}
    for i, l in enumerate(rest):
        if is_answer_line(l): continue
        for n in N:
            if re.search(r'\(' + str(n) + r'\)|(?<![\d(.,£$])\b' + str(n) + r'\s*[\.\)]?\s*(?:' + BL + r')|(?:' + BL + r')\s*\(?' + str(n) + r'\)?(?![\d.,])|^\s*' + str(n) + r'\s*[\.\):]\s', l):
                occ[n].append(i)
    keep = []
    for i, l in enumerate(rest):
        if is_answer_line(l):
            ns = nums_in_answer_line(l)
            if all(occ.get(n) for n in ns if n in occ): continue
        keep.append(l)
    found = set(); out = []; lastslot = -1
    for i, l in enumerate(keep):
        nl = l
        for n in N:
            if n in found: continue
            nl2, ok = slotify(nl, n)
            if ok: nl = nl2; found.add(n); lastslot = i
        out.append(tidy(nl))
    for n in N:
        if n not in found:
            prev = [i for i, l in enumerate(out) if any('{{' + str(k) + '}}' in l for k in N if k < n)]
            at = (prev[-1] + 1) if prev else len(out)
            out.insert(at, f'{n}  {{{{{n}}}}}')
            lastslot = max(lastslot + (1 if at <= lastslot else 0), at)
            report.append(f'{ctx}: Q{n} gap position not found – box added after Q{n-1}')
    body = lines_to_body(out[:lastslot + 1]) if ctx.startswith('R') else lines_to_body(out)
    after = keep[lastslot + 1:] if ctx.startswith('R') else []
    g.update(type='gap', body=body, answers={str(n): textkey(A[n]) for n in N})
    return g, after, images


DOC = [[]]


def convert(path, keyfile, module, imgroot):
    raw = clean(open(path, encoding='utf-8').read())
    src = re.search(r'^Source:\s*(\S+)', raw, re.M).group(1)
    body, _, ktxt = raw.partition('Show Answers')
    if keyfile and os.path.exists(keyfile): ktxt = open(keyfile).read()
    key = parse_key(ktxt)
    if len(key) < 30: raise Fail(f'answer key has {len(key)} answers')
    lines = []
    for l in body.split('\n'):
        cells = [c.strip() for c in re.split(r'\t|\s/\s', l) if c.strip()]
        if len(cells) >= 2 and all(re.match(r'^(?:[A-Z]|[ivx]{1,4})[\.\)]?\s+\S', c) or re.match(r'^\(?\d{1,2}\)?[\.\)]?\s*\S', c) for c in cells) and any(re.match(r'^[A-Z][\.\)]?\s+\S', c) for c in cells):
            lines.extend(cells)
        else:
            lines.append(l)
    # drop page header
    start = 0
    for i, l in enumerate(lines[:12]):
        if l.startswith('IELTS MASTER'): start = i + 1
    lines = lines[start:]
    DOC[0] = lines
    # merge headers like "Questions 21-22" + instruction on same line
    secs = []  # (line index, N)
    marks = []
    for i, l in enumerate(lines):
        s = l.strip()
        m = HEAD.match(s)
        if m and (len(s) < 140):
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
            if module == 'reading' and re.match(r'^(section|part)\s*\d', s, re.I) and abs(b - a) >= 8:
                marks.append(i); continue
            if b < a: a, b = b, a
            if b - a > 20 or a > 45: continue
            secs.append((i, list(range(a, b + 1)), m.group(3).strip(' .:')))
        elif PARTMARK.match(s) and len(s) < 200:
            marks.append(i)
    if not secs: raise Fail('no question headers')
    # dedupe: drop headers whose range is repeated by a later identical header with no items between
    clean_secs = []
    for j, (i, N, tail) in enumerate(secs):
        if any(x[1] == N for x in secs[j + 1:]):
            continue
        clean_secs.append((i, N, tail))
    secs = clean_secs
    # drop a header whose range is split by the following sub-headers (e.g. Part 2: Questions 11-20, then 11-12, 13-14...)
    keep = []
    for j, (i, N, tail) in enumerate(secs):
        subs = [x for x in secs[j + 1:j + 12] if set(x[1]) <= set(N) and x[1] != N]
        if len(N) > 1 and subs and subs[0][1][0] == N[0]:
            continue
        keep.append((i, N, tail))
    secs = keep
    # overlaps (typos like 31-36 then 36-40): give the number to the section that shows it
    for j in range(len(secs) - 1):
        i, N, t = secs[j]; i2, N2, t2 = secs[j + 1]
        ov = [n for n in N if n in N2]
        if ov:
            txt = '\n'.join(lines[i:i2])
            if all(re.search(r'\(' + str(n) + r'\)|^\s*' + str(n) + r'\s*[\.\)]', txt, re.M) for n in ov):
                secs[j + 1] = (i2, [n for n in N2 if n not in ov], t2)
            else:
                secs[j] = (i, [n for n in N if n not in ov], t)
    secs = [x for x in secs if x[1]]
    allN = [n for _, N, _ in secs for n in N]
    if len(allN) != len(set(allN)):
        raise Fail('overlapping question ranges ' + str([N for _, N, _ in secs]))
    maxq = max(key)
    report = []
    ctx0 = ('L' if module == 'listening' else 'R') + os.path.basename(path)[:3]
    secs = [(i, [n for n in N if n <= maxq], t) for i, N, t in secs]
    secs = [x for x in secs if x[1]]
    allN = [n for _, N, _ in secs for n in N]
    # numbers with no header: 1) a sentence that names them ("...answer Questions 8-14"), 2) the instruction block above their first item, 3) the section before
    def missing_runs():
        miss = [n for n in range(1, maxq + 1) if n not in allN]
        runs = []
        for n in miss:
            if runs and runs[-1][-1] == n - 1: runs[-1].append(n)
            else: runs.append([n])
        return runs
    for run in missing_runs():
        cands = []
        for i, l in enumerate(lines):
            m = re.search(r'questions?\s+(\d+)\s*(?:[-–—]|to|and|&)\s*(\d+)', l, re.I)
            if m and len(l) < 260 and int(m.group(1)) == run[0] and int(m.group(2)) <= maxq and not PARTMARK.match(l.strip()):
                cands.append((i, list(range(int(m.group(1)), int(m.group(2)) + 1))))
        if cands:
            i, N = cands[-1]
            N = [n for n in N if n not in allN]
            if N:
                secs.append((i, N, '')); allN += N
    secs.sort(key=lambda x: x[0])
    for run in missing_runs():
        # first item line of run[0] after the previous section's start
        prev = [x for x in secs if max(x[1]) < run[0]]
        st = prev[-1][0] if prev else 0
        nxt = [x for x in secs if min(x[1]) > run[-1]]
        en = nxt[0][0] if nxt else len(lines)
        item = None
        for i in range(st + 1, en):
            if re.match(r'^\s*\(?' + str(run[0]) + r'\)?(?:\s*[\.\):]\s*|\s+)\S', lines[i]) or re.search(r'\(' + str(run[0]) + r'\)\s*[…\._]{2,}|[…\._]{3,}\s*\(' + str(run[0]) + r'\)', lines[i]):
                item = i; break
        if item is None: continue
        b = item
        while b - 1 > st and (not lines[b - 1].strip() or (INSTR.match(lines[b - 1].strip()) and len(lines[b - 1].strip()) < 400) or OPT.match(lines[b - 1].strip()) and len(lines[b - 1].strip()) < 120 or re.match(r'^(list of|example)', lines[b - 1].strip(), re.I)):
            b -= 1
        if b == item:
            b = item - 1
        secs.append((b, run, '')); allN += run
        lines.insert(b, '') if False else None
    secs.sort(key=lambda x: x[0])
    # sections created at an instruction line: that line belongs to the section body
    fixed = []
    for i, N, t in secs:
        if t == '' and not HEAD.match(lines[i].strip()):
            fixed.append((i - 1, N, t))
        else:
            fixed.append((i, N, t))
    secs = fixed
    for n in range(1, maxq + 1):
        if n in allN: continue
        prev = [j for j, x in enumerate(secs) if max(x[1]) < n]
        j = prev[-1] if prev else 0
        i, N, t = secs[j]
        secs[j] = (i, sorted(N + [n]), t); allN.append(n)
        report.append(f'{ctx0}: Q{n} had no heading – joined to the questions before it')
    gaps = [n for n in range(1, maxq + 1) if n not in allN]
    ctx = os.path.basename(path)[:3]
    ctx = ('L' if module == 'listening' else 'R') + ctx
    if gaps: raise Fail(f'questions with no header: {gaps}')
    groups_by_part = []  # list of (partindex, group)
    passages = {}
    partof = lambda li: sum(1 for m in marks if m < li)
    pre_lines = lines[:secs[0][0]]
    info = []  # per section: (first number, marker part, groups, own passage lines, tail lines)
    for j, (i, N, tail) in enumerate(secs):
        end = secs[j + 1][0] if j + 1 < len(secs) else len(lines)
        sec = lines[i + 1:end]
        cut = [k for k, l in enumerate(sec) if PARTMARK.match(l.strip()) and len(l.strip()) < 200]
        tail_lines = []
        if cut:
            tail_lines = sec[cut[0]:]; sec = sec[:cut[0]]
        if tail: sec = [tail] + sec
        g, after, images = build_group(sec, N, key, report, ctx)
        gl = g if isinstance(g, list) else [g]
        before = gl[0].pop('_before', [])
        if images: gl[0]['_imgs'] = images
        own = (pre_lines if j == 0 else []) + before + ['']
        info.append((min(N), partof(i), gl, own, tail_lines, after))
    if module == 'reading':
        # a part with no text of its own takes the text that trails the previous part
        tmp = {}
        for k, x in enumerate(info): tmp.setdefault(x[1], []).append(k)
    if module == 'listening':
        partmap = [(f - 1) // 10 for f, *_ in info]
    else:
        mp = sorted(set(x[1] for x in info))
        if len(mp) == 3 and all(info[k][1] <= info[k + 1][1] for k in range(len(info) - 1)):
            partmap = [mp.index(x[1]) for x in info]
        else:
            starts = [x[0] for x in info]
            b1 = min(starts[1:], key=lambda v: (abs(v - 15), v)) if len(starts) > 1 else 99
            rest3 = [v for v in starts if v > b1]
            b2 = min(rest3, key=lambda v: (abs(v - 28), v)) if rest3 else 99
            partmap = [0 if f < b1 else 1 if f < b2 else 2 for f in starts]
            report.append(f'{ctx}: sections worked out from question numbers (parts start at Q{b1} and Q{b2})')
    chunks = []  # (part, lines)
    for k, (f, pm, gl, own, tl, after) in enumerate(info):
        p = partmap[k]
        for x in gl: groups_by_part.append((p, x))
        if module == 'reading':
            chunks.append([p, own]); chunks.append([p, after])
            if tl:
                q = partmap[k + 1] if k + 1 < len(info) else p
                chunks.append([q, tl])
    if module == 'reading':
        size = lambda ls: sum(len(x.strip()) for x in ls)
        for p in sorted(set(partmap)):
            if p == 0 or size(sum([c[1] for c in chunks if c[0] == p], [])) > 300: continue
            prev = [c for c in chunks if c[0] == p - 1 and size(c[1]) > 300]
            if prev and size(sum([c[1] for c in chunks if c[0] == p - 1], [])) - size(prev[-1][1]) > 300:
                prev[-1][0] = p
                report.append(f'{ctx}: text before Part {p+1} moved into Part {p+1}')
        for p, ls in chunks: passages.setdefault(p, []).extend(ls)
    # parts
    pidx = sorted(set(p for p, _ in groups_by_part))
    if module == 'reading':
        merged = {}
        for p0 in sorted(passages):
            tgt = min([q for q in pidx if q >= p0] or [max(pidx)])
            merged.setdefault(tgt, []).extend(passages[p0])
        passages = merged
    parts = []
    for k, p in enumerate(pidx):
        gs = [g for q, g in groups_by_part if q == p]
        pt = {'title': f'Part {k + 1}'}
        nums = []
        for g in gs:
            nums += g['n'] if g['type'] == 'multi' else [it['n'] for it in g.get('items', [])] or [int(x) for x in g.get('answers', {})]
        pt['instruction'] = (f'Listen and answer questions {min(nums)}–{max(nums)}.' if module == 'listening' else f'Read the text and answer questions {min(nums)}–{max(nums)}.')
        if module == 'reading':
            pl = passages.get(p, [])
            pimgs = []
            pl2 = []
            for l in pl:
                m = re.match(r'^\s*\[IMAGE:\s*(.+?)\]', l)
                if m:
                    fp = os.path.join(imgroot, m.group(1))
                    if not os.path.exists(fp): raise Fail('missing image ' + fp)
                    uri, w = img_uri(fp)
                    pl2.append(f'![picture]({uri})'); continue
                pl2.append(l)
            pl = [l for l in pl2 if not PARTMARK.match(l.strip()) and not re.match(r'^\s*(now,? )?read (the|this) (text|information|passage|article)', l.strip(), re.I)]
            ptitle = ''
            txt = passage_md(pl)
            if not txt.strip():
                report.append(f'{ctx}: part {k+1} has no passage text')
            pt['passage'] = txt
            if pimgs:
                gs[0].setdefault('_imgs', [])
                gs[0]['_imgs'] = pimgs + gs[0]['_imgs']
        for g in gs:
            if g.get('_imgs'):
                paths = [os.path.join(imgroot, x) for x in g['_imgs']]
                miss = [x for x in paths if not os.path.exists(x)]
                if miss: raise Fail('missing image ' + miss[0])
                pth = paths[0] if len(paths) == 1 else stitch(paths)
                g['image'], w = img_uri(pth); g['imageWidth'] = min(w, 640)
            g.pop('_imgs', None)
        pt['groups'] = gs
        parts.append(pt)
    nnum = int(re.search(r'(\d+)\.txt$', path).group(1))
    pack = {'id': f'ppo-{module}-{nnum}', 'module': module,
            'title': f'{"Listening" if module == "listening" else "GT Reading"} Test {nnum}',
            'source': src, 'minutes': 30 if module == 'listening' else 60, 'parts': parts}
    if module == 'listening': pack['audio'] = f'{nnum}_we.mp3'
    # validate coverage
    got = []
    for pt in parts:
        for g in pt['groups']:
            if g['type'] == 'multi': got += g['n']
            elif g['type'] in ('tfng', 'mcq'): got += [it['n'] for it in g['items']]
            else:
                got += [int(x) for x in g['answers']]
                for x in g['answers']:
                    if g['type'] in ('gap', 'select') and '{{' + x + '}}' not in g['body']: raise Fail(f'slot {x} missing in body')
    if sorted(got) != list(range(1, maxq + 1)): raise Fail(f'coverage {sorted(set(range(1,maxq+1))-set(got))} dup {len(got)-len(set(got))}')
    return pack, report


def passage_md(pl):
    out = []
    pend = None
    for l in pl:
        s = l.strip()
        if not s: continue
        if re.fullmatch(r'[A-L]', s):
            pend = s; continue
        if pend:
            out.append(f'[{pend}] {s}'); pend = None; continue
        m = re.match(r'^(?:Paragraph\s+)?([A-L])[\.\)]?\s+(\S.*)$', s)
        if m and not re.match(r'^(A|I)\s+[a-z]', s) and (re.match(r'[A-Z0-9“"‘(]', m.group(2)) or len(s) > 60) and not s.startswith('!['):
            out.append(f'[{m.group(1)}] {m.group(2)}'); continue
        out.append(s)
    lines = [x for x in out if x]
    return lines_to_body(lines)


if __name__ == '__main__':
    srcdir, keysdir, outdir = sys.argv[1:4]
    only = set(sys.argv[4:])
    os.makedirs(outdir, exist_ok=True)
    module = 'listening' if srcdir.rstrip('/').endswith('L') else 'reading'
    fails = {}; allrep = []
    files = sorted(glob.glob(os.path.join(srcdir, '*.txt')))
    for f in files:
        n = int(os.path.basename(f)[:3])
        if only and str(n) not in only: continue
        kf = os.path.join(keysdir, f'{"L" if module == "listening" else "R"}{n:03d}.txt')
        try:
            pack, rep = convert(f, kf, module, srcdir)
            json.dump(pack, open(os.path.join(outdir, pack['id'] + '.json'), 'w'), ensure_ascii=False, indent=1)
            allrep += rep
        except Fail as e:
            fails[n] = str(e)
        except Exception as e:
            import traceback
            fails[n] = 'CRASH ' + repr(e) + traceback.format_exc().split('\n')[-3]
    print(f'{module}: ok {len(files) - len(fails) if not only else len(only)-len(fails)} fail {len(fails)}')
    for k, v in sorted(fails.items()): print(' FAIL', k, v)
    open(os.path.join(outdir, f'_report_{module}.txt'), 'w').write('\n'.join(allrep))
    print(len(allrep), 'notes')
