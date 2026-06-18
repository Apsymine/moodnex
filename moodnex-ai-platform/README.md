# Moodnex AI Marketing Multi-Sites

Moodnex AI Marketing Multi-Sites est un MVP SaaS destiné à centraliser les données marketing de plusieurs sites ou locations, préparer les connexions GA4, Google Ads, Meta Ads et Google Business Profile, générer des insights IA, et afficher à terme un dashboard multi-sites.

Ce Step 1 crée uniquement la base du monorepo. Aucune authentification, base de données, intégration externe ou logique métier n'est encore implémentée.

## Stack cible

- Frontend : Next.js
- Backend : FastAPI Python
- Database : PostgreSQL
- Workers : Python ETL jobs
- IA : OpenAI API
- Infra future : Vercel pour le frontend, backend sur Render/Railway/AWS, PostgreSQL managé

## Structure

```text
moodnex-ai-platform/
├── frontend/
├── backend/
├── workers/
├── database/
├── docs/
├── .gitignore
├── README.md
└── .env.example
```

## Lancer le frontend

```bash
cd frontend
npm install
npm run dev
```

Le frontend sera disponible sur `http://localhost:3000`.

## Lancer le backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Healthcheck :

```bash
curl http://localhost:8000/health
```

Réponse attendue :

```json
{ "status": "ok", "service": "moodnex-backend" }
```

## Prochains steps

1. Ajouter la configuration projet partagée et les conventions de développement.
2. Préparer les bases d'authentification et de tenants multi-sites.
3. Définir le schéma PostgreSQL initial et les migrations.
4. Ajouter les connecteurs API marketing.
5. Construire le dashboard multi-sites et les premiers insights IA.

## Déploiement

Une configuration de base est disponible pour Vercel + Render :

- Frontend : `frontend/vercel.json`
- Backend : `backend/Dockerfile`
- Blueprint Render : `render.yaml`
- Guide : `docs/deployment.md`
