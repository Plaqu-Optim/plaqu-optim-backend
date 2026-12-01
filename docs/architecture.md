# Architecture commune

React (frontend) → HTTP/JSON → FastAPI (backend) → appel Python → optimizer.

Le moteur est une bibliothèque, pas un service HTTP supplémentaire. Le backend adapte les données ; les règles de tournée restent dans le moteur. Le frontend affiche les résultats calculés.

## Contrat à valider en équipe

Le backend est la source de référence des exemples JSON. Entrée prévue : date, hospitals, lots, demands, depot, distances, vehicleCapacity, costParameters, searchParameters. Sortie prévue : route, transfers, remainingShortages, expiredUnits, costBreakdown, runtimeMs.

Les structures détaillées restent à définir dans B2. Ne pas inventer de réponse calculée tant que le moteur n'est pas intégré.

## Répartition à sept membres

| Membre | Optimizer | Backend | Frontend | Autres |
| --- | --- | --- | --- | --- |
| 1 | O1 | B8 | F5 | F7 |
| 2 | O2 | B5 | F8 | O7 |
| 3 | O3 | B2 | F2 | B9 |
| 4 | O9 | B3 | F3 | B7 |
| 5 | O5 | B1 | F1 | O8 |
| 6 | O6 | B6 | F6 | F9 |
| 7 | O4 | B4 | F4 | - |

## Référence de validation

Plan imposé O → A → B → C → O : 20 km ; charge chez B : 4 → 0 → 3 ; coût : 20 + 0 + 2 = 22 points. Sans partage : 80 points. Ce plan sert à tester le calcul, sans présumer de son optimalité.

Cette initialisation pose uniquement la structure. Les tâches métier restent à implémenter.
