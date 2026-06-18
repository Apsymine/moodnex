# Architecture Moodnex AI Marketing Multi-Sites

## Vision technique

Moodnex AI Marketing Multi-Sites est conçu comme un monorepo SaaS séparant clairement l'interface utilisateur, l'API backend, les jobs ETL et la couche database. Cette base permet de faire évoluer chaque partie indépendamment tout en gardant une structure simple pour le MVP.

L'objectif technique est de préparer une plateforme multi-sites capable de centraliser les données marketing, connecter progressivement les sources externes, générer des insights IA et exposer un dashboard opérationnel.

## Rôles des dossiers

### Frontend

Le dossier `frontend/` contient l'application Next.js. Il servira à construire l'interface SaaS, les vues multi-sites, les dashboards marketing et les parcours utilisateur.

### Backend

Le dossier `backend/` contient l'API FastAPI. Il exposera les endpoints nécessaires au frontend, gérera la logique applicative, l'authentification future, les tenants et l'accès aux données.

### Workers

Le dossier `workers/` accueillera les jobs ETL Python. Ils seront responsables de la synchronisation, de la transformation et de la préparation des données issues des plateformes marketing.

### Database

Le dossier `database/` contiendra les migrations PostgreSQL et les notes de schéma. Les tables ne sont pas encore créées dans ce Step 1.

## Roadmap courte

1. Finaliser les conventions de développement et la configuration locale.
2. Ajouter les bases du modèle multi-sites et des tenants.
3. Créer le schéma PostgreSQL initial et les migrations.
4. Préparer les connecteurs GA4, Google Ads, Meta Ads et Google Business Profile.
5. Construire le premier dashboard multi-sites.
6. Ajouter les premiers insights IA avec l'API OpenAI.
