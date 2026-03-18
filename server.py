#!/usr/bin/env python3
"""
Revenue Action Dashboard Server
================================
Real-time shared dashboard with feedback update capability.

Usage:
    python3 server.py

Then open in browser:
    http://localhost:8080        (from this machine)
    http://<your-ip>:8080       (from other machines on the same network)

Press Ctrl+C to stop the server.
"""

import os
import json
import sqlite3
import re
import tornado.ioloop
import tornado.web
import tornado.websocket
from datetime import datetime

# ============================================================
# CONFIGURATION
# ============================================================
PORT = 8080
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DASHBOARD_FILE = os.path.join(SCRIPT_DIR, 'Renewal_Dashboard.html')
DB_FILE = os.path.join(SCRIPT_DIR, 'feedback.db')

# Connected WebSocket clients
ws_clients = set()


# ============================================================
# DATABASE
# ============================================================
def init_db():
    """Initialize SQLite database for feedback storage."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_link TEXT NOT NULL,
            field_name TEXT NOT NULL,
            field_value TEXT,
            updated_by TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(company_link, field_name)
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS feedback_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_link TEXT NOT NULL,
            company_name TEXT DEFAULT '',
            field_name TEXT NOT NULL,
            old_value TEXT,
            new_value TEXT,
            updated_by TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()


def get_all_feedback():
    """Get all feedback records as dict keyed by company_link."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT company_link, field_name, field_value, updated_by, updated_at FROM feedback')
    rows = c.fetchall()
    conn.close()

    result = {}
    for link, field, value, by, at in rows:
        if link not in result:
            result[link] = {}
        result[link][field] = {
            'value': value,
            'updated_by': by,
            'updated_at': at
        }
    return result


def save_feedback(company_link, company_name, updates, updated_by=''):
    """Save feedback updates for a company."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    for field_name, new_value in updates.items():
        # Get old value for logging
        c.execute('SELECT field_value FROM feedback WHERE company_link=? AND field_name=?',
                  (company_link, field_name))
        row = c.fetchone()
        old_value = row[0] if row else ''

        # Upsert feedback
        c.execute('''
            INSERT INTO feedback (company_link, field_name, field_value, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(company_link, field_name)
            DO UPDATE SET field_value=?, updated_by=?, updated_at=?
        ''', (company_link, field_name, new_value, updated_by, now,
              new_value, updated_by, now))

        # Log the change
        c.execute('''
            INSERT INTO feedback_log (company_link, company_name, field_name, old_value, new_value, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (company_link, company_name, field_name, old_value, new_value, updated_by, now))

    conn.commit()
    conn.close()
    return now


def get_feedback_log(limit=100):
    """Get recent feedback change log."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        SELECT company_name, field_name, old_value, new_value, updated_by, updated_at
        FROM feedback_log ORDER BY updated_at DESC LIMIT ?
    ''', (limit,))
    rows = c.fetchall()
    conn.close()
    return [
        {
            'company_name': r[0], 'field_name': r[1],
            'old_value': r[2], 'new_value': r[3],
            'updated_by': r[4], 'updated_at': r[5]
        }
        for r in rows
    ]


# ============================================================
# FEEDBACK UI INJECTION
# ============================================================
FEEDBACK_CSS = '''
<style>
/* ===== Feedback System Styles ===== */
.fb-btn {
    background: #2c7da0; color: white; border: none; border-radius: 4px;
    padding: 4px 10px; cursor: pointer; font-size: 11px; font-family: 'Sarabun', sans-serif;
    font-weight: 500; transition: all 0.2s;
}
.fb-btn:hover { background: #1a5f7a; transform: scale(1.05); }
.fb-btn-sm { padding: 2px 8px; font-size: 10px; }

/* Modal Overlay */
.fb-overlay {
    display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    background: rgba(0,0,0,0.5); z-index: 10000; justify-content: center; align-items: center;
}
.fb-overlay.active { display: flex; }

/* Modal Box */
.fb-modal {
    background: white; border-radius: 12px; width: 700px; max-width: 95vw;
    max-height: 90vh; overflow-y: auto; box-shadow: 0 20px 60px rgba(0,0,0,0.3);
    font-family: 'Sarabun', sans-serif;
}
.fb-modal-header {
    background: linear-gradient(135deg, #1a3a5f 0%, #2c7da0 100%);
    color: white; padding: 20px 25px; border-radius: 12px 12px 0 0;
}
.fb-modal-header h3 { font-size: 18px; margin-bottom: 4px; }
.fb-modal-header .fb-company-name { font-size: 14px; opacity: 0.85; }
.fb-modal-body { padding: 25px; }
.fb-modal-footer {
    padding: 15px 25px; border-top: 1px solid #eee; display: flex;
    justify-content: space-between; align-items: center;
}

/* Form Fields */
.fb-field-group { margin-bottom: 18px; }
.fb-field-label {
    font-size: 12px; font-weight: 600; color: #555; text-transform: uppercase;
    letter-spacing: 0.5px; margin-bottom: 6px;
}
.fb-field-row { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
.fb-select, .fb-input, .fb-textarea {
    width: 100%; padding: 10px 12px; border: 1px solid #ddd; border-radius: 6px;
    font-family: 'Sarabun', sans-serif; font-size: 14px; transition: border-color 0.2s;
}
.fb-select:focus, .fb-input:focus, .fb-textarea:focus {
    border-color: #2c7da0; outline: none; box-shadow: 0 0 0 3px rgba(44,125,160,0.1);
}
.fb-textarea { resize: vertical; min-height: 80px; }

.fb-btn-save {
    background: #048a81; color: white; border: none; border-radius: 6px;
    padding: 10px 30px; cursor: pointer; font-size: 14px; font-weight: 600;
    font-family: 'Sarabun', sans-serif; transition: all 0.2s;
}
.fb-btn-save:hover { background: #037a72; }
.fb-btn-cancel {
    background: #f0f0f0; color: #555; border: none; border-radius: 6px;
    padding: 10px 20px; cursor: pointer; font-size: 14px; font-family: 'Sarabun', sans-serif;
}
.fb-btn-cancel:hover { background: #e0e0e0; }

/* Updated indicator */
.fb-updated { color: #048a81; font-size: 10px; font-style: italic; }

/* User name prompt */
.fb-user-bar {
    position: fixed; bottom: 0; left: 0; right: 0; background: #1a3a5f; color: white;
    padding: 8px 20px; display: flex; align-items: center; gap: 10px; z-index: 9999;
    font-family: 'Sarabun', sans-serif; font-size: 13px;
    box-shadow: 0 -2px 10px rgba(0,0,0,0.15);
}
.fb-user-bar input {
    background: rgba(255,255,255,0.15); border: 1px solid rgba(255,255,255,0.3);
    color: white; padding: 4px 10px; border-radius: 4px; font-size: 13px;
    font-family: 'Sarabun', sans-serif; width: 150px;
}
.fb-user-bar input::placeholder { color: rgba(255,255,255,0.5); }
.fb-user-bar .fb-status { margin-left: auto; font-size: 11px; opacity: 0.7; }
.fb-user-bar .fb-status.connected { color: #4ade80; opacity: 1; }
.fb-user-bar .fb-status.disconnected { color: #f87171; opacity: 1; }

/* Activity feed */
.fb-activity-btn {
    background: rgba(255,255,255,0.15); border: 1px solid rgba(255,255,255,0.3);
    color: white; padding: 4px 12px; border-radius: 4px; cursor: pointer;
    font-size: 12px; font-family: 'Sarabun', sans-serif;
}
.fb-activity-panel {
    display: none; position: fixed; bottom: 45px; right: 20px; width: 400px;
    max-height: 400px; background: white; border-radius: 8px;
    box-shadow: 0 5px 30px rgba(0,0,0,0.2); z-index: 9998; overflow-y: auto;
    font-family: 'Sarabun', sans-serif;
}
.fb-activity-panel.active { display: block; }
.fb-activity-panel h4 {
    padding: 12px 15px; margin: 0; background: #f8f8f8;
    border-bottom: 1px solid #eee; font-size: 14px; color: #333;
    position: sticky; top: 0;
}
.fb-activity-item {
    padding: 10px 15px; border-bottom: 1px solid #f0f0f0; font-size: 12px;
}
.fb-activity-item:last-child { border-bottom: none; }
.fb-activity-item .fb-act-company { font-weight: 600; color: #1a3a5f; }
.fb-activity-item .fb-act-field { color: #2c7da0; }
.fb-activity-item .fb-act-time { color: #999; font-size: 11px; }
.fb-activity-item .fb-act-by { color: #048a81; font-weight: 500; }

/* Toast notification */
.fb-toast {
    position: fixed; top: 20px; right: 20px; background: #048a81; color: white;
    padding: 12px 20px; border-radius: 8px; font-family: 'Sarabun', sans-serif;
    font-size: 14px; z-index: 10001; transform: translateX(120%); transition: transform 0.3s;
    box-shadow: 0 4px 15px rgba(0,0,0,0.2);
}
.fb-toast.show { transform: translateX(0); }

body { padding-bottom: 45px; }
</style>
'''

FEEDBACK_JS = '''
<div class="fb-overlay" id="fbOverlay">
    <div class="fb-modal">
        <div class="fb-modal-header">
            <h3>อัพเดต Feedback</h3>
            <div class="fb-company-name" id="fbCompanyName"></div>
        </div>
        <div class="fb-modal-body">
            <div class="fb-field-row">
                <div class="fb-field-group">
                    <div class="fb-field-label">CC Happy Flag</div>
                    <select class="fb-select" id="fb_cc_happy_flag">
                        <option value="">-- เลือก --</option>
                        <option value="Happy">Happy</option>
                        <option value="ไม่ Happy">ไม่ Happy</option>
                        <option value="50/50">50/50</option>
                        <option value="ยังไม่รู้">ยังไม่รู้</option>
                    </select>
                </div>
                <div class="fb-field-group">
                    <div class="fb-field-label">Potential Status</div>
                    <select class="fb-select" id="fb_potential_status">
                        <option value="">-- เลือก --</option>
                        <option value="received">Received</option>
                        <option value="interesting">Interesting</option>
                        <option value="potential next month">Potential Next Month</option>
                        <option value="not now">Not Now</option>
                        <option value="failed">Failed</option>
                        <option value="N/A">N/A</option>
                    </select>
                </div>
            </div>
            <div class="fb-field-row">
                <div class="fb-field-group">
                    <div class="fb-field-label">Renewal Status</div>
                    <select class="fb-select" id="fb_renewal_status">
                        <option value="">-- เลือก --</option>
                        <option value="NONE">NONE</option>
                        <option value="RENEWED">RENEWED</option>
                        <option value="CANCEL">CANCEL</option>
                        <option value="PENDING">PENDING</option>
                    </select>
                </div>
                <div class="fb-field-group">
                    <div class="fb-field-label">Renewal Value</div>
                    <input type="number" class="fb-input" id="fb_renewal_value" placeholder="0">
                </div>
            </div>
            <div class="fb-field-row">
                <div class="fb-field-group">
                    <div class="fb-field-label">HRSay Potential</div>
                    <select class="fb-select" id="fb_hrsay_potential">
                        <option value="">-- เลือก --</option>
                        <option value="interesting">Interesting</option>
                        <option value="received">Received</option>
                        <option value="not now">Not Now</option>
                        <option value="failed">Failed</option>
                        <option value="N/A">N/A</option>
                    </select>
                </div>
                <div class="fb-field-group">
                    <div class="fb-field-label">HRSay Potential Value</div>
                    <input type="number" class="fb-input" id="fb_hrsay_potential_val" placeholder="0">
                </div>
            </div>
            <div class="fb-field-group">
                <div class="fb-field-label">Pain Point</div>
                <select class="fb-select" id="fb_pain_point">
                    <option value="">-- เลือก --</option>
                    <option value="อยู่ระหว่างพิจารณา">อยู่ระหว่างพิจารณา</option>
                    <option value="ไม่มี Budget">ไม่มี Budget</option>
                    <option value="ไม่ค่อยใช้งาน">ไม่ค่อยใช้งาน</option>
                    <option value="ใช้คู่แข่ง">ใช้คู่แข่ง</option>
                    <option value="HR ลาออก">HR ลาออก</option>
                    <option value="ไม่มี Pain Point">ไม่มี Pain Point</option>
                </select>
            </div>
            <div class="fb-field-group">
                <div class="fb-field-label">หมายเหตุเพิ่มเติม (Note)</div>
                <textarea class="fb-textarea" id="fb_note" placeholder="บันทึกหลังคุยกับลูกค้า..."></textarea>
            </div>
            <div class="fb-field-group">
                <div class="fb-field-label">วันที่คุยล่าสุด (Last Contact Date)</div>
                <input type="date" class="fb-input" id="fb_last_contact_date">
            </div>
        </div>
        <div class="fb-modal-footer">
            <button class="fb-btn-cancel" onclick="fbCloseModal()">ยกเลิก</button>
            <button class="fb-btn-save" onclick="fbSave()">บันทึก</button>
        </div>
    </div>
</div>

<div class="fb-user-bar">
    <span>ชื่อผู้ใช้:</span>
    <input type="text" id="fbUserName" placeholder="ใส่ชื่อคุณ..." value="">
    <button class="fb-activity-btn" onclick="fbToggleActivity()">ประวัติการอัพเดต</button>
    <span class="fb-status disconnected" id="fbStatus">● Disconnected</span>
</div>

<div class="fb-activity-panel" id="fbActivityPanel">
    <h4>ประวัติการอัพเดตล่าสุด</h4>
    <div id="fbActivityList"></div>
</div>

<div class="fb-toast" id="fbToast"></div>

<script>
// ===== FEEDBACK SYSTEM =====
var fbCurrentLink = '';
var fbCurrentCompany = '';
var fbWebSocket = null;
var fbAllFeedback = {};
var fbFieldIds = ['cc_happy_flag', 'potential_status', 'renewal_status', 'renewal_value',
                  'hrsay_potential', 'hrsay_potential_val', 'pain_point', 'note', 'last_contact_date'];

// Initialize user name from localStorage
(function() {
    var saved = localStorage.getItem('fb_username');
    if (saved) document.getElementById('fbUserName').value = saved;
    document.getElementById('fbUserName').addEventListener('change', function() {
        localStorage.setItem('fb_username', this.value);
    });
})();

// ===== WebSocket Connection =====
function fbConnect() {
    var protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    fbWebSocket = new WebSocket(protocol + '//' + location.host + '/ws');

    fbWebSocket.onopen = function() {
        document.getElementById('fbStatus').textContent = '● Connected';
        document.getElementById('fbStatus').className = 'fb-status connected';
    };

    fbWebSocket.onclose = function() {
        document.getElementById('fbStatus').textContent = '● Disconnected';
        document.getElementById('fbStatus').className = 'fb-status disconnected';
        setTimeout(fbConnect, 3000);
    };

    fbWebSocket.onmessage = function(e) {
        var msg = JSON.parse(e.data);
        if (msg.type === 'feedback_update') {
            // Apply the update to our local data
            var link = msg.company_link;
            if (!fbAllFeedback[link]) fbAllFeedback[link] = {};
            for (var field in msg.updates) {
                fbAllFeedback[link][field] = {
                    value: msg.updates[field],
                    updated_by: msg.updated_by,
                    updated_at: msg.updated_at
                };
            }
            fbApplyFeedbackToUI(link);
            fbShowToast(msg.updated_by + ' อัพเดต ' + msg.company_name);
            fbLoadActivity();
        }
    };
}

// ===== Modal Functions =====
function fbOpenModal(link, companyName, currentData) {
    fbCurrentLink = link;
    fbCurrentCompany = companyName;
    document.getElementById('fbCompanyName').textContent = companyName;

    // Pre-fill with current values from data + feedback overrides
    var fb = fbAllFeedback[link] || {};
    document.getElementById('fb_cc_happy_flag').value = (fb.cc_happy_flag && fb.cc_happy_flag.value) || currentData.cc_happy_flag || '';
    document.getElementById('fb_potential_status').value = (fb.potential_status && fb.potential_status.value) || currentData.potential_status || '';
    document.getElementById('fb_renewal_status').value = (fb.renewal_status && fb.renewal_status.value) || currentData.renewal_status || '';
    document.getElementById('fb_renewal_value').value = (fb.renewal_value && fb.renewal_value.value) || currentData.renewal_value || 0;
    document.getElementById('fb_hrsay_potential').value = (fb.hrsay_potential && fb.hrsay_potential.value) || currentData.hrsay_potential || '';
    document.getElementById('fb_hrsay_potential_val').value = (fb.hrsay_potential_val && fb.hrsay_potential_val.value) || currentData.hrsay_potential_val || 0;
    document.getElementById('fb_pain_point').value = (fb.pain_point && fb.pain_point.value) || currentData.pain_point || '';
    document.getElementById('fb_note').value = (fb.note && fb.note.value) || '';
    document.getElementById('fb_last_contact_date').value = (fb.last_contact_date && fb.last_contact_date.value) || new Date().toISOString().split('T')[0];

    document.getElementById('fbOverlay').classList.add('active');
}

function fbCloseModal() {
    document.getElementById('fbOverlay').classList.remove('active');
}

function fbSave() {
    var updates = {};
    fbFieldIds.forEach(function(field) {
        var el = document.getElementById('fb_' + field);
        if (el && el.value !== '') {
            updates[field] = el.value;
        }
    });

    var userName = document.getElementById('fbUserName').value || 'Anonymous';

    fetch('/api/feedback', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            company_link: fbCurrentLink,
            company_name: fbCurrentCompany,
            updates: updates,
            updated_by: userName
        })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            fbCloseModal();
            fbShowToast('บันทึกสำเร็จ!');
        }
    })
    .catch(function(err) {
        alert('เกิดข้อผิดพลาด: ' + err);
    });
}

// ===== Apply feedback overrides to UI =====
function fbApplyFeedbackToUI(link) {
    // Find all table rows with this link and update visual indicators
    var rows = document.querySelectorAll('tr[data-link="' + link + '"]');
    rows.forEach(function(row) {
        var badge = row.querySelector('.fb-updated');
        if (!badge) {
            var firstTd = row.querySelector('td');
            if (firstTd) {
                badge = document.createElement('span');
                badge.className = 'fb-updated';
                firstTd.appendChild(badge);
            }
        }
        if (badge) {
            var fb = fbAllFeedback[link] || {};
            var latestUpdate = '';
            for (var f in fb) {
                if (!latestUpdate || fb[f].updated_at > latestUpdate) {
                    latestUpdate = fb[f].updated_at;
                }
            }
            badge.textContent = ' (อัพเดต: ' + latestUpdate + ')';
        }
    });
}

// ===== Toast Notification =====
function fbShowToast(msg) {
    var toast = document.getElementById('fbToast');
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(function() { toast.classList.remove('show'); }, 3000);
}

// ===== Activity Panel =====
function fbToggleActivity() {
    var panel = document.getElementById('fbActivityPanel');
    panel.classList.toggle('active');
    if (panel.classList.contains('active')) fbLoadActivity();
}

function fbLoadActivity() {
    fetch('/api/feedback/log')
    .then(function(r) { return r.json(); })
    .then(function(data) {
        var html = '';
        data.forEach(function(item) {
            html += '<div class="fb-activity-item">';
            html += '<span class="fb-act-by">' + (item.updated_by || 'Anonymous') + '</span> ';
            html += 'อัพเดต <span class="fb-act-company">' + item.company_name + '</span> ';
            html += '<span class="fb-act-field">' + item.field_name + '</span>: ';
            html += '"' + (item.old_value || '-') + '" → "' + (item.new_value || '-') + '"';
            html += '<br><span class="fb-act-time">' + item.updated_at + '</span>';
            html += '</div>';
        });
        document.getElementById('fbActivityList').innerHTML = html || '<div style="padding:15px;color:#999;">ยังไม่มีประวัติ</div>';
    });
}

// ===== Load initial feedback =====
function fbInit() {
    fetch('/api/feedback')
    .then(function(r) { return r.json(); })
    .then(function(data) {
        fbAllFeedback = data;
        // Apply all feedback to UI
        for (var link in data) {
            fbApplyFeedbackToUI(link);
        }
    });
    fbConnect();
}

// ===== Inject feedback buttons into tables =====
function fbInjectButtons() {
    // Override the table rendering to add feedback buttons
    // This patches the existing renderTable functions
    var origRenderCCTable = typeof renderCCTable === 'function' ? renderCCTable : null;
    var origRenderPortfolioTable = typeof renderPortfolioTable === 'function' ? renderPortfolioTable : null;

    // Watch for table re-renders and inject buttons
    var observer = new MutationObserver(function(mutations) {
        mutations.forEach(function(mut) {
            mut.addedNodes.forEach(function(node) {
                if (node.querySelectorAll) {
                    var rows = node.querySelectorAll('tr[data-link]');
                    rows.forEach(addFeedbackBtnToRow);
                }
            });
        });
    });

    // Observe all tab content areas
    document.querySelectorAll('.tab-content').forEach(function(tc) {
        observer.observe(tc, { childList: true, subtree: true });
    });

    // Also add to existing rows
    document.querySelectorAll('tr').forEach(function(row) {
        var linkCell = row.querySelector('td a[href*="id_emp"]');
        if (linkCell) {
            var link = linkCell.href;
            row.setAttribute('data-link', link);
            addFeedbackBtnToRow(row);
        }
    });
}

function addFeedbackBtnToRow(row) {
    if (row.querySelector('.fb-btn')) return;
    var link = row.getAttribute('data-link');
    if (!link) return;

    var lastTd = row.querySelector('td:last-child');
    if (!lastTd) return;

    var btn = document.createElement('button');
    btn.className = 'fb-btn fb-btn-sm';
    btn.textContent = 'อัพเดต';
    btn.style.marginLeft = '5px';
    btn.onclick = function(e) {
        e.stopPropagation();
        // Find company name from row
        var firstLink = row.querySelector('a');
        var companyName = firstLink ? firstLink.textContent.trim() : 'Unknown';

        // Get current data from the ccData/portfolioData
        var currentData = {};
        var allData = (typeof ccData !== 'undefined' ? ccData : [])
            .concat(typeof portfolioData !== 'undefined' ? portfolioData : []);
        for (var i = 0; i < allData.length; i++) {
            if (allData[i].link === link) {
                currentData = allData[i];
                break;
            }
        }

        fbOpenModal(link, companyName, currentData);
    };

    // Insert button
    var actionDiv = document.createElement('div');
    actionDiv.style.display = 'inline-block';
    actionDiv.appendChild(btn);

    // Add feedback indicator if exists
    if (fbAllFeedback[link]) {
        var indicator = document.createElement('span');
        indicator.className = 'fb-updated';
        indicator.textContent = ' ✓';
        actionDiv.appendChild(indicator);
    }

    lastTd.appendChild(actionDiv);
}

// Initialize on page load
window.addEventListener('load', function() {
    fbInit();
    // Wait a bit for tables to render first
    setTimeout(fbInjectButtons, 1000);
    // Re-inject on tab switches
    document.querySelectorAll('.tab-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
            setTimeout(fbInjectButtons, 500);
        });
    });
});

// Close modal on overlay click
document.getElementById('fbOverlay').addEventListener('click', function(e) {
    if (e.target === this) fbCloseModal();
});
</script>
'''


# ============================================================
# TORNADO HANDLERS
# ============================================================
class DashboardHandler(tornado.web.RequestHandler):
    """Serve the dashboard HTML with injected feedback UI."""

    def get(self):
        if not os.path.exists(DASHBOARD_FILE):
            self.write("Dashboard HTML not found. Run generate_dashboard.py first.")
            return

        with open(DASHBOARD_FILE, 'r', encoding='utf-8') as f:
            html = f.read()

        # Inject feedback CSS before </head>
        html = html.replace('</head>', FEEDBACK_CSS + '\n</head>')

        # Inject feedback JS + UI before </body>
        html = html.replace('</body>', FEEDBACK_JS + '\n</body>')

        self.set_header('Content-Type', 'text/html; charset=utf-8')
        self.write(html)


class FeedbackAPIHandler(tornado.web.RequestHandler):
    """REST API for feedback CRUD."""

    def get(self):
        """Get all feedback data."""
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps(get_all_feedback(), ensure_ascii=False))

    def post(self):
        """Save feedback update."""
        data = json.loads(self.request.body)
        company_link = data.get('company_link', '')
        company_name = data.get('company_name', '')
        updates = data.get('updates', {})
        updated_by = data.get('updated_by', '')

        if not company_link or not updates:
            self.set_status(400)
            self.write(json.dumps({'error': 'Missing company_link or updates'}))
            return

        updated_at = save_feedback(company_link, company_name, updates, updated_by)

        # Broadcast to all WebSocket clients
        msg = json.dumps({
            'type': 'feedback_update',
            'company_link': company_link,
            'company_name': company_name,
            'updates': updates,
            'updated_by': updated_by,
            'updated_at': updated_at
        }, ensure_ascii=False)

        for client in ws_clients.copy():
            try:
                client.write_message(msg)
            except:
                ws_clients.discard(client)

        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps({'status': 'ok', 'updated_at': updated_at}))


class FeedbackLogHandler(tornado.web.RequestHandler):
    """Get feedback change log."""

    def get(self):
        limit = int(self.get_argument('limit', '50'))
        log = get_feedback_log(limit)
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps(log, ensure_ascii=False))


class WebSocketHandler(tornado.websocket.WebSocketHandler):
    """WebSocket for real-time updates."""

    def check_origin(self, origin):
        return True  # Allow connections from any origin

    def open(self):
        ws_clients.add(self)
        print(f"  WebSocket connected. Total clients: {len(ws_clients)}")

    def on_close(self):
        ws_clients.discard(self)
        print(f"  WebSocket disconnected. Total clients: {len(ws_clients)}")

    def on_message(self, message):
        pass  # Client doesn't send messages


# ============================================================
# MAIN
# ============================================================
def get_local_ip():
    """Get the local network IP address."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "localhost"


def make_app():
    return tornado.web.Application([
        (r"/", DashboardHandler),
        (r"/ws", WebSocketHandler),
        (r"/api/feedback", FeedbackAPIHandler),
        (r"/api/feedback/log", FeedbackLogHandler),
    ])


if __name__ == '__main__':
    init_db()

    app = make_app()
    app.listen(PORT, address='0.0.0.0')

    local_ip = get_local_ip()

    print()
    print("=" * 60)
    print("  Revenue Action Dashboard Server")
    print("=" * 60)
    print()
    print(f"  Dashboard is running at:")
    print(f"    Local:   http://localhost:{PORT}")
    print(f"    Network: http://{local_ip}:{PORT}")
    print()
    print(f"  Share the Network URL with your team!")
    print(f"  Everyone will see updates in real-time.")
    print()
    print("  Press Ctrl+C to stop the server.")
    print("=" * 60)
    print()

    tornado.ioloop.IOLoop.current().start()
