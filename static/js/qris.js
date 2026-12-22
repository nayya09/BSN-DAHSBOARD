const qrisNumber = value => Number(value || 0).toLocaleString('id-ID');
const qrisRp = value => 'Rp ' + qrisNumber(value);
const qrisEsc = value => String(value ?? '').replace(/[&<>"]/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'
}[char]));
const qrisYear = document.querySelector('#qrisYear');
const qrisMonth = document.querySelector('#qrisMonth');
const qrisBranch = document.querySelector('#qrisBranch');
const qrisMessage = document.querySelector('#qrisMessage');
let qrisChart;
let qrisSvChart;
let qrisRequest = 0;

async function loadQrisDashboard() {
  const requestId = ++qrisRequest;
  qrisMessage.textContent = 'Memuat data QRIS...';
  qrisMessage.className = 'msg';
  const params = new URLSearchParams({year: qrisYear.value});
  if (qrisYear.value === '2026' && qrisMonth.value) params.set('month', qrisMonth.value);
  if (qrisBranch.value) params.set('branch', qrisBranch.value);

  try {
    const response = await fetch('/api/qris/dashboard?' + params.toString());
    const data = await response.json();
    if (requestId !== qrisRequest) return;
    if (!response.ok) {
      qrisMessage.textContent = data.error || 'Data QRIS tidak dapat dimuat.';
      qrisMessage.className = 'msg err';
      return;
    }
    renderQrisDashboard(data);
    qrisMessage.textContent = '';
  } catch {
    if (requestId !== qrisRequest) return;
    qrisMessage.textContent = 'Tidak bisa terhubung ke server. Pastikan app.py sedang berjalan.';
    qrisMessage.className = 'msg err';
  }
}

function renderQrisDashboard(data) {
  const selectedMonth = qrisMonth.value;
  const selectedBranch = qrisBranch.value;
  const monthOptions = data.months.map(month =>
    `<option value="${qrisEsc(month.code)}">${qrisEsc(month.label)}</option>`).join('');
  if (data.year === '2026') {
    qrisMonth.innerHTML = '<option value="">Semua bulan</option>' + monthOptions;
    qrisMonth.disabled = false;
    qrisMonth.value = selectedMonth;
  } else {
    qrisMonth.innerHTML = '<option value="">Tidak tersedia</option>';
    qrisMonth.disabled = true;
  }
  qrisBranch.innerHTML = '<option value="">Semua cabang</option>' +
    data.branch_options.map(branch =>
      `<option value="${qrisEsc(branch)}">${qrisEsc(branch)}</option>`).join('');
  qrisBranch.value = selectedBranch;

  document.querySelector('#qrisResult').hidden = false;
  document.querySelector('#qrisNote').textContent = data.note;
  const kpi = data.kpi;
  document.querySelector('#qrisKpis').innerHTML = [
    ['Jumlah transaksi (TRX)', qrisNumber(kpi.trx), ''],
    ['Sales volume (SV)', qrisRp(kpi.sv), 'currency'],
    ['Merchant bertransaksi', qrisNumber(kpi.active_merchants), '']
  ].map(([label, value, style]) =>
    `<div class="kpi"><b class="${style}">${qrisEsc(value)}</b><span>${label}</span></div>`
  ).join('');

  if (qrisChart) qrisChart.destroy();
  qrisChart = new Chart(document.querySelector('#qrisTrend'), {
    type: 'line',
    data: {
      labels: data.chart.labels,
      datasets: [
        {label: 'TRX', data: data.chart.trx, borderColor: '#0E9488', backgroundColor: '#0E9488', tension: .25, pointRadius: 3, yAxisID: 'y'},
        {label: 'SV', data: data.chart.sv, borderColor: '#C9A227', backgroundColor: '#C9A227', tension: .25, pointRadius: 3, yAxisID: 'y1'}
      ]
    },
    options: {
      maintainAspectRatio: false,
      interaction: {mode: 'index', intersect: false},
      plugins: {
        tooltip: {callbacks: {label: context =>
          `${context.dataset.label}: ${context.dataset.label === 'SV' ? qrisRp(context.parsed.y) : qrisNumber(context.parsed.y)}`
        }}
      },
      scales: {
        y: {beginAtZero: true, position: 'left', title: {display: true, text: 'TRX'}, ticks: {callback: value => qrisNumber(value)}},
        y1: {beginAtZero: true, position: 'right', title: {display: true, text: 'SV'}, grid: {drawOnChartArea: false}, ticks: {callback: value => qrisRp(value)}}
      }
    }
  });
  if (qrisSvChart) qrisSvChart.destroy();
  qrisSvChart = new Chart(document.querySelector('#qrisSvShare'), {
    type: 'doughnut',
    data: {
      labels: data.sv_share.labels,
      datasets: [{
        data: data.sv_share.values,
        backgroundColor: ['#0E9488', '#C9A227', '#123A63', '#63B7AF', '#8A9BB0', '#D6DDE6'],
        borderColor: '#FFFFFF',
        borderWidth: 2
      }]
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        legend: {position: 'bottom'},
        tooltip: {callbacks: {label: context => `${context.label}: ${qrisRp(context.raw)}`}}
      }
    }
  });

  renderQrisTable('#qrisTopTable', [
    {key: 'merchant', label: 'Merchant'},
    {key: 'branch', label: 'Cabang'},
    {key: 'trx', label: 'TRX', number: true},
    {key: 'sv', label: 'SV', money: true}
  ], data.top_merchants);
  renderQrisTable('#qrisBranchTable', [
    {key: 'branch', label: 'Cabang'},
    {key: 'merchants', label: 'Merchant', number: true},
    {key: 'trx', label: 'TRX', number: true},
    {key: 'sv', label: 'SV', money: true}
  ], data.branches);
}

function renderQrisTable(selector, columns, rows) {
  const host = document.querySelector(selector);
  if (!rows.length) {
    host.innerHTML = '<p class="muted">Tidak ada data untuk periode ini.</p>';
    return;
  }
  host.innerHTML = `<table><thead><tr>${columns.map(column =>
    `<th class="${column.number || column.money ? 'num' : ''}">${column.label}</th>`
  ).join('')}</tr></thead><tbody>${rows.map(row =>
    `<tr>${columns.map(column => {
      const value = row[column.key];
      const text = column.money ? qrisRp(value) : column.number ? qrisNumber(value) : qrisEsc(value);
      return `<td class="${column.number || column.money ? 'num' : ''}">${text}</td>`;
    }).join('')}</tr>`
  ).join('')}</tbody></table>`;
}

qrisYear.addEventListener('change', loadQrisDashboard);
qrisMonth.addEventListener('change', loadQrisDashboard);
qrisBranch.addEventListener('change', loadQrisDashboard);
loadQrisDashboard();
