        // ===== TAB 4: ACTION PLAN FUNCTIONS =====
// Tab 4: Action Plan - แผนจัดการพอร์ท
let selectedActionMonth = '2026-03';
let actionPriorityData = [];
let actionFilteredData = [];
let actionCurrentPage = 1;
const actionPageSize = 25;
let actionChart = null;

// aeActualSales already declared above

function initializeActionPlan() {
  selectActionMonth('2026-03', document.querySelector('.action-month-btn[data-month="2026-03"]'));
  populateActionFilters();
}

function selectActionMonth(month, btn) {
  selectedActionMonth = month;

  // Update button styles
  document.querySelectorAll('.action-month-btn').forEach(b => {
    b.style.backgroundColor = 'transparent';
    b.style.color = '#059669';
  });
  btn.style.backgroundColor = '#059669';
  btn.style.color = 'white';

  // Render all sections
  renderActionKPI(month);
  renderCCPortfolioCards(month);
  actionCurrentPage = 1;
  renderActionPriorityList(month);
  renderActionChart(month);
  renderHappyFlagCCChart();
  renderMonthlyRoadmap();
}

function renderActionKPI(month) {
  const target = 10000000;
  const closed = aeActualSales[month] || 0;
  const gap = target - closed;

  // Count NONE renewals for selected month and overdue
  const noneCount = portfolioData.filter(item => {
    const itemExpire = new Date(item.expire_month + '-01');
    const selectedDate = new Date(month + '-01');
    return item.renewal_status === 'NONE' && itemExpire <= selectedDate;
  }).length;

  // Calculate pipeline value (all NONE items)
  const pipelineValue = portfolioData
    .filter(item => item.renewal_status === 'NONE')
    .reduce((sum, item) => sum + (item.price || 0), 0);

  // Update KPI cards
  const closedEl = document.querySelector('.kpi-closed');
  const gapEl = document.querySelector('.kpi-gap');
  const noneEl = document.querySelector('.kpi-notrenewed');
  const pipelineEl = document.querySelector('.kpi-pipeline');

  if (closedEl) closedEl.textContent = formatCurrency(closed);
  if (gapEl) {
    gapEl.textContent = formatCurrency(gap);
    gapEl.parentElement.style.borderLeftColor = gap < 0 ? '#ef4444' : '#059669';
  }
  if (noneEl) noneEl.textContent = noneCount;
  if (pipelineEl) pipelineEl.textContent = formatCurrency(pipelineValue);
}

function renderCCPortfolioCards(month) {
  const container = document.getElementById('cc-portfolio-container');
  container.innerHTML = '';

  // Group by CC
  const ccGroups = {};
  portfolioData.forEach(item => {
    if (!ccGroups[item.cc]) {
      ccGroups[item.cc] = [];
    }
    ccGroups[item.cc].push(item);
  });

  // Total portfolio value for proportional calculation
  const totalPortfolioValue = portfolioData.reduce((sum, item) => sum + (item.price || 0), 0);
  const teamTarget = 10000000;

  Object.keys(ccGroups).sort().forEach(cc => {
    const items = ccGroups[cc];
    const ccPortfolioValue = items.reduce((sum, item) => sum + (item.price || 0), 0);
    const ccTarget = (ccPortfolioValue / totalPortfolioValue) * teamTarget;

    // Count priority items for this month
    const selectedDate = new Date(month + '-01');
    const p1Count = items.filter(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      return item.renewal_status === 'NONE' && itemExpire < selectedDate;
    }).length;

    const p2Count = items.filter(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      return item.renewal_status === 'NONE' && itemExpire.getTime() === selectedDate.getTime();
    }).length;

    const nextMonth = new Date(selectedDate);
    nextMonth.setMonth(nextMonth.getMonth() + 1);
    const p3Count = items.filter(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      return item.renewal_status === 'NONE' && itemExpire.getTime() === nextMonth.getTime();
    }).length;

    const urgentValue = items
      .filter(item => {
        const itemExpire = new Date(item.expire_month + '-01');
        return item.renewal_status === 'NONE' && itemExpire <= selectedDate;
      })
      .reduce((sum, item) => sum + (item.price || 0), 0);

    const card = document.createElement('div');
    card.style.cssText = `
      background: white;
      padding: 16px;
      border-radius: 8px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.1);
      border-top: 3px solid #059669;
    `;
    card.innerHTML = `
      <div style="font-weight: 700; color: #1f2937; margin-bottom: 12px; font-size: 14px;">${cc}</div>
      <div style="font-size: 12px; color: #666; margin-bottom: 4px;">เป้า: <span style="font-weight: 600; color: #059669;">${formatCurrency(ccTarget)}</span></div>
      <div style="font-size: 12px; color: #666; margin-bottom: 4px;">Pipeline: <span style="font-weight: 600; color: #059669;">${formatCurrency(ccPortfolioValue)}</span></div>
      <div style="font-size: 12px; color: #666; margin-bottom: 4px;">รายการ: <span style="font-weight: 600;">${items.length}</span></div>
      <hr style="margin: 8px 0; border: none; border-top: 1px solid #e5e7eb;">
      <div style="font-size: 11px; color: #999;">
        <div>P1 (เสียหาย): <span style="color: #ef4444; font-weight: 600;">${p1Count}</span></div>
        <div>P2 (เดือนนี้): <span style="color: #f97316; font-weight: 600;">${p2Count}</span></div>
        <div>P3 (เดือนหน้า): <span style="color: #eab308; font-weight: 600;">${p3Count}</span></div>
        <div>Urgent Value: <span style="color: #ef4444; font-weight: 600;">${formatCurrency(urgentValue)}</span></div>
      </div>
    `;
    container.appendChild(card);
  });
}

function renderActionPriorityList(month) {
  const selectedDate = new Date(month + '-01');

  // Filter and classify by priority
  actionPriorityData = portfolioData
    .filter(item => item.renewal_status === 'NONE')
    .map(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      let priority = 'P4';

      if (itemExpire < selectedDate) {
        priority = 'P1';
      } else if (itemExpire.getTime() === selectedDate.getTime()) {
        priority = 'P2';
      } else {
        const nextMonth = new Date(selectedDate);
        nextMonth.setMonth(nextMonth.getMonth() + 1);
        if (itemExpire.getTime() === nextMonth.getTime()) {
          priority = 'P3';
        } else {
          const twoMonthsAhead = new Date(selectedDate);
          twoMonthsAhead.setMonth(twoMonthsAhead.getMonth() + 2);
          const threeMonthsAhead = new Date(selectedDate);
          threeMonthsAhead.setMonth(threeMonthsAhead.getMonth() + 3);
          if (itemExpire >= twoMonthsAhead && itemExpire < threeMonthsAhead) {
            priority = 'P4';
          }
        }
      }

      const daysToExpire = Math.ceil((itemExpire - new Date('2026-03-15')) / (1000 * 60 * 60 * 24));

      return { ...item, priority, daysToExpire, itemExpire };
    })
    .sort((a, b) => {
      const priorityOrder = { P1: 0, P2: 1, P3: 2, P4: 3 };
      if (priorityOrder[a.priority] !== priorityOrder[b.priority]) {
        return priorityOrder[a.priority] - priorityOrder[b.priority];
      }
      return (b.price || 0) - (a.price || 0);
    });

  applyActionFilters();
}

function populateActionFilters() {
  const ccSet = new Set(portfolioData.map(item => item.cc));
  const aeSet = new Set(portfolioData.map(item => item.ae));

  const ccSelect = document.getElementById('action-filter-cc');
  const aeSelect = document.getElementById('action-filter-ae');

  Array.from(ccSet).sort().forEach(cc => {
    const opt = document.createElement('option');
    opt.value = cc;
    opt.textContent = cc;
    ccSelect.appendChild(opt);
  });

  Array.from(aeSet).sort().forEach(ae => {
    const opt = document.createElement('option');
    opt.value = ae;
    opt.textContent = ae;
    aeSelect.appendChild(opt);
  });
}

function applyActionFilters() {
  const ccFilter = document.getElementById('action-filter-cc').value;
  const aeFilter = document.getElementById('action-filter-ae').value;
  const priorityFilter = document.getElementById('action-filter-priority').value;
  const gradeFilter = document.getElementById('action-filter-grade').value;
  const searchFilter = document.getElementById('action-search-company').value.toLowerCase();

  actionFilteredData = actionPriorityData.filter(item => {
    return (!ccFilter || item.cc === ccFilter) &&
           (!aeFilter || item.ae === aeFilter) &&
           (!priorityFilter || item.priority === priorityFilter) &&
           (!gradeFilter || item.grade === gradeFilter) &&
           (!searchFilter || item.company.toLowerCase().includes(searchFilter));
  });

  actionCurrentPage = 1;
  renderActionPriorityTable();
  renderActionPagination();
}

function renderActionPriorityTable() {
  const tbody = document.getElementById('action-priority-tbody');
  tbody.innerHTML = '';

  const start = (actionCurrentPage - 1) * actionPageSize;
  const end = start + actionPageSize;
  const pageData = actionFilteredData.slice(start, end);

  pageData.forEach(item => {
    const row = document.createElement('tr');
    row.style.borderBottom = '1px solid #e5e7eb';

    const priorityColor = {
      P1: '#ef4444',
      P2: '#f97316',
      P3: '#eab308',
      P4: '#6b7280'
    }[item.priority];

    const feedbackCCColor = item.last_feedback_cc ? (new Date(item.last_feedback_cc) > new Date('2026-02-15') ? '#10b981' : '#f97316') : '#d1d5db';
    const feedbackAEColor = item.last_feedback_ae ? (new Date(item.last_feedback_ae) > new Date('2026-02-15') ? '#10b981' : '#f97316') : '#d1d5db';

    const potentialBg = {
      'received': '#dcfce7',
      'potential next month': '#fef3c7',
      'potential next 2-3 months': '#e0e7ff',
      'no potential': '#fee2e2'
    }[item.potential_status] || '#f3f4f6';

    const potentialColor = {
      'received': '#15803d',
      'potential next month': '#92400e',
      'potential next 2-3 months': '#3730a3',
      'no potential': '#991b1b'
    }[item.potential_status] || '#4b5563';

    row.innerHTML = `
      <td style="padding: 12px; color: white; font-weight: 600; background-color: ${priorityColor};">${item.priority}</td>
      <td style="padding: 12px; color: #0ea5e9;"><a href="${item.link}" target="_blank" style="text-decoration: none; color: #0ea5e9; font-weight: 500;">${item.company}</a></td>
      <td style="padding: 12px; color: #1f2937;">${item.cc}</td>
      <td style="padding: 12px; color: #1f2937;">${item.ae}</td>
      <td style="padding: 12px; text-align: center; color: #1f2937; font-weight: 600;">${item.grade}</td>
      <td style="padding: 12px; text-align: right; color: #1f2937; font-weight: 600;">${formatCurrency(item.price || 0)}</td>
      <td style="padding: 12px; text-align: center; color: #1f2937;">${item.expire_month}</td>
      <td style="padding: 12px; text-align: center; color: #1f2937; font-weight: 600;">${item.daysToExpire}</td>
      <td style="padding: 12px; text-align: center;">
        <span style="background-color: ${feedbackCCColor}; color: white; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;">
          ${item.last_feedback_cc ? item.last_feedback_cc.substring(0, 10) : 'N/A'}
        </span>
      </td>
      <td style="padding: 12px; text-align: center;">
        <span style="background-color: ${feedbackAEColor}; color: white; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;">
          ${item.last_feedback_ae ? item.last_feedback_ae.substring(0, 10) : 'N/A'}
        </span>
      </td>
      <td style="padding: 12px; text-align: center;">
        <span style="background-color: ${potentialBg}; color: ${potentialColor}; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;">
          ${item.potential_status}
        </span>
      </td>
    `;
    tbody.appendChild(row);
  });
}

function renderActionPagination() {
  const container = document.getElementById('action-pagination');
  container.innerHTML = '';

  const totalPages = Math.ceil(actionFilteredData.length / actionPageSize);

  if (totalPages <= 1) return;

  // Previous button
  const prevBtn = document.createElement('button');
  prevBtn.textContent = 'ก่อนหน้า';
  prevBtn.disabled = actionCurrentPage === 1;
  prevBtn.style.cssText = `padding: 6px 12px; border: 1px solid #d1d5db; background: ${actionCurrentPage === 1 ? '#f3f4f6' : 'white'}; border-radius: 4px; cursor: pointer; font-size: 13px;`;
  prevBtn.onclick = () => {
    if (actionCurrentPage > 1) {
      actionCurrentPage--;
      renderActionPriorityTable();
      renderActionPagination();
    }
  };
  container.appendChild(prevBtn);

  // Page numbers
  for (let i = 1; i <= totalPages; i++) {
    const pageBtn = document.createElement('button');
    pageBtn.textContent = i;
    pageBtn.style.cssText = `
      padding: 6px 12px;
      border: 1px solid #d1d5db;
      background: ${actionCurrentPage === i ? '#059669' : 'white'};
      color: ${actionCurrentPage === i ? 'white' : '#1f2937'};
      border-radius: 4px;
      cursor: pointer;
      font-size: 13px;
      font-weight: ${actionCurrentPage === i ? '600' : 'normal'};
    `;
    pageBtn.onclick = () => {
      actionCurrentPage = i;
      renderActionPriorityTable();
      renderActionPagination();
      document.querySelector('table').scrollIntoView({ behavior: 'smooth' });
    };
    container.appendChild(pageBtn);
  }

  // Next button
  const nextBtn = document.createElement('button');
  nextBtn.textContent = 'ถัดไป';
  nextBtn.disabled = actionCurrentPage === totalPages;
  nextBtn.style.cssText = `padding: 6px 12px; border: 1px solid #d1d5db; background: ${actionCurrentPage === totalPages ? '#f3f4f6' : 'white'}; border-radius: 4px; cursor: pointer; font-size: 13px;`;
  nextBtn.onclick = () => {
    if (actionCurrentPage < totalPages) {
      actionCurrentPage++;
      renderActionPriorityTable();
      renderActionPagination();
    }
  };
  container.appendChild(nextBtn);

  // Info text
  const info = document.createElement('span');
  info.textContent = `หน้า ${actionCurrentPage} / ${totalPages} (${actionFilteredData.length} รายการ)`;
  info.style.cssText = 'font-size: 12px; color: #666; margin-left: 16px;';
  container.appendChild(info);
}

function renderActionChart(month) {
  const ctx = document.getElementById('action-chart');
  if (!ctx) return;

  // Group by CC and calculate priority values
  const ccGroups = {};
  portfolioData.forEach(item => {
    if (!ccGroups[item.cc]) {
      ccGroups[item.cc] = {
        P1: 0,
        P2: 0,
        P3: 0,
        P4: 0
      };
    }

    if (item.renewal_status === 'NONE') {
      const itemPriority = actionPriorityData.find(ap => ap.company === item.company && ap.cc === item.cc);
      if (itemPriority) {
        ccGroups[item.cc][itemPriority.priority] += item.price || 0;
      }
    }
  });

  const labels = Object.keys(ccGroups).sort();
  const p1Data = labels.map(cc => ccGroups[cc].P1);
  const p2Data = labels.map(cc => ccGroups[cc].P2);
  const p3Data = labels.map(cc => ccGroups[cc].P3);
  const p4Data = labels.map(cc => ccGroups[cc].P4);

  // Destroy previous chart if exists
  if (actionChart) {
    actionChart.destroy();
  }

  actionChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'P1 (Overdue)',
          data: p1Data,
          backgroundColor: '#ef4444'
        },
        {
          label: 'P2 (This Month)',
          data: p2Data,
          backgroundColor: '#f97316'
        },
        {
          label: 'P3 (Next Month)',
          data: p3Data,
          backgroundColor: '#eab308'
        },
        {
          label: 'P4 (2-3 Months)',
          data: p4Data,
          backgroundColor: '#6b7280'
        }
      ]
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { fontSize: 12 }
        }
      },
      scales: {
        x: {
          stacked: true,
          ticks: {
            callback: function(value) {
              return formatCurrency(value);
            }
          }
        },
        y: {
          stacked: true
        }
      }
    }
  });
}

let happyFlagCCChartInstance = null;
function renderHappyFlagCCChart() {
  const canvas = document.getElementById('happy-flag-cc-chart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (happyFlagCCChartInstance) happyFlagCCChartInstance.destroy();

  const ccNames = ['Hatairat', 'Nattadit', 'Onin', 'Pattaraporn'];
  const flagOrder = ['Happy ต่อแน่', '50/50', 'ไม่ Happy', 'ยังไม่รู้'];
  const flagColors = ['#22c55e', '#f59e0b', '#ef4444', '#d1d5db'];

  const datasets = flagOrder.map((flag, i) => {
    return {
      label: flag,
      data: ccNames.map(cc => {
        return portfolioData.filter(d => d.cc === cc && (d.cc_happy_flag || 'ยังไม่รู้') === flag).length;
      }),
      backgroundColor: flagColors[i],
      borderWidth: 1,
      borderColor: '#fff'
    };
  });

  happyFlagCCChartInstance = new Chart(ctx, {
    type: 'bar',
    data: { labels: ccNames, datasets: datasets },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: { position: 'bottom', labels: { font: { family: 'Sarabun', size: 13 }, padding: 16 } },
        tooltip: {
          callbacks: {
            label: function(context) {
              const total = context.chart.data.datasets.reduce((sum, ds) => sum + ds.data[context.dataIndex], 0);
              const pct = ((context.parsed.y / total) * 100).toFixed(1);
              return context.dataset.label + ': ' + context.parsed.y + ' เจ้า (' + pct + '%)';
            }
          }
        }
      },
      scales: {
        x: { stacked: true, grid: { display: false }, ticks: { font: { family: 'Sarabun', size: 13, weight: '600' } } },
        y: { stacked: true, ticks: { font: { family: 'Sarabun' } }, title: { display: true, text: 'จำนวนลูกค้า (เจ้า)', font: { family: 'Sarabun', size: 13 } } }
      }
    }
  });
}

function renderMonthlyRoadmap() {
  const container = document.getElementById('monthly-roadmap');
  container.innerHTML = '';

  const months = ['2026-03', '2026-04', '2026-05', '2026-06'];
  const monthLabels = {
    '2026-03': 'มี.ค. 2026',
    '2026-04': 'เม.ย. 2026',
    '2026-05': 'พ.ค. 2026',
    '2026-06': 'มิ.ย. 2026'
  };

  months.forEach(month => {
    const monthDate = new Date(month + '-01');
    const monthEnd = new Date(monthDate.getFullYear(), monthDate.getMonth() + 1, 0);

    // Count renewals for this month
    const renewedCount = portfolioData.filter(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      return item.renewal_status === 'RENEWED' &&
             itemExpire >= monthDate &&
             itemExpire <= monthEnd;
    }).length;

    // Count pipeline for this month
    const pipelineCount = portfolioData.filter(item => {
      const itemExpire = new Date(item.expire_month + '-01');
      return item.renewal_status === 'NONE' &&
             itemExpire >= monthDate &&
             itemExpire <= monthEnd;
    }).length;

    const pipelineValue = portfolioData
      .filter(item => {
        const itemExpire = new Date(item.expire_month + '-01');
        return item.renewal_status === 'NONE' &&
               itemExpire >= monthDate &&
               itemExpire <= monthEnd;
      })
      .reduce((sum, item) => sum + (item.price || 0), 0);

    const card = document.createElement('div');
    card.style.cssText = `
      background: white;
      padding: 16px;
      border-radius: 8px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.1);
      border-top: 3px solid #059669;
    `;
    card.innerHTML = `
      <div style="font-weight: 700; color: #1f2937; margin-bottom: 12px; font-size: 14px;">${monthLabels[month]}</div>
      <div style="font-size: 12px; color: #666; margin-bottom: 4px;">ต่ออายุแล้ว: <span style="font-weight: 600; color: #10b981;">${renewedCount}</span> รายการ</div>
      <div style="font-size: 12px; color: #666; margin-bottom: 4px;">Pipeline: <span style="font-weight: 600; color: #059669;">${pipelineCount}</span> รายการ</div>
      <div style="font-size: 12px; color: #666; margin-bottom: 8px;">มูลค่า: <span style="font-weight: 600; color: #059669;">${formatCurrency(pipelineValue)}</span></div>
      <div style="background-color: #e5e7eb; border-radius: 4px; height: 8px; overflow: hidden;">
        <div style="background-color: #059669; height: 100%; width: ${(pipelineCount / Math.max(10, pipelineCount + renewedCount)) * 100}%;"></div>
      </div>
    `;
    container.appendChild(card);
  });
}

// formatCurrency - using main declaration above


