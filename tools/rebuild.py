"""One-time migration: turn the WordPress/Elementor copy into a clean static site.

    python3 tools/rebuild.py <old-site-dir> <new-site-dir>
    node tools/purge.mjs <new-site-dir>          # trims and minifies the CSS
    python3 tools/rebuild.py --finish <new-site-dir>

What it does to every page
- drops every WordPress, Elementor, jQuery and plugin script (about 30 per page)
  and loads one small script, assets/js/site.js
- collects all stylesheets; shared ones go to assets/css/site.css, page-only
  ones to assets/css/pages/<page>.css (purge.mjs then removes unused rules)
- turns plugin settings into a few plain data attributes the script reads
- swaps YouTube players for click-to-play thumbnails
- removes WordPress-only markup (sidebar archives, feeds, schema microdata)
- moves images to images/, documents to files/, fonts to assets/fonts/
"""
import os, re, sys, json, html, shutil, hashlib, posixpath
from bs4 import BeautifulSoup, Comment

TOOLS = os.path.dirname(os.path.abspath(__file__))
DROP_PAGES = {'hello-world', 'category/uncategorized', 'author/brandanritchey7', '2023/02'}


def page_list(root):
    out = []
    for dp, dn, fn in os.walk(root):
        if 'index.html' in fn:
            rel = os.path.relpath(dp, root).replace(os.sep, '/')
            rel = '' if rel == '.' else rel
            if rel.startswith(('wp-content', 'wp-includes')) or rel in DROP_PAGES:
                continue
            out.append(rel)
    return sorted(out)


# ---------------------------------------------------------------- asset paths
class Assets:
    def __init__(self, old, new):
        self.old, self.new = old, new
        self.map = {}      # old abs path -> new rel path (from site root)
        self.used = set()

    def new_path(self, old_rel):
        """old_rel: path from old root, e.g. wp-content/uploads/2023/10/x.webp"""
        old_rel = posixpath.normpath(old_rel)
        if old_rel in self.map:
            return self.map[old_rel]
        base = posixpath.basename(old_rel)
        base = re.sub(r'@.*$', '', base) or base   # wget saved "?v=1" as "@v=1"
        ext = posixpath.splitext(base)[1].lower()
        m = re.match(r'wp-content/uploads/(\d{4}/\d\d)/(.+)$', old_rel)
        if m and ext == '.pdf':
            new = 'files/' + m.group(2)
        elif m:
            new = 'images/' + m.group(1) + '/' + m.group(2)
        elif ext in ('.woff2', '.woff', '.ttf', '.eot', '.otf') or (ext == '.svg' and 'font' in old_rel.lower()):
            new = 'assets/fonts/' + base
        else:
            new = 'assets/img/' + base
        taken = {v: k for k, v in self.map.items()}
        if new in taken and self._same(taken[new], old_rel):
            self.map[old_rel] = new
            return new
        if new in taken:
            stem, e = posixpath.splitext(new)
            new = stem + '-' + hashlib.md5(old_rel.encode()).hexdigest()[:6] + e
        self.map[old_rel] = new
        return new

    def _same(self, a, b):
        try:
            return open(os.path.join(self.old, a), 'rb').read() == open(os.path.join(self.old, b), 'rb').read()
        except OSError:
            return False

    def resolve(self, ref, from_dir):
        """ref as written in a file located in from_dir (old-root relative). Returns old-root path or None."""
        clean = html.unescape(ref).split('#')[0].split('?')[0]
        if re.match(r'^(?:[a-z]+:|//|data:)', clean, re.I) or not clean:
            return None
        p = posixpath.normpath(posixpath.join(from_dir, clean))
        if p.startswith('..'):
            return None
        return p

    def finish_copy(self):
        for old_rel in self.used:
            src = os.path.join(self.old, old_rel)
            if not os.path.isfile(src):
                # try the name before url-decoding
                from urllib.parse import unquote
                src = os.path.join(self.old, unquote(old_rel))
                if not os.path.isfile(src):
                    print('  missing asset', old_rel)
                    continue
            dst = os.path.join(self.new, self.map[old_rel])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)


def rel_from(target, from_dir):
    r = posixpath.relpath(target, from_dir or '.')
    return r


# ---------------------------------------------------------------- CSS
URL_RE = re.compile(r'url\(\s*([\'"]?)([^\'")]+)\1\s*\)')


def rewrite_css(text, css_old_dir, css_new_dir, assets):
    def sub(m):
        ref = m.group(2).strip()
        from urllib.parse import unquote
        old = assets.resolve(unquote(ref), css_old_dir)
        if not old:
            return m.group(0)
        if not os.path.isfile(os.path.join(assets.old, old)):
            return m.group(0)
        new = assets.new_path(old)
        assets.used.add(old)
        return 'url("%s")' % rel_from(new, css_new_dir)
    text = URL_RE.sub(sub, text)
    text = re.sub(r'@import\s+url\([^)]*googleapis[^)]*\)\s*;?', '', text)
    return text


# ---------------------------------------------------------------- HTML helpers
KEEP_META = ('description', 'robots', 'viewport', 'theme-color')
YT_RE = re.compile(r'(?:youtu\.be/|v=|embed/|shorts/)([\w-]{11})')


def anim_attrs(el, d):
    name = d.get('animation') or d.get('_animation')
    if name and name != 'none':
        el['data-anim'] = name
        delay = d.get('animation_delay') or d.get('_animation_delay')
        if delay:
            el['data-anim-delay'] = str(delay)
    elif 'elementor-invisible' in el.get('class', []):
        el['class'].remove('elementor-invisible')


def convert_page(old_root, rel, assets, css_registry, page_inline):
    path = os.path.join(old_root, rel, 'index.html')
    soup = BeautifulSoup(open(path, encoding='utf-8').read(), 'lxml')
    page_dir = rel  # old-root relative dir of this page
    page_id = None
    wp = soup.find(attrs={'data-elementor-type': 'wp-page'})
    if wp:
        page_id = wp.get('data-elementor-id')

    # --- stylesheets and inline styles, in document order
    chunks = []
    for el in soup.find_all(['link', 'style']):
        if el.name == 'link':
            rels = el.get('rel') or []
            if 'stylesheet' not in rels:
                continue
            href = el.get('href', '')
            old = assets.resolve(href, page_dir)
            if old and os.path.isfile(os.path.join(old_root, old)):
                chunks.append(('file', old))
            el.decompose()
        else:
            txt = el.string or ''
            if txt.strip():
                chunks.append(('inline', txt, page_dir, el.get('id')))
            el.decompose()
    page_chunks, shared_chunks = [], []
    for c in chunks:
        is_page = False
        if c[0] == 'file':
            m = re.search(r'elementor/css/post-(\d+)\.css$', c[1])
            if m and m.group(1) not in ('50', '58', '88'):
                is_page = True
        else:
            h = hashlib.md5(c[1].encode()).hexdigest()
            page_inline.setdefault(h, set()).add(rel)
            c = ('inline', c[1], c[2], h, c[3])
        (page_chunks if is_page else shared_chunks).append(c)

    # --- head clean-up
    head = soup.head
    for el in head.find_all(['script', 'noscript']):
        if el.name == 'script' and el.get('type') == 'application/ld+json':
            continue
        el.decompose()
    for el in head.find_all('link'):
        rels = ' '.join(el.get('rel') or [])
        if not any(k in rels for k in ('icon', 'canonical')):
            el.decompose()
    for el in head.find_all('meta'):
        n = el.get('name', '')
        if el.get('charset') or el.get('property', '').startswith(('og:', 'article:')) or n.startswith('twitter:') or n in KEEP_META:
            continue
        el.decompose()

    body = soup.body
    for el in body.find_all(['script', 'noscript']):
        el.decompose()
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()

    # WordPress-only bits: default sidebar widgets, scroll-to-top, skip junk
    for el in body.select('#secondary, .widget_archive, .widget_categories, .widget_recent_entries, .widget_recent_comments, .widget_search, #ast-scroll-top'):
        el.decompose()
    # default WordPress blocks in the event sidebar ("Hello world!", archives, categories, search)
    for el in body.select('aside.widget_block'):
        if el.select_one('.wp-block-search, .wp-block-latest-posts, .wp-block-latest-comments, .wp-block-archives, .wp-block-categories'):
            el.decompose()
    for el in body.select('.mec-booking-button, .mec-export-details, .mec-events-meta-group-booking'):
        pass  # kept: they're plain links

    # --- plugin settings -> data attributes
    for el in body.find_all(attrs={'data-settings': True}):
        try:
            d = json.loads(html.unescape(el['data-settings']))
        except Exception:
            d = {}
        anim_attrs(el, d)
        if d.get('background_background') == 'slideshow':
            urls = [g['url'] for g in d.get('background_slideshow_gallery', [])]
            el['data-slideshow'] = json.dumps(urls, ensure_ascii=False)
        if d.get('sticky') == 'bottom':
            el['data-sticky'] = 'bottom'
        if d.get('motion_fx_rotateZ_effect') == 'yes':
            el['data-rotate'] = '-1' if d.get('motion_fx_rotateZ_direction') == 'negative' else '1'
        if d.get('video_type') == 'youtube':
            m = YT_RE.search(d.get('youtube_url', ''))
            v = el.select_one('.elementor-video')
            if m and v:
                title = ''
                nxt = el.find_next(class_='elementor-heading-title')
                if nxt:
                    title = nxt.get_text(' ', strip=True)
                b = soup.new_tag('button', type='button')
                b['class'] = ['rc-yt']
                b['data-yt'] = m.group(1)
                b['aria-label'] = ('Play video: ' + title) if title else 'Play video'
                b['style'] = "background-image:url('https://i.ytimg.com/vi/%s/hqdefault.jpg')" % m.group(1)
                v.replace_with(b)
        del el['data-settings']

    # Elementor popups -> native <dialog> elements opened by their links
    import base64
    from urllib.parse import unquote
    for a in body.find_all('a', href=True):
        h = unquote(a['href'])
        m = re.search(r'#elementor-action:action=popup:open&settings=([A-Za-z0-9+/=]+)', h)
        if m:
            try:
                pid = json.loads(base64.b64decode(m.group(1)))['id']
            except Exception:
                continue
            a['href'] = '#popup-%s' % pid
            a['data-popup'] = str(pid)
    for pop in body.find_all(attrs={'data-elementor-type': 'popup'}):
        pid = pop.get('data-elementor-id')
        title = pop.find(class_='elementor-heading-title')
        dlg = soup.new_tag('dialog', id='popup-%s' % pid)
        dlg['class'] = ['rc-popup']
        if title:
            dlg['aria-label'] = title.get_text(' ', strip=True)
        close = soup.new_tag('button', type='button')
        close['class'] = ['rc-popup-close']
        close['aria-label'] = 'Close'
        close.string = '\u00d7'
        pop.wrap(dlg)
        dlg.insert(0, close)
        del pop['data-elementor-settings']

    # menu: the arrow next to items with a sub-menu (the menu script used to add it)
    for a in body.select('.elementor-nav-menu .menu-item-has-children > a'):
        a['class'] = a.get('class', []) + ['has-submenu']
        sp = soup.new_tag('span'); sp['class'] = ['sub-arrow']
        i = soup.new_tag('i'); i['class'] = ['fas', 'fa-angle-down']
        sp.append(i); a.append(sp)

    # image carousel: plain images in a scrolling row
    for car in body.select('.elementor-image-carousel-wrapper'):
        car['data-rc-carousel'] = ''
        for img in car.select('img[data-src]'):
            img['src'] = img['data-src']; del img['data-src']
            img['class'] = [c for c in img.get('class', []) if c != 'swiper-lazy']
        for pre in car.select('.swiper-lazy-preloader'):
            pre.decompose()

    # tabs: first tab open; accordions: start as the plugin opened them
    for w in body.select('.theplus-tabs-wrapper'):
        w['data-rc-tabs'] = ''
        heads = w.select('.plus-tab-header')
        panes = w.select('.plus-tab-content')
        if heads:
            heads[0]['class'] = heads[0].get('class', []) + ['active']
        if panes:
            panes[0]['class'] = panes[0].get('class', []) + ['active']
    for el in body.select('.active-default'):
        el['class'] = [c for c in el['class'] if c != 'active-default'] + ['active']

    # drop noise attributes
    noise = re.compile(r'^(data-(id|element_type|e-type|widget_type|elementor-[\w-]+|tabs-id|accordion-id|accordion-type|toogle-speed|tab-hover|tab-default|hover)|itemscope|itemtype|itemprop)$')
    for el in soup.find_all(True):
        for a in list(el.attrs):
            if noise.match(a):
                del el[a]

    # links to dropped WordPress pages
    for a in body.find_all('a', href=True):
        h = a['href']
        for d in DROP_PAGES:
            if (d + '/index.html') in h:
                a.unwrap() if a.parent else None
                break

    return soup, page_id, shared_chunks, page_chunks


# Only ASCII whitespace ends a path: Mac screenshot names contain U+202F.
ATTR_REF = re.compile(r'''((?:\.\.\\?/)*(?:wp-content|wp-includes)\\?/[^"' \t\r\n,)&<>]+)''')


def rewrite_html_refs(text, rel, assets):
    from urllib.parse import unquote
    def sub(m):
        ref = m.group(1)
        raw = ref.replace('\\/', '/')
        old = assets.resolve(unquote(raw), rel)
        if not old or not os.path.isfile(os.path.join(assets.old, old)):
            return ref
        assets.used.add(old)
        new = rel_from(assets.new_path(old), rel)
        return new.replace('/', '\\/') if '\\/' in ref else new
    return ATTR_REF.sub(sub, text)


def main():
    if sys.argv[1] == '--finish':
        return finish(sys.argv[2])
    old, new = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    if os.path.exists(new):
        shutil.rmtree(new)
    os.makedirs(new)
    assets = Assets(old, new)
    pages = page_list(old)
    page_inline = {}
    results = []
    for rel in pages:
        soup, pid, shared, pagec = convert_page(old, rel, assets, None, page_inline)
        results.append((rel, soup, pid, shared, pagec))

    # inline <style> blocks seen on every page are shared; the rest belong to their page
    # Named inline blocks (e.g. the theme's) differ slightly between page types:
    # merge every variant into one so it keeps its place in the shared stylesheet.
    import difflib
    variants = {}
    for rel, soup, pid, shared, pagec in results:
        for c in shared:
            if c[0] == 'inline' and c[4]:
                variants.setdefault(c[4], {}).setdefault(c[1], 0)
                variants[c[4]][c[1]] += 1
    merged = {}
    for sid, vs in variants.items():
        ordered = sorted(vs, key=lambda t: -vs[t])
        base = ordered[0].replace('}', '}\n').splitlines()
        for other in ordered[1:]:
            o = other.replace('}', '}\n').splitlines()
            out = []
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, o, autojunk=False).get_opcodes():
                out += base[i1:i2]
                if tag in ('insert', 'replace'):
                    out += o[j1:j2]
            base = out
        merged[sid] = '\n'.join(base)
    n = len(pages)
    shared_order, seen = [], set()
    css_dir = 'assets/css'
    for rel, soup, pid, shared, pagec in results:
        for c in shared:
            if c[0] == 'inline' and c[4]:
                key = 'id:' + c[4]
                if key not in seen:
                    seen.add(key)
                    shared_order.append(('inline', merged[c[4]], c[2], key, c[4]))
                continue
            key = c[1] if c[0] == 'file' else c[3]
            if c[0] == 'inline' and len(page_inline[c[3]]) < n * 0.5:
                pagec.append(c)
                continue
            if key not in seen:
                seen.add(key)
                shared_order.append(c)

    def chunk_text(c):
        if c[0] == 'file':
            t = open(os.path.join(old, c[1]), encoding='utf-8', errors='replace').read()
            return '/* %s */\n' % c[1] + rewrite_css(t, posixpath.dirname(c[1]), css_dir if True else '', assets)
        return rewrite_css(c[1], c[2], css_dir, assets)

    os.makedirs(os.path.join(new, 'assets/css/pages'), exist_ok=True)
    os.makedirs(os.path.join(new, 'assets/js'), exist_ok=True)
    shared_css = '\n/*@@chunk*/\n'.join(chunk_text(c) for c in shared_order)
    shared_css += '\n/*@@chunk*/\n' + open(os.path.join(TOOLS, 'assets/site.css')).read()
    open(os.path.join(new, 'assets/css/site.css'), 'w').write(shared_css)
    shutil.copyfile(os.path.join(TOOLS, 'assets/site.js'), os.path.join(new, 'assets/js/site.js'))

    manifest = {}
    for rel, soup, pid, shared, pagec in results:
        slug = rel.replace('/', '--') or 'home'
        page_css_rel = None
        if pagec:
            # page css lives in assets/css/pages/, so rewrite urls against that dir
            texts = []
            for c in pagec:
                if c[0] == 'file':
                    t = open(os.path.join(old, c[1]), encoding='utf-8', errors='replace').read()
                    texts.append(rewrite_css(t, posixpath.dirname(c[1]), 'assets/css/pages', assets))
                else:
                    texts.append(rewrite_css(c[1], c[2], 'assets/css/pages', assets))
            page_css_rel = 'assets/css/pages/%s.css' % slug
            open(os.path.join(new, page_css_rel), 'w').write('\n/*@@chunk*/\n'.join(texts))
        head = soup.head
        l1 = soup.new_tag('link', rel='stylesheet', href=rel_from('assets/css/site.css', rel))
        head.append(l1)
        if page_css_rel:
            head.append(soup.new_tag('link', rel='stylesheet', href=rel_from(page_css_rel, rel)))
        s = soup.new_tag('script', src=rel_from('assets/js/site.js', rel), defer='')
        head.append(s)
        out = str(soup)
        out = rewrite_html_refs(out, rel, assets)
        # share-preview images need full addresses
        def absolute(m):
            path = posixpath.normpath(posixpath.join(rel, m.group(2)))
            return m.group(1) + 'https://radiantcitychurch.org/' + path + '"'
        out = re.sub(r'(<meta content=")((?:\.\./)*images/[^"]+)"', absolute, out)
        out = re.sub(r'\n\s*\n+', '\n', out)
        # typo in the WordPress content: a paragraph break in the middle of "families"
        out = out.replace('empower fam</p><p>ilies', 'empower families')
        out = out.replace('Site Design: Bridge the Gap', 'Web designed by Bridge The Gap')
        dst =os.path.join(new, rel, 'index.html')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'w', encoding='utf-8').write(out)
        manifest[rel] = page_css_rel
    assets.finish_copy()
    json.dump(manifest, open(os.path.join(new, '.pages.json'), 'w'), indent=1)
    print('pages', len(results), 'assets', len(assets.used))


def finish(new):
    """After purge: strip classes no stylesheet or script uses, and tidy whitespace."""
    new = os.path.abspath(new)
    css = ''
    for dp, dn, fn in os.walk(os.path.join(new, 'assets')):
        for f in fn:
            if f.endswith(('.css', '.js')):
                css += open(os.path.join(dp, f), encoding='utf-8').read()
    used = set(re.findall(r'\.(-?[_a-zA-Z][\w-]*)', css)) | set(re.findall(r"['\"]([\w-]+)['\"]", css))
    for dp, dn, fn in os.walk(new):
        if 'index.html' not in fn or '/assets' in dp:
            continue
        p = os.path.join(dp, 'index.html')
        soup = BeautifulSoup(open(p, encoding='utf-8').read(), 'lxml')
        for el in soup.find_all(class_=True):
            keep = [c for c in el['class'] if c in used]
            if keep:
                el['class'] = keep
            else:
                del el['class']
        out = str(soup)
        out = re.sub(r'[ \t]+\n', '\n', out)
        out = re.sub(r'\n\s*\n+', '\n', out)
        open(p, 'w', encoding='utf-8').write(out)
    pj = os.path.join(new, '.pages.json')
    if os.path.exists(pj):
        os.remove(pj)


if __name__ == '__main__':
    main()
