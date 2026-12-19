// Remove CSS rules no page uses, then minify. Run from a folder where
// `npm i purgecss lightningcss` has been done (NODE_PATH works too).
//   node tools/purge.mjs <site-dir>
import { PurgeCSS } from 'purgecss';
import { transform } from 'lightningcss';
import fs from 'node:fs';
import path from 'node:path';

const site = path.resolve(process.argv[2]);
const manifest = JSON.parse(fs.readFileSync(path.join(site, '.pages.json'), 'utf8'));
const htmlOf = (rel) => path.join(site, rel, 'index.html');
const allHtml = Object.keys(manifest).map(htmlOf);
const js = path.join(site, 'assets/js/site.js');

const safelist = {
  standard: ['active', 'animated', 'elementor-active', 'is-active', 'rc-open', 'rc-slide', 'rc-slideshow', 'elementor-invisible', 'highlighted'],
  greedy: [/^fadeIn/, /^animated/, /elementor-nav-menu--dropdown/, /sub-menu/, /elementor-menu-toggle/],
};

// Each source stylesheet is repaired on its own, so one broken file can't swallow the next.
function normalize(cssFile) {
  const parts = fs.readFileSync(cssFile, 'utf8').split('/*@@chunk*/');
  const fixed = parts.map((p) => {
    try {
      return transform({ filename: 'x.css', code: Buffer.from(p), errorRecovery: true }).code.toString();
    } catch (e) {
      console.warn('  dropped an unparseable stylesheet in', path.basename(cssFile), String(e).slice(0, 120));
      return '';
    }
  });
  fs.writeFileSync(cssFile, fixed.join('\n'));
}

async function purge(cssFile, content) {
  normalize(cssFile);
  const [res] = await new PurgeCSS().purge({
    content: [...content, js],
    css: [cssFile],
    safelist,
    keyframes: true,
    fontFace: false,
    variables: false,
  });
  const { code } = transform({ filename: cssFile, code: Buffer.from(res.css), minify: true, errorRecovery: true });
  const before = fs.statSync(cssFile).size;
  fs.writeFileSync(cssFile, code);
  console.log(path.relative(site, cssFile), Math.round(before / 1024) + 'KB ->', Math.round(code.length / 1024) + 'KB');
}

await purge(path.join(site, 'assets/css/site.css'), allHtml);
for (const [rel, css] of Object.entries(manifest)) {
  if (css) await purge(path.join(site, css), [htmlOf(rel)]);
}
// site.js is left readable: it is small and meant to be edited by hand.
