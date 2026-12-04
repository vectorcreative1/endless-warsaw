/* Konkurs Vectra: wspólne dodatki do gry – powrót na stronę konkursu, oznaczenie AI, muzyka, sprzeciw osoby z postaci.
   (Wersja uproszczona względem kartek: bez planów, bez listy gier.) */
(() => {
  const q = new URLSearchParams(location.search);
  if (q.has('preview') || new URLSearchParams(location.search).has('demo') || q.has('postcard')) return;
  const st = document.createElement('style');
  st.textContent = '#homeBtn{position:fixed;z-index:7;top:max(12px,env(safe-area-inset-top));left:max(12px,env(safe-area-inset-left));' +
    'display:flex;align-items:center;gap:6px;padding:10px 16px 7px 12px;border-radius:999px;background:rgba(255,255,255,.92);color:#26397E;' +
    "font:800 16px/1 Kartki,system-ui,sans-serif;text-decoration:none;box-shadow:0 6px 16px -4px rgba(38,57,126,.45);transition:transform .15s}" +
    '#homeBtn:hover{transform:scale(1.05)}#homeBtn svg{width:18px;height:18px;margin-top:-3px}html.portrait-phone #homeBtn{display:none}';
  const a = document.createElement('a');
  a.id = 'homeBtn'; a.href = '/'; a.setAttribute('aria-label', 'Wróć na stronę konkursu');
  a.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Konkurs';
  const add = () => { document.head.appendChild(st); document.body.appendChild(a); };
  document.body ? add() : addEventListener('DOMContentLoaded', add);
})();

/* Oznaczenie AI (AI Act): tylko gdy gra ma postać narysowaną ze zdjęcia */
(() => {
  const q = new URLSearchParams(location.search);
  if (q.has('preview') || new URLSearchParams(location.search).has('demo') || q.has('postcard') || !q.get('card')) return;
  const st = document.createElement('style');
  st.textContent = "@font-face{font-family:PoppinsAI;font-weight:300;src:url(fonts/Poppins-Light.ttf) format('truetype')}" +
    '#aiMark{position:fixed;z-index:30;right:max(6px,env(safe-area-inset-right));top:max(70px,calc(env(safe-area-inset-top) + 64px));writing-mode:vertical-rl;' +
    "font:300 9px/1 PoppinsAI,'Helvetica Neue',system-ui,sans-serif;letter-spacing:.3em;text-transform:uppercase;color:rgba(255,255,255,.7);" +
    'text-shadow:0 0 3px rgba(20,30,60,.45);pointer-events:none;user-select:none;-webkit-user-select:none}';
  const d = document.createElement('div'); d.id = 'aiMark'; d.textContent = 'Stworzone z pomocą AI';
  const add = () => { document.head.appendChild(st); document.body.appendChild(d); };
  document.body ? add() : addEventListener('DOMContentLoaded', add);
})();

/* Przycisk muzyki w prawym dolnym rogu każdej gry: wycisza muzykę i efekty (pamięta wybór, ten sam co na stronie głównej) */
(() => {
  if (new URLSearchParams(location.search).has('preview') || new URLSearchParams(location.search).has('demo')) return;
  let off = false; try { off = localStorage.getItem('vectraMusic') === 'off'; } catch (e) {}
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
    b.addEventListener('click', e => { e.stopPropagation(); off = !off; b.classList.toggle('off', off); try { localStorage.setItem('vectraMusic', off ? 'off' : 'on'); } catch (x) {} apply(); });
    document.head.appendChild(st); document.body.appendChild(b);
  };
  document.body ? go() : addEventListener('DOMContentLoaded', go);
})();

/* „To ja i nie zgadzam się” – tylko w grze z postacią ze zdjęcia (?card=): osoba z postaci może zgłosić sprzeciw */
(() => {
  const qq = new URLSearchParams(location.search);
  if (qq.has('preview') || new URLSearchParams(location.search).has('demo') || qq.has('postcard') || !qq.get('card')) return;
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
