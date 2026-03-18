        // ===== TAB 2: AE VIEW FUNCTIONS =====

let selectedAEMonth = '2026-03';
let aeCharts = {};

function initializeAE() {
    aeInitialized = true;
    selectAEMonth('2026-03', document.querySelector('.ae-month-btn[data-month="2026-03"]'));
}

function selectAEMonth(month, btn) {
    selectedAEMonth = month;

    // Update button active states
    document.querySelectorAll('.ae-month-btn').forEach(b => {
        b.classList.remove('active');
    });
    if (btn) {
        btn.classList.add('active');
    }

    // Get data for selected month
    const monthData = aeData.filter(d => d.month === month);

    // Render all components
    renderAEKPI(monthData);
    renderAEMonthlyChart();
    renderAELeaderboard(monthData);
    renderAETable(monthData);
}

function renderAEKPI(data) {
    const container = document.getElementById('ae-kpi-container');
    if (!container) return;

    // Calculate totals
    const totalValue = data.reduce((sum, d) => sum + d.current_value, 0);
    const totalCom = data.reduce((sum, d) => sum + d.current_com, 0);
    const target = 10000000;
    const difference = totalValue - target;
    const progress = Math.min((totalValue / target) * 100, 100);

    // Determine progress bar color
    let progressColor = '#27ae60'; // green
    if (progress < 50) {
        progressColor = '#e74c3c'; // red
    } else if (progress < 80) {
        progressColor = '#e67e22'; // orange
    }

    container.innerHTML = `
        <div class="kpi-card">
            <div class="kpi-label">ยอดต่อสัญญา Current</div>
            <div class="kpi-value">${formatCurrency(totalValue)}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">เป้า 10 ล้าน</div>
            <div class="kpi-progress-container">
                <div class="kpi-progress-bar">
                    <div class="kpi-progress-fill" style="width: ${progress}%; background-color: ${progressColor};"></div>
                </div>
                <div class="kpi-progress-text">${progress.toFixed(1)}%</div>
            </div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">จำนวนเจ้าที่ขายได้</div>
            <div class="kpi-value">${totalCom}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">ผลต่างจากเป้า</div>
            <div class="kpi-value" style="color: ${difference >= 0 ? '#27ae60' : '#e74c3c'};">
                ${difference >= 0 ? '+' : ''}${formatCurrency(difference)}
            </div>
        </div>
    `;
}

function renderAEMonthlyChart() {
    const canvas = document.getElementById('ae-monthly-chart');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');

    // Calculate monthly totals
    const months = ['2026-01', '2026-02', '2026-03'];
    const monthLabels = ['ม.ค. 2026', 'ก.พ. 2026', 'มี.ค. 2026'];
    const monthValues = months.map(month => {
        return aeData.filter(d => d.month === month).reduce((sum, d) => sum + d.current_value, 0);
    });

    const target = 10000000;
    const colors = monthValues.map(val => val >= target ? '#27ae60' : '#e67e22');

    // Destroy previous chart if exists
    if (aeCharts.monthlyChart) {
        aeCharts.monthlyChart.destroy();
    }

    aeCharts.monthlyChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: monthLabels,
            datasets: [
                {
                    label: 'ยอดต่อสัญญา Current',
                    data: monthValues,
                    backgroundColor: colors,
                    borderColor: colors,
                    borderWidth: 1
                },
                {
                    label: 'เป้า 10 ล้าน',
                    type: 'line',
                    data: [target, target, target],
                    borderColor: '#e74c3c',
                    borderWidth: 3,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 4,
                    pointBackgroundColor: '#e74c3c',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: true,
                    position: 'bottom'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return (value / 1000000).toFixed(1) + 'M';
                        }
                    }
                }
            }
        }
    });
}

function renderAELeaderboard(data) {
    const canvas = document.getElementById('ae-leaderboard-chart');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');

    // Filter AEs with value > 0 and sort by value descending
    const sortedData = data.filter(d => d.current_value > 0)
        .sort((a, b) => b.current_value - a.current_value)
        .slice(0, 15); // Show top 15

    const labels = sortedData.map(d => d.ae);
    const values = sortedData.map(d => d.current_value);

    // Destroy previous chart if exists
    if (aeCharts.leaderboardChart) {
        aeCharts.leaderboardChart.destroy();
    }

    aeCharts.leaderboardChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'มูลค่า Current',
                    data: values,
                    backgroundColor: '#e67e22',
                    borderColor: '#d35400',
                    borderWidth: 1
                }
            ]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: true,
                    position: 'bottom'
                }
            },
            scales: {
                x: {
                    ticks: {
                        callback: function(value) {
                            return (value / 1000000).toFixed(1) + 'M';
                        }
                    }
                }
            }
        }
    });
}

function renderAETable(data) {
    const container = document.getElementById('ae-table-container');
    if (!container) return;

    // Filter out AEs with all zeros and sort by current_value descending
    const filteredData = data.filter(d =>
        d.current_com > 0 || d.current_value > 0 || d.current_db_com > 0 ||
        d.current_db_value > 0 || d.total_com > 0 || d.total_value > 0
    ).sort((a, b) => b.current_value - a.current_value);

    // Calculate team totals
    const teamTotals = {
        current_com: filteredData.reduce((sum, d) => sum + d.current_com, 0),
        current_value: filteredData.reduce((sum, d) => sum + d.current_value, 0),
        current_db_value: filteredData.reduce((sum, d) => sum + d.current_db_value, 0),
        total_com: filteredData.reduce((sum, d) => sum + d.total_com, 0),
        total_value: filteredData.reduce((sum, d) => sum + d.total_value, 0)
    };

    let html = `
        <table class="ae-table">
            <thead>
                <tr>
                    <th>ลำดับ</th>
                    <th>AE</th>
                    <th>จำนวนเจ้า(Current)</th>
                    <th>มูลค่า Current</th>
                    <th>มูลค่า DB</th>
                    <th>จำนวน Total</th>
                    <th>มูลค่า Total</th>
                </tr>
            </thead>
            <tbody>
    `;

    filteredData.forEach((row, index) => {
        html += `
            <tr>
                <td>${index + 1}</td>
                <td>${row.ae}</td>
                <td>${row.current_com}</td>
                <td>${formatCurrency(row.current_value)}</td>
                <td>${formatCurrency(row.current_db_value)}</td>
                <td>${row.total_com}</td>
                <td>${formatCurrency(row.total_value)}</td>
            </tr>
        `;
    });

    // Add team total row
    html += `
        <tr class="table-total-row">
            <td colspan="1"></td>
            <td><strong>ทีมรวม</strong></td>
            <td><strong>${teamTotals.current_com}</strong></td>
            <td><strong>${formatCurrency(teamTotals.current_value)}</strong></td>
            <td><strong>${formatCurrency(teamTotals.current_db_value)}</strong></td>
            <td><strong>${teamTotals.total_com}</strong></td>
            <td><strong>${formatCurrency(teamTotals.total_value)}</strong></td>
        </tr>
    `;

    html += `
            </tbody>
        </table>
    `;

    container.innerHTML = html;
}

