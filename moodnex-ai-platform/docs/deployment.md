# Deployment

This project is set up for a simple production path:

- Frontend: Vercel from `frontend/`
- Backend: Render from `backend/`
- Database: Render PostgreSQL or any managed PostgreSQL

## Domains

Recommended DNS:

```text
app.moodnex.ma -> Vercel frontend
api.moodnex.ma -> Render backend
```

## Frontend Environment

Set this in Vercel:

```env
NEXT_PUBLIC_API_BASE_URL=https://api.moodnex.ma/api/v1
```

## Backend Environment

Set these in Render. Keep secrets out of the repo:

```env
ENVIRONMENT=production
BACKEND_CORS_ORIGINS=https://app.moodnex.ma
FRONTEND_URL=https://app.moodnex.ma
DATABASE_URL=postgresql://...
JWT_SECRET=replace-with-a-long-random-secret
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://api.moodnex.ma/api/v1/integrations/google/callback
META_APP_ID=...
META_APP_SECRET=...
META_REDIRECT_URI=https://api.moodnex.ma/api/v1/integrations/meta/callback
```

The backend Docker command runs migrations before starting the API:

```bash
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Meta App Settings

In Meta Developers:

```text
App domains:
moodnex.ma
```

Valid OAuth redirect URI:

```text
https://api.moodnex.ma/api/v1/integrations/meta/callback
```

## Google Cloud Settings

Authorized redirect URI:

```text
https://api.moodnex.ma/api/v1/integrations/google/callback
```

## Local Development

Keep using local env values:

```env
FRONTEND_URL=http://localhost:3000
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
META_REDIRECT_URI=http://localhost:8000/api/v1/integrations/meta/callback
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/v1/integrations/google/callback
```

Production and local development can move independently as long as each environment has its own env variables.
