#!/usr/bin/env python3
"""Dịch máy (Google Translate, miễn phí) các file chunk_XX.txt từ tiếng Anh sang tiếng Việt.
Cách dùng:
    pip install deep-translator
    python dich_may.py in out          # in = thư mục chứa chunk_*.txt, out = thư mục kết quả
- Giữ nguyên mọi mã ~..~ (cắt câu tại mã, chỉ dịch phần chữ).
- Tự lưu cache (cache.json): bị ngắt thì chạy lại, nó làm tiếp, không dịch lại.
- Sửa sẵn ký tự font không có: – … nháy cong ® ^ [ ] | ` và chữ hoa có dấu thiếu glyph -> chữ thường.
- Mục đã có VI trong file vào thì giữ nguyên, mục VI trống mới dịch.
"""
import sys, os, re, json, time, glob, random
from deep_translator import GoogleTranslator

TAG = re.compile(r'(~[^~\s]{1,30}~)')
KEEP_UPPER = set('ĂÂÊÔƠĐẢỐỔỆỜỞỦÝỪ')
UPPER_VI = set('ÁÀẢÃẠẮẰẲẴẶẤẦẨẪẬÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ')
SKIP_LABELS = re.compile(r'^[A-Z0-9_ \-/:.]*$')   # ALLCAPS/mã -> không dịch

def clean(s):
    s = (s.replace('–', '-').replace('—', '-').replace('…', '...')
           .replace('‘', "'").replace('’', "'").replace('“', '"').replace('”', '"')
           .replace('®', '').replace('©', '').replace('™', ''))
    for ch in '^[]|`': s = s.replace(ch, '')
    out = []
    for ch in s:
        out.append(ch.lower() if (ch in UPPER_VI and ch not in KEEP_UPPER) else ch)
    return ''.join(out)

def load_cache(p):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return {}

def tr_segments(segs, cache, tr, name=''):
    todo = sorted({s for s in segs if re.search(r'[A-Za-z]{2}', s) and s not in cache})
    total = len(todo); done = 0; fails = 0
    for i in range(0, total, 20):
        batch = todo[i:i+20]
        ok = False
        for attempt in range(4):
            try:
                res = tr.translate_batch(batch)
                if not res or len(res) != len(batch): raise RuntimeError('kết quả rỗng')
                for a, b in zip(batch, res): cache[a] = b or a
                ok = True
                break
            except Exception as e:
                last = repr(e)[:200]
                time.sleep(3 * (attempt + 1))
        if ok:
            fails = 0; done += len(batch)
            print(f'  {name}: đã dịch {done}/{total} đoạn', flush=True)
        else:
            fails += 1
            print(f'  LỖI gọi Google Translate: {last}', flush=True)
            if fails >= 3:
                sys.exit('Dừng: Google từ chối/mất mạng 3 lần liên tiếp. Chờ vài phút hoặc đổi mạng rồi chạy lại (tiến độ đã lưu).')
        json.dump(cache, open('cache.json', 'w', encoding='utf-8'), ensure_ascii=False)
        time.sleep(0.5 + random.random() * 0.5)

def translate_text(en, cache):
    parts = TAG.split(en)
    out = []
    for p in parts:
        if TAG.fullmatch(p) or not re.search(r'[A-Za-z]{2}', p): out.append(p); continue
        lead = re.match(r'\s*', p).group(0); trail = re.search(r'\s*$', p).group(0)
        out.append(lead + cache.get(p.strip(), p.strip()) + trail)
    return clean(''.join(out))

def main(indir, outdir, tr=None, cache_path='cache.json'):
    os.makedirs(outdir, exist_ok=True)
    tr = tr or GoogleTranslator(source='en', target='vi')
    cache = load_cache(cache_path)
    for fn in sorted(glob.glob(os.path.join(indir, 'chunk_*.txt'))):
        L = open(fn, encoding='utf-8-sig').read().split('\n')
        segs = []
        for l in L:
            if l.startswith('EN: '):
                for p in TAG.split(l[4:]):
                    if not TAG.fullmatch(p) and p.strip(): segs.append(p.strip())
        tr_segments(segs, cache, tr, os.path.basename(fn))
        json.dump(cache, open(cache_path, 'w', encoding='utf-8'), ensure_ascii=False)
        out = []; en = ''; head = ''
        for l in L:
            if l.startswith('EN: '): en = l[4:]; out.append(l)
            elif l.startswith('VI:'):
                cur = l[3:].strip()
                hdr = head
                skip = (not cur) and (SKIP_LABELS.match(re.sub(TAG, '', en).strip() or 'X') or 'PLACEHOLDER' in en)
                out.append('VI: ' + (cur if cur else ('' if skip else translate_text(en, cache))))
            else:
                if l.startswith('### '): head = l
                out.append(l)
        open(os.path.join(outdir, os.path.basename(fn)), 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
        print('xong', os.path.basename(fn), flush=True)

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
