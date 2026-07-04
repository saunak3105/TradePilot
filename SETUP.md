# TradePilot — Kaise chalayein (quick setup)

## 1. Prerequisites (aapke system pe already hain)
Docker, Node 22, npm, uv, git — sab verified.

## 2. Project ready karo
```bash
# Ye folder ko yahan rakho:
mv TradePilot /home/saunakarch/TradePilot
cd /home/saunakarch/TradePilot

# Env file banao aur secret set karo
cp .env.example .env
# .env kholo aur JWT_SECRET ki jagah ye command ka output daalo:
openssl rand -hex 32

# Apne design docs (SRS/TDD/DDD/SAD) docs/ folder mein copy kar do
```

## 3. Infra start karo (Postgres + Redis + ChromaDB)
```bash
docker compose up -d postgres redis chromadb
docker compose ps   # sab "healthy" dikhne chahiye
```

## 4. Backend
```bash
cd backend
uv python install 3.12
uv sync --all-groups

# Database tables banao (pehli baar):
uv run alembic revision --autogenerate -m "initial 13-table schema"
uv run alembic upgrade head

# Server chalao:
uv run uvicorn app.main:app --reload --port 8080
```
Check: browser mein `http://localhost:8080/health` kholo —
postgres, redis, chromadb sab "ok" hone chahiye.

## 5. Frontend (naya terminal)
```bash
cd /home/saunakarch/TradePilot/frontend
npm install
npm run dev
```
Kholo: `http://localhost:3000` → Register → Login → Dashboard.

**Note:** Email verification ka token backend ke logs mein print hota hai
(dev mode mein email send nahi hoti). Signup ke baad backend terminal
mein "email_suppressed" wali log line dekho — usme token milega.

## 6. Tests chalane ke liye
```bash
cd backend && uv run pytest -q
cd frontend && npm run lint && npm run build
```

## 7. Git (jab aap chahein)
```bash
cd /home/saunakarch/TradePilot
git init
git add -A
git commit -m "Week 1-2 foundations"
# GitHub pe empty repo banao (saunak3105/TradePilot), phir:
git remote add origin git@github.com:saunak3105/TradePilot.git
git branch -M main
git push -u origin main
```
CI (GitHub Actions) pehle push ke baad khud chal jayega.

## MiMo Code mein use karna ho toh
Project folder mein `mimo` command chalao — AGENTS.md automatically
padh lega aur saare rules follow karega. Pehla prompt:
"Read AGENTS.md and SETUP.md, then verify the full setup works end to end."
