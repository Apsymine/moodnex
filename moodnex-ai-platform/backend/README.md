# Moodnex Backend

Backend FastAPI du MVP SaaS Moodnex AI Marketing Multi-Sites.

## Installation

Depuis le dossier `backend/` :

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Lancement local

```bash
uvicorn app.main:app --reload
```

L'API démarre par défaut sur `http://127.0.0.1:8000`.

## Base de données

Le backend utilise PostgreSQL avec SQLAlchemy et Alembic.

Depuis le dossier `backend/`, après avoir configuré `DATABASE_URL` dans `.env` :

```bash
alembic revision --autogenerate -m "create initial mvp schema"
alembic upgrade head
```

La migration initiale du MVP est déjà présente dans `alembic/versions/`.

## Endpoints

```text
GET /
```

Réponse :

```json
{
  "message": "Moodnex AI Marketing API"
}
```

```text
GET /api/v1/health
```

Réponse :

```json
{
  "status": "ok",
  "service": "moodnex-backend",
  "version": "v1"
}
```

### Auth MVP

Inscription, creation automatique du tenant et creation du user admin :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@moodnex.com",
    "password": "Password123!",
    "full_name": "Moodnex Admin",
    "company_name": "Moodnex",
    "industry": "Technology"
  }'
```

Login et recuperation du JWT :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@moodnex.com",
    "password": "Password123!"
  }'
```

Utilisateur courant avec le token Bearer :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/auth/me" \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### Locations MVP

Créer une location :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/locations" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Casablanca Maarif",
    "brand": "Moodnex Demo",
    "city": "Casablanca",
    "country": "Morocco",
    "website": "https://moodnex.ma",
    "ga4_property_id": "123456789"
  }'
```

Lister les locations actives du tenant courant :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/locations?skip=0&limit=100" \
  -H "Authorization: Bearer TOKEN"
```

Récupérer une location :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/locations/<LOCATION_ID>" \
  -H "Authorization: Bearer TOKEN"
```

Modifier une location :

```bash
curl -X PATCH "http://127.0.0.1:8000/api/v1/locations/<LOCATION_ID>" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "city": "Rabat",
    "brand": "Moodnex Demo Updated"
  }'
```

Supprimer une location avec soft delete :

```bash
curl -X DELETE "http://127.0.0.1:8000/api/v1/locations/<LOCATION_ID>" \
  -H "Authorization: Bearer TOKEN"
```

### Dashboard MVP avec donnees mockees

Generer les donnees demo :

```bash
cd backend
python scripts/seed_mock_data.py
```

Login demo :

```text
demo@moodnex.com
Password123!
```

Tests manuels attendus apres seed :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "demo@moodnex.com",
    "password": "Password123!"
  }'
```

Avec le token Bearer obtenu :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/dashboard/overview" \
  -H "Authorization: Bearer TOKEN"

curl -X GET "http://127.0.0.1:8000/api/v1/dashboard/compare" \
  -H "Authorization: Bearer TOKEN"

curl -X GET "http://127.0.0.1:8000/api/v1/dashboard/locations/<LOCATION_ID>" \
  -H "Authorization: Bearer TOKEN"

curl -X GET "http://127.0.0.1:8000/api/v1/dashboard/locations/<LOCATION_ID>/trends" \
  -H "Authorization: Bearer TOKEN"
```

### Insights MVP

Le moteur d'insights utilise les donnees mockees existantes. Si `OPENAI_API_KEY` est vide, la generation utilise uniquement les regles locales avec `generated_by="rules"`. Si `OPENAI_API_KEY` est configure et que `use_ai=true`, les anomalies detectees par les regles sont enrichies via OpenAI avec une sortie JSON stricte.

Generer des insights rule-based pour le tenant courant :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/insights/generate" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "use_ai": false
  }'
```

Generer des insights pour une location et une periode :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/insights/generate" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "location_id": "<LOCATION_ID>",
    "start_date": "2026-05-01",
    "end_date": "2026-05-21",
    "use_ai": false
  }'
```

Lister les insights du tenant courant :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/insights?limit=100" \
  -H "Authorization: Bearer TOKEN"
```

Filtrer par location ou par status :

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/insights?location_id=<LOCATION_ID>&status=open" \
  -H "Authorization: Bearer TOKEN"
```

Mettre a jour le status d'un insight :

```bash
curl -X PATCH "http://127.0.0.1:8000/api/v1/insights/<INSIGHT_ID>/status" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "resolved"
  }'
```

Status autorises :

```text
open
in_progress
resolved
dismissed
```

Tests manuels recommandes avec le user demo :

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "demo@moodnex.com",
    "password": "Password123!"
  }'

curl -X POST "http://127.0.0.1:8000/api/v1/insights/generate" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"use_ai": false}'

curl -X GET "http://127.0.0.1:8000/api/v1/insights" \
  -H "Authorization: Bearer TOKEN"

curl -X PATCH "http://127.0.0.1:8000/api/v1/insights/<INSIGHT_ID>/status" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"status": "resolved"}'
```

## Structure

```text
backend/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── router.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   └── security.py
│   ├── models/
│   ├── schemas/
│   ├── services/
│   └── db/
│       ├── __init__.py
│       ├── base.py
│       ├── init_db.py
│       └── session.py
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── alembic.ini
├── .env.example
├── requirements.txt
└── README.md
```

## Configuration

La configuration est centralisée dans `app/core/config.py` avec Pydantic Settings.
Les valeurs sont chargées depuis `.env`.

Variables disponibles :

```text
PROJECT_NAME
API_V1_STR
ENVIRONMENT
BACKEND_CORS_ORIGINS
DATABASE_URL
OPENAI_API_KEY
JWT_SECRET
```
