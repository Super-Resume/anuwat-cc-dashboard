# วิธี Deploy Dashboard ขึ้น Cloud

## แนะนำ: Render.com (ฟรี, ง่ายสุด)

Render.com รองรับ Docker, WebSocket, และมี Free Tier ที่ใช้งานได้จริง

---

## ขั้นตอนที่ 1: สร้าง GitHub Repository

1. ไปที่ https://github.com/new สร้าง repository ใหม่ (ชื่อเช่น `revenue-dashboard`)
2. ตั้งเป็น **Private** (เพื่อความปลอดภัย)
3. เปิด Terminal บนเครื่อง Mac แล้วรันคำสั่ง:

```bash
cd ~/path/to/CC_JTG_Dashboard_Data

git init
git add server_cloud.py generate_dashboard.py Renewal_Dashboard.html requirements.txt Dockerfile render.yaml .dockerignore
git add Renewal_Universe_*.csv All_Current_*.csv
git commit -m "Initial dashboard deployment"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/revenue-dashboard.git
git push -u origin main
```

> **หมายเหตุ**: เปลี่ยน `YOUR_USERNAME` เป็น GitHub username ของคุณ

---

## ขั้นตอนที่ 2: สมัคร Render.com

1. ไปที่ https://render.com
2. กด **Sign Up** → เลือก **Sign in with GitHub**
3. อนุญาตให้ Render เข้าถึง repository

---

## ขั้นตอนที่ 3: สร้าง Web Service

1. กด **New +** → **Web Service**
2. เลือก repository `revenue-dashboard`
3. ตั้งค่า:
   - **Name**: `revenue-dashboard`
   - **Region**: Singapore (ใกล้ไทยสุด)
   - **Runtime**: Docker
   - **Instance Type**: Free
4. กด **Create Web Service**

---

## ขั้นตอนที่ 4: เพิ่ม Persistent Disk (สำคัญ!)

ถ้าใช้ Free Plan จะไม่มี Disk — ข้อมูล feedback จะหายเมื่อ redeploy

สำหรับ **Starter Plan ($7/เดือน)**:
1. ไปที่ Settings ของ Service
2. เลื่อนลงไปหา **Disks**
3. กด **Add Disk**:
   - Name: `dashboard-data`
   - Mount Path: `/app/data`
   - Size: 1 GB
4. กด Save

> **Free Plan**: Feedback data จะรีเซ็ตเมื่อ deploy ใหม่ แต่ dashboard ข้อมูลหลักยังอยู่

---

## ขั้นตอนที่ 5: ใช้งาน!

หลัง deploy สำเร็จ (ใช้เวลา 2-5 นาที) คุณจะได้ URL เช่น:

```
https://revenue-dashboard-xxxx.onrender.com
```

- **Dashboard**: `https://revenue-dashboard-xxxx.onrender.com/`
- **Admin Panel**: `https://revenue-dashboard-xxxx.onrender.com/admin`

แชร์ลิงก์นี้ให้ทีม — ทุกคนเข้าได้จากทุกที่!

---

## วิธีอัพเดตข้อมูล CSV

### ผ่าน Admin Panel (แนะนำ)
1. เปิด `https://your-url.onrender.com/admin`
2. ลากไฟล์ CSV ทั้ง 2 ไฟล์มาวาง
3. กด **"อัพโหลดไฟล์"**
4. กด **"อัพเดต Dashboard"**
5. เสร็จ! Dashboard จะอัพเดตทันที

### ผ่าน Git (สำหรับ auto-deploy)
1. วางไฟล์ CSV ใหม่ในโฟลเดอร์
2. Push ขึ้น GitHub:
```bash
git add *.csv
git commit -m "Update CSV data"
git push
```
3. Render จะ auto-deploy ใน 2-5 นาที

---

## ทางเลือกอื่น

### Railway.app
- ไปที่ https://railway.app
- New Project → Deploy from GitHub
- ตั้ง Environment Variable: `PORT=8080`
- ฟรี $5/เดือน (credit)

### Fly.io
```bash
# ติดตั้ง flyctl
brew install flyctl

# Login & Deploy
fly auth login
fly launch
fly deploy
```

### Google Cloud Run
```bash
# ติดตั้ง gcloud CLI
gcloud run deploy revenue-dashboard \
  --source . \
  --region asia-southeast1 \
  --allow-unauthenticated
```

---

## FAQ

**Q: Free Plan ของ Render มีข้อจำกัดอะไร?**
- Server จะ sleep หลัง 15 นาทีไม่มีคนใช้ (wake up ใช้เวลา ~30 วินาที)
- ไม่มี Persistent Disk (feedback data หายเมื่อ redeploy)
- 750 ชม./เดือน (เพียงพอสำหรับ 1 service)

**Q: อยากให้ server ไม่ sleep ต้องทำยังไง?**
- ใช้ Starter Plan ($7/เดือน) — server ทำงาน 24/7 + มี Disk

**Q: WebSocket ทำงานบน Cloud ได้มั้ย?**
- ได้! Render, Railway, Fly.io รองรับ WebSocket

**Q: ข้อมูล CSV ปลอดภัยมั้ย?**
- ใช้ Private GitHub repo
- Render ไม่เปิดเผยไฟล์ในระบบ
- แนะนำอัพโหลดผ่าน Admin Panel แทน commit ใน Git
