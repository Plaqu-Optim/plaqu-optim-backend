# plaqu-optim-backend

API HTTP FastAPI du projet **Plaqu'Optim** (`Plaqu'Optim API`, version `0.1.0`).

> **État vérifié du dépôt (B6) :**
> - Implémentés et montés dans `app/main.py` : `GET /health`, `POST /optimize` (B2/B3/B4), `POST /compare` (B7/O7), `POST /runs`, `GET /runs/{run_id}` et `POST /runs/{run_id}/replay` (B8).
> - Le service CSV B9 (`app/services/csv_export.py`) existe et est testé, mais aucune route HTTP CSV n'est montée.
> - **B5 :** CORS configurable, erreurs JSON cohérentes et tests HTTP d’intégration. Voir [docs/B5.md](docs/B5.md). Les déficits résiduels restent des résultats normaux.
> - Voir aussi : [architecture commune](docs/architecture.md), [contrat de référence (B2)](examples/README.md), [comparaison (B7)](docs/B7.md) et [historique et rejeu (B8)](docs/B8.md).

---

## 1. Prérequis et installation

### Prérequis

- **Python `>=3.11`** (déclaré dans `pyproject.toml` ; vérifié localement avec **Python `3.12.13`** via `uv`).
- **`pip`** et **`venv`** (inclus dans `.venv` avec `uv venv --python 3.12 --seed .venv`).
- **`git`**.
- Les deux dépôts clonés côte à côte :
  - `plaqu-optim-backend/`
  - `plaqu-optim-optimizer/` (requis pour `POST /optimize` et `POST /compare`).
- **`curl`** (optionnel, pour tester en ligne de commande). Sous Windows PowerShell, `curl` est un alias de `Invoke-WebRequest` : utilisez `curl.exe`.

Dépendances déclarées dans `pyproject.toml` :

- Exécution : `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30,<1`
- Développement et tests (`[dev]`) : `pytest>=8,<10`, `httpx>=0.27,<1`
- Moteur (installé séparément en mode editable, non déclaré dans `pyproject.toml`) : `plaqu-optim-optimizer` (`requires-python = ">=3.11"`, aucune dépendance externe).

### Créer l'environnement virtuel et installer les dépendances

Depuis la racine de `plaqu-optim-backend` (dossier contenant `pyproject.toml` et `app/`) :

- **Windows PowerShell (avec `python` standard) :**

  ```powershell
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -e ".[dev]"
  .venv\Scripts\python.exe -m pip install -e ../plaqu-optim-optimizer
  ```

- **Windows PowerShell (avec `uv`, sans installation Python système) :**

  ```powershell
  uv python install 3.12
  uv venv --python 3.12 --seed .venv
  .venv\Scripts\python.exe -m pip install -e ".[dev]"
  .venv\Scripts\python.exe -m pip install -e ../plaqu-optim-optimizer
  ```

- **Linux / macOS :**

  ```bash
  python3 -m venv .venv
  .venv/bin/python -m pip install -e ".[dev]"
  .venv/bin/python -m pip install -e ../plaqu-optim-optimizer
  ```

### Vérifier l'installation du moteur (point d'attention important)

`app/services/optimizer_service.py` (B4) importe directement les modules `plaqu_optim.models`, `cost`, `validator`, `greedy_modes`, `visit_modes` et `tabu`. En revanche, le stub public `plaqu_optim.api.optimize(scenario, parameters)` lève encore explicitement :

```text
NotImplementedError: Le moteur d'optimisation n'est pas encore implémenté.
```

Pour vérifier que le moteur utilisé par le backend est bien importable dans le `.venv` :

```powershell
# Windows PowerShell
.venv\Scripts\python.exe -c "from plaqu_optim.greedy_modes import search_mode; from plaqu_optim.tabu import optimize_tabu; print('Optimizer modules OK')"
```

```bash
# Linux / macOS
.venv/bin/python -c "from plaqu_optim.greedy_modes import search_mode; from plaqu_optim.tabu import optimize_tabu; print('Optimizer modules OK')"
```

### Variables d'environnement et configuration

| Variable | Défaut | Rôle | Source |
| --- | --- | --- | --- |
| `PLAQU_OPTIM_RUNS_DB` | `data/runs.sqlite3` | Chemin de la base SQLite pour l'historique B8 (relatif au dossier de lancement). | `app/main.py`, [docs/B8.md](docs/B8.md) |
| `PLAQU_OPTIM_ENGINE_VERSION` | Version du paquet installé (`0.1.0`) | Identifiant de version/commit enregistré par B8 (utile en installation editable). | `app/services/run_engine.py`, [docs/B8.md](docs/B8.md) |
| `PLAQU_OPTIM_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Origines autorisées, séparées par des virgules (vide = aucune). | `app/config.py`, [.env.example](.env.example), [docs/B5.md](docs/B5.md) |

Exemple PowerShell (optionnel) :

```powershell
$env:PLAQU_OPTIM_RUNS_DB = "data/runs.sqlite3"
$env:PLAQU_OPTIM_ENGINE_VERSION = "4c6e7a5"
```

---

## 2. Lancement du backend

Depuis la racine de `plaqu-optim-backend` :

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

Arrêter le serveur avec `Ctrl+C`. Si le port `8000` est occupé, utilisez par exemple `--port 8001`.

### Routes exposées (vérifiées via `/openapi.json`)

| Méthode | Route | Rôle |
| --- | --- | --- |
| `GET` | `/health` | Vérification de disponibilité |
| `POST` | `/optimize` | Optimisation B2/B3/B4 (`search_mode` O7/O3 → `tabu` O5/O4) |
| `POST` | `/compare` | Comparaison `combined` vs `separated` (B7/O7) |
| `POST` | `/runs` | Exécution et enregistrement SQLite (B8) |
| `GET` | `/runs/{run_id}` | Lecture d'une exécution enregistrée (B8) |
| `POST` | `/runs/{run_id}/replay` | Rejeu sans écrasement de l'original (B8) |

Documentation interactive générée par FastAPI :
- Swagger UI : `http://127.0.0.1:8000/docs`
- ReDoc : `http://127.0.0.1:8000/redoc`
- Schéma OpenAPI JSON : `http://127.0.0.1:8000/openapi.json`

---

## 3. Exemple `GET /health` (vérifié)

- **Windows PowerShell :**

  ```powershell
  curl.exe -i http://127.0.0.1:8000/health
  # ou :
  Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/health"
  ```

- **Linux / macOS :**

  ```bash
  curl -i http://127.0.0.1:8000/health
  ```

- **Réponse réelle vérifiée (`200 OK`, `Content-Type: application/json`) :**

  ```json
  {"status":"ok"}
  ```

---

## 4. Exemple `POST /optimize` avec le scénario commun `examples/scenario_abc.json` (vérifié)

Le scénario officiel de référence est [examples/scenario_abc.json](examples/scenario_abc.json).

- **Windows PowerShell (`curl.exe`) :**

  ```powershell
  curl.exe -i -X POST "http://127.0.0.1:8000/optimize" -H "Content-Type: application/json" --data-binary "@examples/scenario_abc.json"
  ```

- **Windows PowerShell (`Invoke-RestMethod`) :**

  ```powershell
  $body = Get-Content -Raw -Path "examples/scenario_abc.json"
  Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/optimize" -ContentType "application/json" -Body $body
  ```

- **Linux / macOS (`curl`) :**

  ```bash
  curl -i -X POST "http://127.0.0.1:8000/optimize" -H "Content-Type: application/json" --data-binary "@examples/scenario_abc.json"
  ```

- **Résultat attendu (`200 OK`, `runtimeMs` dépend de la machine) :**

  Le calcul direct de B4 avec la version actuelle du moteur donne la tournée A–B–C, 20 km, aucun déficit, une unité périmée et un coût de 22. Le plan fixe de référence est dans `examples/reference_result.json` ; l’optimisation peut choisir un autre plan selon le moteur et le budget.

  La comparaison B7/O7 peut être exécutée indépendamment :

  ```powershell
  curl.exe -i -X POST "http://127.0.0.1:8000/compare" -H "Content-Type: application/json" --data-binary "@examples/scenario_abc.json"
  ```

### Remarques d'implémentation à connaître (vérifiées)

- `POST /optimize` **n'enregistre pas** l'exécution dans SQLite (seul `POST /runs` le fait).
- `app/services/optimizer_service.py` (B4) n'utilise pas `seed` (la recherche O5 est déterministe).
- `POST /runs` (B8) valide le scénario et les paramètres B2 avec le runner réel ; une entrée invalide est signalée par HTTP 422 lorsque le moteur est disponible.
- Les valeurs trouvées par la recherche peuvent évoluer avec le moteur et le budget ; ne pas confondre le plan fixe de référence et un résultat calculé.

---

## 5. Tests automatisés et vérifications manuelles

### Exécuter la suite `pytest`

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m pytest -v
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m pytest -v
  ```

- **Résultat vérifié sur `main` (Python `3.12.13`, `pytest 9.2.0`, optimizer editable installé) :**
  `79 passed, 1 warning in 8.63s`
  *(Avertissement non bloquant : `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`)*

### Cas d'erreur et de couverture partielle (contrat B5)

1. **Valeur invalide (`vehicleCapacity: 0`) → `422 Unprocessable Entity` :**

   ```json
   {"code":"INVALID_INPUT","detail":[{"type":"greater_than","loc":["body","vehicleCapacity"],"msg":"Input should be greater than 0"}]}
   ```

2. **JSON mal formé (`{invalid`) → `422 Unprocessable Entity` :**

   ```json
   {"code":"INVALID_INPUT","detail":[{"type":"json_invalid","loc":["body",1],"msg":"JSON decode error"}]}
   ```

3. **Couverture partielle (`scenario_abc.json` avec `vehicleCapacity: 1`) → `200 OK` :**
   Retourne `remainingShortages` non vide sans créer de stock fictif. Avec le moteur actuel, le calcul direct donne `B/X: 3`, `C/Y: 2` et un coût total de 78.

4. **Autres codes HTTP prévus dans `app/routes/optimize.py` (couverts par `tests/test_optimize.py`) :**
   - `503 Service Unavailable` si le moteur `plaqu-optim-optimizer` est absent ou lève `NotImplementedError`.
   - `502 Bad Gateway` en cas d'exception moteur ou de résultat invalide vis-à-vis de `OptimizationResult`.

5. **CORS préflight (B5) :**
   ```powershell
   curl.exe -i -X OPTIONS "http://127.0.0.1:8000/optimize" -H "Origin: http://localhost:5173" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: Content-Type"
   ```
   Réponse attendue : **`200 OK`** avec `Access-Control-Allow-Origin: http://localhost:5173`. Une origine non autorisée est refusée lors du préflight.

---

## 6. Dépannage

| Symptôme | Cause probable | Vérification |
| --- | --- | --- |
| `python` ouvre le Microsoft Store (Windows) | Alias Windows actif / Python absent | Utiliser `uv python install 3.12` + `uv venv --python 3.12 --seed .venv`, ou installer Python 3.11+ officiel. |
| `ModuleNotFoundError: No module named 'fastapi'` | Mauvais interpréteur | Exécuter avec `.venv\Scripts\python.exe` (Windows) ou `.venv/bin/python` (Linux/macOS) et relancer `pip install -e ".[dev]"`. |
| `503` sur `POST /optimize` ou `POST /compare` | `plaqu-optim-optimizer` non installé dans le `.venv` backend | Lancer `.venv\Scripts\python.exe -m pip install -e ../plaqu-optim-optimizer`. |
| `NotImplementedError` en appelant `plaqu_optim.optimize(...)` | `plaqu_optim.api.optimize` est encore un stub | Le backend utilise `search_mode` et `optimize_tabu` directement (B4). Tester ces imports à la place. |
| `422 Unprocessable Entity` | JSON mal formé ou non conforme au schéma `Scenario` (B2) | Consulter `/docs` ou `examples/scenario.schema.json`. |
| Erreur CORS navigateur | Origine absente de la liste CORS, ou API non joignable | Vérifier `PLAQU_OPTIM_CORS_ORIGINS`, `VITE_API_URL` et redémarrer le backend. Le proxy Vite fonctionne aussi en développement. |
| Port `8000` déjà utilisé | Autre processus en écoute | Arrêter le processus ou démarrer avec `--port 8001`. |

---

## 7. Check-list de reproduction croisée (B6 — à faire valider par un autre membre)

À cocher par un membre d'un autre dépôt sur un clone propre :

- [ ] Cloner `plaqu-optim-backend` et `plaqu-optim-optimizer` dans le même dossier parent.
- [ ] Créer `.venv` (Python `>=3.11`), installer `-e ".[dev]"` puis `-e ../plaqu-optim-optimizer`.
- [ ] Exécuter `.venv\Scripts\python.exe -m pytest -v` (dont `tests/test_b5_integration.py`).
- [ ] Lancer Uvicorn sur `http://127.0.0.1:8000`.
- [ ] Vérifier `GET /health` (`200`, `{"status":"ok"}`) et `/docs`.
- [ ] Vérifier `POST /optimize` avec `examples/scenario_abc.json` (`200`, `mode: "tabu"`, coût et opérations issus du moteur).
- [ ] Vérifier `POST /compare` avec `examples/scenario_abc.json` (`200`, `combined` `22.0` vs `separated` `80.0`).
- [ ] Vérifier un scénario invalide (`vehicleCapacity: 0` → `422`).
- [ ] Vérifier CORS depuis le frontend (`VITE_API_URL=http://localhost:8000`) et les réponses d’erreur documentées dans [docs/B5.md](docs/B5.md).
