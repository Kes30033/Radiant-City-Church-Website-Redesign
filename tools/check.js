const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const pages = fs.readFileSync('/tmp/pages.txt','utf8').trim().split('\n');
  const b = await chromium.launch();
  const missing = new Map(); const external = new Map();
  for (const p of pages) {
    const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
    const pg = await ctx.newPage();
    pg.on('response', r => { const u = r.url(); if (u.startsWith('http://localhost') && r.status() >= 400) missing.set(u.replace('http://localhost:8765',''), p); });
    pg.on('request', r => { const u = r.url(); if (/radiantcitychurch\.org/.test(u)) external.set(u, p); });
    try { await pg.goto('http://localhost:8765' + p, { waitUntil: 'networkidle', timeout: 45000 }); } catch (e) { console.log('timeout', p); }
    await pg.waitForTimeout(1500);
    if (process.argv[2]) await pg.screenshot({ path: '/tmp/shots/local' + p.replace(/\//g,'_') + '.png', fullPage: true });
    await ctx.close();
  }
  console.log('MISSING'); for (const [u,p] of missing) console.log(u, '<-', p);
  console.log('LIVE-REQUESTS'); for (const [u,p] of external) console.log(u, '<-', p);
  await b.close();
})();
