/* Przycisk „domek” w lewym górnym rogu każdej gry i kartki: powrót na stronę główną (wybór gier). */
(() => {
  if (new URLSearchParams(location.search).has('preview')) return;   // podgląd w kafelku – bez przycisku
  let home = '/';                                                    // przycisk „domek” zawsze (także u znajomych z linku)
  try {
    const made = new URLSearchParams(location.search).get('made');
    if (made) sessionStorage.setItem('kartkiBack', made);
    home = sessionStorage.getItem('kartkiBack') || localStorage.getItem('kartkiHome') || '/';
  } catch (e) {}
  if (!/^(https?:\/\/[^/]+)?\/(\?k=[\w-]+)?$/.test(home)) home = '/';
  const st = document.createElement('style');
  st.textContent = '#homeBtn{position:fixed;z-index:7;top:max(12px,env(safe-area-inset-top));left:max(14px,env(safe-area-inset-left));' +
    'height:30px;display:block;filter:drop-shadow(0 1px 2px rgba(20,26,74,.75)) drop-shadow(0 4px 10px rgba(20,40,90,.35));transition:transform .15s;transform-origin:50% 0}' +
    '#homeBtn:hover{transform:scale(1.06)}#homeBtn img{height:100%;width:auto;display:block}' +
    'html.portrait-phone #homeBtn{display:none}';
  const a = document.createElement('a');                               // mała chmurka „Ty w roli głównej” = powrót na stronę główną
  a.id = 'homeBtn'; a.href = home; a.setAttribute('aria-label', 'EndlessPlay – strona główna, wszystkie gry'); a.title = 'Wszystkie gry';
  a.innerHTML = '<img src="/game/ui/logo_endlessplay.webp?v=2" alt="">';      // logo EndlessPlay = powrót na stronę główną
  const add = () => { document.head.appendChild(st); document.body.appendChild(a); };
  document.body ? add() : addEventListener('DOMContentLoaded', add);
})();

/* Plan Standard: bez udostępniania linku (tylko u osoby, która zrobiła grę – odbiorcy nie mają planu w przeglądarce). */
(() => {
  let planName = null; try { planName = localStorage.getItem('kartkiPlan'); } catch (e) {}
  if (planName !== 'standard' || new URLSearchParams(location.search).has('preview')) return;
  const IDS = ['linkBtn', 'share', 'shareGo', 'shareBtn', 'shareTop'];
  const box = document.createElement('div');
  box.id = 'planWall';
  box.innerHTML = '<div class="pw"><b>Udostępnianie jest w Premium ✨</b><p>W planie Standard gry i kartki są tylko dla Ciebie. ' +
    'Premium: 9,99 zł za pierwszy miesiąc, potem 19,99 zł / mies. Anulujesz w każdej chwili.</p><button type="button">OK</button></div>';
  const st = document.createElement('style');
  st.textContent = '#planWall{position:fixed;inset:0;z-index:50;display:none;align-items:center;justify-content:center;background:rgba(15,30,70,.55);padding:16px}' +
    '#planWall.on{display:flex}#planWall .pw{max-width:420px;background:#FFF6D6;color:#26397E;border-radius:26px;padding:22px 22px 18px;text-align:center;' +
    'font:600 17px/1.4 Kartki,system-ui,sans-serif;box-shadow:0 20px 50px rgba(0,0,30,.35)}#planWall b{display:block;font-size:22px;margin-bottom:6px}' +
    '#planWall button{margin-top:10px;border:0;border-radius:999px;padding:12px 30px 9px;font:800 18px/1 Kartki,system-ui,sans-serif;color:#fff;background:#D8342B;cursor:pointer}';
  const add = () => { document.head.appendChild(st); document.body.appendChild(box); };
  document.body ? add() : addEventListener('DOMContentLoaded', add);
  box.addEventListener('click', e => { if (e.target === box || e.target.tagName === 'BUTTON') box.classList.remove('on'); });
  addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('button'); if (!b || !IDS.includes(b.id)) return;
    e.preventDefault(); e.stopImmediatePropagation(); box.classList.add('on');
  }, true);
})();


/* Oznaczenie AI (AI Act, przejrzystość): mały, półprzezroczysty, pionowy napis w prawym górnym rogu każdej gry i kartki. */
(() => {
  if (new URLSearchParams(location.search).has('preview')) return;   // miniatury i podglądy w kafelkach – bez napisu
  const st = document.createElement('style');
  st.textContent = "@font-face{font-family:PoppinsAI;font-weight:300;src:url(/game/fonts/Poppins-Light.ttf) format('truetype')}" +
    '#aiMark{position:fixed;z-index:30;right:max(6px,env(safe-area-inset-right));top:max(70px,calc(env(safe-area-inset-top) + 64px));writing-mode:vertical-rl;' +
    "font:300 8px/1 PoppinsAI,'Helvetica Neue',system-ui,sans-serif;letter-spacing:.3em;text-transform:uppercase;color:rgba(255,255,255,.62);" +
    'text-shadow:0 0 3px rgba(20,30,60,.45);pointer-events:none;user-select:none;-webkit-user-select:none}' +
    '@media (min-width:900px){#aiMark{font-size:9px}}';
  const d = document.createElement('div'); d.id = 'aiMark'; d.textContent = 'Stworzone z pomocą AI'; d.setAttribute('aria-label', 'Treść stworzona z pomocą sztucznej inteligencji');
  const add = () => { document.head.appendChild(st); document.body.appendChild(d); };
  document.body ? add() : addEventListener('DOMContentLoaded', add);
})();

/* Przycisk „udostępnij” obok domku (w każdej grze; kartka pop-up ma własny duży przycisk) */
(() => {
  if (new URLSearchParams(location.search).has('preview')) return;
  const go = () => {
    if (/\/popup\//.test(location.pathname)) return;                     // kartka pop-up ma własny duży przycisk „Udostępnij” u góry
    const st = document.createElement('style');
    st.textContent = '#shareTop{position:fixed;z-index:7;width:46px;height:46px;border-radius:50%;border:0;display:grid;place-items:center;background:rgba(255,255,255,.92);color:#26397E;' +
      'box-shadow:0 6px 16px -4px rgba(38,57,126,.45);cursor:pointer;transition:transform .15s;padding:0}#shareTop:hover{transform:scale(1.08)}#shareTop svg{width:22px;height:22px}' +
      'html.portrait-phone #shareTop{display:none}#shareTop.ok::after{content:"Skopiowano ✓";position:absolute;left:54px;white-space:nowrap;background:#26397E;color:#fff;font:700 13px/1 system-ui;padding:7px 10px;border-radius:999px}';
    const b = document.createElement('button'); b.id = 'shareTop'; b.type = 'button'; b.title = 'Udostępnij'; b.setAttribute('aria-label', 'Udostępnij');
    b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 15V4"/><path d="M7.5 8.5 12 4l4.5 4.5"/><path d="M5 13v6h14v-6"/></svg>';
    document.head.appendChild(st); document.body.appendChild(b);
    const place = () => { const h = document.getElementById('homeBtn'), r = h ? h.getBoundingClientRect() : null;
      b.style.top = (r ? r.bottom + 6 : 10) + 'px'; b.style.left = (r ? r.left + (r.width - 46) / 2 : 10) + 'px'; };   // pod chmurką
    place(); setTimeout(place, 300); addEventListener('resize', place);
    const li = document.querySelector('#homeBtn img'); if (li) li.addEventListener('load', place);   // logo wczytane – przycisk obok niego
    b.addEventListener('click', async e => { e.stopPropagation();
      const u = new URL(location.href); u.searchParams.delete('made'); const url = u.toString();
      try { if (navigator.share) await navigator.share({ title: document.title, url }); else { await navigator.clipboard.writeText(url); b.classList.add('ok'); setTimeout(() => b.classList.remove('ok'), 1600); } } catch (x) {}
    });
  };
  document.body ? go() : addEventListener('DOMContentLoaded', go);
})();

/* Przycisk muzyki w prawym dolnym rogu każdej gry: wycisza muzykę i efekty (pamięta wybór, ten sam co na stronie głównej) */
(() => {
  if (new URLSearchParams(location.search).has('preview')) return;
  let off = false; try { off = localStorage.getItem('kartkiMusic') === 'off'; } catch (e) {}
  const media = new Set(), ctxs = new Set();
  const play0 = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function(){ media.add(this); this.muted = off; return play0.apply(this, arguments); };   // każde audio z gry
  const AC0 = window.AudioContext || window.webkitAudioContext;
  if (AC0){ const Wrapped = function(...a){ const c = new AC0(...a); ctxs.add(c); if (off) c.suspend().catch(() => {}); return c; };
    Wrapped.prototype = AC0.prototype; window.AudioContext = Wrapped; if (window.webkitAudioContext) window.webkitAudioContext = Wrapped;
    const res0 = AC0.prototype.resume; AC0.prototype.resume = function(){ ctxs.add(this); return off ? Promise.resolve() : res0.apply(this, arguments); }; }
  const apply = () => { media.forEach(m => m.muted = off); ctxs.forEach(c => { try { off ? c.suspend() : c.resume(); } catch (e) {} }); };
  const go = () => {
    const own = document.getElementById('musicBtn') || document.getElementById('mute');   // gra ma własny przycisk muzyki – tylko przenosimy go w róg
    if (own){ Object.assign(own.style, { position: 'fixed', right: '14px', bottom: '14px', top: 'auto', left: 'auto' }); return; }
    const st = document.createElement('style');
    st.textContent = '#sndBtn{position:fixed;z-index:7;right:max(14px,env(safe-area-inset-right));bottom:max(14px,env(safe-area-inset-bottom));width:46px;height:46px;border-radius:50%;border:0;' +
      'display:grid;place-items:center;background:rgba(255,255,255,.92);color:#26397E;box-shadow:0 6px 16px -4px rgba(38,57,126,.45);cursor:pointer;padding:0}' +
      '#sndBtn svg{width:22px;height:22px}#sndBtn.off .on,#sndBtn:not(.off) .of{display:none}' +
      '@media (pointer:coarse){#sndBtn{bottom:auto;top:max(12px,env(safe-area-inset-top));right:max(12px,env(safe-area-inset-right))}}';   // telefon: dół zajmują przyciski sterowania
    const b = document.createElement('button'); b.id = 'sndBtn'; b.type = 'button'; b.setAttribute('aria-label', 'Muzyka i dźwięki');
    b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/><path class="of" d="M3 3l18 18"/></svg>';
    b.classList.toggle('off', off);
    b.addEventListener('pointerdown', e => e.stopPropagation());
    b.addEventListener('click', e => { e.stopPropagation(); off = !off; b.classList.toggle('off', off); try { localStorage.setItem('kartkiMusic', off ? 'off' : 'on'); } catch (x) {} apply(); });
    document.head.appendChild(st); document.body.appendChild(b);
  };
  document.body ? go() : addEventListener('DOMContentLoaded', go);
})();

/* „To ja i nie zgadzam się” – osoba z postaci może zgłosić sprzeciw z każdej gry/kartki (zgłoszenie trafia do nas, usuwamy postać) */
(() => {
  if (new URLSearchParams(location.search).has('preview')) return;
  const go = () => {
    const st = document.createElement('style');
    st.textContent = '#objLink{position:fixed;z-index:7;left:50%;transform:translateX(-50%);bottom:max(6px,env(safe-area-inset-bottom));background:none;border:0;padding:4px 6px;cursor:pointer;' +
      "font:500 11px/1 PoppinsAI,'Helvetica Neue',system-ui,sans-serif;color:rgba(255,255,255,.75);text-decoration:underline;text-shadow:0 0 3px rgba(20,30,60,.6)}" +
      '#objBox{position:fixed;inset:0;z-index:80;display:none;align-items:center;justify-content:center;background:rgba(10,24,60,.6);padding:14px}#objBox.on{display:flex}' +
      '#objBox .b{background:#FFF6D6;color:#26397E;border-radius:22px;max-width:420px;width:100%;padding:18px 20px;font:500 15px/1.4 system-ui,sans-serif;box-shadow:0 20px 50px rgba(0,0,30,.4)}' +
      '#objBox h3{margin:0 0 6px;font-size:20px;color:#D8342B}#objBox textarea,#objBox input{width:100%;box-sizing:border-box;margin:6px 0;padding:9px 12px;border-radius:12px;border:2px solid rgba(38,57,126,.2);font:inherit}' +
      '#objBox .r{display:flex;gap:10px;justify-content:flex-end;margin-top:8px}#objBox button{border:0;border-radius:999px;padding:10px 18px;font:700 15px system-ui;cursor:pointer}' +
      '#objBox .s{background:#D8342B;color:#fff}#objBox .c{background:rgba(38,57,126,.1);color:#26397E}';
    const l = document.createElement('button'); l.id = 'objLink'; l.type = 'button'; l.textContent = 'To ja i nie zgadzam się';
    const box = document.createElement('div'); box.id = 'objBox';
    box.innerHTML = '<div class="b"><h3>To ja i nie zgadzam się</h3><p>Jeśli to Twoja postać i nie zgadzasz się na nią, napisz – usuniemy ją razem ze wszystkimi grami i kartkami w ciągu 48 godzin.</p>' +
      '<input id="objContact" type="text" maxlength="200" placeholder="Twój e-mail lub telefon (żeby dać znać, że usunęliśmy)"><textarea id="objText" rows="3" maxlength="1000" placeholder="Imię na postaci / co chcesz usunąć (nieobowiązkowo)"></textarea>' +
      '<div class="r"><button type="button" class="c">Anuluj</button><button type="button" class="s">Wyślij zgłoszenie</button></div></div>';
    document.head.appendChild(st); document.body.append(l, box);
    const stop = e => e.stopPropagation();
    [l, box].forEach(el => { el.addEventListener('pointerdown', stop); el.addEventListener('keydown', stop); });
    l.onclick = e => { e.stopPropagation(); box.classList.add('on'); };
    box.querySelector('.c').onclick = () => box.classList.remove('on');
    box.addEventListener('click', e => { if (e.target === box) box.classList.remove('on'); });
    box.querySelector('.s').onclick = async () => {
      const q = new URLSearchParams(location.search);
      try { await fetch('/api/objection', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ page: location.pathname + location.search, card: q.get('card') || '', contact: box.querySelector('#objContact').value, text: box.querySelector('#objText').value }) }); } catch (x) {}
      box.querySelector('.b').innerHTML = '<h3>Dziękujemy</h3><p>Zgłoszenie dotarło. Usuniemy postać w ciągu 48 godzin.</p><div class="r"><button type="button" class="c">Zamknij</button></div>';
      box.querySelector('.c').onclick = () => box.classList.remove('on');
    };
  };
  document.body ? go() : addEventListener('DOMContentLoaded', go);
})();
