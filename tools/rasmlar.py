"""Telegram kanaldagi jamoa rasmlarini yuklab, ilova uchun saralaydi.

tools/rasm_postlar.txt:
  N<TAB>yangi jamoa nomlari (|), indeksi videolar.json dagi jamoalardan keyin boshlanadi
  R<TAB>postId,jamoaIdx,yil(2 raqam),rasmlar soni;...
Natija: uzbminifutbol/rasmlar/<post>_<k>.jpg, uzbminifutbol/rasmlar/k/<post>_<k>.jpg (kichik)
va uzbminifutbol/rasmlar.json {"n":[yangi nomlar],"r":[[jamoa,yil,post,soni],...]}
"""
import io, json, os, re, sys, time, html
import requests
from PIL import Image

CH = 'UZBminiFutboL'
ROOT = os.path.join(os.path.dirname(__file__), '..', 'uzbminifutbol')
OUT = os.path.join(ROOT, 'rasmlar')
os.makedirs(os.path.join(OUT, 'k'), exist_ok=True)
base = len(json.load(open(os.path.join(ROOT, 'videolar.json')))['t'])

lines = dict(l.split('\t', 1) for l in open(os.path.join(os.path.dirname(__file__), 'rasm_postlar.txt')).read().strip().split('\n'))
names = lines['N'].split('|')
rows = [r.split(',') for r in lines['R'].split(';') if r]

# LOCHIN MFK va LOCHIN NAMANGAN PFK -> LOCHIN
merge = {names.index('LOCHIN MFK'): names.index('LOCHIN'), names.index('LOCHIN NAMANGAN PFK'): names.index('LOCHIN')}
keep = [i for i in range(len(names)) if i not in merge]
newidx = {old: new for new, old in enumerate(keep)}
for a, b in merge.items():
    newidx[a] = newidx[b]
names = [names[i] for i in keep]

def team(t):
    t = int(t)
    return t if t < base else base + newidx[t - base]

rows.sort(key=lambda r: int(r[0]))
last = '18'
items = []
for p, t, y, n in rows:
    y = y or last
    last = y
    items.append([team(t), int(y), int(p), int(n)])

S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (compatible; rasm-arxiv/1.0)'

def get(url, tries=5):
    for i in range(tries):
        try:
            r = S.get(url, timeout=30)
            if r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After', 10)) + 1); continue
            if r.ok:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return None

def photos(post):
    r = get(f'https://t.me/{CH}/{post}?embed=1&mode=tme')
    if not r:
        return []
    urls = re.findall(r"tgme_widget_message_photo_wrap[^>]*?background-image:url\('([^']+)'\)", r.text)
    return [html.unescape(u) for u in urls]

def save(img, path, w, q):
    im = img.copy()
    im.thumbnail((w, w * 2))
    im.save(path, 'JPEG', quality=q, optimize=True, progressive=True)

out = []
missing = 0
for i, (t, y, p, n) in enumerate(items):
    have = sorted(f for f in os.listdir(OUT) if f.startswith(f'{p}_') and f.endswith('.jpg'))
    if not have:
        urls = photos(p)[:max(n, 1)]
        for k, u in enumerate(urls):
            r = get(u)
            if not r:
                continue
            try:
                img = Image.open(io.BytesIO(r.content)).convert('RGB')
            except Exception:
                continue
            save(img, os.path.join(OUT, f'{p}_{k}.jpg'), 1080, 80)
            save(img, os.path.join(OUT, 'k', f'{p}_{k}.jpg'), 420, 72)
            have.append(f'{p}_{k}.jpg')
        time.sleep(0.4)
    if have:
        out.append([t, y, p, len(have)])
    else:
        missing += 1
    if i % 50 == 0:
        print(i, len(items), 'topilmadi:', missing, flush=True)

json.dump({'n': names, 'r': out}, open(os.path.join(ROOT, 'rasmlar.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('tayyor:', len(out), 'post,', sum(x[3] for x in out), 'rasm; topilmadi:', missing)
