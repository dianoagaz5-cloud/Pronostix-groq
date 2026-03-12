# ⚽ PronostiX — Site de Pronostics Football IA

> Analyse experte en temps réel combinant **Claude AI** + **API-Football** pour générer des pronostics fiables sur tous les matchs du jour.

---

## 🚀 Déploiement sur Railway (recommandé)

### Étape 1 — Préparer le code sur GitHub

1. Crée un dépôt GitHub (ex: `pronostix`)
2. Dépose tous les fichiers du projet avec cette structure :

```
pronostix/
├── backend/
│   ├── __init__.py
│   └── main.py
├── frontend/
│   └── index.html
├── requirements.txt
├── railway.toml
└── README.md
```

> ⚠️ Copie le fichier `backend/requirements.txt` → racine du projet comme `requirements.txt`

### Étape 2 — Créer le projet Railway

1. Va sur [railway.app](https://railway.app)
2. **New Project** → **Deploy from GitHub repo**
3. Sélectionne ton dépôt `pronostix`
4. Railway détectera automatiquement Python

### Étape 3 — Configurer les variables d'environnement

Dans Railway → **Variables**, ajoute :

| Variable | Valeur |
|----------|--------|
| `FOOTBALL_API_KEY` | Ta clé API-Football (api-sports.io) |
| `ANTHROPIC_API_KEY` | Ta clé Claude (console.anthropic.com) |

### Étape 4 — Obtenir les clés API

#### 🔑 API-Football
1. Va sur [api-sports.io](https://api-sports.io)
2. Crée un compte (plan gratuit = 100 req/jour)
3. Copie ta clé dans le dashboard

#### 🔑 Anthropic (Claude API)
1. Va sur [console.anthropic.com](https://console.anthropic.com)
2. **API Keys** → **Create Key**
3. Copie la clé

### Étape 5 — Déployer

Railway démarre automatiquement. Ton site sera disponible sur :
```
https://ton-projet.up.railway.app
```

---

## 🛠️ Lancement en local

```bash
# Cloner le repo
git clone https://github.com/ton-user/pronostix.git
cd pronostix

# Installer les dépendances
pip install -r requirements.txt

# Configurer les variables
export FOOTBALL_API_KEY="ta_cle_ici"
export ANTHROPIC_API_KEY="ta_cle_anthropic_ici"

# Lancer
uvicorn backend.main:app --reload --port 8000

# Ouvrir dans le navigateur
open http://localhost:8000
```

---

## 📊 Ce que le site analyse

Pour chaque match du jour, l'IA analyse :

| Données | Source |
|---------|--------|
| Matchs du jour (non joués) | API-Football |
| Confrontations directes (H2H) | API-Football |
| Classements & points | API-Football |
| Blessés & suspendus | API-Football |
| Forme récente | API-Football |
| Analyse experte | Claude AI (Opus) |

---

## 🎯 Types de pronostics générés

Comme sur **1xBet**, le site propose :

- **1X2** — Victoire domicile / Nul / Victoire extérieur
- **Double chance** — 1X, X2, 12
- **BTTS** — Les deux équipes marquent : Oui/Non
- **Plus/Moins de 2.5 buts**
- **Plus/Moins de 1.5 buts**
- **Mi-temps/Fin de match**
- **Score exact**
- **Handicap asiatique**
- **Première équipe à marquer**

---

## ⚠️ Avertissement

> Les pronostics sont fournis **à titre informatif uniquement**.  
> Le jeu peut être addictif. Jouez de manière responsable.  
> **18+ uniquement.**  
> Aide : [joueurs-info-service.fr](https://www.joueurs-info-service.fr) — 09 74 75 13 13

---

## 🔧 Stack technique

- **Backend** : Python 3.11 + FastAPI + HTTPX
- **IA** : Anthropic Claude Opus 4.5
- **Données** : API-Football (api-sports.io)
- **Frontend** : HTML/CSS/JS vanilla (aucune dépendance)
- **Déploiement** : Railway
