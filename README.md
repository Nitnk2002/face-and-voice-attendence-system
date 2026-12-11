# 🎓 Apni Kaksha — Face & Voice Biometric Attendance System

> **Attendance that knows it's really you.**  
> A classroom-isolated, multi-modal biometric attendance platform built with **Next.js 16**, **FastAPI**, **InsightFace (SCRFD + 512-D ArcFace)**, **MiniFASNet-V2 Anti-Spoofing**, and **Supabase PostgreSQL**.

![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=next.js&logoColor=white)
![React](https://img.shields.io/badge/React-19-149ECA?style=flat-square&logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.13-009688?style=flat-square&logo=fastapi&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL%20%2B%20Realtime-3ECF8E?style=flat-square&logo=supabase&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-172B4D?style=flat-square)

---

## ✨ Key Features

| Module | Capabilities |
|---|---|
| **Facial Recognition** | InsightFace **SCRFD** face detection & 5-point alignment + L2-normalized **512-D ArcFace** cosine similarity matching |
| **Server-Side Anti-Spoofing** | **MiniFASNet-V2** neural liveness classifier + **2D FFT Moiré** LCD grid detection, RGB subpixel variance, and specular glare checks enforced strictly on the backend |
| **Voice Verification Fallback** | Browser **16 kHz, 16-bit mono PCM WAV** capture with self-replay preview and a pluggable `VoiceVerifier` interface (teacher-assisted mode ready for drop-in ONNX speaker models) |
| **Centralized Biometrics & Classroom Isolation** | Students enroll once in `student_biometrics`; live verification matches **only** against students enrolled in the active course (`class_id`) |
| **Three Role-Isolated Portals** | Dedicated **Admin Console** (`/admin/*`), **Teacher Portal** (`/dashboard/*`), and **Student Hub** (`/student/*`, `/join`) with server-enforced portal login |
| **Defense-in-Depth Security** | 15-min JWT + 7-day `HttpOnly` refresh token rotation (`user_sessions`), Origin/CSRF checks, IDOR ownership guards, rate limiting, **Supabase RLS**, and an append-only **SHA-256 hash-chained `audit_logs`** ledger |
| **Interactive Classroom UX** | Live Kiosk HUD with animated corner brackets & laser sweep, quick roster search & filter pills (`All`/`Pending`/`Present`), Light/Dark mode, `Ctrl+K` Command Palette, Hero Biometric Playground, and **Supabase Realtime** roster sync |

---

## 🏗️ Project Structure

```text
FACE AND VOICE ATTENDENCE SYSTEM/
├── web_app/
│   ├── frontend/                          # Active Next.js 16 + React 19 + Tailwind v4 App (Vercel)
│   │   ├── src/
│   │   │   ├── app/
│   │   │   │   ├── page.tsx               # Interactive homepage + Biometric Playground + Pipeline Diagram
│   │   │   │   ├── login/                 # Teacher login portal
│   │   │   │   ├── student/               # Student login, dashboard, classes, attendance & profile
│   │   │   │   ├── join/                  # Course join code & self-enrollment (Face + Voice)
│   │   │   │   ├── dashboard/             # Teacher dashboard, classes, sessions, reports & Live Kiosk
│   │   │   │   └── admin/                 # Admin console, user/faculty provisioning & audit logs
│   │   │   ├── components/
│   │   │   │   ├── layout/                # DashboardLayout, Sidebar, Topbar, CommandPalette, PublicNavbar
│   │   │   │   ├── providers/             # ThemeProvider (Light/Dark)
│   │   │   │   └── ui/                    # BiometricPipelineDiagram, ToastProvider, StatCard, ConfirmDialog
│   │   │   ├── lib/
│   │   │   │   ├── api.ts                 # Centralized authFetch, auto refresh & portal routing helpers
│   │   │   │   ├── audioRecorder.ts       # 16 kHz mono WAV browser recorder (Web Audio API)
│   │   │   │   └── supabase.ts            # Read-only Realtime subscription client
│   │   │   └── proxy.ts                   # Edge route protection across Admin/Teacher/Student portals
│   │   └── next.config.ts                 # Security headers, DEV_ORIGINS & API rewrites
│   │
│   └── backend/                           # Active FastAPI + SQLAlchemy + InsightFace API (Render)
│       ├── main.py                        # FastAPI app, strict CORS allowlist & security headers
│       ├── core/                          # Config validation, JWT/bcrypt, face/anti-spoof & voice engines
│       ├── api/v1/                        # auth, attendance, enrollment, portal & admin routers
│       ├── domain/models/                 # SQLAlchemy ORM models (9 tables)
│       ├── infrastructure/                # pg8000 pooled DB engine & session dependency
│       ├── migrations/                    # Idempotent SQL migrations (004_security_audit_and_rls.sql + rollback)
│       ├── scripts/                       # Pre-migration backup & verification utilities
│       └── tests/                         # Automated security, RBAC, IDOR, CSRF & audit-chain tests
│
├── start_project.bat                      # Windows quick launcher for FastAPI + Next.js
└── README.md
```

---

## ⚙️ Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, Lucide Icons, WebRTC, Web Audio API |
| **Backend** | FastAPI, Python 3.13, Uvicorn, SQLAlchemy, Pydantic Settings, `pg8000` |
| **Biometrics & PAD** | InsightFace (`SCRFD` + `ArcFace 512-D`), OpenCV, `MiniFASNet-V2`, 2D FFT Moiré & glare heuristics, pluggable `VoiceVerifier` |
| **Database & Realtime** | Supabase PostgreSQL 15, Row Level Security (RLS), PostgreSQL Triggers, Supabase Realtime |
| **Deployment** | Vercel (Frontend) · Render (FastAPI Backend) · Supabase (Managed PostgreSQL) |

---

## 🚀 Local Setup & Running the Project

### Prerequisites
- **Python 3.11 – 3.13**
- **Node.js 20+** and **npm**
- A [Supabase](https://supabase.com) PostgreSQL project

### 1. Clone the Repository
```bash
git clone https://github.com/your-username/face-and-voice-attendence-system.git
cd face-and-voice-attendence-system
```

### 2. Configure & Start the Backend (`FastAPI`)
```powershell
cd web_app/backend
pip install -r requirements.txt
```

Create `web_app/backend/.env`:
```env
APP_ENV=development
SECRET_KEY=<generate-a-strong-32+-char-random-secret>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
SUPABASE_URL=https://<your-project-ref>.supabase.co
SUPABASE_ANON_KEY=<your-supabase-anon-key>
DATABASE_URL=postgresql+pg8000://postgres.<your-project-ref>:<URL_ENCODED_PASSWORD>@<pooler-host>:6543/postgres
```

Apply the idempotent security, audit-log, and RLS migration in **Supabase SQL Editor** (or via Python):
```powershell
python migrations/004_security_audit_and_rls.py
```

Start the FastAPI server:
```powershell
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
API Swagger Docs: `http://localhost:8000/docs`

### 3. Configure & Start the Frontend (`Next.js 16`)
```powershell
cd web_app/frontend
npm install
```

Create `web_app/frontend/.env.local`:
```env
NEXT_PUBLIC_SUPABASE_URL=https://<your-project-ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<your-supabase-anon-key>
NEXT_PUBLIC_API_URL=http://localhost:8000
DEV_ORIGINS=localhost,localhost:3000,127.0.0.1
```

Start the development server:
```powershell
npm run dev
```
Open **`http://localhost:3000`** in your browser.

---

## ☁️ Production Deployment (Vercel + Render)

To prevent **"Backend connecting or sleeping"** or CORS/cookie issues after deploying:

1. **Render (FastAPI Backend — Root Directory: `web_app/backend`):**
   - `APP_ENV=production`
   - `COOKIE_SECURE=true`
   - `COOKIE_SAMESITE=none`
   - `ALLOWED_ORIGINS=https://your-app.vercel.app` *(exact HTTPS origin, no trailing slash)*
   - Health Check Path: `/api/health`
2. **Vercel (Next.js Frontend — Root Directory: `web_app/frontend`):**
   - `NEXT_PUBLIC_API_URL=https://your-backend.onrender.com`
   - `BACKEND_URL=https://your-backend.onrender.com`
3. **Keep Render Free Instance Awake (Optional):**
   - Set GitHub Repository Variable `RENDER_HEALTH_URL=https://your-backend.onrender.com/api/health` under **Settings → Secrets and variables → Actions → Variables** so [.github/workflows/keep-backend-awake.yml](.github/workflows/keep-backend-awake.yml) pings it every 12 minutes.

---

## 🗄️ Database Schema (9 Core Tables)

| Table | Purpose |
|---|---|
| `users` | Admin, Teacher, and Student accounts (`is_active`, case-insensitive email index, role CHECK) |
| `user_sessions` | Active `HttpOnly` refresh token SHA-256 hashes with per-browser revocation |
| `password_reset_tokens` | Single-use, expiring password reset token hashes |
| `classes` | Teacher-owned classrooms with unique 6-character join codes |
| `enrollments` | Student-to-class membership (`UNIQUE(class_id, student_id)`) |
| `student_biometrics` | Centralized 1-to-1 512-D facial embeddings and voice profiles |
| `attendance_sessions` | Timestamped lecture sessions per classroom |
| `attendance_records` | Idempotent check-ins (`UNIQUE(session_id, student_id)`), method, `marked_by`, `override_reason` (Realtime enabled) |
| `audit_logs` | Append-only SHA-256 hash-chained security ledger protected by a PostgreSQL immutability trigger |

---

## 🧪 Testing & Verification

### Backend Security, RBAC, IDOR & Audit Tests
```powershell
cd web_app/backend
python -m unittest discover -s tests -p "test_*.py" -v
```
*(Verifies portal-enforced login, RBAC, cross-class IDOR rejection, `HttpOnly` refresh rotation, CSRF origin validation, rate limiting, closed-session guards, migration/rollback, and SHA-256 audit-chain tamper detection — 20/20 tests passing.)*

### Frontend Type Check & Production Build
```powershell
cd web_app/frontend
npx tsc --noEmit
npm run build
```

---

## 👥 Project Team

Developed as **CS 706: Major Project - I** at the **Department of Computer Science & Engineering (CSE), Indore Institute of Science & Technology (IIST)**:
- **Nitish Kumar** (CSE)
- **Harshit Singh** (CSE)
- **Nigam Kumar** (CSE)

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
