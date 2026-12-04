/* Wspólne dla stron konkursu: zapisany uczestnik (w tej przeglądarce), link do gry, ranking */
window.K = (() => {
  const KEY = 'vectraKonkurs';
  const player = () => { try { const p = JSON.parse(localStorage.getItem(KEY) || 'null'); return p && p.pid ? p : null; } catch (e) { return null; } };
  const save = v => { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) {} };
  const gameUrl = card => card ? `game.html?card=${encodeURIComponent(card)}` : 'game.html';
  const plural = n => n === 1 ? 'gracz' : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? 'graczy' : 'graczy';
  function ranking(list, total){
    const me = player();
    fetch('/api/top' + (me ? '?pid=' + encodeURIComponent(me.pid) : '')).then(r => r.json()).then(d => {
      list.innerHTML = '';
      if (total) total.textContent = d.total ? `${d.total} ${plural(d.total)}` : '';
      const rows = d.top.slice();
      if (d.me && !rows.some(r => r.pid === d.me.pid)) rows.push(d.me);
      if (!rows.length){ list.innerHTML = '<li class="empty">Na razie pusto – zagraj pierwszy!</li>'; return; }
      for (const r of rows){
        const li = document.createElement('li'); if (me && r.pid === me.pid) li.className = 'me';
        const b = document.createElement('b'); b.textContent = r.rank;
        const im = document.createElement('img'); im.src = r.avatar; im.alt = '';
        const n = document.createElement('span'); n.textContent = r.name;
        const s = document.createElement('i'); s.textContent = r.score;
        li.append(b, im, n, s); list.append(li);
      }
    }).catch(() => { list.innerHTML = '<li class="empty">Ranking jest teraz niedostępny.</li>'; });
  }
  return { player, save, gameUrl, ranking };
})();
