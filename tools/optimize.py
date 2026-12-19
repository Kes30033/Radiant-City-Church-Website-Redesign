"""Speed up the static copy without changing how it looks.

1. Re-encode every JPEG/PNG under wp-content/uploads as WebP (quality 82),
   capping width at 2400px, when that saves at least 20%. References in
   HTML/CSS/JS (plain, %-encoded and JSON-escaped) are rewritten and the
   original file is removed once nothing points at it.
2. Add loading="lazy" + decoding="async" to <img> tags that don't already
   say how to load, except the first two images on each page (above the fold).

Usage: python3 tools/optimize.py site
"""
import os, re, sys, urllib.parse
from PIL import Image

ROOT = os.path.abspath(sys.argv[1])
UP = os.path.join(ROOT, 'wp-content', 'uploads')
MAX_W, QUALITY = 2400, 82

# --- 1. convert images -----------------------------------------------------
mapping = {}  # (yyyy, mm, name) -> new name
saved = 0
for dp, dn, fn in os.walk(UP):
    m = re.search(r'uploads/(\d{4})/(\d\d)$', dp.replace(os.sep, '/'))
    if not m:
        continue
    for f in fn:
        base, ext = os.path.splitext(f)
        if ext.lower() not in ('.jpg', '.jpeg', '.png'):
            continue
        new = base + '.webp'
        if os.path.exists(os.path.join(dp, new)):
            new = base + '-' + ext[1:].lower() + '.webp'
        src = os.path.join(dp, f)
        try:
            im = Image.open(src)
            im.load()
        except Exception as e:
            print('skip', src, e)
            continue
        if im.mode not in ('RGB', 'RGBA'):
            im = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
        if im.width > MAX_W:
            im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
        dst = os.path.join(dp, new)
        im.save(dst, 'WEBP', quality=QUALITY, method=6)
        before, after = os.path.getsize(src), os.path.getsize(dst)
        if after > before * 0.8:
            os.remove(dst)
            continue
        saved += before - after
        mapping[(m.group(1), m.group(2), f)] = new

print(f'converted {len(mapping)} images, saving {saved/1e6:.0f} MB')

# --- 2. rewrite references ---------------------------------------------------
REF = re.compile(r'(?<=/)(\d{4})(\\?/)(\d\d)\2([^"\'<>,()&? \t\r\n/\\]*(?:\\u[0-9a-fA-F]{4}[^"\'<>,()&? \t\r\n/\\]*)*?\.(?:jpe?g|png|JPE?G|PNG))(?![\w.])')

def decode(name):
    name = re.sub(r'\\u([0-9a-fA-F]{4})', lambda x: chr(int(x.group(1), 16)), name)
    return urllib.parse.unquote(name)

def sub(m):
    key = (m.group(1), m.group(3), decode(m.group(4)))
    if key not in mapping:
        return m.group(0)
    old_name, new_name = key[2], mapping[key]
    old_ext = os.path.splitext(old_name)[1]
    new_tail = new_name[len(os.path.splitext(old_name)[0]):]  # ".webp" or "-png.webp"
    raw = m.group(4)
    return m.group(0)[:-len(old_ext)] + new_tail if raw.endswith(old_ext) else m.group(0)

IMG = re.compile(r'<img\b[^>]*>', re.I)
def lazy(html):
    count = 0
    def add(m):
        nonlocal count
        tag = m.group(0); count += 1
        if count <= 2 or 'loading=' in tag:
            return tag
        extra = ' loading="lazy"' + ('' if 'decoding=' in tag else ' decoding="async"')
        return tag[:-2] + extra + ' />' if tag.endswith('/>') else tag[:-1] + extra + '>'
    return IMG.sub(add, html)

for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if not f.endswith(('.html', '.css', '.js')):
            continue
        p = os.path.join(dp, f)
        try:
            t = open(p, encoding='utf-8').read()
        except UnicodeDecodeError:
            continue
        n = REF.sub(sub, t)
        if f.endswith('.html'):
            n = lazy(n)
        if n != t:
            open(p, 'w', encoding='utf-8').write(n)

# --- 3. remove originals nothing references any more -------------------------
corpus = []
for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if f.endswith(('.html', '.css', '.js')):
            try:
                corpus.append(open(os.path.join(dp, f), encoding='utf-8').read())
            except UnicodeDecodeError:
                pass
corpus = '\n'.join(corpus)
removed = kept = 0
for (y, mo, old), new in mapping.items():
    forms = {old, urllib.parse.quote(old), old.encode('unicode_escape').decode().replace('\\u', '\\\\u')}
    forms |= {old.encode('ascii', 'backslashreplace').decode()}
    if any(fm in corpus for fm in forms):
        kept += 1
        continue
    os.remove(os.path.join(UP, y, mo, old))
    removed += 1
print('removed', removed, 'originals; kept', kept, 'still referenced')
