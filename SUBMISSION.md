# Checklist de rendu

## A remettre

- [x] Dépôt lisible : [installation Windows](SOLUTION.md) et démarrage sans clés ni dépendances tierces.
- [x] Prototype exécutable : `py -3.12 run.py --claim-dir data/sample-claim`, ou `py -3.12 ui.py`.
- [x] [Schéma officiel de l’EvidenceStore](contracts/evidence-store.schema.json), conservé intact.
- [x] [Décision vérifiée](results/example-decision.json) et [preuves associées](results/verified/stores/CLM-SYN-001.json).
- [x] Score et signaux : fiche « Cohérence & risque » et [règles, seuil et montant](SOLUTION.md#architecture-and-boundary).
- [x] Revue humaine : [preuve manquante](results/verified/stores/CLM-SYN-002.json) ; [revue fraude](results/verified/stores/CLM-SYN-003.json).
- [x] Évaluation : [protocole](EVALUATION_PROTOCOL.md), [chiffres et matrices](results/submission/evaluation.json), [sorties des modèles](results/verified/tri-modal-smoke.json).
- [x] [Limites, coûts, latence et risques](DELIVERY_REPORT.md), [règles de sécurité](SECURITY.md).
- [x] Démonstration de **l’équipe, sans audio (4 min 53)** : [vidéo MP4](docs/DEMO_VERICLAIM.mp4), disponible sur `http://127.0.0.1:8000/demo`, et [déroulé de cinq minutes pour le jury](JURY_DEMO.md).
- [x] Aucun secret ni pièce privée ajouté à ce rendu. [Contrôle de publication](verify_publication.py) et [provenance des médias](MEDIA_PROVENANCE.md).

## Format de demonstration

1. Presenter le dossier entrant.
2. Montrer les sorties des specialistes.
3. Montrer l'EvidenceStore et les identifiants de preuves.
4. Afficher la decision, les citations et le score de fraude.
5. Executer un cas degrade et expliquer le comportement attendu.

## Questions de soutenance

- Quelle partie est deterministe et quelle partie est probabiliste ?
- Comment empechez-vous l'arbitre d'utiliser une piece brute ?
- Comment detectez-vous une citation inventee ?
- Quels cas doivent obligatoirement etre transmis a un humain ?
- Qu'avez-vous mesure, et quelles erreurs restent non mesurees ?
