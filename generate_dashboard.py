#!/usr/bin/env python3
"""
Revenue Action Dashboard Generator
===================================
Reads CSV data files and generates an updated Renewal_Dashboard.html

Usage:
    python3 generate_dashboard.py

Expected CSV files in the same directory:
    - Renewal_Universe_*.csv  (newest file matching this pattern)
    - All_Current_*.csv       (newest file matching this pattern)

Output:
    - Renewal_Dashboard.html  (in the same directory)
"""

import csv
import json
import re
import os
import glob
from datetime import datetime, date
from collections import defaultdict


# ============================================================
# CONFIGURATION
# ============================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_FILE = os.path.join(SCRIPT_DIR, 'Renewal_Dashboard.html')
OUTPUT_FILE = os.path.join(SCRIPT_DIR, 'Renewal_Dashboard.html')

ALL_CCS = ['Hatairat', 'Nattadit', 'Onin', 'Pattaraporn']


def find_latest_csv(pattern):
    """Find the newest CSV file matching a glob pattern."""
    files = glob.glob(os.path.join(SCRIPT_DIR, pattern))
    if not files:
        raise FileNotFoundError(f"No CSV files found matching: {pattern}")
    return max(files, key=os.path.getmtime)


def safe_float(val, default=0.0):
    """Safely convert to float."""
    if val is None or val == '' or val == 'null' or val == 'N/A':
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def safe_int(val, default=0):
    """Safely convert to int."""
    if val is None or val == '' or val == 'null' or val == 'N/A':
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def safe_str(val, default=''):
    """Safely convert to string, handling null."""
    if val is None or val == 'null':
        return default
    return str(val).strip()


def extract_id_emp(link):
    """Extract id_emp from aecall link URL."""
    match = re.search(r'id_emp=(\d+)', str(link))
    return match.group(1) if match else ''


def determine_branding_status(row):
    """Determine branding status from HRSAY fields."""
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
    """Calculate a health score (1-10) based on usage and feedback metrics."""
    score = 5  # base

    job_quota = safe_float(row.get('LATEST_PKG_JOB_NUMJOBQUOTA', 0))
    job_usage = safe_float(row.get('LATEST_PKG_JOB_NUMJOBUSAGE', 0))

    if job_quota > 0 and job_quota < 99999:
        usage_pct = (job_usage / job_quota) * 100
        if usage_pct >= 80:
            score += 2
        elif usage_pct >= 50:
            score += 1
        elif usage_pct < 20:
            score -= 2
    elif job_quota >= 99999:
        if job_usage > 10:
            score += 1
        elif job_usage == 0:
            score -= 1

    active_user = safe_int(row.get('ACTIVE_USER', 0))
    if active_user > 0:
        score += 1
    else:
        score -= 1

    db1m = safe_int(row.get('DB1MONTH_NUM_JOB', 0))
    if db1m > 0:
        score += 1

    happy = safe_str(row.get('cc_happy_flag', ''))
    if 'Happy' in happy and 'ไม่' not in happy:
        score += 1
    elif 'ไม่ Happy' in happy:
        score -= 1

    return max(1, min(10, score))


def determine_risk(health_score, row):
    """Determine risk level based on health score and other factors."""
    if health_score <= 3:
        return 'Critical'
    elif health_score <= 5:
        return 'High'
    elif health_score <= 7:
        return 'Medium'
    else:
        return 'Low'


# ============================================================
# DATA LOADING
# ============================================================
def load_renewal_universe(filepath):
    """Load and parse Renewal_Universe CSV."""
    data = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    print(f"  Loaded {len(data)} records from Renewal_Universe")
    return data


def load_all_current(filepath):
    """Load and parse All_Current CSV."""
    data = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            id_emp = row.get('id_emp', '')
            if id_emp:
                data[id_emp] = row
    print(f"  Loaded {len(data)} records from All_Current")
    return data


# ============================================================
# DATA GENERATION
# ============================================================
def generate_cc_data(renewals, all_current):
    """Generate ccData / portfolioData from CSVs."""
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
            'potential_date': safe_str(ac.get('LATEST_POTENTIAL_UPDATE_DATE', '')),
        }
        result.append(record)

    return result


def generate_health_data(all_current):
    """Generate healthData from All_Current CSV."""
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
    """Generate bridgeData - potential/interesting deals from All_Current."""
    result = []
    for id_emp, r in all_current.items():
        potential = safe_str(r.get('LATEST_POTENTIAL_JOB_STATUS_MEANING', ''))
        # Include records with potential status indicating interesting/bridge opportunities
        if potential not in ('received', ''):
            potential_date = safe_str(r.get('LATEST_POTENTIAL_DATE', ''))
            # Format date as DD/MM/YYYY if present
            if potential_date and 'T' in potential_date:
                potential_date = potential_date.split('T')[0]
            if potential_date:
                try:
                    dt = datetime.strptime(potential_date[:10], '%Y-%m-%d')
                    potential_date = dt.strftime('%d/%m/%Y')
                except:
                    pass

            received_month = ''
            rd = safe_str(r.get('LATEST_RECEIVED_JOB_DATE', ''))
            if rd:
                received_month = rd[:7]

            expire_month = ''
            pkg_end = safe_str(r.get('LATEST_PKG_JOB_END', ''))
            if pkg_end:
                try:
                    dt = datetime.strptime(pkg_end[:10], '%Y-%m-%d')
                    expire_month = dt.strftime('%Y-%m')
                except:
                    expire_month = 'unknown'
            else:
                expire_month = 'unknown'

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
    """Generate aeData - aggregated AE performance by month."""
    today = date.today()
    # Get months to report (Jan to current month of current year)
    months = []
    for m in range(1, today.month + 1):
        months.append(f"{today.year}-{m:02d}")

    # Aggregate from Renewal_Universe by received_date month
    ae_month_data = defaultdict(lambda: {
        'current_com': 0, 'current_value': 0.0,
        'current_db_com': 0, 'current_db_value': 0.0,
        'total_com': 0, 'total_value': 0.0
    })

    for r in renewals:
        rd = safe_str(r.get('received_date', ''))
        ae = safe_str(r.get('AE_OWNER', ''))
        if not rd or not ae:
            continue

        month = rd[:7]
        if month not in months:
            continue

        price = safe_float(r.get('price', 0))
        renewal_val = safe_float(r.get('renewal_value', 0))
        id_emp = safe_str(r.get('id_emp', ''))
        ac = all_current.get(id_emp, {})

        key = (month, ae)
        ae_month_data[key]['total_com'] += 1
        ae_month_data[key]['total_value'] += price

        # Determine if "current" (existing client) vs new
        grade_on_received = safe_str(ac.get('GRADE_ON_RECEIVED', ''))
        client_status = safe_str(ac.get('client_status', ''))

        if client_status == 'Current' or grade_on_received == 'Current':
            ae_month_data[key]['current_com'] += 1
            ae_month_data[key]['current_value'] += price

        # Check if DB-related
        source = safe_str(ac.get('source', ''))
        if source and 'db' in source.lower():
            ae_month_data[key]['current_db_com'] += 1
            ae_month_data[key]['current_db_value'] += price

    # Also add HRSay received data
    for id_emp, ac in all_current.items():
        hrsay_date = safe_str(ac.get('LATEST_HRSAY_RECEIVED_DATE', ''))
        if not hrsay_date:
            continue
        month = hrsay_date[:7]
        if month not in months:
            continue
        ae = safe_str(ac.get('AE_OWNER', ''))
        if not ae:
            continue
        hrsay_val = safe_float(ac.get('LATEST_HRSAY_RECEIVED_VALUE', 0))
        if hrsay_val > 0:
            key = (month, ae)
            ae_month_data[key]['total_com'] += 1
            ae_month_data[key]['total_value'] += hrsay_val

    # Build result
    result = []
    all_aes = sorted(set(ae for (_, ae) in ae_month_data.keys()))
    for month in months:
        for ae in all_aes:
            key = (month, ae)
            d = ae_month_data.get(key, {
                'current_com': 0, 'current_value': 0.0,
                'current_db_com': 0, 'current_db_value': 0.0,
                'total_com': 0, 'total_value': 0.0
            })
            result.append({
                'month': month,
                'ae': ae,
                'current_com': d['current_com'],
                'current_value': d['current_value'],
                'current_db_com': d['current_db_com'],
                'current_db_value': d['current_db_value'],
                'total_com': d['total_com'],
                'total_value': d['total_value'],
            })

    return result


def generate_ae_actual_sales(renewals, all_current):
    """Generate aeActualSales - total received revenue by month."""
    today = date.today()
    months = []
    for m in range(1, today.month + 1):
        months.append(f"{today.year}-{m:02d}")

    sales = defaultdict(float)

    # From Renewal_Universe
    for r in renewals:
        rd = safe_str(r.get('received_date', ''))
        if rd and rd[:7] in months:
            sales[rd[:7]] += safe_float(r.get('price', 0))

    # Add HRSay received
    for id_emp, ac in all_current.items():
        hrsay_date = safe_str(ac.get('LATEST_HRSAY_RECEIVED_DATE', ''))
        if hrsay_date and hrsay_date[:7] in months:
            sales[hrsay_date[:7]] += safe_float(ac.get('LATEST_HRSAY_RECEIVED_VALUE', 0))

    # Also add search received
    for id_emp, ac in all_current.items():
        search_date = safe_str(ac.get('LATEST_RECEIVED_SEARCH_DATE', ''))
        if search_date and search_date[:7] in months:
            sales[search_date[:7]] += safe_float(ac.get('LATEST_RECEIVED_SEARCH_VALUE', 0))

    result = {}
    for month in months:
        result[month] = int(sales.get(month, 0))

    return result


# ============================================================
# HTML TEMPLATE HANDLING
# ============================================================
def update_html(template_path, output_path, cc_data, ae_data, bridge_data, health_data, portfolio_data, ae_actual_sales, today_str, all_ccs):
    """Update the HTML template with new data."""
    with open(template_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Replace ccData
    content = re.sub(
        r'var ccData\s*=\s*\[.*?\];',
        f'var ccData ={json.dumps(cc_data, ensure_ascii=False)};',
        content, count=1, flags=re.DOTALL
    )

    # Replace aeData
    content = re.sub(
        r'var aeData\s*=\s*\[.*?\];',
        f'var aeData = {json.dumps(ae_data, ensure_ascii=False)};',
        content, count=1, flags=re.DOTALL
    )

    # Replace bridgeData
    content = re.sub(
        r'var bridgeData\s*=\s*\[.*?\];',
        f'var bridgeData = {json.dumps(bridge_data, ensure_ascii=False)};',
        content, count=1, flags=re.DOTALL
    )

    # Replace healthData
    content = re.sub(
        r'var healthData\s*=\s*\[.*?\];',
        f'var healthData = {json.dumps(health_data, ensure_ascii=False)};',
        content, count=1, flags=re.DOTALL
    )

    # Replace portfolioData
    content = re.sub(
        r'var portfolioData\s*=\s*\[.*?\];',
        f'var portfolioData = {json.dumps(portfolio_data, ensure_ascii=False)};',
        content, count=1, flags=re.DOTALL
    )

    # Replace TODAY
    content = re.sub(
        r"var TODAY\s*=\s*new Date\('[^']+'\);",
        f"var TODAY = new Date('{today_str}');",
        content, count=1
    )

    # Replace aeActualSales
    sales_js = json.dumps(ae_actual_sales, ensure_ascii=False)
    # Format it nicely
    sales_formatted = "{\n"
    items = list(ae_actual_sales.items())
    for i, (k, v) in enumerate(items):
        comma = ',' if i < len(items) - 1 else ''
        sales_formatted += f"            '{k}': {v}{comma}\n"
    sales_formatted += "        }"

    content = re.sub(
        r'var aeActualSales\s*=\s*\{[^}]+\};',
        f'var aeActualSales = {sales_formatted};',
        content, count=1
    )

    # Replace ALL_CCS
    ccs_js = json.dumps(all_ccs, ensure_ascii=False)
    content = re.sub(
        r"const ALL_CCS\s*=\s*\[[^\]]+\];",
        f"const ALL_CCS = {ccs_js};",
        content, count=1
    )

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"  Dashboard saved to: {output_path}")


# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 60)
    print("Revenue Action Dashboard Generator")
    print("=" * 60)
    print()

    # Find CSV files
    try:
        renewal_csv = find_latest_csv('Renewal_Universe_*.csv')
        print(f"  Renewal CSV: {os.path.basename(renewal_csv)}")
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        return

    try:
        current_csv = find_latest_csv('All_Current_*.csv')
        print(f"  Current CSV: {os.path.basename(current_csv)}")
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        return

    if not os.path.exists(TEMPLATE_FILE):
        print(f"ERROR: Template not found: {TEMPLATE_FILE}")
        return

    print()

    # Load data
    print("[1/7] Loading Renewal Universe data...")
    renewals = load_renewal_universe(renewal_csv)

    print("[2/7] Loading All Current data...")
    all_current = load_all_current(current_csv)

    # Detect CCs from Renewal data
    detected_ccs = sorted(set(r.get('CC', '') for r in renewals if r.get('CC', '')))
    ccs_to_use = detected_ccs if detected_ccs else ALL_CCS
    print(f"  Detected CCs: {ccs_to_use}")

    # Generate data
    print("[3/7] Generating ccData & portfolioData...")
    cc_data = generate_cc_data(renewals, all_current)
    portfolio_data = cc_data.copy()  # Same data
    print(f"  Generated {len(cc_data)} records")

    print("[4/7] Generating healthData...")
    health_data = generate_health_data(all_current)
    print(f"  Generated {len(health_data)} records")

    print("[5/7] Generating bridgeData...")
    bridge_data = generate_bridge_data(all_current)
    print(f"  Generated {len(bridge_data)} records")

    print("[6/7] Generating aeData...")
    ae_data = generate_ae_data(renewals, all_current)
    print(f"  Generated {len(ae_data)} records")

    print("[7/7] Generating aeActualSales...")
    ae_actual_sales = generate_ae_actual_sales(renewals, all_current)
    print(f"  Sales by month: {ae_actual_sales}")

    # Today's date
    today_str = date.today().strftime('%Y-%m-%d')

    print()
    print("Updating HTML dashboard...")
    update_html(
        TEMPLATE_FILE, OUTPUT_FILE,
        cc_data, ae_data, bridge_data, health_data, portfolio_data,
        ae_actual_sales, today_str, ccs_to_use
    )

    print()
    print("=" * 60)
    print("Dashboard generation complete!")
    print(f"  Output: {OUTPUT_FILE}")
    print(f"  Date: {today_str}")
    print(f"  Records: ccData={len(cc_data)}, healthData={len(health_data)}, bridgeData={len(bridge_data)}, aeData={len(ae_data)}")
    print("=" * 60)


if __name__ == '__main__':
    main()
