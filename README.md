# plaqu-optim-backend

API HTTP FastAPI du projet **Plaqu'Optim** (`Plaqu'Optim API`, version `0.1.0`).

> **État actuel du dépôt :** seul `GET /health` est implémenté et monté dans `app/main.py`. Les endpoints `POST /optimize` (B3) et `/compare` (B7), les schémas Pydantic et le scénario A-B-C (B2), la connexion au moteur `plaqu-optim-optimizer` (B4), la configuration/CORS (B5) et la persistance (B8) sont encore des fichiers de réservation (*placeholders*).

Voir aussi : [architecture commune](docs/architecture.md) et [contrat de référence (B2)](examples/README.md).

---

## 1. Prérequis et installation

### Prérequis

- **Python `>=3.11`** (déclaré dans `pyproject.toml`).
- **`pip`** et le module standard **`venv`**.
- **`git`**.
- **`curl`** (optionnel, pour tester l'API en ligne de commande). Sur Windows PowerShell, `curl` est un alias de `Invoke-WebRequest` : utilisez `curl.exe` pour appeler le binaire curl natif.

Les dépendances sont déclarées dans `pyproject.toml` (il n'y a pas de `requirements.txt` dans ce dépôt) :

- Exécution : `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30,<1`
- Développement et tests (`[dev]`) : `pytest>=8,<10`, `httpx>=0.27,<1` (requis par `fastapi.testclient.TestClient`)

### Cloner et vérifier Python

Placez-vous à la racine du dépôt `plaqu-optim-backend` (le dossier contenant `pyproject.toml` et `app/`).

- **Windows PowerShell :**

  ```powershell
  python --version
  # Si "python" ouvre le Microsoft Store ou est absent, vérifiez le lanceur Python :
  py -0p
  ```

- **Linux / macOS :**

  ```bash
  python3 --version
  ```

### Créer et activer l'environnement virtuel

- **Windows PowerShell :**

  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  ```

  > Si l'exécution des scripts PowerShell est bloquée par la politique locale, vous pouvez appeler directement `.venv\Scripts\python.exe` sans activer l'environnement (comme dans les commandes ci-dessous).

- **Linux / macOS :**

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

### Installer les dépendances du backend

Depuis la racine de `plaqu-optim-backend` :

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m pip install -e ".[dev]"
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m pip install -e ".[dev]"
  ```

Pour installer uniquement les dépendances d'exécution (sans `pytest` ni `httpx`), remplacez `".[dev]"` par `.`.

### Connexion au moteur `plaqu-optim-optimizer` (B4 — non actif actuellement)

Le moteur `plaqu-optim-optimizer` est une bibliothèque Python indépendante (layout `src/`, aucune dépendance externe, `requires-python = ">=3.11"`). **Elle n'est pas encore nécessaire pour démarrer ce backend** et `app/services/optimizer_service.py` est encore un placeholder (B4).

Lorsque l'intégration B4 sera prête, depuis la racine de `plaqu-optim-backend` avec le dépôt voisin `../plaqu-optim-optimizer` cloné au même niveau :

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m pip install -e ../plaqu-optim-optimizer
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m pip install -e ../plaqu-optim-optimizer
  ```

Vérification de l'import Python (une fois installé) :

```powershell
# Windows PowerShell
.venv\Scripts\python.exe -c "from plaqu_optim import optimize; print('Import OK')"
```

```bash
# Linux / macOS
.venv/bin/python -c "from plaqu_optim import optimize; print('Import OK')"
```

> **Blocage actuel côté moteur :** `plaqu_optim.api.optimize(scenario, parameters)` lève explicitement `NotImplementedError("Le moteur d'optimisation n'est pas encore implémenté.")`. Lors de l'intégration B4, fixez une version ou un commit testé du moteur.

### Variables d'environnement et configuration

- **Aucune variable d'environnement n'est requise actuellement.**
- Aucun fichier `.env` ou `.env.example` n'est utilisé par le code à ce stade, et aucun middleware CORS n'est configuré (`app/main.py` instancie uniquement `FastAPI` et inclut `health_router`).
- Le `.gitignore` ignore déjà `.env` et `.env.*` tout en autorisant un futur `.env.example`.
- La configuration applicative, CORS et le stockage seront ajoutés avec **B5** et **B8**. Aucun paramètre de scénario ne doit être placé dans la configuration du serveur.

---

## 2. Lancement du backend

- **Répertoire de travail :** racine de `plaqu-optim-backend` (contenant `app/main.py`).
- **Hôte et port par défaut :** `127.0.0.1:8000` (accessible via `http://localhost:8000` ou `http://127.0.0.1:8000`).

### Commande de démarrage

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

> `--reload` est destiné au développement local. Si le port `8000` est déjà occupé, utilisez un autre port (par exemple `--port 8001`).

### URLs utiles

| Ressource | URL | État actuel |
| --- | --- | --- |
| Racine de l'API | `http://localhost:8000/` | `404 Not Found` (aucune route racine définie) |
| Vérification de santé | `http://localhost:8000/health` | Opérationnel (`GET`) |
| Documentation Swagger UI | `http://localhost:8000/docs` | Opérationnel (généré par FastAPI) |
| Documentation ReDoc | `http://localhost:8000/redoc` | Opérationnel (généré par FastAPI) |
| Schéma OpenAPI JSON | `http://localhost:8000/openapi.json` | Opérationnel (généré par FastAPI) |

### Arrêter le serveur

Appuyez sur `Ctrl+C` dans le terminal où Uvicorn est exécuté.

---

## 3. Endpoint `GET /health`

- **URL :** `http://localhost:8000/health`
- **Méthode HTTP :** `GET`
- **Implémentation :** `app/routes/health.py` (monté dans `app/main.py`)
- **Statut HTTP attendu :** `200 OK`
- **En-tête réponse :** `Content-Type: application/json`
- **Corps JSON exact :**

```json
{"status": "ok"}
```

### Commandes de vérification

- **Windows PowerShell (`Invoke-RestMethod`) :**

  ```powershell
  Invoke-RestMethod -Method Get -Uri "http://localhost:8000/health"
  ```

  Pour afficher également le code HTTP :

  ```powershell
  Invoke-WebRequest -Method Get -Uri "http://localhost:8000/health"
  ```

- **Windows PowerShell (`curl.exe`) :**

  ```powershell
  curl.exe -i http://localhost:8000/health
  ```

- **Linux / macOS (`curl`) :**

  ```bash
  curl -i http://localhost:8000/health
  ```

---

## 4. Endpoint `POST /optimize` (non implémenté — bloqué)

> **Important :** `POST /optimize` n'est **pas** implémenté aujourd'hui.
> - `app/routes/optimize.py` est un placeholder (B3) et n'est pas inclus dans `app/main.py`.
> - `app/schemas.py` est un placeholder (B2) : aucun schéma Pydantic n'est défini.
> - `app/services/optimizer_service.py` est un placeholder (B4) : le moteur n'est pas connecté.
> - `examples/` ne contient **aucun fichier JSON** de scénario A-B-C (seul `examples/README.md` existe).
>
> Appeler `POST http://localhost:8000/optimize` dans l'état actuel renvoie **`404 Not Found`**. Aucun contrat JSON fictif ni résultat simulé n'est inventé ici.

### Contrat prévu (à figer dans B2)

- **URL prévue :** `http://localhost:8000/optimize`
- **Méthode HTTP prévue :** `POST`
- **En-têtes requis (JSON API) :** `Content-Type: application/json`, `Accept: application/json`

D'après [docs/architecture.md](docs/architecture.md), les champs de haut niveau prévus sont :

- **Entrée prévue (noms de champs uniquement, structure détaillée à définir dans B2) :**
  `date`, `hospitals`, `lots`, `demands`, `depot`, `distances`, `vehicleCapacity`, `costParameters`, `searchParameters`.
- **Sortie prévue (structure détaillée à définir dans B2) :**

| Champ prévu | Rôle attendu |
| --- | --- |
| `route` | Ordre de la tournée (séquence de visites, ex. `O → A → B → C → O` pour le plan de référence). |
| `transfers` | Transferts effectués (prélèvements et livraisons par site/lot) permettant de suivre l'évolution de la charge du véhicule (ex. charge chez `B` : `4 → 0 → 3` ; le nom exact d'un éventuel champ dédié à la charge du véhicule reste à définir dans B2). |
| `remainingShortages` | Manques / demandes restantes non couvertes après redistribution. |
| `expiredUnits` | Quantités périmées (unités expirées). |
| `costBreakdown` | Décomposition du coût total (détail des composantes à figer dans B2 ; ex. `20 + 0 + 2 = 22 points` pour le plan de référence). |
| `runtimeMs` | Temps d'exécution du calcul en millisecondes. |

### Scénario de référence A-B-C

Le fichier JSON officiel du scénario A-B-C et sa réponse attendue doivent être publiés dans `examples/` par **B2** (voir [examples/README.md](examples/README.md)).

Valeurs de validation de référence déjà documentées dans [docs/architecture.md](docs/architecture.md) (plan imposé servant à vérifier le calcul, sans présumer de son optimalité) :

- Tournée imposée `O → A → B → C → O` : `20 km`
- Charge chez `B` : `4 → 0 → 3`
- Coût : `20 + 0 + 2 = 22 points`
- Sans partage : `80 points`

### Gabarits de requête (non exécutables avant B2, B3 et B4)

Une fois le scénario officiel publié dans `examples/` (remplacez `<scenario-abc>.json` par le nom de fichier validé par B2) :

- **Windows PowerShell (`curl.exe`) :**

  ```powershell
  curl.exe -i -X POST "http://localhost:8000/optimize" -H "Content-Type: application/json" -d "@examples/<scenario-abc>.json"
  ```

- **Windows PowerShell (`Invoke-RestMethod`) :**

  ```powershell
  $body = Get-Content -Raw -Path "examples/<scenario-abc>.json"
  Invoke-RestMethod -Method Post -Uri "http://localhost:8000/optimize" -ContentType "application/json" -Body $body
  ```

- **Linux / macOS (`curl`) :**

  ```bash
  curl -i -X POST "http://localhost:8000/optimize" -H "Content-Type: application/json" -d "@examples/<scenario-abc>.json"
  ```

---

## 5. Tests et diagnostic

### Exécuter les tests automatisés

Actuellement, seule la suite `tests/test_health.py` (`test_health`) existe. Elle vérifie que `GET /health` renvoie `200` et `{"status": "ok"}`.

- **Windows PowerShell :**

  ```powershell
  .venv\Scripts\python.exe -m pytest -v
  ```

- **Linux / macOS :**

  ```bash
  .venv/bin/python -m pytest -v
  ```

### Tester `GET /health`

1. Démarrez le serveur Uvicorn (section 2).
2. Exécutez l'une des commandes de la section 3.
3. Vérifiez le statut `200 OK` et le corps `{"status": "ok"}`.
4. Vérifiez que `http://localhost:8000/docs` affiche la documentation Swagger contenant `GET /health`.

### Tester `POST /optimize` (après B2, B3, B4 et implémentation du moteur)

1. Lancez une requête `POST /optimize` avec le fichier A-B-C officiel publié dans `examples/` (section 4).
2. Vérifiez le code HTTP de succès défini par B2/B3 et la présence des champs `route`, `transfers`, `remainingShortages`, `expiredUnits`, `costBreakdown`, `runtimeMs`.
3. Vérifiez la cohérence des métriques avec les valeurs de référence (`20 km`, charge chez `B` : `4 → 0 → 3`, coût `22 points` pour le plan imposé).

### Tester les entrées invalides (après B2 et B3)

Une fois les schémas Pydantic (B2) et la route (B3) en place, vérifiez notamment :

- JSON mal formé.
- Champs obligatoires manquants ou types incorrects.
- Valeurs incohérentes (quantités, capacités ou distances négatives, identifiants inconnus).

Avec FastAPI et Pydantic, les erreurs de validation de schéma renvoient `422 Unprocessable Entity` avec le détail des champs invalides (et les règles métier suivront le contrat arrêté en B2/B3). À ce stade, la route n'existe pas encore et renvoie `404 Not Found`.

### Tester une demande partiellement couverte (après B2, B3, B4 et moteur)

Avec un scénario où le stock valide disponible est inférieur à la demande totale :

- Vérifiez que la réponse ne crée pas de stock fictif.
- Vérifiez que `remainingShortages` est non nul et correspond à la demande non couverte.
- Vérifiez que la pénalité associée apparaît dans `costBreakdown` (selon les règles O1/B2).

### Diagnostiquer les erreurs backend et d'intégration moteur

| Symptôme | Couche / cause probable | Vérification recommandée |
| --- | --- | --- |
| `python` ouvre le Microsoft Store (Windows) | Python `3.11+` non installé ou alias Windows actif | Exécuter `py -0p` ; installer Python 3.11+ et cocher *Add to PATH* ou utiliser `py -3.11`. |
| `ModuleNotFoundError: No module named 'fastapi'` (ou `'uvicorn'`, `'httpx'`) | Mauvais interpréteur ou dépendances non installées | Vérifier l'utilisation de `.venv\Scripts\python.exe` (Windows) / `.venv/bin/python` (Linux/macOS) et relancer `pip install -e ".[dev]"`. |
| `ModuleNotFoundError: No module named 'plaqu_optim'` | Moteur non installé dans le venv du backend | Installer le dépôt voisin avec `pip install -e ../plaqu-optim-optimizer` et tester l'import. |
| `NotImplementedError: Le moteur d'optimisation n'est pas encore implémenté.` | `plaqu_optim.api.optimize` est encore un stub | Vérifier l'avancement du dépôt `plaqu-optim-optimizer` (O1–O5). |
| `404 Not Found` sur `POST /optimize` ou `/compare` | Route non implémentée ou non incluse dans `app/main.py` | Vérifier les modules `app/routes/optimize.py` (B3) et `app/routes/compare.py` (B7). |
| `422 Unprocessable Entity` sur `POST /optimize` | Requête JSON non conforme aux schémas Pydantic | Comparer le JSON envoyé avec le schéma exposé sur `http://localhost:8000/docs` et dans `app/schemas.py` (B2). |
| `500 Internal Server Error` sur `POST /optimize` | Exception non gérée dans `app/services/optimizer_service.py` (B4) ou dans le moteur | Consulter la trace complète dans le terminal Uvicorn. |
| Erreur CORS depuis le frontend | `CORSMiddleware` non encore configuré | Attendu tant que B5 n'est pas implémenté ; tester l'API directement avec `curl` ou PowerShell. |
| Erreur de port déjà utilisé | Un autre processus écoute sur `8000` | Arrêter l'autre serveur ou lancer Uvicorn avec `--port 8001`. |

---

## 6. Reproductibilité et dépendances d'équipe

État des étapes de bout en bout à partir d'un clone propre :

| Étape | État actuel | Dépendance / blocage |
| --- | --- | --- |
| 1. Cloner `plaqu-optim-backend` | Disponible | — |
| 2. Installer Python `>=3.11` et outils | Disponible (sur poste équipé) | Prérequis local |
| 3. Créer `.venv` et installer `-e ".[dev]"` | Disponible | — |
| 4. Configurer l'environnement | Aucune variable requise | B5 (CORS et configuration applicative à venir) |
| 5. Lancer FastAPI (`uvicorn app.main:app`) | Disponible | — |
| 6. Tester `GET /health` et `/docs` | Disponible | — |
| 7. Exécuter `POST /optimize` avec le scénario A-B-C | **Bloqué** | B2 (`app/schemas.py` + JSON A-B-C dans `examples/`), B3 (`app/routes/optimize.py`), B4 (`app/services/optimizer_service.py`) et moteur `plaqu-optim-optimizer` |
| 8. Comprendre les résultats retournés | Partiel (rôles des champs prévus documentés) | Contrat final B2 et sortie réelle du moteur |

Autres tâches référencées dans [docs/architecture.md](docs/architecture.md) : **B1** (Membre 5 — périmètre exact non précisé dans les sources du backend), **B7** (`app/routes/compare.py`, placeholder) et **B8** (`app/storage/runs.py`, placeholder).
