        // ===== TAB 3: BRIDGE VIEW FUNCTIONS =====
// Tab 3: CC↔AE Bridge Analysis
// Pure JS for bridge deals analysis - 303 renewed deals


function initializeBridge() {
    bridgeInitialized = true;
    renderBridgeKPIs();
    renderBridgeHeatmap();
    renderLeadTimeAnalysis();
    renderRevenueSourceAnalysis();
    renderBridgeTable();
}

function renderBridgeKPIs() {
    if (!window.bridgeData || window.bridgeData.length === 0) return;

    const data = window.bridgeData;

    // Calculate KPIs
    const total = data.length;

    const beforeExpiry = data.filter(d => {
        const rec = parseInt(d.received_month.split('-')[1]);
        const exp = parseInt(d.expire_month.split('-')[1]);
        return rec < exp;
    }).length;
    const beforePercent = ((beforeExpiry / total) * 100).toFixed(1);

    const sameMonth = data.filter(d => {
        const rec = d.received_month.split('-')[1];
        const exp = d.expire_month.split('-')[1];
        return rec === exp;
    }).length;

    const afterExpiry = data.filter(d => {
        const rec = parseInt(d.received_month.split('-')[1]);
        const exp = parseInt(d.expire_month.split('-')[1]);
        return rec > exp;
    }).length;

    const kpiContainer = document.getElementById('bridge-kpi-container');
    if (!kpiContainer) return;

    const totalPrice = data.reduce((sum, d) => sum + (d.price || 0), 0);

    kpiContainer.innerHTML = `
        <div class="kpi-card">
            <div class="kpi-label">Total Renewed Deals</div>
            <div class="kpi-value">${total}</div>
            <div class="kpi-subtitle">หมายเหตุ: ปิดสำเร็จ</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">ปิดก่อนหมดอายุ</div>
            <div class="kpi-value">${beforeExpiry}</div>
            <div class="kpi-subtitle">${beforePercent}% of total</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">ปิดเดือนเดียวกัน</div>
            <div class="kpi-value">${sameMonth}</div>
            <div class="kpi-subtitle">${((sameMonth / total) * 100).toFixed(1)}% of total</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">ปิดหลังหมดอายุ</div>
            <div class="kpi-value">${afterExpiry}</div>
            <div class="kpi-subtitle">${((afterExpiry / total) * 100).toFixed(1)}% of total</div>
        </div>
    `;
}

function renderBridgeHeatmap() {
    if (!window.bridgeData || window.bridgeData.length === 0) return;

    const data = window.bridgeData;
    const receivedMonths = ['2026-01', '2026-02', '2026-03'];
    const expireMonths = Array.from(new Set(data.map(d => d.expire_month))).filter(m => m !== 'unknown').sort();

    // Create heatmap matrix
    const matrix = {};
    expireMonths.forEach(em => {
        matrix[em] = {};
        receivedMonths.forEach(rm => {
            matrix[em][rm] = 0;
        });
    });

    // Fill matrix with price sums
    data.forEach(d => {
        if (d.expire_month !== 'unknown' && matrix[d.expire_month]) {
            matrix[d.expire_month][d.received_month] = (matrix[d.expire_month][d.received_month] || 0) + (d.price || 0);
        }
    });

    // Find max value for color intensity
    let maxValue = 0;
    Object.values(matrix).forEach(row => {
        Object.values(row).forEach(val => {
            if (val > maxValue) maxValue = val;
        });
    });

    // Generate heatmap HTML
    const container = document.getElementById('bridge-heatmap');
    if (!container) return;

    let html = '<table class="heatmap-table"><thead><tr><th>Expire Month</th>';
    receivedMonths.forEach(rm => {
        html += `<th>${rm.split('-')[1]}</th>`;
    });
    html += '</tr></thead><tbody>';

    expireMonths.forEach(em => {
        html += `<tr><td class="month-label">${em.split('-')[1]}</td>`;
        receivedMonths.forEach(rm => {
            const value = matrix[em][rm];
            const intensity = value === 0 ? 0 : (value / maxValue);
            const opacity = Math.max(0.1, intensity);
            const bgColor = `rgba(124, 58, 237, ${opacity * 0.8})`;
            const displayValue = value === 0 ? '-' : formatCurrency(value);
            html += `<td style="background-color: ${bgColor}; color: ${intensity > 0.5 ? '#fff' : '#000'};">${displayValue}</td>`;
        });
        html += '</tr>';
    });

    html += '</tbody></table>';
    container.innerHTML = html;
}

function renderLeadTimeAnalysis() {
    if (!window.bridgeData || window.bridgeData.length === 0) return;

    const data = window.bridgeData;
    const expireMonths = Array.from(new Set(data.map(d => d.expire_month)))
        .filter(m => m !== 'unknown' && m.startsWith('2026'))
        .sort();

    const container = document.getElementById('lead-time-analysis');
    if (!container) return;

    let html = '<div class="lead-time-container">';

    expireMonths.forEach(em => {
        const monthDeals = data.filter(d => d.expire_month === em);
        const green3plus = monthDeals.filter(d => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(em.split('-')[1]);
            return (exp - rec) >= 3;
        }).reduce((sum, d) => sum + (d.price || 0), 0);

        const yellow1to2 = monthDeals.filter(d => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(em.split('-')[1]);
            const diff = exp - rec;
            return diff >= 1 && diff < 3;
        }).reduce((sum, d) => sum + (d.price || 0), 0);

        const orange0 = monthDeals.filter(d => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(em.split('-')[1]);
            return rec === exp;
        }).reduce((sum, d) => sum + (d.price || 0), 0);

        const redNeg = monthDeals.filter(d => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(em.split('-')[1]);
            return rec > exp;
        }).reduce((sum, d) => sum + (d.price || 0), 0);

        const total = green3plus + yellow1to2 + orange0 + redNeg;
        const avgLeadTime = monthDeals.reduce((sum, d) => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(em.split('-')[1]);
            return sum + (exp - rec);
        }, 0) / monthDeals.length;

        html += `
            <div class="lead-time-item">
                <div class="lead-time-month">Expire: ${em.split('-')[1]} (${monthDeals.length} deals)</div>
                <div class="lead-time-bar-container">
                    ${green3plus > 0 ? `<div class="bar-segment" style="width: ${(green3plus / total) * 100}%; background-color: #10b981;"></div>` : ''}
                    ${yellow1to2 > 0 ? `<div class="bar-segment" style="width: ${(yellow1to2 / total) * 100}%; background-color: #eab308;"></div>` : ''}
                    ${orange0 > 0 ? `<div class="bar-segment" style="width: ${(orange0 / total) * 100}%; background-color: #f97316;"></div>` : ''}
                    ${redNeg > 0 ? `<div class="bar-segment" style="width: ${(redNeg / total) * 100}%; background-color: #ef4444;"></div>` : ''}
                </div>
                <div class="lead-time-stats">Avg lead time: ${avgLeadTime.toFixed(1)} months</div>
            </div>
        `;
    });

    html += '</div>';
    container.innerHTML = html;
}

function renderRevenueSourceAnalysis() {
    if (!window.bridgeData || window.bridgeData.length === 0) return;

    const data = window.bridgeData;
    const receivedMonths = ['2026-01', '2026-02', '2026-03'];
    const container = document.getElementById('revenue-source-analysis');
    if (!container) return;

    let html = '<div class="revenue-source-container">';

    receivedMonths.forEach(rm => {
        const monthDeals = data.filter(d => d.received_month === rm);
        const expireBreakdown = {};

        monthDeals.forEach(d => {
            const em = d.expire_month;
            expireBreakdown[em] = (expireBreakdown[em] || 0) + (d.price || 0);
        });

        const sortedExpires = Object.keys(expireBreakdown).sort();
        const totalRevenue = monthDeals.reduce((sum, d) => sum + (d.price || 0), 0);

        html += `<div class="revenue-card">
            <div class="revenue-month">Received: ${rm.split('-')[1]}</div>
            <div class="revenue-amount">${formatCurrency(totalRevenue)}</div>
            <div class="revenue-breakdown">`;

        sortedExpires.forEach(em => {
            const amount = expireBreakdown[em];
            const pct = ((amount / totalRevenue) * 100).toFixed(1);
            html += `<div class="breakdown-item">
                <span class="expire-label">Exp ${em.split('-')[1]}</span>
                <div class="breakdown-bar" style="background: linear-gradient(90deg, #7c3aed 0%, #a78bfa 100%); width: ${pct}%;"></div>
                <span class="breakdown-pct">${pct}%</span>
            </div>`;
        });

        html += '</div></div>';
    });

    html += '</div>';
    container.innerHTML = html;
}

function renderBridgeTable() {
    if (!window.bridgeData || window.bridgeData.length === 0) return;

    const data = window.bridgeData;
    const pageSize = 15;
    let currentPage = 1;

    const container = document.getElementById('bridge-table-container');
    if (!container) return;

    function renderPage(page) {
        const start = (page - 1) * pageSize;
        const end = start + pageSize;
        const pageData = data.slice(start, end);

        let html = '<div class="table-wrapper"><table class="bridge-detail-table"><thead><tr>';
        html += '<th>Company</th><th>CC</th><th>AE</th><th>Grade</th><th>Deal Price</th><th>Prev Value</th><th>Expire</th><th>Received</th><th>Lead Time</th>';
        html += '</tr></thead><tbody>';

        pageData.forEach(d => {
            const rec = parseInt(d.received_month.split('-')[1]);
            const exp = parseInt(d.expire_month.split('-')[1]);
            const leadTime = exp - rec;
            let leadColor = '#10b981';
            if (leadTime >= 3) leadColor = '#10b981';
            else if (leadTime >= 1 && leadTime < 3) leadColor = '#eab308';
            else if (leadTime === 0) leadColor = '#f97316';
            else leadColor = '#ef4444';

            const companyLink = d.link ? `<a href="${d.link}" target="_blank">${d.company}</a>` : d.company;

            html += `<tr>
                <td class="company-cell">${companyLink}</td>
                <td>${d.cc || '-'}</td>
                <td>${d.ae || '-'}</td>
                <td>${d.grade || '-'}</td>
                <td class="price-cell">${formatCurrency(d.price)}</td>
                <td class="price-cell">${d.prev_value ? formatCurrency(d.prev_value) : '-'}</td>
                <td>${d.expire_month.split('-')[1]}</td>
                <td>${d.received_month.split('-')[1]}</td>
                <td style="color: ${leadColor}; font-weight: bold;">${leadTime}</td>
            </tr>`;
        });

        html += '</tbody></table></div>';

        // Pagination
        const totalPages = Math.ceil(data.length / pageSize);
        html += '<div class="pagination">';
        for (let i = 1; i <= totalPages; i++) {
            const active = i === currentPage ? 'active' : '';
            html += `<button class="page-btn ${active}" onclick="window.bridgePageClick && window.bridgePageClick(${i})">${i}</button>`;
        }
        html += `<span class="page-info">Page ${currentPage} of ${totalPages} (${data.length} total)</span></div>`;

        container.innerHTML = html;
    }

    window.bridgePageClick = function(page) {
        currentPage = page;
        renderPage(page);
    };

    renderPage(1);
}

// Helper function to format currency (assumes global formatCurrency exists)
if (typeof formatCurrency === 'undefined') {
    window.formatCurrency = function(value) {
        if (!value) return '฿0';
        return '฿' + value.toLocaleString('th-TH');
    };
}

