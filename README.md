# Radiant City Church website

**Preview:** https://kes30033.github.io/Radiant-City-Church-Website-Redesign/

The Radiant City Church website (https://radiantcitychurch.org), rebuilt as a plain static
site with no WordPress. It looks the same as the current site and is the starting point for
the redesign. No domain is connected yet; that waits for approval from the church leaders.

## What's here

```
site/
  index.html, about/, guests/, sermons/, events/<event>/ ...   one folder per page (53 pages)
  assets/css/site.css            styles shared by every page
  assets/css/pages/<page>.css    styles used only by that page
  assets/js/site.js              the only script (menu, slideshow, pop-ups, videos, tabs)
  assets/fonts/, assets/img/     fonts and icons
  images/YYYY/MM/                photos (WebP)
  files/                         PDFs (reading plan, City Group guides, ...)
tools/                           scripts used to build this from the WordPress site
```

Each page is a normal HTML file: change the text in it and push to `main`, and the preview
updates about two minutes later.

## How it was rebuilt

The WordPress site loaded 32 scripts and 46 stylesheets on every page (jQuery,
Elementor, Elementor Pro, The Plus Addons, Modern Events Calendar, Astra and more). The
rebuild keeps each page's layout and content and drops all of that:

| | WordPress copy | Rebuild |
|---|---|---|
| Scripts per page | 32 files, 1.5 MB | 1 file, 8 KB |
| Stylesheets per page | 46 files, 1.7 MB | 2 files, about 230 KB |
| Home page HTML | 165 KB | 40 KB |
| Whole site | 85 MB | 71 MB |

- YouTube videos show a thumbnail and only load the player when clicked (the Sermons
  page used to load 190 players).
- Sermon series open in pop-up windows again. They were broken on the WordPress copy.
- Default WordPress leftovers are gone: the "Hello world!" post, archive and category pages,
  and the Recent Posts / Comments / Archives boxes on event pages.

Every page was checked against the WordPress copy with full-page screenshots at desktop
(1440px) and phone (390px) widths.

Steps (run once, kept for reference):

```sh
python3 tools/rebuild.py <wordpress-copy> <output>   # clean HTML, collect CSS, move assets
node tools/purge.mjs <output>                         # drop unused CSS rules, minify
python3 tools/rebuild.py --finish <output>            # drop classes nothing uses
```

`purge.mjs` needs `npm i purgecss lightningcss`. The WordPress copy itself is in the git
history (commit `bf7348d`).

## Not working yet

- **Events calendar** (`/events/`): it showed "No event found" on the WordPress copy too,
  because its list came from WordPress. Upcoming events need a new source, such as Church
  Center or a simple list in the page.
- **Google Tag Manager** was removed so preview visits don't count in the church's
  analytics. Add it back at launch.

Sign-up, giving and contact links go to Church Center (Planning Center), and sermons and
livestream use Subsplash and YouTube, so all of these keep working.

## Shareable preview

`.github/workflows/preview.yml` publishes `site/` to GitHub Pages on every push to `main`.
The preview is marked `noindex` and has a `robots.txt` that blocks crawlers, so it never
shows up in search results next to the real site. Drop that step when this goes live on
the church's domain.

## Preview locally

```sh
cd site
python3 -m http.server 8000
```

Then open http://localhost:8000.
