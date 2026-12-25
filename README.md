# plaqu-optim-backend

API FastAPI avec `GET /health` et les routes d'historique `/runs`. `/optimize` et `/compare` seront ajoutés avec le contrat commun et le moteur. Le calcul et le rejeu de l'historique nécessitent un moteur/adaptateur disponible.

## Installation et lancement (PowerShell, Python 3.11+)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Documentation interactive : http://localhost:8000/docs ; santé : http://localhost:8000/health.

```powershell
.venv\Scripts\python.exe -m pytest
```

## Intégration ultérieure du moteur (B4)

Depuis ce dossier, installer le clone voisin avec `.venv\Scripts\python.exe -m pip install -e ../plaqu-optim-optimizer`. Fixer une version ou un commit testé lors de l'intégration. Cette dépendance n'est pas encore nécessaire au démarrage.

CORS reste à configurer dans B5. La configuration SQLite de B8 est décrite ci-dessous. Aucun paramètre de scénario ne doit être placé dans la configuration du serveur.

Voir [l'architecture](docs/architecture.md) et [le contrat à publier](examples/README.md).

## B8 : historique et rejeu

[Documentation B8](docs/B8.md). Routes `/runs`, `/runs/{id}` et `/runs/{id}/replay`. Le moteur réel et la validation métier restent à brancher via B4/B5. Sans moteur disponible, une requête de calcul reçoit 503 sans créer de résultat fictif.
