const $ = s => document.querySelector(s);
const num = n => Number(n || 0).toLocaleString('id-ID');
const rp = n => 'Rp ' + num(n);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const NAVY = '#0A2A4A', TEAL = '#0E9488', GOLD = '#C9A227';
let merchantChart;

const fileInput = $('#merchantFile');
const drop = $('#merchantDrop');
const msg = $('#merchantMsg');

if (fileInput && drop) {
  fileInput.addEventListener('change', () => fileInput.files[0] && sendMerchant(fileInput.files[0]));
  ['dragover', 'dragenter'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove('drag'); }));
  drop.addEventListener('drop', ev => ev.dataTransfer.files[0] && sendMerchant(ev.dataTransfer.files[0]));
}
loadCurrentMerchant();

async function sendMerchant(file) {
  msg.textContent = 'Memproses ' + file.name + ' ...';
  msg.className = 'msg';
  const fd = new FormData();
  fd.append('file', file);
  try {
    const res = await fetch('/api/reward-merchant/process', {method: 'POST', body: fd});
    const data = await res.json();
    if (!res.ok) {
      msg.textContent = data.error || 'Gagal memproses file.';
      msg.className = 'msg err';
      return;
    }
    msg.textContent = file.name + ' berhasil diproses (' + num(data.kpi.merchant) + ' merchant).';
    msg.className = 'msg ok';
    renderMerchant(data);
  } catch (e) {
    msg.textContent = 'Tidak bisa terhubung ke server. Pastikan app.py sedang berjalan.';
    msg.className = 'msg err';
  }
}

async function loadCurrentMerchant() {
  const status = $('#merchantDataStatus');
  try {
    const res = await fetch('/api/reward-merchant/current');
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Data tersimpan gagal dimuat.');
    if (data.available) {
      renderMerchant(data.payload);
      status.textContent = 'Menampilkan data merchant terakhir yang tersimpan di server.';
    } else {
      status.textContent = 'Belum ada data merchant tersimpan. Minta admin mengunggah data.';
    }
  } catch (e) {
    status.textContent = e.message || 'Data merchant tersimpan gagal dimuat.';
    status.classList.add('warn');
  }
  status.hidden = false;
}

function renderMerchant(data) {
  const k = data.kpi;
  $('#merchantDataStatus').hidden = true;
  $('#merchantResult').hidden = false;
  if ($('#btnExportMerchant')) $('#btnExportMerchant').hidden = false;
  $('#merchantReward').textContent = rp(k.reward_diberikan);
  $('#merchantEligible').textContent = num(k.merchant_eligible);
  $('#merchantTotal').textContent = num(k.merchant);
  $('#merchantPotential').textContent = 'Potensi reward ' + rp(k.potensi_reward);
  const cards = [
    ['Jumlah merchant', k.merchant, '', false],
    ['Jumlah transaksi', k.jumlah_transaksi, '', false],
    ['Amount transaksi', k.amount_transaksi ? 'Rp ' + num(k.amount_transaksi) : 'Rp 0', 'good', true],
    ['Merchant dapat reward', k.merchant_eligible, 'good', false],
    ['Merchant tidak dapat reward', k.merchant_not_eligible, 'bad', false],
  ];
  $('#merchantKpis').innerHTML = cards.map(([l, v, c, currency]) =>
    `<div class="kpi ${c}"><b${currency ? ' class="currency"' : ''}>${typeof v === 'number' ? num(v) : esc(v)}</b><span>${l}</span></div>`).join('');

  const top = data.top_merchant;
  if (merchantChart) merchantChart.destroy();
  merchantChart = new Chart($('#merchantTop'), {
    type: 'bar',
    data: {
      labels: top.map(r => r.merchant),
      datasets: [{label: 'Amount transaksi', data: top.map(r => r.amount), backgroundColor: TEAL, borderRadius: 4}]
    },
    options: {
      indexAxis: 'y', maintainAspectRatio: false,
      plugins: {legend: {display: false}},
      scales: {x: {beginAtZero: true, ticks: {callback: v => num(v)}}}
    }
  });

  $('#merchantTier').innerHTML = `
    <div class="tscroll"><table>
      <thead><tr><th>Amount transaksi</th><th>Potensi reward</th><th>Saldo minimum</th></tr></thead>
      <tbody>
        <tr><td>Rp 250.000.000 ke atas</td><td class="num">${rp(550000)}</td><td class="num">${rp(125000000)}</td></tr>
        <tr><td>&gt; Rp 200.000.000</td><td class="num">${rp(450000)}</td><td class="num">${rp(100000000)}</td></tr>
        <tr><td>&gt; Rp 150.000.000</td><td class="num">${rp(350000)}</td><td class="num">${rp(75000000)}</td></tr>
        <tr><td>&gt; Rp 100.000.000</td><td class="num">${rp(250000)}</td><td class="num">${rp(50000000)}</td></tr>
        <tr><td>Rp 50.000.000 - Rp 100.000.000</td><td class="num">${rp(150000)}</td><td class="num">${rp(25000000)}</td></tr>
        <tr><td>Di bawah Rp 50.000.000</td><td class="num">${rp(0)}</td><td class="num">${rp(0)}</td></tr>
      </tbody>
    </table></div>`;

  merchantCabang.setRows(data.cabang);
  merchantDetail.setRows(data.detail);
}

function makeMerchantTable(host, cols, opts = {}) {
  const el = $(host);
  let rows = [], page = 0, query = '';
  const size = opts.size || 15;
  el.innerHTML = `<div class="tools">${opts.search === false ? '' : '<input type="search" placeholder="Cari merchant atau cabang..." aria-label="Cari">'}<select data-filter="branch"></select>${opts.statusFilter ? '<select data-filter="status" aria-label="Status reward"><option value="">Semua status</option><option>DIBERIKAN</option><option>TIDAK DIBERIKAN</option></select>' : ''}</div><div class="tscroll"></div><div class="pager"></div>`;
  const input = el.querySelector('input');
  const selects = el.querySelectorAll('select');
  const branchSelect = el.querySelector('select[data-filter="branch"]');
  const statusSelect = el.querySelector('select[data-filter="status"]');
  const body = el.querySelector('.tscroll');
  const pager = el.querySelector('.pager');
  if (input) input.addEventListener('input', e => { query = e.target.value.toLowerCase(); page = 0; draw(); });
  selects.forEach(select => select.addEventListener('change', () => { page = 0; draw(); }));

  function statusChip(value) {
    const given = String(value).toUpperCase() === 'DIBERIKAN';
    return `<span class="chip ${given ? 'VALID' : 'INVALID'}">${esc(value)}</span>`;
  }
  function money(value) {
    if (value == null || value === '') return '–';
    return rp(value);
  }
  function draw() {
    let list = rows.filter(r => !query || JSON.stringify(Object.values(r)).toLowerCase().includes(query));
    if (branchSelect && branchSelect.value) list = list.filter(r => String(r.cabang || r['Kantor Cabang']) === branchSelect.value);
    if (statusSelect && statusSelect.value) list = list.filter(r => String(r['Status Reward']) === statusSelect.value);
    const pages = Math.max(1, Math.ceil(list.length / size));
    page = Math.min(page, pages - 1);
    const view = list.slice(page * size, page * size + size);
    body.innerHTML = `<table><thead><tr>${cols.map(c => `<th class="${c.num ? 'num' : ''}">${c.label}</th>`).join('')}</tr></thead><tbody>` +
      (view.length ? view.map(r => `<tr>${cols.map(c => {
        let value = r[c.key];
        if (c.format === 'money') value = money(value);
        else if (c.format === 'chip') value = statusChip(value);
        else value = esc(value ?? '');
        return `<td class="${c.num ? 'num' : ''}">${value}</td>`;
      }).join('')}</tr>`).join('') : `<tr><td colspan="${cols.length}" class="muted">Tidak ada data.</td></tr>`) +
      '</tbody></table>';
    pager.innerHTML = `<span>${num(list.length)} baris</span><span><button ${page === 0 ? 'disabled' : ''} data-p="-1">Sebelumnya</button> Hal ${page + 1} / ${pages} <button ${page >= pages - 1 ? 'disabled' : ''} data-p="1">Berikutnya</button></span>`;
    pager.querySelectorAll('button').forEach(b => b.onclick = () => { page += +b.dataset.p; draw(); });
  }
  return {setRows(r) {
    rows = r;
    page = 0;
    const branchKey = r.length ? (r[0].cabang != null ? 'cabang' : 'Kantor Cabang') : 'cabang';
    const branches = [...new Set(r.map(x => x[branchKey] ?? x.cabang))].filter(Boolean).sort();
    branchSelect.innerHTML = '<option value="">Semua cabang</option>' + branches.map(v => `<option>${esc(v)}</option>`).join('');
    if (statusSelect) statusSelect.value = '';
    draw();
  }};
}

const merchantCabang = makeMerchantTable('#merchantCabangTable', [
  {key:'cabang', label:'Cabang'},
  {key:'merchant', label:'Jumlah merchant', num:true},
  {key:'transaksi', label:'Jumlah transaksi', num:true},
  {key:'amount', label:'Amount transaksi', num:true, format:'money'},
  {key:'potensi', label:'Potensi reward', num:true, format:'money'},
  {key:'diberikan', label:'Reward diberikan', num:true, format:'money'},
], {search:false, size:15});

const merchantDetail = makeMerchantTable('#merchantDetailTable', [
  {key:'Merchant Name', label:'Merchant'},
  {key:'Kantor Cabang', label:'Cabang'},
  {key:'Jumlah Transaksi', label:'Jumlah transaksi', num:true},
  {key:'Amount Transaksi', label:'Amount transaksi', num:true, format:'money'},
  {key:'Potensi Reward', label:'Potensi reward', num:true, format:'money'},
  {key:'Saldo 30 Juni', label:'Saldo 30 Juni', num:true, format:'money'},
  {key:'Saldo Minimum Reward', label:'Saldo minimum', num:true, format:'money'},
  {key:'Reward Yg Akan Diberikan', label:'Reward diberikan', num:true, format:'money'},
  {key:'Status Reward', label:'Status', format:'chip'},
], {size:20, statusFilter:true});

document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === t));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === 'pane-' + t.dataset.tab));
}));
