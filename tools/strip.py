import os, re, sys
ROOT = sys.argv[1]
rx = [
 re.compile(r'<script[^>]*>\s*var ctPublic(?:Functions)? = .*?</script>\s*', re.S),
 re.compile(r"<link rel='dns-prefetch' href='https://fd\.cleantalk\.org/' />\s*"),
 re.compile(r"<link[^>]*cleantalk-public[^>]*>\s*"),
 re.compile(r'<script[^>]*(?:apbct-public-bundle|ct_bot_detector)[^>]*></script>\s*'),
 re.compile(r'<script[^>]*>\s*\(function\(w,d,s,l,i\).*?googletagmanager.*?</script>\s*', re.S),
 re.compile(r'<noscript><iframe src="https://www\.googletagmanager\.com/ns\.html[^>]*></iframe></noscript>\s*'),
]
n = 0
for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if f.endswith('.html'):
            p = os.path.join(dp, f); t = open(p, encoding='utf-8').read(); o = t
            for r in rx: t = r.sub('', t)
            if t != o: open(p, 'w', encoding='utf-8').write(t); n += 1
print('changed', n)
