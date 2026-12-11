# Project Synopsis Reference — Apni Kaksha (CS 706: Major Project - I)

> **Institution:** Indore Institute of Science & Technology (IIST)  
> **Department:** Department of Computer Science & Engineering (CSE)  
> **Course:** CS 706: Major Project - I  
> **Note:** This standalone reference file contains all project details required to fill out or update the IIST Project Synopsis. `README.md` has not been modified.

---

## Cover & Metadata Table

| Field | Project Data |
|---|---|
| **Project Title** | **Apni Kaksha: Multi-Modal Face & Voice Biometric Attendance System with Server-Side Anti-Spoofing and Tamper-Evident Audit Logging** |
| **Student Name(s)** | Nitish Kumar, Harshit Singh, Nigam Kumar |
| **Branch / Department** | Computer Science & Engineering (CSE) |
| **Roll Number(s)** | `[Fill Roll Numbers]` |
| **Batch** | `[Fill Year/Batch, e.g., 2022–2026]` |
| **Faculty Advisor** | `Prof. [Fill Faculty Advisor Name]` |
| **Date of Submission** | `[DD/MM/YYYY]` |

---

## 1. Introduction

This project presents **Apni Kaksha**, a web-based, multi-modal biometric attendance management system developed as part of the **CS 706: Major Project - I** course at the Department of Computer Science & Engineering, Indore Institute of Science & Technology (IIST).

The project aims to automate classroom attendance marking using **512-dimensional ArcFace facial recognition**, **16 kHz mono WAV voiceprint verification**, and **server-side multi-layer anti-spoofing**. This work is significant because traditional roll calls consume 10–15 minutes of every lecture, disrupt teaching flow, and remain vulnerable to proxy signatures and shared QR codes. The proposed solution combines deep metric learning, presentation-attack detection (MiniFASNet-V2 + 2D FFT Moiré & specular glare checks), classroom-isolated matching, and strict Role-Based Access Control (RBAC) across three dedicated portals (Admin, Teacher, and Student) to deliver fast, tamper-evident attendance records.

---

## 2. Objective & Scope

### 2.1 Primary Objective
To design, build, and verify a secure, classroom-isolated Face and Voice Attendance System that eliminates manual roll-call overhead and proxy attendance while safeguarding student biometric data through server-enforced access control and cryptographic audit logging.

### 2.2 Secondary Objectives
- **Biometric Recognition:** Implement SCRFD face detection and 512-D ArcFace cosine-similarity matching scoped strictly to students enrolled in the active course, plus a 16 kHz WAV voice verification fallback with a pluggable `VoiceVerifier` interface.
- **Anti-Spoofing Defense:** Enforce multi-layer server-side presentation-attack detection (MiniFASNet-V2, 2D FFT Moiré LCD grid detection, RGB subpixel variance, and glass specular glare checks) so spoofing cannot be bypassed via direct API calls.
- **Security & Compliance:** Implement centralized portal-enforced authentication, 15-minute JWT access tokens with 7-day `HttpOnly` refresh token rotation (`user_sessions`), CSRF Origin checks, IDOR classroom-ownership enforcement, Supabase Row Level Security (RLS), and an append-only SHA-256 hash-chained `audit_logs` ledger.
- **Classroom UX & Realtime Sync:** Deliver an interactive Next.js 16 interface featuring glare-free Dark Mode, a `Ctrl+K` command palette, an animated Live Kiosk HUD, quick roster search/filters, and real-time roster updates via Supabase Realtime.
- **Validation:** Verify security, RBAC, IDOR, CSRF, and migration/rollback integrity through automated backend tests and frontend type-checking/build verification.

### 2.3 Project Scope
**Included in Scope:**
- Three role-isolated web portals: **Admin Console** (`/admin/*`), **Teacher Portal** (`/dashboard/*`), and **Student Hub** (`/student/*`, `/join`).
- Centralized one-time student biometric enrollment (`student_biometrics`) reused across multiple courses via 6-character classroom join codes.
- Live classroom attendance kiosk with webcam facial scanning (2.5 s cadence), 16 kHz voice recording fallback, and audited manual instructor override.
- FastAPI REST API v1, PostgreSQL normalized schema (9 tables), idempotent SQL migrations with backup/rollback scripts, and CSV attendance reporting.

**Explicitly Excluded from Scope:**
- Dedicated physical hardware manufacturing (e.g., custom RFID/fingerprint wall terminals).
- Automated SMS/telecom gateway billing or third-party University ERP/LMS integration (planned for Major Project - II / future roadmap).
- Unsupervised, zero-human-oversight biometric rejection without instructor review authority.

---

## 3. Problem Statement & Motivation

### 3.1 Problem Description
Currently, most colleges track lecture attendance using paper registers, manual roll calls, or static QR codes. Calling 60–100 names wastes 10–15 minutes per lecture (up to 20% of instructional time), paper sheets are prone to proxy signatures, and manual transcription into institutional spreadsheets delays attendance shortage alerts by weeks.

### 3.2 Existing Solutions & Limitations
- **Paper Registers & Manual Roll Call:** Zero hardware cost, but slow, disruptive, error-prone during spreadsheet entry, and trivially forged by peers.
- **RFID Smart Cards / Static QR Codes:** Faster than calling names, but cards are easily swapped and QR screenshots are shared over messaging apps to mark absent students present.
- **Basic Webcam Face-Recognition Prototypes:** Match faces without server-side liveness checks (easily fooled by holding up a smartphone photo), search the entire campus database (increasing false positives), or expose database anon keys directly in browser code without RBAC or audit trails.

### 3.3 Motivation for This Project
This project is motivated by the need to reclaim instructional time while maintaining academic integrity and student data privacy (aligned with India's Digital Personal Data Protection Act, 2023). Apni Kaksha closes the real-world security and usability gaps of basic biometric demos by enforcing classroom isolation, server-side anti-spoofing, strict portal RBAC, and tamper-evident SHA-256 audit logging in a clean web application that runs on standard podium laptops.

---

## 4. Related Work & Literature Review

### 4.1 Existing Research & Technologies
1. **Deng et al. (CVPR, 2019):** *"ArcFace: Additive Angular Margin Loss for Deep Face Recognition"* — Introduces angular margin metric learning producing L2-normalized 512-D facial embeddings used in Apni Kaksha for high-precision cosine matching.
2. **Guo et al. (ICLR, 2022):** *"Sample and Computation Redistribution for Efficient Face Detection (SCRFD)"* — Provides fast, accurate face detection and 5-point landmark alignment suitable for CPU-based classroom servers.
3. **Minivision Technology (2020) & Yu et al. (IEEE TPAMI, 2023):** *"Silent-Face-Anti-Spoofing (MiniFASNet-V2)"* & *"Deep Learning for Face Anti-Spoofing: A Survey"* — Guides our server-side neural liveness classifier paired with 2D FFT Moiré and specular glare heuristics.
4. **Desplanques et al. (Interspeech, 2020):** *"ECAPA-TDNN: Emphasized Channel Attention, Propagation and Aggregation in TDNN Based Speaker Verification"* — Informs our pluggable `VoiceVerifier` architecture for 16 kHz speaker verification.

### 4.2 Technology & Framework Review
- **Frontend (`Next.js 16`, `React 19`, `TypeScript`, `Tailwind CSS v4`):** App Router middleware guards, server/client separation, responsive Dark Mode kiosk UI, and zero-reflow GPU animations.
- **Backend (`FastAPI`, `Python 3.13`, `SQLAlchemy`, `Uvicorn`):** High-performance async REST API, Pydantic startup config validation, OpenCV + InsightFace inference, and dependency-injected RBAC.
- **Biometrics (`InsightFace SCRFD + ArcFace 512-D`, `MiniFASNet-V2`, `Web Audio API 16 kHz WAV`):** Accurate face embeddings, server-side presentation-attack screening, and uncompressed browser audio capture.
- **Database & Realtime (`Supabase PostgreSQL`, `pg8000`, `Supabase Realtime`):** ACID transactions, composite unique constraints, PostgreSQL Row Level Security (RLS), immutability triggers, and live WebSocket roster sync.

---

## 5. Proposed Methodology

### 5.1 System Architecture
Apni Kaksha follows a **Three-Tier Layered Web Architecture**:
1. **Tier 1 — Presentation & Capture Layer (Next.js 16 / Vercel):** Role-isolated portals (Admin, Teacher, Student), WebRTC camera HUD, 16 kHz WAV recorder, Next.js route middleware, and `authFetch` client with automatic token refresh.
2. **Tier 2 — API & Biometric Inference Layer (FastAPI / Render):** Centralized portal-enforced `/api/v1/auth` service, RBAC + IDOR ownership guards, SCRFD + 512-D ArcFace matcher, MiniFASNet-V2 + 2D FFT anti-spoofing gate, and pluggable `VoiceVerifier`.
3. **Tier 3 — Persistence & Realtime Layer (Supabase PostgreSQL):** Normalized 9-table schema (`users`, `user_sessions`, `password_reset_tokens`, `classes`, `enrollments`, `student_biometrics`, `attendance_sessions`, `attendance_records`, `audit_logs`), Row Level Security lockdown, SHA-256 hash-chained audit trigger, and Realtime WebSocket broadcasts.

### 5.2 Implementation Strategy
- **Phase 1 — Requirements, Threat Modeling & Schema Design (Weeks 1–2):** Defined RBAC matrix, classroom-isolation ER schema, and API v1 contracts.
- **Phase 2 — Core Biometrics & Backend API Development (Weeks 3–6):** Built FastAPI endpoints, SCRFD/ArcFace matching, MiniFASNet-V2 + FFT anti-spoofing, 16 kHz WAV capture, and centralized biometric storage.
- **Phase 3 — Security Hardening, Database Migrations & UI Polish (Weeks 7–10):** Implemented `HttpOnly` refresh rotation, CSRF Origin checks, RLS lockdown, SHA-256 audit chain, backup/rollback SQL scripts, and interactive Dark Mode / HUD kiosk UI.
- **Phase 4 — Automated Testing, Validation & Documentation (Weeks 11–12):** Executed 20/20 backend security/RBAC/IDOR tests, 36/36 Next.js production route build, ESLint/TypeScript checks, and prepared final report, IEEE paper, and presentation.

### 5.3 Quality Assurance & Testing
- **Unit & Security Testing (`unittest` + FastAPI `TestClient`):** 20/20 automated tests passing in 0.81 s covering portal login isolation, RBAC, teacher/student IDOR prevention, refresh rotation, CSRF origin validation, rate limiting, closed-session guards, and audit-chain tamper detection.
- **Static & Build Verification:** `npx tsc --noEmit` (0 errors), `npx eslint` (0 errors/warnings on redesigned UI files), and `npm run build` (36/36 routes compiled).
- **Database Migration Testing:** Verified idempotent SQL migration (`004_security_audit_and_rls.sql`), pre-migration backup utility, and rollback script (`004_rollback.sql`).
- **User Acceptance Testing (UAT):** End-to-end classroom walkthroughs across Admin, Teacher, and Student portals on desktop and mobile/LAN viewports.

---

## 6. Expected Outcomes & Deliverables

### 6.1 Technical Deliverables
- Production-ready **Apni Kaksha** full-stack web application (`enterprise_app/frontend` & `enterprise_app/backend`).
- Normalized PostgreSQL schema, idempotent migration scripts, pre-migration backup, and rollback scripts.
- Interactive OpenAPI / Swagger API v1 documentation (`/docs` in dev mode) and deployment configuration for Vercel, Render, and Supabase.

### 6.2 Documentation Deliverables
- IIST CS 706 Project Synopsis (`IIST_CS706_Project_Synopsis_Apni_Kaksha.docx`).
- 6-Page IEEE Format Research Paper (`Apni_Kaksha_IEEE_Research_Paper.docx`).
- Interactive Project Presentation (`Apni_Kaksha_Interactive_Presentation.pptx`) & Audio Showcase Video (`apni_kaksha_showcase.mp4`).
- Security Audit Report, Architecture Redesign Plan, and Automated Test Suite (`enterprise_app/backend/tests/`).

### 6.3 Expected Project Outcomes
- Cuts per-lecture attendance overhead by ~65% (from ~11.3 min to ~3.8 min in a 90-student class at 2.5 s scan cadence).
- Eliminates proxy attendance via class-scoped dual-modal biometrics and server-side anti-spoofing.
- Demonstrates full-stack software engineering, computer vision, database security, and privacy-by-design practices.

---

## 7. Timeline & Milestones (12 Weeks)

| Phase | Description | Duration | Deliverable |
|---|---|---|---|
| **Phase 1** | Problem Analysis, Architecture & ER Schema Design | 2 Weeks | System Design & Synopsis |
| **Phase 2** | Biometric Engine (ArcFace, Anti-Spoof, Voice) & API Dev | 4 Weeks | FastAPI Backend & Biometric Pipeline |
| **Phase 3** | Security Hardening (RBAC, RLS, Audit Chain) & Interactive UI | 4 Weeks | Hardened Full-Stack App (36 Routes) |
| **Phase 4** | Automated Testing, Verification & Final Documentation | 2 Weeks | Test Report (20/20 Pass), IEEE Paper & PPT |

---

## 8. Team & Resources

### 8.1 Project Team
| Role | Name & Roll No. | Responsibility |
|---|---|---|
| **Faculty Advisor** | `Prof. [Professor Name]` | Technical guidance, architecture review & evaluation |
| **Team Member (Lead)** | Nitish Kumar — `[Roll No.]` | Full-stack architecture, security/RBAC, database & biometric integration |
| **Team Member** | Harshit Singh — `[Roll No.]` | Frontend portals, interactive HUD UI, real-time sync & testing |
| **Team Member** | Nigam Kumar — `[Roll No.]` | Computer vision pipeline, anti-spoofing, voice module & documentation |

*(Adjust individual responsibilities as needed for your team.)*

### 8.2 Resources & Infrastructure
- **Hardware Resources:** Laptop/PC with 8+ GB RAM and HD webcam + microphone for kiosk testing; smartphone for LAN/spoof-attack testing; IIST CSE computer lab facilities.
- **Software Resources:** Python 3.13, Node.js 20+, Next.js 16, React 19, FastAPI, SQLAlchemy, OpenCV, InsightFace, PostgreSQL/Supabase, Git, VS Code.
- **Other Resources:** IEEE Xplore / arXiv research literature, OWASP security guidelines, and IIST faculty mentorship.

---

## 9. References

**Research Papers:**
1. J. Deng, J. Guo, N. Xue, and S. Zafeiriou, *"ArcFace: Additive Angular Margin Loss for Deep Face Recognition,"* Proc. IEEE/CVF CVPR, pp. 4690–4699, 2019.
2. J. Guo, J. Deng, A. Lattas, and S. Zafeiriou, *"Sample and Computation Redistribution for Efficient Face Detection (SCRFD),"* Proc. ICLR, 2022.
3. B. Desplanques, J. Thienpondt, and K. Demuynck, *"ECAPA-TDNN: Emphasized Channel Attention, Propagation and Aggregation in TDNN Based Speaker Verification,"* Proc. Interspeech, pp. 3830–3834, 2020.
4. Z. Yu et al., *"Deep Learning for Face Anti-Spoofing: A Survey,"* IEEE Trans. Pattern Anal. Mach. Intell., vol. 45, no. 5, pp. 5609–5631, 2023.

**Books & Technical Documentation:**
5. FastAPI Official Documentation. https://fastapi.tiangolo.com/
6. Next.js 16 App Router Documentation. https://nextjs.org/docs
7. PostgreSQL 15 Row Security Policies Documentation. https://www.postgresql.org/docs/current/ddl-rowsecurity.html

**Online Resources:**
8. InsightFace Deep Face Analysis Project. GitHub: https://github.com/deepinsight/insightface
9. Silent-Face-Anti-Spoofing (MiniFASNet-V2). GitHub: https://github.com/minivision-ai/Silent-Face-Anti-Spoofing
10. OWASP Authentication & CSRF Prevention Cheat Sheets. https://cheatsheetseries.owasp.org/
