# 🟩 Scrabble AI Arena — Guide de démarrage

## Prérequis

- **Python 3.10+**
- **Node.js 18+**
- **Ollama** installé et lancé (`ollama serve`)
- Clé **OpenRouter** (déjà configurée dans `.env`)

## 1. Backend

```powershell
cd backend

# Créer l'environnement virtuel
python -m venv venv
.\venv\Scripts\Activate.ps1

# Installer les dépendances
pip install -r requirements.txt

# Lancer le serveur
python main.py
```

Le backend démarre sur **http://localhost:8001**.

## 2. Frontend

```powershell
cd frontend

# Installer les dépendances
npm install

# Lancer le serveur de développement
npm run dev
```

Le frontend démarre sur **http://localhost:3001**.

## 3. Utilisation

1. Ouvrir **http://localhost:3001** dans le navigateur
2. Aller dans **Modèles** → activer au moins 2 modèles (Ollama ou OpenRouter)
3. Revenir sur **Partie** → configurer le nombre de parties et joueurs
4. Cliquer sur **Lancer** et observer les IA jouer au Scrabble !

## Architecture

```
scrabble/
├── backend/
│   ├── main.py              # FastAPI + WebSocket
│   ├── config.py             # Configuration
│   ├── requirements.txt
│   ├── ai/                   # Providers (Ollama, OpenRouter)
│   ├── api/                  # Routes REST
│   ├── database/             # SQLAlchemy models + manager
│   └── game/                 # Moteur Scrabble (board, tiles, engine, dictionary)
├── frontend/
│   ├── src/
│   │   ├── app/              # Pages Next.js (partie, dashboard, analytics, models, history)
│   │   ├── components/       # Composants (Sidebar, ScrabbleBoard)
│   │   └── lib/              # API client, WebSocket hook, types
│   ├── package.json
│   └── tailwind.config.ts
├── .env                      # Variables d'environnement
└── START.md                  # Ce fichier
```

## Ports

| Service   | Port |
|-----------|------|
| Backend   | 8001 |
| Frontend  | 3001 |
| Ollama    | 11434 |

## Fonctionnalités

- **Plateau visuel** 15×15 avec cases premium (TW, DW, TL, DL) et animations
- **Chat IA** — les modèles discutent entre eux pendant la partie
- **Parties en batch** — lancer 1 à 300 parties simultanées
- **Dashboard** — classement des modèles avec win rate, scores, meilleur mot
- **Analytics** — graphiques d'évolution, distribution, comparaisons
- **Gestion des modèles** — activer/désactiver Ollama et OpenRouter
- **Historique** — toutes les parties avec détails et événements
- **Dictionnaire français** — commun à tous les joueurs (ODS)
