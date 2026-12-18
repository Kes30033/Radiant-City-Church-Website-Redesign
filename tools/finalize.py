"""Turn the wget mirror into a clean, self-contained static site.

- fetch assets still referenced by absolute URL (lazy images, Elementor JSON settings)
- rewrite those to relative paths
- strip "@ver=..." suffixes from file names and references
- rewrite absolute links to known pages to relative links
- drop WordPress-only head tags (feeds, xmlrpc, oEmbed, emoji script)
"""
import os, re, sys, urllib.parse, urllib.request, shutil

ROOT = os.path.abspath(sys.argv[1])
HOST_RE = r'https?:(?:\\?/){2}(?:www\.)?radiantcitychurch\.org'
URL_RE = re.compile(HOST_RE + r'((?:\\?/)[^"\' \t\r\n<>()&]*)?')

def rel(from_file, target_path):
    d = os.path.dirname(from_file)
    return os.path.relpath(os.path.join(ROOT, target_path.lstrip('/')), d).replace(os.sep, '/')

def local_name(path):
    p = urllib.parse.unquote(path)
    p = re.sub(r'@ver=[^/]*?(?=(\.css|\.js)?$)', '', p)
    return p

failed = set()
def ensure(path):
    """path like /wp-content/x.jpg (unquoted). Download if missing."""
    dest = os.path.join(ROOT, path.lstrip('/'))
    if os.path.isfile(dest):
        return True
    if path in failed:
        return False
    url = 'https://radiantcitychurch.org' + urllib.parse.quote(path)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, 'wb').write(data)
        print('fetched', path)
        return True
    except Exception as e:
        print('FAILED', path, e)
        failed.add(path)
        return False

# 1. rename @ver files
renames = {}
for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if '@ver=' in f:
            new = re.sub(r'@ver=[^.]*(?:\.[0-9]+)*', '', f)
            new = re.sub(r'(\.css|\.js)\1$', r'\1', new)  # foo.css.css -> foo.css
            src, dst = os.path.join(dp, f), os.path.join(dp, new)
            if not os.path.exists(dst):
                os.rename(src, dst)
            else:
                os.remove(src)
            renames[f] = new

def fix_ver_refs(text):
    for old, new in sorted(renames.items(), key=lambda x: -len(x[0])):
        text = text.replace(old, new)
        text = text.replace(old.replace('@', '%40'), new)
    return text

pages = set()
for dp, dn, fn in os.walk(ROOT):
    if 'index.html' in fn:
        pages.add('/' + os.path.relpath(dp, ROOT).replace(os.sep, '/').strip('.') )

HEAD_JUNK = [
    re.compile(r'<link[^>]*rel=["\'](?:EditURI|pingback|shortlink|https://api\.w\.org/|wlwmanifest)["\'][^>]*>\s*'),
    re.compile(r'<link[^>]*rel=["\']alternate["\'][^>]*(?:feed|oembed|wp-json)[^>]*>\s*'),
    re.compile(r'<script[^>]*id=["\']wp-emoji-settings["\'][^>]*>.*?</script>\s*', re.S),
    re.compile(r'<script[^>]*>\s*window\._wpemojiSettings.*?</script>\s*', re.S),
    re.compile(r'<script[^>]*type=["\']module["\'][^>]*>[^<]*wp-emoji[^<]*</script>\s*', re.S),
    re.compile(r'<style[^>]*id=["\']wp-emoji-styles-inline-css["\'][^>]*>.*?</style>\s*', re.S),
]

def process(fpath, text, is_html):
    text = fix_ver_refs(text)
    if is_html:
        for rx in HEAD_JUNK:
            text = rx.sub('', text)

    def sub(m):
        whole = m.group(0)
        raw = m.group(1) or '/'
        escaped = '\\/' in raw or '\\/' in whole[:12]
        path = raw.replace('\\/', '/')
        if escaped:
            path = re.sub(r'\\u([0-9a-fA-F]{4})', lambda x: chr(int(x.group(1), 16)), path)
        path_only = re.split(r'[?#]', path)[0]
        start = m.start()
        before = text[max(0, start - 40):start]
        if path_only.startswith(('/wp-content/', '/wp-includes/')):
            if path_only.endswith('/') or '.' not in path_only.rsplit('/', 1)[-1]:
                r = rel(fpath, path_only.rstrip('/')) + ('/' if path_only.endswith('/') else '')
            else:
                ln = local_name(path_only)
                if not ensure(ln):
                    return whole
                r = rel(fpath, ln)
        elif re.search(r'href=["\']$', before) and not escaped:
            p = urllib.parse.unquote(path_only).rstrip('/')
            frag = path[len(path_only):]
            if frag.startswith('?'):
                return whole
            if p == '':
                p_key = '/'
            else:
                p_key = p
            if p_key not in pages:
                return whole
            r = rel(fpath, (p if p else '') + '/index.html') + frag
        else:
            return whole
        return r.replace('/', '\\/') if escaped else r

    text = URL_RE.sub(sub, text)
    return text

for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if f.endswith(('.html', '.css', '.js')):
            fp = os.path.join(dp, f)
            try:
                t = open(fp, encoding='utf-8').read()
            except UnicodeDecodeError:
                continue
            n = process(fp, t, f.endswith('.html'))
            if n != t:
                open(fp, 'w', encoding='utf-8').write(n)

print('renamed', len(renames), 'failed', sorted(failed))
