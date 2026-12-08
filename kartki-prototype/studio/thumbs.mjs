// Miniatury do listy „Moje gry i kartki”: gra otwarta w niewidocznym Chrome, chwila rozgrywki, zrzut 400×225 jpg.
//   node studio/thumbs.mjs <adres strony> <plik.jpg> <gra> [<adres> <plik> <gra> ...]
// gra: walka | popup | sanki | kula | lap-prezenty | hero
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';

const CHROME = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'].find(p => fs.existsSync(p));
if (!CHROME) { console.error('brak Chrome'); process.exit(1); }
const port = 9500 + Math.floor(Math.random() * 400), prof = fs.mkdtempSync(path.join(os.tmpdir(), 'kartki-thumb-'));
const ch = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--mute-audio', '--autoplay-policy=no-user-gesture-required', 'about:blank']);
const sl = ms => new Promise(r => setTimeout(r, ms));
let page = null;
for (let i = 0; i < 40 && !page; i++) { await sl(250); try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === 'page'); } catch (e) {} }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (pend[m.id]) { pend[m.id](m.result || {}); delete pend[m.id]; } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
const ev = e => send('Runtime.evaluate', { expression: e });
await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });

// co zrobić w grze przed zrzutem: [czekaj ms, kod, czekaj ms]
const ACT = {
  walka: [2500, '', 0],                                                       // adres z ?preview=1 – od razu walka
  popup: [2500, 'document.body.click()', 4500],                               // otwarta kartka
  sanki: [2500, "document.getElementById('goBtn').click()", 4300],            // już na stoku
  'lap-prezenty': [3000, "document.getElementById('playBtn').click()", 3500],  // w trakcie łapania
  kula: [3000, '', 0], hero: [2000, '', 0], sniezki: [5500, '', 0], siatka: [6500, '', 0], wrozba: [6000, '', 0], bombki: [9000, '', 0], chor: [7000, '', 0], oplatek: [800, '', 0],          // adres z ?preview=1 – gra sama
};
const a = process.argv.slice(2);
for (let i = 0; i + 2 < a.length; i += 3) {
  const [url, out, game] = a.slice(i, i + 3), [w1, code, w2] = ACT[game] || [2500, '', 0];
  try {
    await send('Page.navigate', { url }); await sl(w1);
    if (code) { await ev(code); await sl(w2); }
    await ev("for (const s of ['#hint', '#homeBtn', '#shareBtn', '#shareTop', '#aiMark']) { const e = document.querySelector(s); if (e) e.style.display = 'none'; }");
    const c = game === 'popup' ? { x: 150, y: 30, width: 980, height: 551 } : { x: 0, y: 0, width: 1280, height: 720 };   // kartka: zbliżenie na środek
    const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 78, clip: Object.assign(c, { scale: 400 / c.width }) });
    fs.mkdirSync(path.dirname(out), { recursive: true }); fs.writeFileSync(out, Buffer.from(r.data, 'base64')); console.log('ok', out);
  } catch (e) { console.log('błąd', out, e.message); }
}
ws.close(); ch.kill(); await new Promise(r => ch.once('exit', r)); await sl(300);
try { fs.rmSync(prof, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch (e) {}
