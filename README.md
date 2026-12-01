# plaqu-optim-backend

API FastAPI. Seul `GET /health` est disponible à ce stade. `/optimize` et `/compare` seront ajoutés avec le contrat commun et le moteur.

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

CORS, configuration applicative et stockage seront configurés avec B5/B8. Aucun paramètre de scénario ne doit être placé dans la configuration du serveur.

Voir [l'architecture](docs/architecture.md) et [le contrat à publier](examples/README.md).
