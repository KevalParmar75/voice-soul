# Sarvam Voice Widget

A one-line `<script>` embed that adds a **multilingual Indic voice assistant** to any website, powered by **Sarvam AI** (`saaras:v4`, `sarvam-105b-conversations`, `bulbul:v4-flash`) and built with **Astryx** (`@astryxdesign/core` + `@astryxdesign/theme-stone`).

Built for the **Sarvam AI Year-End Hackathon (Open Initiative Track)**.

## Key Features

- **Real Account Auth & Private Workspaces:** Salted `scrypt` password hashing + Bearer session tokens. Each user can only view, preview, copy, or delete their own indexed websites.
- **Public Runtime for Visitors:** Embedded `widget.js` stays publicly callable via `POST /api/voice-ask` so visitors on your site don't need to log in.
- **Shadow DOM Isolation:** Zero CSS conflicts with host websites.
- **Built with Astryx UI:** Real `ThemeProvider` (`stone` theme extended with Sarvam saffron accent), dark/light mode toggle, zero raw layout divs, responsive grids, interactive `Stepper`, `TabList`, `CodeBlock`, `Dialog`, and `List`.
- **Routes:**
  - `/` — Landing Hero, Private Widget Builder, Getting Started Guide, and API Docs
  - `/login` — Full-page Sign In / Create Account screen
  - `/demo` — Public PayFlow India sandbox embedding `/widget.js` live
  - `/preview/[siteId]` — Authenticated 1-click live preview for your own private widget

## Run Locally

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Add your SARVAM_API_KEY to .env (or leave blank to run in demo mode)
uvicorn main:app --reload --port 8000
```

### 2. Frontend (Next.js + Astryx)

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Open:
- **Home / Builder / Guide / Docs:** http://localhost:3000
- **Sign In / Register:** http://localhost:3000/login
- **Public Sandbox Demo:** http://localhost:3000/demo
