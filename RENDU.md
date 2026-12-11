# VeriClaim - dossier de rendu

> Archive du prototype initial. Instructions, résultats et limites actuels : [SOLUTION.md](SOLUTION.md), [DELIVERY_REPORT.md](DELIVERY_REPORT.md), [JURY_DEMO.md](JURY_DEMO.md). Les anciens paramètres de service cloud ci-dessous sont inactifs.

## 1. Installation (Python 3.9+, aucune dependance)
    python run.py     # cas officiels + perturbations + metriques + results/report.html
    python ui.py      # interface web http://127.0.0.1:8000
    python -m unittest tests.test_vericlaim
Option : `pip install pypdf` (vrais PDF) ; LLM_API_KEY et LLM_MODEL pour les photos JPG/PNG. Aucun secret dans le depot (`.env` ignore).

## 2. Correspondance avec la checklist
| Exigence | Ou |
|---|---|
| Prototype sur un dossier complet | `python run.py`, `python ui.py`, `data/sample-claim` |
| Contrat EvidenceStore | `contracts/evidence-store.schema.json`, verifie par `vericlaim/schema.py` ; exemples dans `results/stores/` |
| Decision avec citations | `results/example-decision.json`, `results/report.html` |
| Score de fraude et signaux | `arbiter.analyse` : 4 signaux, poids .5 / .4 / .2 / .25, noisy-OR, base .05 |
| Cas d'erreur / revue humaine | 7 perturbations, fichier `results/report.html` |
| Evaluation | section 3 et `results/metrics.json` |
| Limites, cout, latence, risques | section 4 |
| Presentation | `SOLUTION.md` (plan 6 min) |

## 3. Protocole d'evaluation
- **Jeu** : 4 dossiers officiels + 7 perturbations du dossier 001 (piece absente, sans photo, date invalide, police inconnue, montant x5, devis anterieur + montant, type de fichier non supporte).
- **Mesure** : (decision, route) identiques au resultat attendu ; citations absentes de l'EvidenceStore ; stores conformes au schema ; latence de bout en bout par dossier.
- **Resultats** : officiels 4/4, perturbations 7/7, stores conformes 11/11, citations invalides 0, latence moyenne environ 1 ms (max < 20 ms).
- **Metriques completes** (`results/metrics.json`) : routage exact 11/11, precision de l'automatique 2/2, taux de revue humaine 0,82, fraude TP/FP/FN = 2/0/0 (seulement 2 cas positifs : pas de F1 significatif), p95 de latence, echecs par type, distribution des scores. Comportement sans modele vision : revue humaine (teste).
- **Non mesure** : precision/rappel de la fraude (aucun label), vrais PDF, photos reelles, VehiDE, audio, jeu de test independant. Les perturbations ont ete ecrites avec les regles ; 7/7 n'est donc pas une preuve de generalisation.

## 4. Limites, cout, risques
- **Cout** : 0 EUR en mode local ; avec photos reelles, un appel vision par image (non mesure).
- **Latence** : mesuree sans reseau ; elle dependra du modele vision.
- **Risques** : poids de fraude fixes non calibres ; vision SVG heuristique ; faux positifs de revue (cout humain) preferes aux paiements errones ; lettre = projet, jamais envoyee automatiquement.
- **Donnees** : jeu synthetique uniquement.

## 5. Questions de soutenance
- **Deterministe / probabiliste** : extraction, regles, score et arbitre sont deterministes ; seule la vision des photos reelles est probabiliste (sortie validee, une relance).
- **Arbitre sans piece brute** : il ne recoit que l'EvidenceStore (dict) ; un test interdit open/pathlib/urllib dans arbiter.py et verifie qu'une copie du store donne la meme decision.
- **Citation inventee** : `validate()` compare chaque citation aux evidence_id et clauses du store ; sinon decision `undetermined` + revue humaine.
- **Transmis a un humain** : piece manquante ou illisible, dossier invalide, cas ambigu, citation invalide, fraude probable (`fraud_review`). Une exclusion claire est automatique.
- **Mesure / non mesure** : voir section 3.
