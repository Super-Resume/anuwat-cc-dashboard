#!/usr/bin/env python3
"""
=================================================================
  Renewal Dashboard — Rebuild Script
=================================================================
  วิธีใช้:  python3 rebuild_dashboard.py

  Script นี้จะ:
    1. อ่าน source files (CSV + HTML)
    2. สร้าง JSON ตัวกลาง 4 ไฟล์
    3. ฝัง JSON ลงใน Renewal_Dashboard.html
    4. อัปเดต aeActualSales และวันที่ TODAY

  ไฟล์ที่ต้องอยู่ในโฟลเดอร์เดียวกัน:
    - All_Current_*.csv          (ข้อมูลลูกค้าทั้งหมด)
    - Renewal_Universe_*.csv     (ข้อมูล renewal tracking)
    - ยอดเดือนJan2026.html       (ยอด AE ม.ค.)
    - ยอดเดือนFeb2026.html       (ยอด AE ก.พ.)
    - ยอดเดือนMar2026.html       (ยอด AE มี.ค.)
    - Renewal_Jan2026.html       (Renewal deals ม.ค.)
    - Renewal_Feb2026.html       (Renewal deals ก.พ.)
    - Renewal_Mar2026.html       (Renewal deals มี.ค.)
    - Renewal_Dashboard.html     (Dashboard ตัวที่จะอัปเดต)
=================================================================
"""

import json, csv, os, sys, glob
from html.parser import HTMLParser
from datetime import date
from difflib import get_close_matches

# ─── CONFIG ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MONTHS = [
    ('Jan', '2026-01'),
    ('Feb', '2026-02'),
    ('Mar', '2026-03'),
]

# ─── HELPERS ──────────────────────────────────────────────

def find_file(pattern):
    """Find a file matching glob pattern in BASE_DIR."""
    matches = glob.glob(os.path.join(BASE_DIR, pattern))
    if not matches:
        print(f"  ❌ ไม่พบไฟล์: {pattern}")
        return None
    return sorted(matches)[-1]  # latest if multiple

def parse_num(s):
    """Parse number from string, handling commas and Thai text."""
    if not s:
        return 0
    s = str(s).replace(',', '').replace(' ', '').strip()
    if not s or s == '-' or s == 'null' or 'ไม่มี' in s:
        return 0
    try:
        return float(s)
    except:
        return 0

def safe_str(val):
    """Convert value to string, treating 'null' as empty."""
    if val is None:
        return ''
    s = str(val).strip()
    return '' if s == 'null' else s


# ─── HTML TABLE PARSER ────────────────────────────────────

class TableParserWithLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.current_table = []
        self.current_row = []
        self.current_cell = ""
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.row_links = []
        self.current_link = ""

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.in_table = True
            self.current_table = []
        elif tag == 'tr' and self.in_table:
            self.in_row = True
            self.current_row = []
            self.row_links = []
        elif tag in ('td', 'th') and self.in_row:
            self.in_cell = True
            self.current_cell = ""
        elif tag == 'a' and self.in_cell:
            for name, val in attrs:
                if name == 'href':
                    self.current_link = val

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.in_cell:
            self.in_cell = False
            self.current_row.append(self.current_cell.strip())
            if self.current_link:
                self.row_links.append(self.current_link)
                self.current_link = ""
        elif tag == 'tr' and self.in_row:
            self.in_row = False
            if self.current_row:
                self.current_table.append({'cells': self.current_row, 'links': self.row_links})
        elif tag == 'table' and self.in_table:
            self.in_table = False
            self.tables.append(self.current_table)

    def handle_data(self, data):
        if self.in_cell:
            self.current_cell += data

def parse_html_table(filepath):
    """Parse HTML file and return first table as list of {cells, links}."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    parser = TableParserWithLinks()
    parser.feed(content)
    return parser.tables[0] if parser.tables else []


# ═══════════════════════════════════════════════════════════
#  STEP 1: Build portfolio_data_v2.json
# ═══════════════════════════════════════════════════════════

def build_portfolio(renewal_csv, all_current_csv):
    print("\n📦 Building portfolio_data_v2.json ...")

    # Read All_Current for cross-reference (keyed by id_emp)
    ac_lookup = {}
    with open(all_current_csv, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            emp_id = row.get('id_emp', '').strip()
            if emp_id:
                ac_lookup[emp_id] = row

    # Read Renewal Universe
    records = []
    with open(renewal_csv, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            emp_id = row.get('id_emp', '').strip()
            ac = ac_lookup.get(emp_id, {})

            records.append({
                "company": safe_str(row.get('company_name')),
                "link": safe_str(row.get('aecall_link')),
                "grade": safe_str(row.get('current_grade')),
                "price": parse_num(row.get('price')),
                "renewal_value": parse_num(row.get('renewal_value')),
                "ae": safe_str(row.get('AE_OWNER')),
                "cc": safe_str(row.get('CC')),
                "expire_month": safe_str(row.get('expire_month')),
                "renewal_status": safe_str(row.get('renewal_status')),
                "last_feedback_cc": safe_str(ac.get('last_feedback_date_cc', '')),
                "last_feedback_ae": safe_str(ac.get('last_feedback_date_ae', '')),
                "potential_status": safe_str(ac.get('LATEST_POTENTIAL_JOB_STATUS_MEANING', '')),
                "cc_happy_flag": safe_str(ac.get('cc_happy_flag', '')),
            })

    outpath = os.path.join(BASE_DIR, 'portfolio_data_v2.json')
    with open(outpath, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"  ✅ {len(records)} records")
    return records


# ═══════════════════════════════════════════════════════════
#  STEP 2: Build ae_monthly_data.json
# ═══════════════════════════════════════════════════════════

def build_ae_monthly():
    print("\n📦 Building ae_monthly_data.json ...")

    all_ae = []
    for suffix, month_code in MONTHS:
        filepath = find_file(f'ยอดเดือน{suffix}2026.html')
        if not filepath:
            continue

        table = parse_html_table(filepath)

        for row_data in table[3:]:  # skip 3 header rows
            cells = row_data['cells']
            if len(cells) < 24:
                continue
            try:
                int(cells[0])
            except:
                continue

            ae = cells[1].strip()
            if not ae:
                continue

            all_ae.append({
                "month": month_code,
                "ae": ae,
                "current_com": int(parse_num(cells[6])),
                "current_value": parse_num(cells[7]),
                "current_db_com": int(parse_num(cells[8])),
                "current_db_value": parse_num(cells[9]),
                "total_com": int(parse_num(cells[22])),
                "total_value": parse_num(cells[23]),
            })

        month_count = len([r for r in all_ae if r['month'] == month_code])
        print(f"  {month_code}: {month_count} AEs")

    outpath = os.path.join(BASE_DIR, 'ae_monthly_data.json')
    with open(outpath, 'w', encoding='utf-8') as f:
        json.dump(all_ae, f, ensure_ascii=False, indent=2)

    print(f"  ✅ {len(all_ae)} records total")
    return all_ae


# ═══════════════════════════════════════════════════════════
#  STEP 3: Build bridge_deals_data.json
# ═══════════════════════════════════════════════════════════

def build_bridge(renewal_csv):
    print("\n📦 Building bridge_deals_data.json ...")

    # Build lookup from Renewal Universe
    csv_by_link = {}
    csv_by_company = {}
    with open(renewal_csv, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            entry = {
                'cc': safe_str(row.get('CC')),
                'grade': safe_str(row.get('current_grade')),
                'expire_month': safe_str(row.get('expire_month')),
                'link': safe_str(row.get('aecall_link')),
            }
            link = entry['link']
            if link:
                csv_by_link[link] = entry
            cn = safe_str(row.get('company_name')).lower()
            if cn:
                csv_by_company[cn] = entry

    all_deals = []
    for suffix, month_code in MONTHS:
        filepath = find_file(f'Renewal_{suffix}2026.html')
        if not filepath:
            continue

        table = parse_html_table(filepath)
        month_count = 0

        for row_data in table[1:]:  # skip header
            cells = row_data['cells']
            links = row_data['links']
            if len(cells) < 14:
                continue
            try:
                int(cells[0])
            except:
                continue

            ae = cells[1].strip()
            company = cells[2].strip()
            price = parse_num(cells[10])
            prev_value = parse_num(cells[11])
            potential_date = cells[13].strip()
            link = links[0] if links else ""

            deal = {
                "ae": ae, "company": company, "price": price,
                "prev_value": prev_value, "potential_date": potential_date,
                "received_month": month_code,
                "expire_month": "", "cc": "", "grade": "", "link": link
            }

            # Cross-reference
            ref = None
            if link and link in csv_by_link:
                ref = csv_by_link[link]
            elif company.lower() in csv_by_company:
                ref = csv_by_company[company.lower()]
            else:
                close = get_close_matches(company.lower(), list(csv_by_company.keys()), n=1, cutoff=0.8)
                if close:
                    ref = csv_by_company[close[0]]

            if ref:
                deal['cc'] = ref['cc']
                deal['grade'] = ref['grade']
                deal['expire_month'] = ref['expire_month']
                if not deal['link']:
                    deal['link'] = ref['link']
            else:
                deal['expire_month'] = 'unknown'

            all_deals.append(deal)
            month_count += 1

        print(f"  {month_code}: {month_count} deals")

    outpath = os.path.join(BASE_DIR, 'bridge_deals_data.json')
    with open(outpath, 'w', encoding='utf-8') as f:
        json.dump(all_deals, f, ensure_ascii=False, indent=2)

    print(f"  ✅ {len(all_deals)} records total")
    return all_deals


# ═══════════════════════════════════════════════════════════
#  STEP 4: Build health_data.json
# ═══════════════════════════════════════════════════════════

def build_health(all_current_csv, renewal_csv):
    print("\n📦 Building health_data.json ...")

    # Build apply_direct lookup from application_record.csv
    apply_direct_lookup = {}
    app_csv = find_file('application_record.csv')
    if app_csv:
        with open(app_csv, 'r', encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                id_emp = row.get('id_emp', '').strip()
                avg_val = float(row.get('avg_applications_per_position', 0) or 0)
                if id_emp:
                    apply_direct_lookup[id_emp] = round(avg_val, 1)
        print(f"  ✅ apply_direct loaded: {len(apply_direct_lookup)} companies")
    else:
        print("  ⚠️  application_record.csv not found — avg_apply_direct will be 0")

    # Build portfolio lookup
    portfolio_ids = set()
    with open(renewal_csv, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            emp_id = row.get('id_emp', '').strip()
            if emp_id:
                portfolio_ids.add(emp_id)

    records = []
    with open(all_current_csv, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            emp_id = safe_str(row.get('id_emp'))

            job_quota = int(parse_num(row.get('LATEST_PKG_JOB_NUMJOBQUOTA', 0)))
            job_usage = int(parse_num(row.get('LATEST_PKG_JOB_NUMJOBUSAGE', 0)))
            usage_pct = round(job_usage / job_quota * 100, 1) if job_quota > 0 else 0

            db1m = int(parse_num(row.get('DB1MONTH_NUM_JOB', 0)))
            db3m = int(parse_num(row.get('DB3MONTH_NUM_JOB', 0)))
            db6m = int(parse_num(row.get('DB6MONTH_NUM_JOB', 0)))
            active_user = int(parse_num(row.get('ACTIVE_USER', 0)))
            online_pos = int(parse_num(row.get('ONLINE_POSITION', 0)))
            search_usage = int(parse_num(row.get('LATEST_PKG_JOB_SEARCH_CREDIT_USAGE', 0)))

            # Health score calculation
            score = 0
            if usage_pct >= 80: score += 30
            elif usage_pct >= 50: score += 20
            elif usage_pct >= 20: score += 10

            if db1m > 0: score += 25
            elif db3m > 0: score += 15
            elif db6m > 0: score += 5

            if active_user >= 3: score += 20
            elif active_user >= 1: score += 10

            if online_pos > 0: score += 10
            if search_usage > 0: score += 15

            # Risk classification
            if score >= 70: risk = "low"
            elif score >= 40: risk = "medium"
            else: risk = "high"

            records.append({
                "company": safe_str(row.get('company_name')),
                "link": f"https://aecall.superresume.com/ae/comse?id_emp={emp_id}" if emp_id else "",
                "grade": safe_str(row.get('grade')),
                "cc": safe_str(row.get('CC')),
                "ae": safe_str(row.get('AE_OWNER')),
                "price": parse_num(row.get('LATEST_PKG_JOB_VALUE', 0)),
                "pkg_end": safe_str(row.get('LATEST_PKG_JOB_END')),
                "job_quota": job_quota,
                "job_usage": job_usage,
                "usage_pct": usage_pct,
                "db1m": db1m,
                "db3m": db3m,
                "db6m": db6m,
                "est_remain": parse_num(row.get('ESTIMATE_REMAIN_MONTH', 0)),
                "predict_end": safe_str(row.get('PREDICT_END_MONTH')),
                "active_user": active_user,
                "search_quota": int(parse_num(row.get('LATEST_PKG_JOB_SEARCH_CREDIT_QUOTA', 0))),
                "search_usage": search_usage,
                "search_pct": parse_num(row.get('LATEST_PKG_JOB_SEARCH_CREDIT_USAGE_PERC', 0)),
                "online_pos": online_pos,
                "jtg_usage": int(parse_num(row.get('JTG_1YEAR_JOB_USAGE', 0))),
                "avg_month_usage": parse_num(row.get('JTG_AVG_MONTH_USAGE', 0)),
                "last_fb_cc": safe_str(row.get('last_feedback_date_cc')),
                "last_fb_ae": safe_str(row.get('last_feedback_date_ae')),
                "last_call_cc": safe_str(row.get('last_call_date_cc')),
                "pain_point": safe_str(row.get('PAIN_POINT')),
                "cc_pain": safe_str(row.get('cc_pain_point')),
                "happy_flag": safe_str(row.get('cc_happy_flag')),
                "potential_status": safe_str(row.get('LATEST_POTENTIAL_JOB_STATUS_MEANING')),
                "health_score": score,
                "risk": risk,
                "in_portfolio": emp_id in portfolio_ids,
                "avg_apply_direct": apply_direct_lookup.get(emp_id, 0),
            })

    outpath = os.path.join(BASE_DIR, 'health_data.json')
    with open(outpath, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    risk_counts = {}
    for r in records:
        risk_counts[r['risk']] = risk_counts.get(r['risk'], 0) + 1
    print(f"  ✅ {len(records)} records | Risk: {risk_counts}")
    return records


# ═══════════════════════════════════════════════════════════
#  STEP 5: Inject JSON into Dashboard HTML
# ═══════════════════════════════════════════════════════════

def inject_dashboard(portfolio, ae_data, bridge, health):
    print("\n🔧 Injecting data into Renewal_Dashboard.html ...")

    dashboard_path = os.path.join(BASE_DIR, 'Renewal_Dashboard.html')
    with open(dashboard_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    def make_var_line(varname, data):
        json_str = json.dumps(data, ensure_ascii=False, separators=(',', ': '))
        return f"        var {varname} = {json_str};\n"

    # Find data lines dynamically
    data_map = {
        'ccData': None,
        'aeData': None,
        'bridgeData': None,
        'healthData': None,
        'portfolioData': None,
    }
    actual_sales_line = None
    today_line = None

    for i, line in enumerate(lines):
        stripped = line.strip()
        for varname in data_map:
            if stripped.startswith(f'var {varname} =') or stripped.startswith(f'var {varname}='):
                data_map[varname] = i
        if "'2026-03':" in stripped and actual_sales_line is None:
            actual_sales_line = i
        if "var TODAY" in stripped:
            today_line = i

    print(f"  Found data lines: {data_map}")

    # Replace data lines
    if data_map['ccData'] is not None:
        lines[data_map['ccData']] = make_var_line('ccData', portfolio)
    if data_map['portfolioData'] is not None:
        lines[data_map['portfolioData']] = make_var_line('portfolioData', portfolio)
    if data_map['aeData'] is not None:
        lines[data_map['aeData']] = make_var_line('aeData', ae_data)
    if data_map['bridgeData'] is not None:
        lines[data_map['bridgeData']] = make_var_line('bridgeData', bridge)
    if data_map['healthData'] is not None:
        lines[data_map['healthData']] = make_var_line('healthData', health)

    # Update aeActualSales for March
    mar_current = sum(r['current_value'] for r in ae_data if r['month'] == '2026-03')
    if actual_sales_line is not None:
        lines[actual_sales_line] = f"            '2026-03': {int(mar_current)}\n"
        print(f"  aeActualSales['2026-03'] = ฿{mar_current:,.0f}")

    # Update TODAY
    today_str = date.today().strftime('%Y-%m-%d')
    if today_line is not None:
        lines[today_line] = f"        var TODAY = new Date('{today_str}');\n"
        print(f"  TODAY = {today_str}")

    # Write back
    with open(dashboard_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)

    size = os.path.getsize(dashboard_path)
    print(f"  ✅ Dashboard saved: {size/1024/1024:.1f} MB")


# ═══════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print("  Renewal Dashboard — Rebuild Script")
    print("=" * 60)

    # Find source files
    renewal_csv = find_file('Renewal_Universe_*.csv')
    all_current_csv = find_file('All_Current_*.csv')
    dashboard = find_file('Renewal_Dashboard.html')

    if not all([renewal_csv, all_current_csv, dashboard]):
        print("\n❌ ไม่พบไฟล์ source บางตัว กรุณาตรวจสอบว่าไฟล์อยู่ครบ")
        sys.exit(1)

    print(f"\n📂 Source files:")
    print(f"  CSV: {os.path.basename(renewal_csv)}")
    print(f"  CSV: {os.path.basename(all_current_csv)}")
    print(f"  Dashboard: {os.path.basename(dashboard)}")

    # Build all 4 JSONs
    portfolio = build_portfolio(renewal_csv, all_current_csv)
    ae_data = build_ae_monthly()
    bridge = build_bridge(renewal_csv)
    health = build_health(all_current_csv, renewal_csv)

    # Inject into Dashboard
    inject_dashboard(portfolio, ae_data, bridge, health)

    # Summary
    print("\n" + "=" * 60)
    print("  ✅ REBUILD COMPLETE!")
    print("=" * 60)
    print(f"  portfolio_data_v2.json : {len(portfolio):,} records")
    print(f"  ae_monthly_data.json   : {len(ae_data):,} records")
    print(f"  bridge_deals_data.json : {len(bridge):,} records")
    print(f"  health_data.json       : {len(health):,} records")
    print(f"  Renewal_Dashboard.html : Updated ✅")
    print("=" * 60)


if __name__ == '__main__':
    main()
