# Radiant City Church website

**Preview:** https://kes30033.github.io/Radiant-City-Church-Website-Redesign/

A one-to-one static copy of https://radiantcitychurch.org, taken on 18 December 2026.
It is the starting point for the redesign. No domain is connected yet; that waits for
approval from the church leaders.

## What's here

- `site/` – the full website: 57 pages (every page, event and archive page in the live
  site's sitemap) plus all the images, fonts, styles and scripts they use. Every file is
  served locally; nothing loads from the WordPress server.
- `tools/` – the scripts used to build the copy, so it can be refreshed from the live site.

## Preview it

```sh
cd site
python3 -m http.server 8000
```

Then open http://localhost:8000. Any static host (Netlify, Cloudflare Pages, GitHub Pages,
Vercel) can serve the `site/` folder as is. Links are relative, so it also works from a
sub-path.

## What doesn't work on a static copy

These pieces depend on the WordPress server, so they need a replacement before launch:

- **Events calendar filters** (month/week/day/search on `/events/`) – they ask WordPress
  for data. The event detail pages themselves are copied.
- **Site search** (the sidebar search box on event pages) and the comment form on the
  default "Hello world!" post.

Sign-up, connect and giving forms go to Church Center (Planning Center), so they keep
working.

Removed on purpose:

- **Google Tag Manager** (`GTM-M7XP4XFN`), so preview visits don't show up in the church's
  analytics. Add it back at launch.
- **CleanTalk anti-spam**, WordPress feed/oEmbed/xmlrpc links and the emoji script, which
  all need WordPress.

Third-party embeds (Subsplash sermons/livestream, Google Maps, YouTube, Church Center
giving and forms) are kept as they are on the live site.

## Refreshing the copy

```sh
wget -i tools/urls.txt --page-requisites --convert-links --adjust-extension \
  --span-hosts --domains=radiantcitychurch.org --no-host-directories -e robots=off \
  --restrict-file-names=windows -P mirror
python3 tools/finalize.py mirror   # fetch leftover assets, relative links, clean names
python3 tools/strip.py mirror      # remove analytics and WordPress-only scripts
```

Elementor loads some scripts on demand (`wp-content/plugins/elementor/assets/js/chunks/`,
`elementor-pro/assets/js/*.bundle.min.js`); copy those across from `site/` or download them
again. `tools/check.js` (Playwright) opens every page and lists any missing file.

## Shareable preview

`.github/workflows/preview.yml` publishes `site/` to GitHub Pages on every push to `main`.
The preview is marked `noindex` and has a `robots.txt` that blocks crawlers, so it never
shows up in search results next to the real site. Drop that step when this goes live on
the church's domain.

## Speed

`tools/optimize.py site` re-encodes every uploaded JPEG/PNG as WebP (max 2400px wide,
quality 82), rewrites all references and lazy-loads images below the fold. On 18 Dec 2026
this took the site from 322 MB to 85 MB and roughly halved page weight (home 15 MB to 7 MB,
About 20 MB to 6 MB). Run it again after any fresh copy from the live site.
