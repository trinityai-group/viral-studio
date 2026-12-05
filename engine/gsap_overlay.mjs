// Trinity premium overlay: GSAP-animated cards, chips, CTA and the MRS mascot, rendered frame by
// frame (deterministic: the GSAP timeline is seeked, not played) to a transparent PNG sequence.
//   node gsap_overlay.mjs <spec.json> <out_dir>
// spec: { fonts:{serif,sans,bold}, logo, mascot (svg path), sceneDur, xfade, scenes:[{kicker,title:[a,b],sub,chips?,cta?}] }
import { readFileSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(process.env.PW_FROM || import.meta.url);
const { chromium } = require('playwright');

const [specPath, outDir] = process.argv.slice(2);
const S = JSON.parse(readFileSync(specPath, 'utf8'));
mkdirSync(outDir, { recursive: true });
const W = 1080, H = 1920, FPS = 30;
const step = S.sceneDur - S.xfade, total = S.sceneDur * S.scenes.length - S.xfade * (S.scenes.length - 1);
const gsapJs = readFileSync(new URL('./vendor/gsap.min.js', import.meta.url), 'utf8');
const mascot = S.mascot ? readFileSync(S.mascot, 'utf8').replace('<svg ', '<svg class="mascot-svg" ') : '';
const logo = S.logo ? 'data:image/png;base64,' + readFileSync(S.logo).toString('base64') : '';
const font = (n, p) => `@font-face{font-family:${n};src:url(data:font/ttf;base64,${readFileSync(p).toString('base64')})}`;
const esc = (t) => String(t).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));

const scenes = S.scenes.map((sc, i) => `
  <div class="scene" id="s${i}">
    <div class="card ${sc.cta ? 'cta-card' : ''}">
      <div class="kicker">${esc(sc.kicker)}</div>
      <div class="title">${esc(sc.title[0])} <span class="gold">${esc(sc.title[1])}</span></div>
      ${sc.sub ? `<div class="sub">${esc(sc.sub)}</div>` : ''}
    </div>
    ${(sc.chips || []).length ? `<div class="chips">${sc.chips.map((c) => `<span class="chip">${esc(c)}</span>`).join('')}</div>` : ''}
    ${sc.cta ? `<div class="pill">${esc(sc.cta.text)}</div><div class="url">${esc(sc.cta.url)}</div>` : ''}
  </div>`).join('');

const html = `<!doctype html><html><head><style>
${font('Serif', S.fonts.serif)}${font('Sans', S.fonts.sans)}${font('Bold', S.fonts.bold)}
html,body{margin:0;width:${W}px;height:${H}px;background:transparent;overflow:hidden}
.top{position:absolute;left:0;top:0;width:100%;height:210px;background:linear-gradient(rgba(0,0,0,.55),transparent)}
.brand{position:absolute;left:60px;top:80px;font:500 27px Sans;letter-spacing:6px;color:#fff}
.logo{position:absolute;right:60px;top:48px;width:104px}
.scene{position:absolute;inset:0}
.card{position:absolute;left:70px;right:70px;bottom:330px;padding:50px 54px;border-radius:38px;
  background:linear-gradient(rgba(255,255,255,.09),rgba(255,255,255,0) 55%),rgba(12,14,18,.78);
  border:2px solid rgba(199,168,107,.6);box-shadow:0 30px 80px rgba(0,0,0,.45)}
.cta-card{bottom:auto;top:520px}
.kicker{font:700 30px Bold;letter-spacing:4px;color:#C7A86B;margin-bottom:14px}
.title{font:800 78px/1.12 Serif;color:#F4ECDD}
.gold{color:#C7A86B}
.sub{font:500 37px/1.35 Sans;color:#CDC8BE;margin-top:20px}
.chips{position:absolute;left:70px;right:70px;bottom:240px;display:flex;gap:18px;flex-wrap:wrap}
.chip{font:700 31px Bold;color:#14120E;background:#C7A86B;padding:16px 32px;border-radius:40px;box-shadow:0 12px 30px rgba(0,0,0,.35)}
.pill{position:absolute;left:110px;right:110px;top:1040px;text-align:center;font:500 40px Sans;color:#fff;padding:30px;border-radius:60px;
  background:linear-gradient(90deg,rgba(60,48,26,.95),rgba(199,168,107,.95));border:3px solid #D6B778;box-shadow:0 0 40px rgba(214,183,120,.45)}
.url{position:absolute;left:0;right:0;top:1180px;text-align:center;font:700 36px Bold;color:#fff;text-shadow:0 2px 12px rgba(0,0,0,.6)}
.mascot{position:absolute;width:420px;left:-30px;bottom:-40px;transform-origin:50% 100%}
.mascot-svg{width:100%;height:auto;display:block}
</style></head><body>
<div class="top"></div><div class="brand">MEMBRANE ROOFING SYSTEMS</div>${logo ? `<img class="logo" src="${logo}">` : ''}
${scenes}
${mascot ? `<div class="mascot" id="mascot">${mascot}</div>` : ''}
<script>${gsapJs}</script>
<script>
const tl = gsap.timeline({ paused: true });
const n = ${S.scenes.length}, step = ${step}, dur = ${S.sceneDur};
gsap.set('.scene', { autoAlpha: 0 });
for (let i = 0; i < n; i++) {
  const t0 = i * step, s = '#s' + i, last = i === n - 1;
  tl.set(s, { autoAlpha: 1 }, t0);
  tl.from(s + ' .card', { y: -260, autoAlpha: 0, scale: .94, duration: .75, ease: 'back.out(1.6)' }, t0 + .2);
  tl.from(s + ' .kicker', { x: -40, autoAlpha: 0, duration: .4, ease: 'power2.out' }, t0 + .45);
  tl.from(s + ' .title', { y: 30, autoAlpha: 0, duration: .5, ease: 'power3.out' }, t0 + .55);
  tl.from(s + ' .sub', { y: 20, autoAlpha: 0, duration: .45, ease: 'power2.out' }, t0 + .8);
  tl.from(s + ' .chip', { y: 90, autoAlpha: 0, scale: .6, duration: .5, ease: 'back.out(2.2)', stagger: .16 }, t0 + 1.0);
  tl.from(s + ' .pill', { y: 120, autoAlpha: 0, scale: .8, duration: .6, ease: 'back.out(1.8)' }, t0 + 1.1);
  tl.to(s + ' .pill', { scale: 1.05, duration: .45, yoyo: true, repeat: 3, ease: 'sine.inOut' }, t0 + 1.8);
  tl.from(s + ' .url', { autoAlpha: 0, y: 20, duration: .4 }, t0 + 1.5);
  if (!last) tl.to(s + ' > *', { autoAlpha: 0, y: 40, duration: .35, ease: 'power2.in' }, t0 + dur - .55);
}
const m = '#mascot';
if (document.querySelector(m)) {
  // intro: slides in, hops and waves; leaves; returns for the CTA and points at the button
  tl.from(m, { x: -480, duration: .8, ease: 'back.out(1.4)' }, .3);
  tl.to(m, { rotation: -6, duration: .22, yoyo: true, repeat: 5, ease: 'sine.inOut' }, 1.0);
  tl.to(m, { y: -24, duration: .25, yoyo: true, repeat: 1, ease: 'power1.out' }, 1.1);
  tl.to(m, { x: -520, duration: .5, ease: 'power2.in' }, step - .5);
  const tc = (n - 1) * step;
  tl.set(m, { left: 'auto', right: '-30px', x: 520 }, tc);
  tl.to(m, { x: 0, duration: .8, ease: 'back.out(1.4)' }, tc + .3);
  tl.to(m, { rotation: 5, duration: .25, yoyo: true, repeat: 5, ease: 'sine.inOut' }, tc + 1.2);
}
tl.to({}, { duration: ${total} - tl.duration() > 0 ? ${total} - tl.duration() : .01 });
window.seek = (t) => tl.seek(t, false);
</script></body></html>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W, height: H } });
await page.setContent(html, { waitUntil: 'load' });
await page.evaluate(async () => { await document.fonts.ready; return true; });
console.error('page ready');
const frames = Math.min(Math.round(total * FPS), +(process.env.MAXF || 1e9));
for (let f = 0; f < frames; f++) {
  await page.evaluate((t) => window.seek(t), f / FPS);
  await page.screenshot({ path: `${outDir}/o_${String(f).padStart(4, '0')}.png`, omitBackground: true });
  if (f % 60 === 0) console.error('frame', f);
}
await browser.close();
console.log(JSON.stringify({ frames, seconds: total }));
