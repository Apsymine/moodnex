# Database Schema Notes

Le schéma initial du MVP est défini avec SQLAlchemy dans `backend/app/models/` et versionné avec Alembic dans `backend/alembic/versions/`.

## Tables

### tenants

Organisation cliente du SaaS. Contient le nom, le secteur, le plan actif et les timestamps de création/mise à jour.

Relations principales :
- possède plusieurs users
- possède plusieurs locations
- possède plusieurs api_connections
- possède plusieurs daily_metrics, ads_metrics, local_metrics
- possède plusieurs insights

### users

Utilisateurs rattachés à un tenant. L'email est unique. Le rôle par défaut est `admin`; `is_active` vaut `true` par défaut.

### locations

Sites, établissements ou points de vente suivis pour un tenant. Stocke les identifiants externes GA4, Google Ads, Meta et Google Business Profile. `is_active` vaut `true` par défaut.

Relations principales :
- appartient à un tenant
- possède plusieurs daily_metrics
- possède plusieurs ads_metrics
- possède plusieurs local_metrics
- possède plusieurs insights

### api_connections

Connexions API externes par tenant. Les tokens sont prévus pour être stockés chiffrés. Le statut par défaut est `connected`.

### daily_metrics

Métriques organiques/web quotidiennes par tenant et location. Source par défaut : `ga4`. Les compteurs et montants démarrent à `0`.

### ads_metrics

Métriques publicitaires quotidiennes par tenant et location. La plateforme est obligatoire. Les champs impressions, clicks, spend, conversions, cpa et roas démarrent à `0`.

### local_metrics

Métriques locales quotidiennes par tenant et location : vues, appels, clics site web, itinéraires, nombre d'avis et note moyenne.

### insights

Insights générés pour un tenant, éventuellement rattachés à une location. `priority` vaut `medium`, `status` vaut `open` et `generated_by` vaut `ai` par défaut.

## Migrations

Commandes depuis `backend/` :

```bash
alembic revision --autogenerate -m "create initial mvp schema"
alembic upgrade head
```
