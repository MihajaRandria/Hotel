# Hotel App — Application de Gestion Hôtelière

[![Python Version](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/framework-Dash%20%2F%20Plotly-00bc8c)](https://dash.plotly.com/)
[![UI](https://img.shields.io/badge/UI-Bootstrap%205.3%20%2B%20Icons-purple)](https://getbootstrap.com/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Application complète de gestion hôtelière développée en Python (Dash/Plotly) avec SQLite, conçue pour les établissements hôteliers modernes.

---

## 🌟 Fonctionnalités Principales

### 1. 📊 Tableau de bord (Dashboard)
- **Indicateurs KPI temps réel** : Total chambres, occupées, réservées, nettoyage, maintenance, taux d'occupation.
- **Matrice interactive des chambres** : Vue visuelle groupée par étage avec états colorés, tooltips et raccourcis d'actions.
- **Graphiques analytiques** :
  - Répartition du temps par état (barre empilée).
  - Courbe des revenus quotidiens et tendance d'occupation.
  - Revenus générés par chambre (classement).
  - Nombre de clients distincts par chambre.
- **Tâches du jour** : Arrivées et départs prévus avec boutons d'action rapide (Check-in / Check-out).
- **Mode Sombre (Dark Mode)** intégré pour toutes les vues et graphiques.

### 2. 🛎️ Réception (Opérations quotidiennes)
- **Réservation** : Formulaire complet avec détection automatique des chevauchements de dates et calcul de montant.
- **Check-in Direct** : Pour les clients sans réservation préalable (walk-in).
- **Libérer Chambre (Check-out)** : Recalcul automatique du montant selon les nuits réelles et libération de la chambre.
- **Annulation** : Annulation sécurisée avec boîte de dialogue de confirmation et mise à jour d'état.
- **Maintenance & Nettoyage** : Mise en indisponibilité temporaire avec contrôle des réservations actives et horodatage.
- **Exports dédiés** : Exportation de l'historique des réservations en XLSX et CSV.

### 3. 📅 Tableau & Historique (Opérations)
- **Diagramme de Gantt** interactif visualisant les occupations, réservations, nettoyages et maintenances.
- **Journal d'audit combiné** : Filtrage multi-critères (statut, source, chambre, client) avec pagination.
- **Export universel** : Téléchargement instantané des données filtrées en Excel (.xlsx formaté) et CSV.

### 4. ⚙️ Administration & Sécurité
- **Gestion des chambres** : Ajout, modification de type/numéro, et suppression contrôlée.
- **Tarification** : Mise à jour dynamique des tarifs par chambre.
- **Zone de danger sécurisée** : Purge ciblée ou totale des données nécessitant une confirmation explicite (`CONFIRM`).
- **Traçabilité complète** : Journalisation de toutes les actions (utilisateur, type, détails, horodatage).

---

## 📁 Structure du Projet

```text
hotel_app/
├── .github/
│   └── workflows/
│       └── ci.yml              # Pipeline GitHub Actions CI (tests automatisés)
├── assets/
│   ├── app.js                  # Interactions JS (toasts, tri des tables, recherche)
│   ├── style.css               # Feuilles de style personnalisées
│   └── variables.css           # Design tokens CSS (couleurs, espacements, rayons)
├── pages/
│   ├── __init__.py             # Package des pages Dash multi-pages
│   ├── actions.py              # Page Réception (6 onglets de gestion)
│   ├── administration.py       # Page Administration (chambres, prix, zone de danger)
│   ├── dashboard.py            # Page Tableau de bord (KPIs, matrice, graphiques)
│   └── operations.py           # Page Tableau (Gantt, audit log, export)
├── tests/
│   ├── __init__.py
│   ├── test_credentials.py     # Tests de l'authentification et hachage
│   ├── test_dashboard_db.py    # Tests des requêtes analytics et filtres
│   └── test_db.py              # Tests du module CRUD SQLite et contraintes
├── .env.example                # Exemple de configuration des variables d'environnement
├── .gitignore                  # Fichiers et dossiers exclus du dépôt Git
├── app.py                      # Point d'entrée principal Dash & serveur Flask
├── credentials.py              # Module d'authentification sécurisée (SHA-256 + sel)
├── dashboard_db.py             # Requêtes analytics et agrégations SQL
├── db.py                       # Module CRUD SQLite et règles métier
├── docker-compose.yml          # Déploiement multi-conteneurs Docker
├── Dockerfile                  # Image Docker de production
├── requirements.txt            # Dépendances Python
├── start.bat                   # Script de lancement automatique Windows
└── start.sh                    # Script de lancement Linux / macOS
```

---

## 🚀 Démarrage Rapide

### Prérequis
- **Python 3.9+** (recommandé : 3.11 ou 3.12)
- Navigateur web moderne

---

### Méthode 1 : Avec les scripts automatiques

#### Sur Windows
Double-cliquez sur `start.bat` ou lancez en invite de commande :
```cmd
start.bat
```

#### Sur Linux / macOS
```bash
chmod +x start.sh
./start.sh
```

---

### Méthode 2 : Installation manuelle

```bash
# 1. Cloner le dépôt
git clone https://github.com/votre-compte/hotel-app.git
cd hotel-app

# 2. Créer et activer un environnement virtuel
python3 -m venv venv
source venv/bin/activate       # Linux / macOS
# ou sur Windows :
# venv\Scripts\activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les variables d'environnement (optionnel)
cp .env.example .env

# 5. Démarrer l'application
python app.py
```

L'application est immédiatement accessible sur [http://127.0.0.1:8051](http://127.0.0.1:8051).

---

## 🔑 Identifiants de Connexion

| Rôle | Nom d'utilisateur | Mot de passe par défaut | Permissions |
|---|---|---|---|
| **Administrateur** | `admin` | `admin` | Accès complet (Tableau de bord, Réception, Tableau, Administration) |
| **Invité / Consultation** | `guest` | `guest` | Consultation & Réception standard |

> 💡 *Les mots de passe peuvent être modifiés via les variables d'environnement `HOTEL_ADMIN_PASSWORD` et `HOTEL_GUEST_PASSWORD`.*

---

## ⚙️ Configuration (.env)

Vous pouvez configurer l'application en copiant `.env.example` vers `.env` :

```env
# Serveur
HOST=127.0.0.1
PORT=8051
DEBUG=False

# Sécurité
SECRET_KEY=votre-cle-secrete-production
HOTEL_SECRET_SALT=votre-sel-de-hachage

# Mots de passe
HOTEL_ADMIN_PASSWORD=mon_mot_de_passe_admin
HOTEL_GUEST_PASSWORD=mon_mot_de_passe_guest
```

---

## 🧪 Tests Automatisés

Le projet inclut une suite de tests unitaires complète couvrant le CRUD, les contraintes métier, l'authentification et les modules analytics.

Exécuter les tests :
```bash
# Avec unittest
python -m unittest discover -s tests -p "test_*.py" -v

# Ou avec pytest
pytest tests/ -v
```

---

## 🐳 Déploiement avec Docker

### Avec Docker Compose
```bash
docker-compose up -d --build
```

### Avec Docker CLI
```bash
docker build -t hotel-app .
docker run -d -p 8051:8051 --name hotel-app-container hotel-app
```

---

## 🌐 Déploiement en Production (Linux / Gunicorn)

Pour un déploiement serveur de production sans Docker :
```bash
./start.sh --prod
# Ou directement :
gunicorn app:server -b 0.0.0.0:8051 -w 4 --timeout 120
```

---

## 🛡️ Sécurité & Bonnes Pratiques
- Mots de passe stockés sous forme de hachages SHA-256 salés.
- Protection contre les injections SQL par requêtes paramétrées SQLite et liste blanche de tables.
- Traçabilité complète des opérations critiques dans `journal_actions`.
- Base de données SQLite avec mode transactionnel et verrous gérés.

---

## 📄 Licence

Ce projet est sous licence MIT. Libre d'utilisation et d'adaptation.
