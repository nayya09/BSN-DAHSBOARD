const $ = s => document.querySelector(s);
const num = n => Number(n || 0).toLocaleString('id-ID');
const rp = n => 'Rp ' + num(n);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const NAVY = '#0A2A4A', TEAL = '#0E9488', GOLD = '#C9A227', RED = '#C2410C', SLATE = '#6B7C93';
const STATUS_COLOR = {'VALID': TEAL, 'INVALID': RED, 'DUPLICATE': GOLD, 'OUT OF PERIOD': SLATE,
  'CIF NOT ELIGIBLE': '#5B7FA6', 'PRIORITY NOT ELIGIBLE': '#8E6FB5', 'CEK CLUSTER': '#B0B8C4'};
let charts = {};

/* ---------- upload ---------- */
const fileInput = $('#file'), msg = $('#msg'), drop = $('#drop');
if (fileInput && drop) {
  fileInput.addEventListener('change', () => fileInput.files[0] && send(fileInput.files[0]));
  ['dragover', 'dragenter'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove('drag'); }));
  drop.addEventListener('drop', ev => ev.dataTransfer.files[0] && send(ev.dataTransfer.files[0]));
}
loadCurrentData();

async function send(file) {
  setMsg('Memproses ' + file.name + ' ...', '');
  const fd = new FormData(); fd.append('file', file);
  try {
    const res = await fetch('/api/aktivasi/process', {method: 'POST', body: fd});
    const data = await res.json();
    if (!res.ok) return setMsg(data.error || 'Gagal memproses file.', 'err');
    setMsg(file.name + ' berhasil diproses (' + num(data.kpi.total_respons) + ' respons).', 'ok');
    render(data);
  } catch (e) { setMsg('Tidak bisa terhubung ke server. Pastikan app.py sedang berjalan.', 'err'); }
}
function setMsg(t, c) { msg.textContent = t; msg.className = 'msg ' + c; }
async function loadCurrentData() {
  const status = $('#dataStatus');
  try {
    const res = await fetch('/api/aktivasi/current');
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Data tersimpan gagal dimuat.');
    if (data.available) {
      render(data.payload);
      status.textContent = 'Menampilkan data aktivasi terakhir yang tersimpan di server.';
    } else {
      status.textContent = 'Belum ada data aktivasi tersimpan. Minta admin mengunggah data.';
    }
  } catch (e) {
    status.textContent = e.message || 'Data aktivasi tersimpan gagal dimuat.';
    status.classList.add('warn');
  }
  status.hidden = false;
}

/* ---------- render ---------- */
function render(d) {
  const k = d.kpi;
  $('#dataStatus').hidden = true;
  $('#result').hidden = false;
  if ($('#btnExport')) $('#btnExport').hidden = false;
  $('#kReward').textContent = rp(k.reward);
  $('#kEligible').textContent = num(k.peserta_eligible);
  $('#kPeserta').textContent = num(k.peserta);
  $('#kPer').textContent = num(k.reward_per_cif);
  const items = [
    ['Total respons', k.total_respons, ''], ['CIF cocok', k.cif_cocok, ''],
    ['Aktivasi valid', k.valid, 'good'], ['Invalid', k.invalid, 'bad'],
    ['Duplicate', k.duplicate, 'warn'], ['Out of period', k.out_of_period, 'warn'],
    ['CIF tidak eligible', k.cif_not_eligible, 'bad'], ['Prioritas tidak eligible', k.priority_not_eligible, 'bad'],
  ];
  $('#kpis').innerHTML = items.map(([l, v, c]) => `<div class="kpi ${c}"><b>${num(v)}</b><span>${l}</span></div>`).join('');
  const m = d.mapping;
  $('#mapNote').textContent = 'Kolom form yang terbaca: ' + Object.entries(m).map(([f, c]) => f + ' = "' + c + '"').join(', ') + '.';
  const tk = d.cabang_tak_dikenal || [];
  $('#clusterWarn').hidden = !tk.length;
  if (tk.length) $('#clusterWarn').innerHTML = 'Cabang di form yang belum ada di master (cluster tidak diketahui): <b>' + tk.map(esc).join(', ') + '</b>. CIF prioritas selain K5 dari cabang ini ditandai CEK CLUSTER. Tambahkan ke <code>data/master_cabang.csv</code> bila perlu.';
  drawCharts(d.charts);
  tTop.setRows(d.top); tPegawai.setRows(d.pegawai); tCabang.setRows(d.cabang); tDetail.setRows(d.detail);
}

function chart(id, cfg) { if (charts[id]) charts[id].destroy(); charts[id] = new Chart($('#' + id), cfg); }
function drawCharts(c) {
  Chart.defaults.font.family = '"Plus Jakarta Sans", system-ui, sans-serif';
  const sl = Object.keys(c.status);
  chart('cStatus', {type: 'doughnut', data: {labels: sl, datasets: [{data: sl.map(s => c.status[s]), backgroundColor: sl.map(s => STATUS_COLOR[s] || SLATE), borderWidth: 2}]},
    options: {maintainAspectRatio: false, cutout: '62%', plugins: {legend: {position: 'right'}}}});
  const cl = Object.keys(c.cluster).sort();
  chart('cCluster', {type: 'bar', data: {labels: cl.map(x => x === '-' ? 'Belum ada cluster' : 'Cluster ' + x), datasets: [{label: 'Aktivasi valid', data: cl.map(x => c.cluster[x]), backgroundColor: TEAL, borderRadius: 4}]},
    options: {maintainAspectRatio: false, plugins: {legend: {display: false}}, scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
  const pl = [1,2,3,4,5,6,7,8,9];
  chart('cPrio', {type: 'bar', data: {labels: pl.map(p => 'K' + p), datasets: [
    {label: 'Valid', data: pl.map(p => c.prioritas.valid[p] || 0), backgroundColor: TEAL, borderRadius: 4},
    {label: 'Total cocok', data: pl.map(p => c.prioritas.total[p] || 0), backgroundColor: '#C8D3E1', borderRadius: 4}]},
    options: {maintainAspectRatio: false, scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
  chart('cCabang', {type: 'bar', data: {labels: c.top_cabang.map(x => x.cabang), datasets: [{label: 'Aktivasi valid', data: c.top_cabang.map(x => x.aktivasi_valid), backgroundColor: NAVY, borderRadius: 4}]},
    options: {indexAxis: 'y', maintainAspectRatio: false, plugins: {legend: {display: false}}, scales: {x: {beginAtZero: true, ticks: {precision: 0}}}}});
}

/* ---------- tabel (cari, filter, halaman) ---------- */
function chip(s) { const cls = ['VALID', 'INVALID', 'DUPLICATE'].includes(s) ? s : s === 'OUT OF PERIOD' ? 'OUTOFPERIOD' : 'other'; return `<span class="chip ${cls}">${esc(s)}</span>`; }
function ach(v) { if (v == null) return '<span class="muted">–</span>'; const w = Math.min(v, 100); return `<div class="bar ${v < 80 ? 'low' : ''}"><i style="width:${w * .6}px"></i>${v}%</div>`; }
function yesno(v) { return v ? '<span class="chip VALID">Eligible</span>' : '<span class="chip OUTOFPERIOD">Belum</span>'; }

function makeTable(host, cols, opts = {}) {
  const el = $(host); const size = opts.size || 15;
  let rows = [], page = 0, q = '', f = {};
  const filters = opts.filters || [];
  el.innerHTML = `<div class="tools">${opts.search === false ? '' : '<input type="search" placeholder="Cari..." aria-label="Cari">'}${filters.map(k => `<select data-f="${k}" aria-label="${k}"></select>`).join('')}</div><div class="tscroll"></div><div class="pager"></div>`;
  const body = el.querySelector('.tscroll'), pager = el.querySelector('.pager');
  const input = el.querySelector('input');
  if (input) input.addEventListener('input', e => { q = e.target.value.toLowerCase(); page = 0; draw(); });
  el.querySelectorAll('select').forEach(s => s.addEventListener('change', e => { f[s.dataset.f] = e.target.value; page = 0; draw(); }));
  function draw() {
    const list = rows.filter(r => (!q || JSON.stringify(Object.values(r)).toLowerCase().includes(q)) && filters.every(k => !f[k] || String(r[k]) === f[k]));
    const pages = Math.max(1, Math.ceil(list.length / size)); page = Math.min(page, pages - 1);
    const view = list.slice(page * size, page * size + size);
    body.innerHTML = `<table><thead><tr>${cols.map(c => `<th class="${c.num ? 'num' : ''}">${c.l}</th>`).join('')}</tr></thead><tbody>` +
      (view.length ? view.map(r => `<tr>${cols.map(c => `<td class="${c.num ? 'num' : ''}">${c.f ? c.f(r[c.k], r) : esc(r[c.k] ?? '')}</td>`).join('')}</tr>`).join('') :
        `<tr><td colspan="${cols.length}" class="muted">Tidak ada data yang cocok.</td></tr>`) + '</tbody></table>';
    pager.innerHTML = `<span>${num(list.length)} baris</span><span><button ${page === 0 ? 'disabled' : ''} data-p="-1">Sebelumnya</button> Hal ${page + 1} / ${pages} <button ${page >= pages - 1 ? 'disabled' : ''} data-p="1">Berikutnya</button></span>`;
    pager.querySelectorAll('button').forEach(b => b.onclick = () => { page += +b.dataset.p; draw(); });
  }
  return {setRows(r) { rows = r; page = 0;
    el.querySelectorAll('select').forEach(s => { const k = s.dataset.f; const vals = [...new Set(r.map(x => x[k]))].filter(v => v !== '' && v != null).sort();
      s.innerHTML = `<option value="">Semua ${k}</option>` + vals.map(v => `<option>${esc(v)}</option>`).join(''); f[k] = ''; });
    draw(); }};
}
const tTop = makeTable('#tTop', [
  {k: 'cabang', l: 'Cabang'}, {k: 'cluster', l: 'Cluster'}, {k: 'pegawai', l: 'Pegawai teratas'},
  {k: 'nip', l: 'NIP'}, {k: 'aktivasi_valid', l: 'Aktivasi valid', num: 1}], {search: false, size: 10});
const tPegawai = makeTable('#tPegawai', [
  {k: 'nip', l: 'NIP'}, {k: 'pegawai', l: 'Nama pegawai'}, {k: 'jabatan', l: 'Jabatan'}, {k: 'cabang', l: 'Cabang'}, {k: 'cluster', l: 'Cluster'},
  {k: 'target_individu', l: 'Target individu', num: 1, f: v => v == null ? '–' : num(v)},
  {k: 'total_input', l: 'Total input', num: 1}, {k: 'aktivasi_valid', l: 'Aktivasi valid', num: 1},
  {k: 'achievement', l: 'Achievement', f: ach}, {k: 'eligible', l: 'Status', f: yesno},
  {k: 'reward', l: 'Estimasi reward', num: 1, f: rp}], {filters: ['cluster', 'cabang']});
const tCabang = makeTable('#tCabang', [
  {k: 'kode_cabang', l: 'Kode'}, {k: 'cabang', l: 'Cabang'}, {k: 'cluster', l: 'Cluster'},
  {k: 'total_target', l: 'Total target (master)', num: 1, f: v => v == null ? '–' : num(v)},
  {k: 'total_input', l: 'Total input', num: 1}, {k: 'aktivasi_valid', l: 'Aktivasi valid', num: 1},
  {k: 'duplicate', l: 'Duplicate', num: 1}, {k: 'invalid', l: 'Invalid', num: 1}, {k: 'out_of_period', l: 'Out of period', num: 1},
  {k: 'target_individu', l: 'Target individu', num: 1, f: v => v == null ? '–' : num(v)},
  ...[1,2,3,4,5,6,7].map(i => ({k: 'k' + i, l: 'K' + i, num: 1, f: v => v == null ? '–' : num(v)})),
  {k: 'achievement', l: 'Achievement', f: ach}, {k: 'reward', l: 'Estimasi reward', num: 1, f: rp}], {filters: ['cluster']});
const tDetail = makeTable('#tDetail', [
  {k: 'timestamp', l: 'Waktu isi'}, {k: 'pegawai', l: 'Pegawai'}, {k: 'cabang', l: 'Cabang'}, {k: 'cif_form', l: 'CIF di form'},
  {k: 'cif', l: 'CIF terbaca'}, {k: 'nama_nasabah', l: 'Nasabah'}, {k: 'tgl_buka_cif', l: 'Buka CIF'},
  {k: 'prioritas', l: 'Prioritas', num: 1, f: v => v ? 'K' + v : '–'}, {k: 'status', l: 'Status', f: chip}, {k: 'alasan', l: 'Alasan'}],
  {filters: ['status', 'cluster'], size: 20});

/* ---------- tab ---------- */
document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === t));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === 'pane-' + t.dataset.tab));
}));
