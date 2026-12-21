"""Builds site/404.html and site/sitemap.xml.

Run from the repo root:  python3 tools/make_extras.py
- 404.html reuses the header and footer of the Livestream page. It uses
  <base href="/"> so it works at any depth; the preview workflow points the
  base at the GitHub Pages folder instead.
- sitemap.xml lists every page under https://radiantcitychurch.org/.
"""
import datetime
import os
import re

SITE = 'site'
DOMAIN = 'https://radiantcitychurch.org/'

BODY_404 = '''<div class="elementor rc-404">
<section class="rc-404-hero">
<p class="rc-404-code">404</p>
<h1>We can&#8217;t find that page</h1>
<p>The link may be old, or the page may have moved. Here are a few places to start:</p>
<p><a class="rc-404-btn" href="index.html">Go to the home page</a></p>
<p class="rc-404-links">
<a href="guests/index.html">Plan a visit</a>
<a href="sermons/index.html">Sermons</a>
<a href="events/index.html">Events</a>
<a href="contact/index.html">Contact us</a>
</p>
</section>
</div>
'''

STYLE_404 = '''<style>
.rc-404-hero{background:#3d3934;color:#fff;text-align:center;padding:260px 24px 120px;border-bottom:1px solid #ffffff26;font-family:Montserrat,sans-serif}
.rc-404-hero .rc-404-code{font-family:Jost,sans-serif;font-size:clamp(96px,22vw,180px);font-weight:700;line-height:1;color:#f89d23;margin:0 auto}
.rc-404-hero h1{font-family:Jost,sans-serif;color:#fff;font-size:clamp(28px,5vw,44px);margin:16px 0 12px}
.rc-404-hero p{max-width:560px;margin:0 auto 28px;font-size:17px;line-height:1.6}
.rc-404-links{display:flex;flex-wrap:wrap;gap:12px 24px;justify-content:center;align-items:center}
.rc-404-links a{color:#fff;text-decoration:underline;text-underline-offset:4px}
.rc-404-links a:hover{color:#f89d23}
.rc-404-hero a.rc-404-btn{display:inline-block;background:#f89d23;color:#fff;text-decoration:none;font-weight:700;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px}
.rc-404-hero a.rc-404-btn:hover{background:#fff;color:#3d3934}
</style>
'''


def make_404():
    src = open(os.path.join(SITE, 'livestream/index.html'), encoding='utf-8').read()
    head, body = src.split('</head>', 1)
    # keep only what a 404 needs in <head>
    head = re.sub(r'<title>.*?</title>', '<title>Page not found - Radiant City Church</title>', head, flags=re.S)
    head = re.sub(r'<meta[^>]*(?:property="og:|name="twitter:|name="description"|name="robots")[^>]*>\n?', '', head)
    head = re.sub(r'<meta content="[^"]*" (?:property="og:[^"]*"|name="(?:description|robots|twitter:[^"]*)")/>\n?', '', head)
    head = re.sub(r'<link[^>]*rel="canonical"[^>]*>\n?', '', head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\n?', '', head, flags=re.S)
    head = head.replace('<head>', '<head>\n<base href="/"/>\n<meta content="noindex" name="robots"/>', 1)
    head += STYLE_404
    # swap the page content for the 404 message
    start = body.index('<div class="elementor elementor-1264">')
    page_div = _matching_div(body, start)
    body = body[:start] + BODY_404 + body[page_div:]
    out = head + '</head>' + body
    # links were relative to /livestream/; with <base href="/"> they become relative to the site root
    out = out.replace('"../', '"').replace(', ../', ', ').replace('url(../', 'url(')
    out = out.replace('href="index.html#content"', 'href="#content"')
    open(os.path.join(SITE, '404.html'), 'w', encoding='utf-8').write(out)


def _matching_div(html, start):
    """Index just past the </div> that closes the <div> opening at start."""
    depth = 0
    for m in re.finditer(r'<div\b|</div>', html[start:]):
        depth += 1 if m.group() == '<div' else -1
        if depth == 0:
            return start + m.end()
    raise ValueError('unbalanced div')


def make_sitemap():
    today = datetime.date.today().isoformat()
    urls = []
    for dp, _, files in os.walk(SITE):
        if 'index.html' in files:
            rel = os.path.relpath(dp, SITE).replace(os.sep, '/')
            urls.append('' if rel == '.' else rel + '/')
    urls.sort(key=lambda u: (u.count('/'), u))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append(f'  <url><loc>{DOMAIN}{u}</loc><lastmod>{today}</lastmod></url>')
    lines.append('</urlset>')
    open(os.path.join(SITE, 'sitemap.xml'), 'w').write('\n'.join(lines) + '\n')
    open(os.path.join(SITE, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}sitemap.xml\n')
    return len(urls)


if __name__ == '__main__':
    make_404()
    print('pages in sitemap:', make_sitemap())
