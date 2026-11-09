# DocMind

[![CI](https://github.com/Skander-Bardaoui/docmind/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Skander-Bardaoui/docmind/actions/workflows/ci.yml)

Assistant RAG sur vos propres documents (PDF, TXT, MD, DOCX, PPTX) : import, questions en
langage naturel, réponses citées (fichier, page, extrait) ou « Je ne sais pas ».

## Stack

- **Backend** : Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic
- **Base** : PostgreSQL 16 + pgvector
- **Embeddings** : locaux (`sentence-transformers`, `intfloat/multilingual-e5-base`, 768 dims)
- **LLM** : API Groq (SDK `groq`, client asynchrone)
- **Auth** : comptes locaux, mots de passe Argon2, JWT signés (expiration 24 h)
- **Frontend** : React 18 + TypeScript + Tailwind (Vite)
- **Infra** : Docker Compose

## Structure

```
backend/            API FastAPI (app/, tests/, Dockerfile, requirements.txt)
frontend/           SPA React (src/, Dockerfile, Vite)
docs/               documentation
evaluation/         jeux de test et scripts d'évaluation RAG
scripts/            scripts utilitaires (init-db.sql)
.github/workflows/  CI GitHub Actions
```

## Démarrage rapide

```bash
cp .env.example .env       # puis renseigner GROQ_API_KEY et JWT_SECRET
docker compose up -d db    # PostgreSQL + pgvector (healthy)
docker compose up -d backend
docker compose exec backend alembic upgrade head
docker compose up -d frontend
```

- Interface : http://localhost:5173
- API : http://localhost:8000 — documentation : http://localhost:8000/docs

Le frontend peut aussi tourner hors Docker :

```bash
cd frontend
npm install
npm run dev                # http://localhost:5173
```

Configuration frontend : `frontend/.env.example` (`VITE_API_URL`, défaut
`http://localhost:8000`).

Générer un secret JWT :

```bash
openssl rand -hex 32
```

## Authentification

- `POST /auth/register` — crée un compte, renvoie un jeton et le profil.
- `POST /auth/login` — vérifie les identifiants, renvoie un jeton.
- `GET /auth/me` — profil de l'utilisateur du jeton.
- Toutes les routes métier exigent `Authorization: Bearer <token>`.
- Les données sont isolées par utilisateur : une ressource d'un autre compte
  répond `404`.
- Limitation de débit en mémoire : `/auth` (20 req/min par IP) et `/chat`
  (30 req/min par utilisateur), configurables via `.env`.

## Vérifications

```bash
docker compose ps
docker compose exec db psql -U docmind -d docmind -c "\dx"
curl http://localhost:8000/health
cd frontend && npm run typecheck && npm run build
```
