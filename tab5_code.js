// ===== TAB 5: CUSTOMER HEALTH FUNCTIONS =====
// Tab 5: Customer Health Monitor
// healthInitialized declared above
let healthFilteredData = [];
let healthCurrentPage = 1;
const healthPageSize = 30;
let healthCharts = {};

function initializeHealth() {
  healthInitialized = true;
  populateHealthFilters();
  renderHealthKPIs();
  renderHealthRiskDonut();
  renderHealthScoreHistogram();
  renderHealthUsageChart();
  renderHealthCCRiskChart();
  healthFilteredData = healthData.slice();
  healthCurrentPage = 1;
  renderHealthTable();
  renderHealthPagination();
}

function populateHealthFilters() {
  const ccSelect = document.getElementById('health-filter-cc');
  ccSelect.innerHTML = '<option value="">ทั้งหมด</option>';
  const ccSet = new Set(healthData.map(d => d.cc).filter(Boolean));
  Array.from(ccSet).sort().forEach(cc => {
    const opt = document.createElement('option');
    opt.value = cc;
    opt.textContent = cc;
    ccSelect.appendChild(opt);
  });
}

function renderHealthKPIs() {
  const container = document.getElementById('health-kpi-container');
  if (!container) return;

  const total = healthData.length;
  const avgScore = (healthData.reduce((s, d) => s + d.health_score, 0) / total).toFixed(0);
  const critical = healthData.filter(d => d.risk === 'Critical').length;
  const high = healthData.filter(d => d.risk === 'High').length;
  const zeroUsage = healthData.filter(d => d.job_quota > 0 && d.usage_pct === 0).length;
  const noPost3m = healthData.filter(d => d.db3m === 0).length;

  container.innerHTML = `
    <div class="health-kpi-card">
      <div class="health-kpi-label">ลูกค้าทั้งหมด</div>
      <div class="health-kpi-value" style="color: #1f2937;">${total.toLocaleString()}</div>
    </div>
    <div class="health-kpi-card">
      <div class="health-kpi-label">Health Score เฉลี่ย</div>
      <div class="health-kpi-value" style="color: ${avgScore >= 60 ? '#22c55e' : avgScore >= 40 ? '#f59e0b' : '#ef4444'};">${avgScore}/100</div>
    </div>
    <div class="health-kpi-card">
      <div class="health-kpi-label">Critical + High Risk</div>
      <div class="health-kpi-value" style="color: #ef4444;">${critical + high}</div>
      <div style="font-size: 12px; color: #6b7280;">${((critical + high) / total * 100).toFixed(1)}% ของทั้งหมด</div>
    </div>
    <div class="health-kpi-card">
      <div class="health-kpi-label">ไม่ใช้ Job เลย</div>
      <div class="health-kpi-value" style="color: #dc2626;">${zeroUsage}</div>
      <div style="font-size: 12px; color: #6b7280;">มี Quota แต่ไม่ใช้</div>
    </div>
    <div class="health-kpi-card">
      <div class="health-kpi-label">ไม่โพสต์งาน 3 เดือน</div>
      <div class="health-kpi-value" style="color: #f97316;">${noPost3m}</div>
      <div style="font-size: 12px; color: #6b7280;">${((noPost3m) / total * 100).toFixed(1)}% ของทั้งหมด</div>
    </div>
  `;
}

function renderHealthRiskDonut() {
  const ctx = document.getElementById('health-risk-donut');
  if (!ctx) return;
  if (healthCharts.riskDonut) healthCharts.riskDonut.destroy();

  const counts = { Critical: 0, High: 0, Medium: 0, Low: 0 };
  healthData.forEach(d => counts[d.risk]++);

  healthCharts.riskDonut = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['Critical', 'High', 'Medium', 'Low'],
      datasets: [{
        data: [counts.Critical, counts.High, counts.Medium, counts.Low],
        backgroundColor: ['#dc2626', '#f97316', '#eab308', '#22c55e'],
        borderWidth: 2, borderColor: '#fff'
      }]
    },
    options: {
      responsive: true, cutout: '55%',
      plugins: {
        legend: { position: 'bottom', labels: { font: { family: 'Sarabun', size: 12 }, padding: 12 } },
        tooltip: { callbacks: { label: function(ctx) {
          const total = ctx.dataset.data.reduce((a,b) => a+b, 0);
          return ctx.label + ': ' + ctx.parsed + ' (' + ((ctx.parsed/total)*100).toFixed(1) + '%)';
        }}}
      }
    }
  });
}

function renderHealthScoreHistogram() {
  const ctx = document.getElementById('health-score-histogram');
  if (!ctx) return;
  if (healthCharts.histogram) healthCharts.histogram.destroy();

  const bins = [0,0,0,0,0,0,0,0,0,0]; // 0-10, 10-20, ..., 90-100
  healthData.forEach(d => {
    const idx = Math.min(Math.floor(d.health_score / 10), 9);
    bins[idx]++;
  });

  const labels = ['0-10','10-20','20-30','30-40','40-50','50-60','60-70','70-80','80-90','90-100'];
  const colors = ['#dc2626','#dc2626','#f97316','#f97316','#eab308','#eab308','#84cc16','#22c55e','#22c55e','#22c55e'];

  healthCharts.histogram = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{ data: bins, backgroundColor: colors, borderWidth: 0, borderRadius: 4 }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { family: 'Sarabun', size: 11 } } },
        y: { ticks: { font: { family: 'Sarabun' } }, title: { display: true, text: 'จำนวนลูกค้า', font: { family: 'Sarabun', size: 12 } } }
      }
    }
  });
}

function renderHealthUsageChart() {
  const ctx = document.getElementById('health-usage-chart');
  if (!ctx) return;
  if (healthCharts.usage) healthCharts.usage.destroy();

  const groups = { 'ไม่ใช้ (0%)': 0, '1-30%': 0, '30-50%': 0, '50-70%': 0, '70-100%': 0, '>100%': 0 };
  healthData.forEach(d => {
    if (d.job_quota === 0) return;
    const p = d.usage_pct;
    if (p === 0) groups['ไม่ใช้ (0%)']++;
    else if (p <= 30) groups['1-30%']++;
    else if (p <= 50) groups['30-50%']++;
    else if (p <= 70) groups['50-70%']++;
    else if (p <= 100) groups['70-100%']++;
    else groups['>100%']++;
  });

  healthCharts.usage = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: Object.keys(groups),
      datasets: [{ data: Object.values(groups), backgroundColor: ['#ef4444','#f97316','#eab308','#84cc16','#22c55e','#3b82f6'], borderWidth: 0, borderRadius: 4 }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { family: 'Sarabun', size: 11 } } },
        y: { ticks: { font: { family: 'Sarabun' } }, title: { display: true, text: 'จำนวนลูกค้า', font: { family: 'Sarabun', size: 12 } } }
      }
    }
  });
}

function renderHealthCCRiskChart() {
  const ctx = document.getElementById('health-cc-risk-chart');
  if (!ctx) return;
  if (healthCharts.ccRisk) healthCharts.ccRisk.destroy();

  const ccNames = Array.from(new Set(healthData.map(d => d.cc).filter(Boolean))).sort();
  const risks = ['Critical', 'High', 'Medium', 'Low'];
  const riskColors = ['#dc2626', '#f97316', '#eab308', '#22c55e'];

  const datasets = risks.map((risk, i) => ({
    label: risk,
    data: ccNames.map(cc => healthData.filter(d => d.cc === cc && d.risk === risk).length),
    backgroundColor: riskColors[i], borderWidth: 0
  }));

  healthCharts.ccRisk = new Chart(ctx, {
    type: 'bar',
    data: { labels: ccNames, datasets: datasets },
    options: {
      responsive: true,
      plugins: { legend: { position: 'bottom', labels: { font: { family: 'Sarabun', size: 12 }, padding: 12 } } },
      scales: {
        x: { stacked: true, grid: { display: false }, ticks: { font: { family: 'Sarabun', size: 12, weight: '600' } } },
        y: { stacked: true, ticks: { font: { family: 'Sarabun' } } }
      }
    }
  });
}

function applyHealthFilters() {
  const riskFilter = document.getElementById('health-filter-risk').value;
  const ccFilter = document.getElementById('health-filter-cc').value;
  const gradeFilter = document.getElementById('health-filter-grade').value;
  const usageFilter = document.getElementById('health-filter-usage').value;
  const searchFilter = document.getElementById('health-search').value.toLowerCase();

  healthFilteredData = healthData.filter(d => {
    if (riskFilter && d.risk !== riskFilter) return false;
    if (ccFilter && d.cc !== ccFilter) return false;
    if (gradeFilter && d.grade !== gradeFilter) return false;
    if (searchFilter && !d.company.toLowerCase().includes(searchFilter)) return false;
    if (usageFilter) {
      if (usageFilter === 'zero' && d.usage_pct !== 0) return false;
      if (usageFilter === 'low' && (d.usage_pct === 0 || d.usage_pct >= 30)) return false;
      if (usageFilter === 'mid' && (d.usage_pct < 30 || d.usage_pct >= 70)) return false;
      if (usageFilter === 'high' && d.usage_pct < 70) return false;
    }
    return true;
  });

  healthCurrentPage = 1;
  renderHealthTable();
  renderHealthPagination();
}

function renderHealthTable() {
  const tbody = document.getElementById('health-table-tbody');
  if (!tbody) return;
  tbody.innerHTML = '';

  const start = (healthCurrentPage - 1) * healthPageSize;
  const end = start + healthPageSize;
  const pageData = healthFilteredData.slice(start, end);

  pageData.forEach((d, i) => {
    const riskClass = 'risk-' + d.risk.toLowerCase();
    const scoreColor = d.health_score >= 70 ? '#22c55e' : d.health_score >= 45 ? '#eab308' : d.health_score >= 25 ? '#f97316' : '#dc2626';
    const usageColor = d.usage_pct === 0 ? '#ef4444' : d.usage_pct < 30 ? '#f97316' : d.usage_pct < 70 ? '#eab308' : '#22c55e';

    const happyIcon = d.happy_flag === 'Happy ต่อแน่' ? '😊' : d.happy_flag === '50/50' ? '😐' : d.happy_flag === 'ไม่ Happy' ? '😟' : '❓';

    const row = document.createElement('tr');
    row.innerHTML = `
      <td style="color:#9ca3af;">${start + i + 1}</td>
      <td><span class="risk-badge ${riskClass}">${d.risk}</span></td>
      <td>
        <span class="score-bar"><span class="score-fill" style="width:${d.health_score}%; background:${scoreColor};"></span></span>
        <span style="font-weight:600; font-size:12px; color:${scoreColor};">${d.health_score}</span>
      </td>
      <td><a href="${d.link}" target="_blank" style="color:#0ea5e9; text-decoration:none; font-weight:500;">${d.company.length > 35 ? d.company.substring(0, 35) + '...' : d.company}</a></td>
      <td>${d.cc}</td>
      <td style="text-align:center; font-weight:600;">${d.grade}</td>
      <td style="text-align:right;">${formatCurrency(d.price)}</td>
      <td style="text-align:center;">${d.job_quota}</td>
      <td style="text-align:center;">${d.job_usage}</td>
      <td style="text-align:center; font-weight:700; color:${usageColor};">${d.usage_pct}%</td>
      <td style="text-align:center; ${d.db1m === 0 ? 'color:#ef4444;' : ''}">${d.db1m}</td>
      <td style="text-align:center; ${d.db3m === 0 ? 'color:#ef4444;' : ''}">${d.db3m}</td>
      <td style="text-align:center;">${d.active_user}</td>
      <td style="text-align:center; color:${d.search_pct === 0 ? '#ef4444' : '#22c55e'};">${d.search_pct}%</td>
      <td style="text-align:center; font-size:16px;" title="${d.happy_flag}">${happyIcon}</td>
      <td style="font-size:11px; color:#6b7280;">${d.pkg_end ? d.pkg_end.substring(0,10) : '-'}</td>
    `;
    tbody.appendChild(row);
  });
}

function renderHealthPagination() {
  const container = document.getElementById('health-pagination');
  if (!container) return;
  container.innerHTML = '';

  const totalPages = Math.ceil(healthFilteredData.length / healthPageSize);
  if (totalPages <= 1) return;

  const info = document.createElement('span');
  info.style.cssText = 'font-size:13px; color:#6b7280; margin-right:12px;';
  info.textContent = `แสดง ${((healthCurrentPage-1)*healthPageSize)+1}-${Math.min(healthCurrentPage*healthPageSize, healthFilteredData.length)} จาก ${healthFilteredData.length} รายการ`;
  container.appendChild(info);

  if (healthCurrentPage > 1) {
    const prev = document.createElement('button');
    prev.textContent = '← ก่อนหน้า';
    prev.style.cssText = 'padding:6px 14px; border:1px solid #d1d5db; background:white; border-radius:6px; cursor:pointer; font-family:Sarabun; font-size:13px;';
    prev.onclick = function() { healthCurrentPage--; renderHealthTable(); renderHealthPagination(); };
    container.appendChild(prev);
  }

  const pageInfo = document.createElement('span');
  pageInfo.style.cssText = 'padding:6px 14px; background:#1f2937; color:white; border-radius:6px; font-size:13px; font-weight:600;';
  pageInfo.textContent = `${healthCurrentPage} / ${totalPages}`;
  container.appendChild(pageInfo);

  if (healthCurrentPage < totalPages) {
    const next = document.createElement('button');
    next.textContent = 'ถัดไป →';
    next.style.cssText = 'padding:6px 14px; border:1px solid #d1d5db; background:white; border-radius:6px; cursor:pointer; font-family:Sarabun; font-size:13px;';
    next.onclick = function() { healthCurrentPage++; renderHealthTable(); renderHealthPagination(); };
    container.appendChild(next);
  }
}

