(function(){
  const qs = new URLSearchParams(location.search);
  const room = (qs.get('room') || '').trim(); // e.g., "F1" or "F7 (PC)"
  const dayParam = (qs.get('day') || 'today').trim();
  const refreshMs = Number(qs.get('refresh_ms') || 30000);

  const title = document.getElementById('title');
  const subtitle = document.getElementById('subtitle');
  const roomNameEl = document.getElementById('roomname');
  const clockEl = document.getElementById('clock');
  const dateEl = document.getElementById('date');
  const listEl = document.getElementById('list');
  const nowCard = document.getElementById('nowCard');
  const footleft = document.getElementById('footleft');
  const footright = document.getElementById('footright');
let lastHash = '';
const mainEl = document.querySelector('.main');
function hashStr(s){
  // простой djb2 xor — достаточно для сравнения
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h) ^ s.charCodeAt(i);
  return (h >>> 0).toString(16);
}
  function pad2(n){ return String(n).padStart(2,'0'); }
  function min(t){ try{ const [h,m]=String(t).split(':').map(Number); return h*60+m;}catch(e){return 99999;} }
  function fmtDate(d){ return d.toLocaleDateString('sk-SK',{weekday:'long', day:'2-digit', month:'2-digit', year:'numeric'}); }

  function tick(){
    const now = new Date();
    clockEl.textContent = `${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
    dateEl.textContent = fmtDate(now);
  }
  tick(); setInterval(tick, 1000);

  function setHeader(){
    title.textContent = `Rozvrh na dnes — miestnosť ${room || '???'}`;
    subtitle.textContent = (dayParam === 'today') ? 'Dnes' : dayParam;
    if (roomNameEl) roomNameEl.textContent = room || '???';
  }
  setHeader();

  async function load(){
    if(!room){
      nowCard.innerHTML = `<div class="help">V URL nie je zadaná miestnosť. Príklad: <code>?room=F1&day=today</code></div>`;
      return;
    }
    try{
      const url = new URL(location.origin + '/api/room_day');
      url.searchParams.set('room', room);
      if(dayParam) url.searchParams.set('day_param', dayParam);
      const r = await fetch(url.toString());
      if(!r.ok){ throw new Error('HTTP '+r.status); }
      const {items, day} = await r.json();
      render(items, day);
    }catch(e){
      nowCard.innerHTML = `<div class="help">Chyba načítania údajov</div>`;
    }
  }

function render(items, day){
  listEl.innerHTML = '';
  nowCard.innerHTML = '';

  const now = new Date();
  const nowM = now.getHours()*60+now.getMinutes();

  // текущая пара
  let current = null;
  for (const it of items){
    const startM = (()=>{ const [h,m]=String(it.Start).split(':').map(Number); return h*60+m; })();
    const endM   = (()=>{ const [h,m]=String(it.End).split(':').map(Number);   return h*60+m; })();
    if (nowM >= startM && nowM < endM) { current = it; break; }
  }

  if (current){
    const metaText = current.Room ? `Miestnosť ${current.Room}` : '';
    nowCard.innerHTML = `
      <div class="nowtop">
        <span class="badge badge--accent">${current.Start}–${current.End}</span>
        <div class="course">${current.Course || ''} <span class="notes">${current.Notes || ''}</span></div>
        <span class="badge">${current.Teacher || '—'}</span>
      </div>
      <div class="meta">${metaText}</div>
    `;
    // лёгкая «появляшка» карточки
    nowCard.classList.add('pop');
    setTimeout(()=> nowCard.classList.remove('pop'), 280);
  } else {
    nowCard.innerHTML = `<div class="help">Teraz neprebieha žiadna hodina</div>`;
  }

  // список занятий (плавное появление)
  items.forEach((it, idx) => {
    const row = document.createElement('div');
    row.className = 'row enter'; // << анимация входа

    // подсветка текущего слота
    const startM = (()=>{ const [h,m]=String(it.Start).split(':').map(Number); return h*60+m; })();
    const endM   = (()=>{ const [h,m]=String(it.End).split(':').map(Number);   return h*60+m; })();
    if (nowM >= startM && nowM < endM) row.classList.add('now');
    else if (nowM >= endM)            row.classList.add('past');

    row.innerHTML = `
      <div class="badge">${it.Start || ''}</div>
      <div class="badge">${it.End || ''}</div>
      <div><div class="course">${it.Course || ''} <span class="notes">${it.Notes || ''}</span></div></div>
      <div class="badge">${it.Teacher || '—'}</div>
    `;

    listEl.appendChild(row);
    // снимем класс enter после показа, чтобы при следующем обновлении снова анимировалось
    setTimeout(()=> row.classList.remove('enter'), 450 + idx*10);
  });

  footleft.textContent  = `Počet predmetov: ${items.length} · Deň: ${day}`;
  //footright.textContent = `Obnovovanie každých ${Math.round(refreshMs/1000)} s`;
  // короткая вспышка «обновлено»
  footright.classList.add('flash');
  setTimeout(()=> footright.classList.remove('flash'), 600);
}


  load();
  setInterval(load, refreshMs);
})();
