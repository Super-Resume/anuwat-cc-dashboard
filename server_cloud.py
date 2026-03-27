#!/usr/bin/env python3
"""
Revenue Action Dashboard - Cloud Server
========================================
Cloud-ready version with CSV upload via web UI.
Supports Render, Railway, Fly.io, or any Docker host.

Usage:
    python3 server_cloud.py

Environment Variables:
    PORT           - HTTP port (default: 8080)
    DATA_DIR       - Directory for persistent data (default: ./data)
"""

import os
import json
import sqlite3
import re
import shutil
import tornado.ioloop
import tornado.web
import tornado.websocket
from datetime import datetime, date
from collections import defaultdict

# ============================================================
# CONFIGURATION
# ============================================================
PORT = int(os.environ.get('PORT', 8080))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('DATA_DIR', os.path.join(SCRIPT_DIR, 'data'))
os.makedirs(DATA_DIR, exist_ok=True)

DASHBOARD_FILE = os.path.join(SCRIPT_DIR, 'Renewal_Dashboard.html')
DB_FILE = os.path.join(DATA_DIR, 'feedback.db')
UPLOAD_DIR = os.path.join(DATA_DIR, 'csv_uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Connected WebSocket clients
ws_clients = set()

# ============================================================
# SAFE CONVERSION HELPERS (same as generate_dashboard.py)
# ============================================================
def safe_float(val, default=0.0):
    if val is None or val == '' or val == 'null' or val == 'N/A':
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

def safe_int(val, default=0):
    if val is None or val == '' or val == 'null' or val == 'N/A':
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default

def safe_str(val, default=''):
    if val is None or val == 'null':
        return default
    return str(val).strip()


# ============================================================
# DATABASE
# ============================================================
def init_db():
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
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT company_link, field_name, field_value, updated_by, updated_at FROM feedback')
    rows = c.fetchall()
    conn.close()
    result = {}
    for link, field, value, by, at in rows:
        if link not in result:
            result[link] = {}
        result[link][field] = {'value': value, 'updated_by': by, 'updated_at': at}
    return result


def save_feedback(company_link, company_name, updates, updated_by=''):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for field_name, new_value in updates.items():
        c.execute('SELECT field_value FROM feedback WHERE company_link=? AND field_name=?',
                  (company_link, field_name))
        row = c.fetchone()
        old_value = row[0] if row else ''
        c.execute('''
            INSERT INTO feedback (company_link, field_name, field_value, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(company_link, field_name)
            DO UPDATE SET field_value=?, updated_by=?, updated_at=?
        ''', (company_link, field_name, new_value, updated_by, now,
              new_value, updated_by, now))
        c.execute('''
            INSERT INTO feedback_log (company_link, company_name, field_name, old_value, new_value, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (company_link, company_name, field_name, old_value, new_value, updated_by, now))
    conn.commit()
    conn.close()
    return now


def get_feedback_log(limit=100):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        SELECT company_name, field_name, old_value, new_value, updated_by, updated_at
        FROM feedback_log ORDER BY updated_at DESC LIMIT ?
    ''', (limit,))
    rows = c.fetchall()
    conn.close()
    return [
        {'company_name': r[0], 'field_name': r[1], 'old_value': r[2],
         'new_value': r[3], 'updated_by': r[4], 'updated_at': r[5]}
        for r in rows
    ]


# ============================================================
# DASHBOARD GENERATION (inline version of generate_dashboard.py)
# ============================================================
import csv
import glob

ALL_CCS = ['Hatairat', 'Nattadit', 'Onin', 'Pattaraporn']

def find_latest_csv(pattern, search_dir=None):
    search_dir = search_dir or UPLOAD_DIR
    files = glob.glob(os.path.join(search_dir, pattern))
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def determine_branding_status(row):
    published = safe_str(row.get('HRSAY_PUBLISHED', ''))
    have = safe_str(row.get('HRSAY_HAVE', ''))
    buy_pkg = safe_str(row.get('LASTEST_BUY_HRSAY_PKG_TYPE', ''))
    if buy_pkg and buy_pkg != 'null':
        if buy_pkg.lower() == 'gold':
            return 'Premium'
        elif buy_pkg.lower() in ('silver', 'platinum', 'basic'):
            return 'Active'
    if have == 'true' or published == 'true':
        return 'Free Only'
    return 'None'


def calculate_health_score(row):
    score = 5
    job_quota = safe_float(row.get('LATEST_PKG_JOB_NUMJOBQUOTA', 0))
    job_usage = safe_float(row.get('LATEST_PKG_JOB_NUMJOBUSAGE', 0))
    if job_quota > 0 and job_quota < 99999:
        usage_pct = (job_usage / job_quota) * 100
        if usage_pct >= 80: score += 2
        elif usage_pct >= 50: score += 1
        elif usage_pct < 20: score -= 2
    elif job_quota >= 99999:
        if job_usage > 10: score += 1
        elif job_usage == 0: score -= 1
    if safe_int(row.get('ACTIVE_USER', 0)) > 0: score += 1
    else: score -= 1
    if safe_int(row.get('DB1MONTH_NUM_JOB', 0)) > 0: score += 1
    happy = safe_str(row.get('cc_happy_flag', ''))
    if 'Happy' in happy and 'ไม่' not in happy: score += 1
    elif 'ไม่ Happy' in happy: score -= 1
    return max(1, min(10, score))


def determine_risk(health_score, row):
    if health_score <= 3: return 'Critical'
    elif health_score <= 5: return 'High'
    elif health_score <= 7: return 'Medium'
    else: return 'Low'


def load_renewal_universe(filepath):
    data = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data


def load_all_current(filepath):
    data = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            id_emp = row.get('id_emp', '')
            if id_emp:
                data[id_emp] = row
    return data


def generate_cc_data(renewals, all_current):
    result = []
    for r in renewals:
        id_emp = safe_str(r.get('id_emp', ''))
        ac = all_current.get(id_emp, {})
        record = {
            'company': safe_str(r.get('company_name', '')),
            'link': safe_str(r.get('aecall_link', '')),
            'grade': safe_str(r.get('current_grade', '')),
            'price': safe_float(r.get('price', 0)),
            'renewal_value': safe_float(r.get('renewal_value', 0)),
            'ae': safe_str(r.get('AE_OWNER', '')),
            'cc': safe_str(r.get('CC', '')),
            'expire_month': safe_str(r.get('expire_month', '')),
            'renewal_status': safe_str(r.get('renewal_status', 'NONE')),
            'last_feedback_cc': safe_str(ac.get('last_feedback_date_cc', '')),
            'last_feedback_ae': safe_str(ac.get('last_feedback_date_ae', '')),
            'potential_status': safe_str(ac.get('LATEST_POTENTIAL_JOB_STATUS_MEANING', '')),
            'cc_happy_flag': safe_str(ac.get('cc_happy_flag', '')),
            'hrsay_pkg': safe_str(ac.get('LASTEST_HRSAY_PKG_TYPE', '')),
            'hrsay_buy_pkg': safe_str(ac.get('LASTEST_BUY_HRSAY_PKG_TYPE', '')),
            'hrsay_potential': safe_str(ac.get('LATEST_HRSAY_POTENTIAL_STATUS_MEANING', '')),
            'hrsay_potential_val': safe_float(ac.get('LATEST_HRSAY_POTENTIAL_VALUE', 0)),
            'branding_status': determine_branding_status(ac) if ac else 'None',
            'yousay_score': safe_float(ac.get('YOUSAY_REVIEW_SCORE', 0)),
        }
        result.append(record)
    return result


def generate_health_data(all_current):
    result = []
    for id_emp, r in all_current.items():
        job_quota = safe_float(r.get('LATEST_PKG_JOB_NUMJOBQUOTA', 0))
        job_usage = safe_float(r.get('LATEST_PKG_JOB_NUMJOBUSAGE', 0))
        usage_pct = round((job_usage / job_quota * 100), 1) if job_quota > 0 else 0.0
        search_quota = safe_float(r.get('LATEST_PKG_JOB_SEARCH_CREDIT_QUOTA', 0))
        search_usage = safe_float(r.get('LATEST_PKG_JOB_SEARCH_CREDIT_USAGE', 0))
        search_pct = round((search_usage / search_quota * 100), 1) if search_quota > 0 else 0.0
        health_score = calculate_health_score(r)
        record = {
            'company': safe_str(r.get('company_name', '')),
            'link': f"https://aecall.superresume.com/ae/comse?id_emp={id_emp}",
            'grade': safe_str(r.get('grade', '')),
            'cc': safe_str(r.get('CC', '')),
            'ae': safe_str(r.get('AE_OWNER', '')),
            'price': safe_float(r.get('LATEST_PKG_JOB_VALUE', 0)),
            'pkg_end': safe_str(r.get('LATEST_PKG_JOB_END', '')),
            'job_quota': safe_int(r.get('LATEST_PKG_JOB_NUMJOBQUOTA', 0)),
            'job_usage': safe_int(r.get('LATEST_PKG_JOB_NUMJOBUSAGE', 0)),
            'usage_pct': usage_pct,
            'db1m': safe_int(r.get('DB1MONTH_NUM_JOB', 0)),
            'db3m': safe_int(r.get('DB3MONTH_NUM_JOB', 0)),
            'db6m': safe_int(r.get('DB6MONTH_NUM_JOB', 0)),
            'est_remain': safe_int(r.get('ESTIMATE_REMAIN_MONTH', 0)),
            'predict_end': safe_str(r.get('PREDICT_END_MONTH', '')),
            'active_user': safe_int(r.get('ACTIVE_USER', 0)),
            'search_quota': safe_int(r.get('LATEST_PKG_JOB_SEARCH_CREDIT_QUOTA', 0)),
            'search_usage': safe_int(r.get('LATEST_PKG_JOB_SEARCH_CREDIT_USAGE', 0)),
            'search_pct': search_pct,
            'online_pos': safe_int(r.get('ONLINE_POSITION', 0)),
            'last_fb_cc': safe_str(r.get('last_feedback_date_cc', '')),
            'last_fb_ae': safe_str(r.get('last_feedback_date_ae', '')),
            'last_call_cc': safe_str(r.get('last_call_date_cc', '')),
            'pain_point': safe_str(r.get('PAIN_POINT', '')),
            'cc_pain': safe_str(r.get('cc_pain_point', '')),
            'happy_flag': safe_str(r.get('cc_happy_flag', '')),
            'potential_status': safe_str(r.get('LATEST_POTENTIAL_JOB_STATUS_MEANING', '')),
            'health_score': health_score,
            'risk': determine_risk(health_score, r),
            'hrsay_pkg': safe_str(r.get('LASTEST_HRSAY_PKG_TYPE', '')),
            'hrsay_published': safe_str(r.get('HRSAY_PUBLISHED', '')),
            'hrsay_buy_pkg': safe_str(r.get('LASTEST_BUY_HRSAY_PKG_TYPE', '')),
            'hrsay_buy_end': safe_str(r.get('LASTEST_BUY_HRSAY_PKG_END_DATE', '')),
            'hrsay_potential': safe_str(r.get('LATEST_HRSAY_POTENTIAL_STATUS_MEANING', '')),
            'hrsay_potential_pkg': safe_str(r.get('LATEST_HRSAY_POTENTIAL_PACKAGE', '')),
            'hrsay_potential_val': safe_float(r.get('LATEST_HRSAY_POTENTIAL_VALUE', 0)),
            'yousay_score': safe_float(r.get('YOUSAY_REVIEW_SCORE', 0)),
            'yousay_reviews': safe_int(r.get('YOUSAY_NUM_REVIEW', 0)),
            'branding_status': determine_branding_status(r),
            'brands_dna_ae': safe_str(r.get('AE_BrandsDNA', '')),
            'hrsay_received_val': safe_float(r.get('LATEST_HRSAY_RECEIVED_VALUE', 0)),
        }
        result.append(record)
    return result


def generate_bridge_data(all_current):
    result = []
    for id_emp, r in all_current.items():
        potential = safe_str(r.get('LATEST_POTENTIAL_JOB_STATUS_MEANING', ''))
        if potential not in ('received', ''):
            potential_date = safe_str(r.get('LATEST_POTENTIAL_DATE', ''))
            if potential_date and 'T' in potential_date:
                potential_date = potential_date.split('T')[0]
            if potential_date:
                try:
                    dt = datetime.strptime(potential_date[:10], '%Y-%m-%d')
                    potential_date = dt.strftime('%d/%m/%Y')
                except: pass
            received_month = ''
            rd = safe_str(r.get('LATEST_RECEIVED_JOB_DATE', ''))
            if rd: received_month = rd[:7]
            expire_month = ''
            pkg_end = safe_str(r.get('LATEST_PKG_JOB_END', ''))
            if pkg_end:
                try:
                    dt = datetime.strptime(pkg_end[:10], '%Y-%m-%d')
                    expire_month = dt.strftime('%Y-%m')
                except: expire_month = 'unknown'
            else: expire_month = 'unknown'
            record = {
                'ae': safe_str(r.get('AE_OWNER', '')),
                'company': safe_str(r.get('company_name', '')),
                'price': safe_float(r.get('LATEST_POTENTIAL_JOB_VALUE', 0)),
                'prev_value': safe_float(r.get('LATEST_PKG_JOB_VALUE', 0)),
                'potential_date': potential_date,
                'received_month': received_month,
                'expire_month': expire_month,
                'cc': safe_str(r.get('CC', '')),
                'grade': safe_str(r.get('grade', '')),
                'link': f"https://aecall.superresume.com/ae/comse?id_emp={id_emp}" if id_emp else '',
            }
            result.append(record)
    return result


def generate_ae_data(renewals, all_current):
    today = date.today()
    months = [f"{today.year}-{m:02d}" for m in range(1, today.month + 1)]
    ae_month_data = defaultdict(lambda: {
        'current_com': 0, 'current_value': 0.0,
        'current_db_com': 0, 'current_db_value': 0.0,
        'total_com': 0, 'total_value': 0.0
    })
    for r in renewals:
        rd = safe_str(r.get('received_date', ''))
        ae = safe_str(r.get('AE_OWNER', ''))
        if not rd or not ae: continue
        month = rd[:7]
        if month not in months: continue
        price = safe_float(r.get('price', 0))
        id_emp = safe_str(r.get('id_emp', ''))
        ac = all_current.get(id_emp, {})
        key = (month, ae)
        ae_month_data[key]['total_com'] += 1
        ae_month_data[key]['total_value'] += price
        if safe_str(ac.get('client_status', '')) == 'Current' or safe_str(ac.get('GRADE_ON_RECEIVED', '')) == 'Current':
            ae_month_data[key]['current_com'] += 1
            ae_month_data[key]['current_value'] += price
        if 'db' in safe_str(ac.get('source', '')).lower():
            ae_month_data[key]['current_db_com'] += 1
            ae_month_data[key]['current_db_value'] += price
    for id_emp, ac in all_current.items():
        hrsay_date = safe_str(ac.get('LATEST_HRSAY_RECEIVED_DATE', ''))
        if not hrsay_date: continue
        month = hrsay_date[:7]
        if month not in months: continue
        ae = safe_str(ac.get('AE_OWNER', ''))
        if not ae: continue
        hrsay_val = safe_float(ac.get('LATEST_HRSAY_RECEIVED_VALUE', 0))
        if hrsay_val > 0:
            key = (month, ae)
            ae_month_data[key]['total_com'] += 1
            ae_month_data[key]['total_value'] += hrsay_val
    result = []
    all_aes = sorted(set(ae for (_, ae) in ae_month_data.keys()))
    for month in months:
        for ae in all_aes:
            key = (month, ae)
            d = ae_month_data.get(key, {'current_com': 0, 'current_value': 0.0, 'current_db_com': 0, 'current_db_value': 0.0, 'total_com': 0, 'total_value': 0.0})
            result.append({'month': month, 'ae': ae, 'current_com': d['current_com'], 'current_value': d['current_value'], 'current_db_com': d['current_db_com'], 'current_db_value': d['current_db_value'], 'total_com': d['total_com'], 'total_value': d['total_value']})
    return result


def generate_ae_actual_sales(renewals, all_current):
    today = date.today()
    months = [f"{today.year}-{m:02d}" for m in range(1, today.month + 1)]
    sales = defaultdict(float)
    for r in renewals:
        rd = safe_str(r.get('received_date', ''))
        if rd and rd[:7] in months:
            sales[rd[:7]] += safe_float(r.get('price', 0))
    for id_emp, ac in all_current.items():
        hrsay_date = safe_str(ac.get('LATEST_HRSAY_RECEIVED_DATE', ''))
        if hrsay_date and hrsay_date[:7] in months:
            sales[hrsay_date[:7]] += safe_float(ac.get('LATEST_HRSAY_RECEIVED_VALUE', 0))
    for id_emp, ac in all_current.items():
        search_date = safe_str(ac.get('LATEST_RECEIVED_SEARCH_DATE', ''))
        if search_date and search_date[:7] in months:
            sales[search_date[:7]] += safe_float(ac.get('LATEST_RECEIVED_SEARCH_VALUE', 0))
    return {month: int(sales.get(month, 0)) for month in months}


def regenerate_dashboard():
    """Regenerate the dashboard HTML from the latest CSV files."""
    # Search in both UPLOAD_DIR and SCRIPT_DIR for CSV files
    renewal_csv = find_latest_csv('Renewal_Universe_*.csv', UPLOAD_DIR)
    if not renewal_csv:
        renewal_csv = find_latest_csv('Renewal_Universe_*.csv', SCRIPT_DIR)
    current_csv = find_latest_csv('All_Current_*.csv', UPLOAD_DIR)
    if not current_csv:
        current_csv = find_latest_csv('All_Current_*.csv', SCRIPT_DIR)

    if not renewal_csv or not current_csv:
        return False, "CSV files not found. Please upload both Renewal_Universe and All_Current CSVs."

    renewals = load_renewal_universe(renewal_csv)
    all_current = load_all_current(current_csv)

    detected_ccs = sorted(set(r.get('CC', '') for r in renewals if r.get('CC', '')))
    ccs_to_use = detected_ccs if detected_ccs else ALL_CCS

    cc_data = generate_cc_data(renewals, all_current)
    portfolio_data = cc_data.copy()
    health_data = generate_health_data(all_current)
    bridge_data = generate_bridge_data(all_current)
    ae_data = generate_ae_data(renewals, all_current)
    ae_actual_sales = generate_ae_actual_sales(renewals, all_current)
    today_str = date.today().strftime('%Y-%m-%d')

    # Update HTML
    if not os.path.exists(DASHBOARD_FILE):
        return False, "Dashboard HTML template not found."

    with open(DASHBOARD_FILE, 'r', encoding='utf-8') as f:
        content = f.read()

    content = re.sub(r'var ccData\s*=\s*\[.*?\];', f'var ccData ={json.dumps(cc_data, ensure_ascii=False)};', content, count=1, flags=re.DOTALL)
    content = re.sub(r'var aeData\s*=\s*\[.*?\];', f'var aeData = {json.dumps(ae_data, ensure_ascii=False)};', content, count=1, flags=re.DOTALL)
    content = re.sub(r'var bridgeData\s*=\s*\[.*?\];', f'var bridgeData = {json.dumps(bridge_data, ensure_ascii=False)};', content, count=1, flags=re.DOTALL)
    content = re.sub(r'var healthData\s*=\s*\[.*?\];', f'var healthData = {json.dumps(health_data, ensure_ascii=False)};', content, count=1, flags=re.DOTALL)
    content = re.sub(r'var portfolioData\s*=\s*\[.*?\];', f'var portfolioData = {json.dumps(portfolio_data, ensure_ascii=False)};', content, count=1, flags=re.DOTALL)
    content = re.sub(r"var TODAY\s*=\s*new Date\('[^']+'\);", f"var TODAY = new Date('{today_str}');", content, count=1)

    sales_formatted = "{\n"
    items = list(ae_actual_sales.items())
    for i, (k, v) in enumerate(items):
        comma = ',' if i < len(items) - 1 else ''
        sales_formatted += f"            '{k}': {v}{comma}\n"
    sales_formatted += "        }"
    content = re.sub(r'var aeActualSales\s*=\s*\{[^}]+\};', f'var aeActualSales = {sales_formatted};', content, count=1)
    content = re.sub(r"const ALL_CCS\s*=\s*\[[^\]]+\];", f"const ALL_CCS = {json.dumps(ccs_to_use, ensure_ascii=False)};", content, count=1)

    with open(DASHBOARD_FILE, 'w', encoding='utf-8') as f:
        f.write(content)

    stats = f"ccData={len(cc_data)}, healthData={len(health_data)}, bridgeData={len(bridge_data)}, aeData={len(ae_data)}"
    return True, f"Dashboard updated! {stats} | Date: {today_str}"


# ============================================================
# FEEDBACK UI INJECTION (same as server.py)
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
.fb-overlay {
    display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    background: rgba(0,0,0,0.5); z-index: 10000; justify-content: center; align-items: center;
}
.fb-overlay.active { display: flex; }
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
.fb-updated { color: #048a81; font-size: 10px; font-style: italic; }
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
var fbCurrentLink = '';
var fbCurrentCompany = '';
var fbWebSocket = null;
var fbAllFeedback = {};
var fbFieldIds = ['cc_happy_flag', 'potential_status', 'renewal_status', 'renewal_value',
                  'hrsay_potential', 'hrsay_potential_val', 'pain_point', 'note', 'last_contact_date'];

(function() {
    var saved = localStorage.getItem('fb_username');
    if (saved) document.getElementById('fbUserName').value = saved;
    document.getElementById('fbUserName').addEventListener('change', function() {
        localStorage.setItem('fb_username', this.value);
    });
})();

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

function fbOpenModal(link, companyName, currentData) {
    fbCurrentLink = link;
    fbCurrentCompany = companyName;
    document.getElementById('fbCompanyName').textContent = companyName;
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

function fbCloseModal() { document.getElementById('fbOverlay').classList.remove('active'); }

function fbSave() {
    var updates = {};
    fbFieldIds.forEach(function(field) {
        var el = document.getElementById('fb_' + field);
        if (el && el.value !== '') updates[field] = el.value;
    });
    var userName = document.getElementById('fbUserName').value || 'Anonymous';
    fetch('/api/feedback', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ company_link: fbCurrentLink, company_name: fbCurrentCompany, updates: updates, updated_by: userName })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) { if (data.status === 'ok') { fbCloseModal(); fbShowToast('บันทึกสำเร็จ!'); } })
    .catch(function(err) { alert('เกิดข้อผิดพลาด: ' + err); });
}

function fbApplyFeedbackToUI(link) {
    var rows = document.querySelectorAll('tr[data-link="' + link + '"]');
    rows.forEach(function(row) {
        var badge = row.querySelector('.fb-updated');
        if (!badge) {
            var firstTd = row.querySelector('td');
            if (firstTd) { badge = document.createElement('span'); badge.className = 'fb-updated'; firstTd.appendChild(badge); }
        }
        if (badge) {
            var fb = fbAllFeedback[link] || {};
            var latestUpdate = '';
            for (var f in fb) { if (!latestUpdate || fb[f].updated_at > latestUpdate) latestUpdate = fb[f].updated_at; }
            badge.textContent = ' (อัพเดต: ' + latestUpdate + ')';
        }
    });
}

function fbShowToast(msg) {
    var toast = document.getElementById('fbToast');
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(function() { toast.classList.remove('show'); }, 3000);
}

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

function fbInit() {
    fetch('/api/feedback')
    .then(function(r) { return r.json(); })
    .then(function(data) {
        fbAllFeedback = data;
        for (var link in data) fbApplyFeedbackToUI(link);
    });
    fbConnect();
}

function fbInjectButtons() {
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
    document.querySelectorAll('.tab-content').forEach(function(tc) {
        observer.observe(tc, { childList: true, subtree: true });
    });
    document.querySelectorAll('tr').forEach(function(row) {
        var linkCell = row.querySelector('td a[href*="id_emp"]');
        if (linkCell) {
            row.setAttribute('data-link', linkCell.href);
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
        var firstLink = row.querySelector('a');
        var companyName = firstLink ? firstLink.textContent.trim() : 'Unknown';
        var currentData = {};
        var allData = (typeof ccData !== 'undefined' ? ccData : []).concat(typeof portfolioData !== 'undefined' ? portfolioData : []);
        for (var i = 0; i < allData.length; i++) { if (allData[i].link === link) { currentData = allData[i]; break; } }
        fbOpenModal(link, companyName, currentData);
    };
    var actionDiv = document.createElement('div');
    actionDiv.style.display = 'inline-block';
    actionDiv.appendChild(btn);
    if (fbAllFeedback[link]) {
        var indicator = document.createElement('span');
        indicator.className = 'fb-updated';
        indicator.textContent = ' ✓';
        actionDiv.appendChild(indicator);
    }
    lastTd.appendChild(actionDiv);
}

window.addEventListener('load', function() {
    fbInit();
    setTimeout(fbInjectButtons, 1000);
    document.querySelectorAll('.tab-btn').forEach(function(btn) {
        btn.addEventListener('click', function() { setTimeout(fbInjectButtons, 500); });
    });
});
document.getElementById('fbOverlay').addEventListener('click', function(e) { if (e.target === this) fbCloseModal(); });
</script>
'''


# ============================================================
# CSV UPLOAD PAGE
# ============================================================
UPLOAD_PAGE_HTML = '''<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dashboard Admin - Upload CSV</title>
<link href="https://fonts.googleapis.com/css2?family=Sarabun:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: 'Sarabun', sans-serif; background: #f0f4f8; min-height: 100vh; }
.header {
    background: linear-gradient(135deg, #1a3a5f 0%, #2c7da0 100%);
    color: white; padding: 20px 30px;
}
.header h1 { font-size: 22px; font-weight: 600; }
.header p { font-size: 13px; opacity: 0.8; margin-top: 4px; }
.container { max-width: 800px; margin: 30px auto; padding: 0 20px; }
.card {
    background: white; border-radius: 12px; padding: 30px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.08); margin-bottom: 20px;
}
.card h2 { font-size: 18px; color: #1a3a5f; margin-bottom: 15px; }
.upload-zone {
    border: 2px dashed #ccc; border-radius: 8px; padding: 40px; text-align: center;
    cursor: pointer; transition: all 0.3s; margin-bottom: 15px;
}
.upload-zone:hover, .upload-zone.dragover { border-color: #2c7da0; background: #f0f8ff; }
.upload-zone p { color: #666; font-size: 14px; }
.upload-zone .icon { font-size: 40px; margin-bottom: 10px; }
.file-input { display: none; }
.file-list { margin: 15px 0; }
.file-item {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 15px; background: #f8f9fa; border-radius: 6px; margin-bottom: 8px;
    font-size: 14px;
}
.file-item .name { color: #333; font-weight: 500; }
.file-item .size { color: #999; font-size: 12px; }
.file-item .remove { color: #e74c3c; cursor: pointer; font-size: 18px; }
.btn {
    display: inline-block; padding: 12px 30px; border: none; border-radius: 8px;
    font-family: 'Sarabun', sans-serif; font-size: 15px; font-weight: 600;
    cursor: pointer; transition: all 0.2s;
}
.btn-primary { background: #2c7da0; color: white; }
.btn-primary:hover { background: #1a5f7a; }
.btn-primary:disabled { background: #ccc; cursor: not-allowed; }
.btn-success { background: #048a81; color: white; }
.btn-success:hover { background: #037a72; }
.status-msg {
    padding: 12px 15px; border-radius: 6px; margin-top: 15px; font-size: 14px; display: none;
}
.status-msg.success { display: block; background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
.status-msg.error { display: block; background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
.status-msg.loading { display: block; background: #fff3cd; color: #856404; border: 1px solid #ffeeba; }
.current-files { margin-top: 10px; }
.current-files .file-tag {
    display: inline-block; background: #e8f4f8; color: #2c7da0; padding: 4px 12px;
    border-radius: 20px; font-size: 12px; margin-right: 8px; margin-bottom: 5px;
}
.nav-link {
    display: inline-block; margin-top: 15px; color: #2c7da0; text-decoration: none;
    font-size: 14px;
}
.nav-link:hover { text-decoration: underline; }
.progress-bar {
    height: 4px; background: #e0e0e0; border-radius: 2px; margin-top: 10px; overflow: hidden; display: none;
}
.progress-bar .fill { height: 100%; background: #2c7da0; width: 0%; transition: width 0.3s; }
</style>
</head>
<body>
<div class="header">
    <h1>Dashboard Admin Panel</h1>
    <p>อัพโหลดไฟล์ CSV เพื่ออัพเดตข้อมูล Dashboard</p>
</div>
<div class="container">
    <div class="card">
        <h2>อัพโหลดไฟล์ CSV</h2>
        <p style="color:#666;font-size:13px;margin-bottom:15px;">
            อัพโหลดไฟล์ CSV ทั้ง 2 ไฟล์ แล้วกด "อัพเดต Dashboard" เพื่อรีเจนเนอเรตข้อมูลใหม่
        </p>

        <div class="upload-zone" id="uploadZone" onclick="document.getElementById('fileInput').click()">
            <div class="icon">📁</div>
            <p><strong>คลิกเพื่อเลือกไฟล์</strong> หรือลากไฟล์มาวางที่นี่</p>
            <p style="font-size:12px;color:#999;margin-top:5px;">รองรับ: Renewal_Universe_*.csv และ All_Current_*.csv</p>
        </div>
        <input type="file" class="file-input" id="fileInput" accept=".csv" multiple>

        <div class="file-list" id="fileList"></div>

        <div class="progress-bar" id="progressBar"><div class="fill" id="progressFill"></div></div>
        <div class="status-msg" id="statusMsg"></div>

        <div style="margin-top:20px; display:flex; gap:10px;">
            <button class="btn btn-primary" id="uploadBtn" onclick="uploadFiles()" disabled>
                อัพโหลดไฟล์
            </button>
            <button class="btn btn-success" id="regenerateBtn" onclick="regenerateDashboard()">
                อัพเดต Dashboard
            </button>
        </div>
    </div>

    <div class="card">
        <h2>ไฟล์ CSV ปัจจุบัน</h2>
        <div class="current-files" id="currentFiles">กำลังโหลด...</div>
    </div>

    <a href="/" class="nav-link">← กลับไปหน้า Dashboard</a>
</div>

<script>
var selectedFiles = [];

// Drag & drop
var zone = document.getElementById('uploadZone');
zone.addEventListener('dragover', function(e) { e.preventDefault(); zone.classList.add('dragover'); });
zone.addEventListener('dragleave', function() { zone.classList.remove('dragover'); });
zone.addEventListener('drop', function(e) {
    e.preventDefault(); zone.classList.remove('dragover');
    handleFiles(e.dataTransfer.files);
});

document.getElementById('fileInput').addEventListener('change', function() {
    handleFiles(this.files);
});

function handleFiles(files) {
    for (var i = 0; i < files.length; i++) {
        if (files[i].name.endsWith('.csv')) {
            selectedFiles.push(files[i]);
        }
    }
    renderFileList();
}

function renderFileList() {
    var html = '';
    selectedFiles.forEach(function(f, idx) {
        var size = (f.size / 1024 / 1024).toFixed(2);
        html += '<div class="file-item">';
        html += '<span class="name">' + f.name + '</span>';
        html += '<span class="size">' + size + ' MB</span>';
        html += '<span class="remove" onclick="removeFile(' + idx + ')">✕</span>';
        html += '</div>';
    });
    document.getElementById('fileList').innerHTML = html;
    document.getElementById('uploadBtn').disabled = selectedFiles.length === 0;
}

function removeFile(idx) {
    selectedFiles.splice(idx, 1);
    renderFileList();
}

function showStatus(type, msg) {
    var el = document.getElementById('statusMsg');
    el.className = 'status-msg ' + type;
    el.textContent = msg;
}

function uploadFiles() {
    if (selectedFiles.length === 0) return;
    var formData = new FormData();
    selectedFiles.forEach(function(f) { formData.append('files', f); });

    showStatus('loading', 'กำลังอัพโหลด...');
    document.getElementById('progressBar').style.display = 'block';
    document.getElementById('progressFill').style.width = '30%';

    fetch('/api/upload-csv', { method: 'POST', body: formData })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        document.getElementById('progressFill').style.width = '100%';
        if (data.status === 'ok') {
            showStatus('success', 'อัพโหลดสำเร็จ! ' + data.files.join(', '));
            selectedFiles = [];
            renderFileList();
            loadCurrentFiles();
        } else {
            showStatus('error', 'เกิดข้อผิดพลาด: ' + data.error);
        }
        setTimeout(function() { document.getElementById('progressBar').style.display = 'none'; }, 1000);
    })
    .catch(function(err) {
        showStatus('error', 'อัพโหลดล้มเหลว: ' + err);
        document.getElementById('progressBar').style.display = 'none';
    });
}

function regenerateDashboard() {
    showStatus('loading', 'กำลังอัพเดต Dashboard... (อาจใช้เวลา 10-30 วินาที)');
    document.getElementById('regenerateBtn').disabled = true;

    fetch('/api/regenerate', { method: 'POST' })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            showStatus('success', data.message);
        } else {
            showStatus('error', data.error);
        }
        document.getElementById('regenerateBtn').disabled = false;
    })
    .catch(function(err) {
        showStatus('error', 'เกิดข้อผิดพลาด: ' + err);
        document.getElementById('regenerateBtn').disabled = false;
    });
}

function loadCurrentFiles() {
    fetch('/api/csv-files')
    .then(function(r) { return r.json(); })
    .then(function(data) {
        var html = '';
        if (data.files && data.files.length > 0) {
            data.files.forEach(function(f) {
                html += '<span class="file-tag">' + f.name + ' (' + f.date + ')</span>';
            });
        } else {
            html = '<span style="color:#999;font-size:13px;">ยังไม่มีไฟล์ CSV</span>';
        }
        document.getElementById('currentFiles').innerHTML = html;
    });
}

loadCurrentFiles();
</script>
</body>
</html>'''


# ============================================================
# TORNADO HANDLERS
# ============================================================
class DashboardHandler(tornado.web.RequestHandler):
    def get(self):
        if not os.path.exists(DASHBOARD_FILE):
            self.write("Dashboard HTML not found. Run generate_dashboard.py first.")
            return
        with open(DASHBOARD_FILE, 'r', encoding='utf-8') as f:
            html = f.read()
        html = html.replace('</head>', FEEDBACK_CSS + '\n</head>')
        html = html.replace('</body>', FEEDBACK_JS + '\n</body>')
        self.set_header('Content-Type', 'text/html; charset=utf-8')
        self.write(html)


class AdminHandler(tornado.web.RequestHandler):
    def get(self):
        self.set_header('Content-Type', 'text/html; charset=utf-8')
        self.write(UPLOAD_PAGE_HTML)


class CSVUploadHandler(tornado.web.RequestHandler):
    def post(self):
        files = self.request.files.get('files', [])
        if not files:
            self.write(json.dumps({'status': 'error', 'error': 'No files uploaded'}))
            return
        uploaded = []
        for f in files:
            filename = f['filename']
            filepath = os.path.join(UPLOAD_DIR, filename)
            with open(filepath, 'wb') as out:
                out.write(f['body'])
            uploaded.append(filename)
            print(f"  Uploaded: {filename} ({len(f['body'])} bytes)")

        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps({'status': 'ok', 'files': uploaded}, ensure_ascii=False))


class CSVFilesHandler(tornado.web.RequestHandler):
    def get(self):
        files = []
        # Check both UPLOAD_DIR and SCRIPT_DIR
        for d in [UPLOAD_DIR, SCRIPT_DIR]:
            for f in glob.glob(os.path.join(d, '*.csv')):
                mtime = datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d %H:%M')
                files.append({'name': os.path.basename(f), 'date': mtime, 'dir': d})
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps({'files': files}, ensure_ascii=False))


class RegenerateHandler(tornado.web.RequestHandler):
    def post(self):
        try:
            success, message = regenerate_dashboard()
            if success:
                # Notify all WebSocket clients to refresh
                msg = json.dumps({'type': 'dashboard_updated', 'message': message})
                for client in ws_clients.copy():
                    try:
                        client.write_message(msg)
                    except:
                        ws_clients.discard(client)
                self.write(json.dumps({'status': 'ok', 'message': message}, ensure_ascii=False))
            else:
                self.write(json.dumps({'status': 'error', 'error': message}, ensure_ascii=False))
        except Exception as e:
            self.write(json.dumps({'status': 'error', 'error': str(e)}, ensure_ascii=False))


class FeedbackAPIHandler(tornado.web.RequestHandler):
    def get(self):
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps(get_all_feedback(), ensure_ascii=False))

    def post(self):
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
        msg = json.dumps({
            'type': 'feedback_update', 'company_link': company_link,
            'company_name': company_name, 'updates': updates,
            'updated_by': updated_by, 'updated_at': updated_at
        }, ensure_ascii=False)
        for client in ws_clients.copy():
            try: client.write_message(msg)
            except: ws_clients.discard(client)
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps({'status': 'ok', 'updated_at': updated_at}))


class FeedbackLogHandler(tornado.web.RequestHandler):
    def get(self):
        limit = int(self.get_argument('limit', '50'))
        log = get_feedback_log(limit)
        self.set_header('Content-Type', 'application/json')
        self.write(json.dumps(log, ensure_ascii=False))


class FeedbackByIdHandler(tornado.web.RequestHandler):
    """Return note (and metadata) for a single company identified by id_emp."""
    def set_default_headers(self):
        self.set_header('Access-Control-Allow-Origin', '*')
        self.set_header('Content-Type', 'application/json')

    def get(self, id_emp):
        company_link = f"https://aecall.superresume.com/ae/comse?id_emp={id_emp}"
        all_fb = get_all_feedback()
        fb = all_fb.get(company_link, {})
        note_data = fb.get('note', {})
        result = {
            'id': id_emp,
            'company_link': company_link,
            'note': note_data.get('value', '') if note_data else '',
            'updated_by': note_data.get('updated_by', '') if note_data else '',
            'updated_at': note_data.get('updated_at', '') if note_data else ''
        }
        self.write(json.dumps(result, ensure_ascii=False))


class WebSocketHandler(tornado.websocket.WebSocketHandler):
    def check_origin(self, origin):
        return True

    def open(self):
        ws_clients.add(self)
        print(f"  WebSocket connected. Total: {len(ws_clients)}")

    def on_close(self):
        ws_clients.discard(self)
        print(f"  WebSocket disconnected. Total: {len(ws_clients)}")

    def on_message(self, message):
        pass


# ============================================================
# MAIN
# ============================================================
def make_app():
    return tornado.web.Application([
        (r"/", DashboardHandler),
        (r"/admin", AdminHandler),
        (r"/ws", WebSocketHandler),
        (r"/feedback/(\w+)", FeedbackByIdHandler),
        (r"/api/feedback", FeedbackAPIHandler),
        (r"/api/feedback/log", FeedbackLogHandler),
        (r"/api/upload-csv", CSVUploadHandler),
        (r"/api/csv-files", CSVFilesHandler),
        (r"/api/regenerate", RegenerateHandler),
    ], max_buffer_size=200 * 1024 * 1024)  # 200MB max upload


if __name__ == '__main__':
    init_db()
    app = make_app()
    app.listen(PORT, address='0.0.0.0')

    print()
    print("=" * 60)
    print("  Revenue Action Dashboard - Cloud Server")
    print("=" * 60)
    print()
    print(f"  Dashboard:  http://localhost:{PORT}")
    print(f"  Admin Panel: http://localhost:{PORT}/admin")
    print()
    print(f"  Data dir: {DATA_DIR}")
    print(f"  Upload dir: {UPLOAD_DIR}")
    print()
    print("  Press Ctrl+C to stop.")
    print("=" * 60)
    print()

    tornado.ioloop.IOLoop.current().start()
