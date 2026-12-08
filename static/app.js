const CX0 = MAP_W / 2, CY0 = MAP_H / 2;
const WHEEL_ZOOM = 2.0;
const S = { kom: KOM_DEFAULT, met: 'produksi', thn: TAHUN_DEFAULT, mode: 'both', zoom: 1, cx: CX0, cy: CY0, sel: '', anim: false };
let GEO = [], DATA = null, busy = false, dirty = false;
const img = document.getElementById('map'), tip = document.getElementById('tip');
const numberFormat = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 });
const komSelect = document.getElementById('kom'), yearSelect = document.getElementById('thn');

const qs = (t = 0) => new URLSearchParams({ kom: S.kom, met: S.met, thn: S.thn, mode: S.mode,
  zoom: S.zoom.toFixed(3), cx: S.cx.toFixed(2), cy: S.cy.toFixed(2), sel: S.sel, t: t.toFixed(3) });

function draw() {
  if (busy) { dirty = true; return; }
  busy = true;
  img.src = '/render.png?' + qs(S.anim ? (performance.now() / 1000 * 0.6) % 1 : 0);
}
img.onload = () => { busy = false; if (S.anim || dirty) { dirty = false; setTimeout(draw, 40); } };
img.onerror = () => { busy = false; };

function setText(id, value) { document.getElementById(id).textContent = value; }
function showInfo() {
  if (!DATA) return;
  const entries = Object.entries(DATA.values);
  const ranked = entries.slice().sort((a, b) => a[1].rank - b[1].rank);
  const total = entries.reduce((sum, [, value]) => sum + value.value, 0);
  const average = entries.length ? total / entries.length : 0;
  const best = ranked[0];
  const unit = best ? best[1].text.replace(/^[\d.,\s]+/, '') : 'ton';

  setText('total-value', `${numberFormat.format(total)} ${unit}`);
  setText('average-value', `${numberFormat.format(average)} ${unit}`);
  setText('highest-name', best ? best[0] : '—');
  setText('highest-value', best ? best[1].text : 'Data tidak tersedia');
  setText('district-count', `${entries.length}`);
  setText('metric-context', `${komSelect.selectedOptions[0].text} · Tahun ${S.thn}`);
  setText('insight-period', `${komSelect.selectedOptions[0].text} · ${S.thn}`);

  renderTopList(ranked.slice(0, 5), best ? best[1].value : 0);
  renderDistribution(entries);

  const selected = S.sel && DATA.values[S.sel] ? DATA.values[S.sel] : null;
  setText('selected-name', selected ? S.sel : 'Pilih wilayah pada peta');
  setText('selected-description', selected
    ? `Produksi ${komSelect.selectedOptions[0].text.toLowerCase()} pada tahun ${S.thn}.`
    : 'Klik salah satu kecamatan untuk melihat angka produksi, peringkat, dan kelasnya.');
  setText('selected-value', selected ? selected.text : '—');
  setText('selected-rank', selected ? `${selected.rank} / ${DATA.n}` : '—');
  setText('selected-class', selected ? `${selected.kelas} / 5` : '—');
}

function renderTopList(ranked, maxValue) {
  const list = document.getElementById('top-list');
  list.replaceChildren();
  for (const [name, value] of ranked) {
    const row = document.createElement('div');
    row.className = 'top-row';
    const rank = document.createElement('span');
    rank.className = 'top-rank';
    rank.textContent = String(value.rank).padStart(2, '0');
    const label = document.createElement('span');
    label.className = 'top-name';
    label.textContent = name;
    const track = document.createElement('span');
    track.className = 'bar-track';
    const fill = document.createElement('span');
    fill.className = 'bar-fill';
    fill.style.display = 'block';
    fill.style.width = `${maxValue ? Math.max(3, value.value / maxValue * 100) : 0}%`;
    track.append(fill);
    const amount = document.createElement('span');
    amount.className = 'top-value';
    amount.textContent = value.text;
    row.append(rank, label, track, amount);
    list.append(row);
  }
}

function renderDistribution(entries) {
  const counts = [0, 0, 0, 0, 0];
  for (const [, value] of entries) counts[value.kelas - 1]++;
  const maxCount = Math.max(1, ...counts);
  const container = document.getElementById('class-distribution');
  container.replaceChildren();
  counts.forEach((count, index) => {
    const row = document.createElement('div');
    row.className = 'class-row';
    const label = document.createElement('span');
    label.className = 'class-label';
    label.textContent = `Kelas ${index + 1}`;
    const track = document.createElement('span');
    track.className = 'class-track';
    const fill = document.createElement('span');
    fill.className = 'class-fill';
    fill.style.display = 'block';
    fill.style.width = `${count / maxCount * 100}%`;
    track.append(fill);
    const amount = document.createElement('span');
    amount.className = 'class-count';
    amount.textContent = String(count);
    row.append(label, track, amount);
    container.append(row);
  });
}

function loadState() {
  fetch('/api/state?' + qs())
    .then(response => {
      if (!response.ok) throw new Error(`Permintaan data gagal (${response.status}).`);
      return response.json();
    })
    .then(data => { DATA = data; showInfo(); })
    .catch(error => {
      setText('total-value', 'Tidak tersedia');
      setText('average-value', 'Tidak tersedia');
      setText('highest-name', 'Tidak tersedia');
      setText('highest-value', error.message);
      setText('selected-description', 'Data ringkasan tidak dapat dimuat. Muat ulang halaman untuk mencoba kembali.');
      document.getElementById('top-list').textContent = 'Data tidak dapat dimuat.';
    });
}
function refresh() { loadState(); draw(); }

// Koordinat layar (piksel gambar) <-> koordinat peta.
const scale = () => img.naturalWidth ? img.naturalWidth / img.getBoundingClientRect().width : 1000 / img.getBoundingClientRect().width;
function toImg(e) { const r = img.getBoundingClientRect(), k = scale(); return [(e.clientX - r.left) * k, (e.clientY - r.top) * k]; }
const toMap = (px, py) => [(px - CX0) / S.zoom + S.cx, (py - CY0) / S.zoom + S.cy];

function inside(x, y, rings) {
  let c = false;
  for (const r of rings) for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [xi, yi] = r[i], [xj, yj] = r[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi) c = !c;
  }
  return c;
}
const pick = (px, py) => { if (px > CX0 * 2) return null; const [mx, my] = toMap(px, py);
  const feature = GEO.find(k => inside(mx, my, k.rings)); return feature ? feature.nama : null; };

let drag = null;
img.addEventListener('pointerdown', e => { img.setPointerCapture(e.pointerId); drag = { x: e.clientX, y: e.clientY, moved: 0 }; img.style.cursor = 'grabbing'; });
img.addEventListener('pointermove', e => {
  const [px, py] = toImg(e);
  if (drag) {
    const k = scale(), dx = (e.clientX - drag.x) * k, dy = (e.clientY - drag.y) * k;
    drag.moved += Math.abs(dx) + Math.abs(dy);
    S.cx -= dx / S.zoom; S.cy -= dy / S.zoom; drag.x = e.clientX; drag.y = e.clientY;
    tip.style.display = 'none'; draw(); return;
  }
  const name = pick(px, py);
  if (name && DATA && DATA.values[name]) {
    const stageRect = img.parentElement.getBoundingClientRect();
    tip.textContent = `${name}: ${DATA.values[name].text}`;
    tip.style.left = `${e.clientX - stageRect.left + 12}px`;
    tip.style.top = `${e.clientY - stageRect.top + 12}px`;
    tip.style.display = 'block';
  } else tip.style.display = 'none';
});
img.addEventListener('pointerup', e => {
  img.style.cursor = 'grab';
  if (drag && drag.moved < 6) { const [px, py] = toImg(e); const name = pick(px, py); S.sel = (name && name !== S.sel) ? name : ''; refresh(); }
  drag = null;
});
img.addEventListener('pointerleave', () => { tip.style.display = 'none'; });
function zoomAt(f, px = CX0, py = CY0) {
  const [mx, my] = toMap(px, py);
  S.zoom = Math.max(0.8, Math.min(10, S.zoom * f));
  S.cx = mx - (px - CX0) / S.zoom; S.cy = my - (py - CY0) / S.zoom; draw();
}
img.addEventListener('wheel', e => { e.preventDefault(); const [px, py] = toImg(e); zoomAt(e.deltaY < 0 ? WHEEL_ZOOM : 1 / WHEEL_ZOOM, px, py); }, { passive: false });
document.getElementById('zin').onclick = () => zoomAt(1.4);
document.getElementById('zout').onclick = () => zoomAt(1 / 1.4);
document.getElementById('reset').onclick = () => { S.zoom = 1; S.cx = CX0; S.cy = CY0; S.sel = ''; refresh(); };
for (const id of ['kom', 'thn', 'mode']) document.getElementById(id).onchange = e => {
  S[id] = id === 'thn' ? +e.target.value : e.target.value; refresh();
};
document.getElementById('anim').onchange = e => { S.anim = e.target.checked; draw(); };
document.querySelectorAll('.side-nav .nav-link').forEach(link => link.addEventListener('click', () => {
  document.querySelectorAll('.side-nav .nav-link').forEach(item => item.classList.toggle('active', item === link));
}));

fetch('/api/geo')
  .then(response => {
    if (!response.ok) throw new Error(`Permintaan geometri peta gagal (${response.status}).`);
    return response.json();
  })
  .then(features => { GEO = features; })
  .catch(error => { setText('selected-description', error.message); });
refresh();
