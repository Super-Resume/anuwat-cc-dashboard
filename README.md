# CC Revenue Action Dashboard

Dashboard สำหรับทีม CC (Customer Contact) ใช้ติดตาม Renewal, Customer Health และ Feedback ของลูกค้า

---

## สารบัญ

- [โครงสร้าง Project](#โครงสร้าง-project)
- [Tech Stack](#tech-stack)
- [Tabs ใน Dashboard](#tabs-ใน-dashboard)
- [การรัน Local (Mac)](#การรัน-local-mac)
- [การ Build และรันด้วย Docker](#การ-build-และรันด้วย-docker)
- [Deploy บน Render.com](#deploy-บน-rendercom)
- [การอัพเดทข้อมูล](#การอัพเดทข้อมูล)
- [โครงสร้าง API](#โครงสร้าง-api)

---

## โครงสร้าง Project

```
cc-dashboard/
├── Renewal_Dashboard.html       # ไฟล์ Dashboard หลัก (Single-page HTML)
├── server.py                    # Server สำหรับรันบนเครื่อง local
├── server_cloud.py              # Server สำหรับ Docker / Cloud (Render)
├── generate_dashboard.py        # สร้าง Dashboard จาก CSV ใหม่
├── rebuild_dashboard.py         # Rebuild dashboard จาก HTML + CSV
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Docker image สำหรับ deploy
├── render.yaml                  # Config สำหรับ deploy บน Render.com
├── start_dashboard.command      # Double-click เพื่อเปิด Dashboard บน Mac
├── fetch_renewal.sh             # ดึงข้อมูล Renewal จาก aecall
├── fetch_Sales.sh               # ดึงข้อมูลยอดขายจาก aecall
├── fetch_myclient.sh            # ดึงข้อมูล MyClient จาก aecall
├── export_databricks.sh         # Export CSV จาก Databricks
├── feedback.db                  # SQLite DB เก็บ Feedback (สร้างอัตโนมัติ)
├── *.csv                        # ไฟล์ข้อมูล CSV (Renewal_Universe, All_Current)
└── data/                        # Persistent data directory (Docker)
    ├── feedback.db
    └── csv_uploads/
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML / CSS / JavaScript (Vanilla) |
| Charts | Chart.js + ChartDataLabels |
| Backend | Python 3.11 + Tornado (async web framework) |
| Database | SQLite (feedback storage + audit log) |
| Data Source | CSV files จาก Databricks Oracle |
| Container | Docker |
| Cloud Host | Render.com (Docker runtime) |
| Font | Google Fonts — Sarabun |

---

## Tabs ใน Dashboard

| Tab | ชื่อ | เนื้อหา |
|-----|------|---------|
| 1 | ยอดต่อสัญญา | ภาพรวม Renewal + ยอดขายรายเดือน |
| 2 | CC Performance | Performance ของแต่ละ CC |
| 3 | Renewal Pipeline | Pipeline การต่อสัญญา |
| 4 | Renewal Status | สถานะ Renewal แต่ละรายการ |
| 5 | Customer Health | วิเคราะห์ Usage & Risk ของลูกค้า + Note จาก Feedback API |
| 6 | CC-AE Alignment | Workload, Gap และ Revenue Risk |

---

## การรัน Local (Mac)

### วิธีที่ 1 — Double-click (ง่ายที่สุด)

```bash
# Double-click ไฟล์นี้ใน Finder
start_dashboard.command
```

สคริปต์จะติดตั้ง `tornado` ให้อัตโนมัติถ้ายังไม่มี แล้วเปิด server บน port 8080

เปิด browser: **http://localhost:8080**

---

### วิธีที่ 2 — Terminal

```bash
# 1. ติดตั้ง dependency
pip3 install tornado

# 2. รัน server
python3 server.py
```

เปิด browser: **http://localhost:8080**

---

### ข้อแตกต่าง server.py vs server_cloud.py

| | `server.py` | `server_cloud.py` |
|--|-------------|------------------|
| ใช้งาน | Local / Mac | Docker / Cloud |
| ข้อมูล CSV | อ่านจาก project directory | อ่านจาก `/app/data/csv_uploads/` |
| Upload CSV | ไม่มี UI upload | มี Admin UI ที่ `/admin` |
| feedback.db | บันทึกใน project directory | บันทึกใน `/app/data/` (persistent disk) |

---

## การ Build และรันด้วย Docker

### Build Image

```bash
docker build -t cc-dashboard .
```

> Dockerfile ใช้ `python:3.11-slim`, copy `server_cloud.py`, `generate_dashboard.py`, `Renewal_Dashboard.html` และ CSV files ทั้งหมด

### รัน Container

```bash
docker run -p 8080:8080 cc-dashboard
```

เปิด browser: **http://localhost:8080**

---

### รัน พร้อม Persistent Volume (แนะนำ)

ถ้าต้องการให้ feedback.db และ CSV ที่ upload ไม่หายหลัง container restart:

```bash
docker run -p 8080:8080 \
  -v $(pwd)/data:/app/data \
  cc-dashboard
```

---

### Build + Run ในคำสั่งเดียว (สำหรับ dev)

```bash
# หยุด container เก่า แล้ว build และรันใหม่
docker stop $(docker ps -q --filter ancestor=cc-dashboard) 2>/dev/null; true
docker build -t cc-dashboard . && docker run -p 8080:8080 cc-dashboard
```

---

### Admin UI — อัพโหลด CSV ผ่าน Browser

เมื่อรันด้วย Docker สามารถ upload CSV ใหม่ผ่าน:

**http://localhost:8080/admin**

ไฟล์ที่ต้องอัพโหลด:
- `Renewal_Universe_*.csv` — ข้อมูล Renewal Universe
- `All_Current_*.csv` — ข้อมูลลูกค้าปัจจุบัน (จาก Databricks)

หลัง upload ระบบจะ regenerate Dashboard อัตโนมัติ

---

## Deploy บน Render.com

Project นี้มี `render.yaml` พร้อม deploy แล้ว

### ขั้นตอน

1. Push code ขึ้น GitHub
2. ไปที่ [render.com](https://render.com) → New → Blueprint
3. เชื่อมต่อ GitHub repo นี้
4. Render จะอ่าน `render.yaml` และ deploy อัตโนมัติ

### Config ใน render.yaml

```yaml
services:
  - type: web
    name: revenue-dashboard
    runtime: docker       # ใช้ Dockerfile
    plan: free
    envVars:
      - key: PORT
        value: 8080
      - key: DATA_DIR
        value: /app/data
    disk:
      name: dashboard-data
      mountPath: /app/data  # Persistent disk 1GB สำหรับ feedback.db + CSV
      sizeGB: 1
```

> Persistent disk ทำให้ feedback.db ไม่หายเมื่อ service restart

### URL หลังจาก Deploy

```
https://revenue-dashboard.onrender.com
https://revenue-dashboard.onrender.com/admin    # อัพโหลด CSV
```

---

## การอัพเดทข้อมูล

### ขั้นตอนการ refresh ข้อมูลทั้งหมด

```
[Databricks/Oracle]
      ↓ export_databricks.sh
[All_Current_*.csv]
      ↓
[aecall.superresume.com]
      ↓ fetch_renewal.sh / fetch_Sales.sh / fetch_myclient.sh
[Renewal_*.html / ยอดเดือน*.html / MyClient.html]
      ↓
[generate_dashboard.py หรือ Admin UI Upload]
      ↓
[Renewal_Dashboard.html] ← ข้อมูลใหม่ถูก embed ลงไป
```

---

### 1. Export CSV จาก Databricks

```bash
bash export_databricks.sh
```

ต้องติดตั้ง Databricks CLI และตั้งค่า cluster ID ใน script ก่อน
ผลลัพธ์: `All_Current_*.csv`

---

### 2. ดึงข้อมูล Renewal จาก aecall

```bash
bash fetch_renewal.sh      # → Renewal_MarYYYY.html
bash fetch_Sales.sh        # → ยอดเดือนMar2026.html
bash fetch_myclient.sh     # → MyClient.html
```

> Script เหล่านี้ใช้ JWT cookie สำหรับ authenticate กับ aecall.superresume.com
> JWT มีอายุจำกัด ถ้า fetch ไม่ได้ต้องอัพเดท token ใน script

---

### 3. Generate Dashboard

#### วิธีที่ 1 — รัน generate_dashboard.py

```bash
python3 generate_dashboard.py
```

Script จะหา CSV ล่าสุดที่ match pattern `Renewal_Universe_*.csv` และ `All_Current_*.csv`
แล้ว inject ข้อมูลใหม่เข้าไปใน `Renewal_Dashboard.html`

#### วิธีที่ 2 — Upload ผ่าน Admin UI

เปิด `http://localhost:8080/admin` แล้วอัพโหลด CSV
ระบบจะ regenerate Dashboard ให้อัตโนมัติ

---

## โครงสร้าง API

Server expose endpoints ดังนี้:

| Method | Path | คำอธิบาย |
|--------|------|----------|
| GET | `/` | ให้บริการ `Renewal_Dashboard.html` |
| GET | `/admin` | Admin UI สำหรับ upload CSV |
| POST | `/upload` | รับไฟล์ CSV และ regenerate dashboard |
| GET | `/api/feedback` | ดึง feedback ทั้งหมดจาก SQLite |
| POST | `/api/feedback` | บันทึก feedback ใหม่ |
| GET | `/api/feedback-log` | ดึง audit log ของ feedback |
| GET | `/ws` | WebSocket สำหรับ real-time sync ระหว่าง browser |

### External API (read-only)

| Method | URL | คำอธิบาย |
|--------|-----|----------|
| GET | `https://cc-dashboard.jobtopgun.com/feedback/{idEmp}` | ดึง feedback note ล่าสุดของลูกค้า (ใช้ใน Customer Health tab) |

Response:
```json
{
  "id": 895312,
  "idEmp": 12,
  "feedbackDate": "2026-03-17",
  "createFbDate": "17/03/2569 10:27:18",
  "feedback": "เธอว่าตอนนี้ไม่มีอะไรให้ช่วย..."
}
```

---

## Environment Variables

| Variable | Default | คำอธิบาย |
|----------|---------|----------|
| `PORT` | `8080` | Port ที่ server ฟัง |
| `DATA_DIR` | `./data` | Directory สำหรับ feedback.db และ CSV uploads |

---

## Database Schema (SQLite)

### ตาราง `feedback`

เก็บ feedback ล่าสุดของแต่ละ company + field (1 row ต่อ field)

| Column | Type | คำอธิบาย |
|--------|------|----------|
| id | INTEGER PK | Auto increment |
| company_link | TEXT | aecall link ของลูกค้า |
| field_name | TEXT | ชื่อ field ที่แก้ไข |
| field_value | TEXT | ค่าล่าสุด |
| updated_by | TEXT | ชื่อผู้แก้ไข |
| updated_at | TEXT | วันเวลาที่แก้ไข |

### ตาราง `feedback_log`

Audit log บันทึกทุกการเปลี่ยนแปลง

| Column | Type | คำอธิบาย |
|--------|------|----------|
| id | INTEGER PK | Auto increment |
| company_link | TEXT | aecall link ของลูกค้า |
| company_name | TEXT | ชื่อบริษัท |
| field_name | TEXT | ชื่อ field ที่แก้ไข |
| old_value | TEXT | ค่าเก่า |
| new_value | TEXT | ค่าใหม่ |
| updated_by | TEXT | ชื่อผู้แก้ไข |
| updated_at | TEXT | วันเวลาที่แก้ไข |
