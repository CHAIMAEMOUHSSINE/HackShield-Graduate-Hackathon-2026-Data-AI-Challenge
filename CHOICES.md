# Choix et vérification finale

VeriClaim sépare l’extraction des pièces, le calcul de la recommandation et la revue humaine pour rendre chaque décision traçable. Le score signale des incohérences ; il ne prouve pas une fraude. Le rendu utilise les dossiers synthétiques du kit. Le PDF illustré et la vidéo de l’équipe sont publics ; les originaux et archives restent locaux.

Correction demandée : « la vd demo cest dans la platforme http://127.0.0.1:8001/ comment manipuler et voir les images et naviguer dans la platforme pas ce que tu as fait fait vites ». La démonstration publique est désormais la capture de l’équipe dans le prototype, et non le diaporama initial. Elle dure 4 min 53 s, sans audio, avec les passages sensibles masqués.

## Vérifications

- `py -3.12 -B -S -m unittest discover -s tests -q` : 36 tests réussis. Aucun test modifié ou désactivé dans ce dernier commit.
- `py -3.12 -B -S verify_submission.py` : 4/4 cas officiels, 7/7 variantes de développement, aucune citation officielle manquante. `run.py --claim-dir data/sample-claim` : 1 550 € proposés.
- `node tests/browser_smoke.mjs` : réussi dans Chrome depuis une copie neuve, sans dossiers préchargés. Lecture et déplacement dans la vidéo vérifiés sur `/demo`.
- PDF : huit pages, trois captures, aucune adresse e-mail dans le texte extractible. Liens relatifs du README, de la checklist, du protocole et du guide jury vérifiés. `verify_publication.py` : aucune alerte.
- Le workflow GitHub Actions cible maintenant `BRANCH_JWT` pour les pushes et les pull requests. Les contrôles ont été exécutés localement, pas sur GitHub pour ce commit.

## NOT DONE

- Réception du rendu par AXA/SecDojo non confirmée : vérifier l’accusé de réception officiel. Compléter le dossier privé avec le nom d’équipe et les coordonnées d’inscription sans les ajouter au dépôt public.
- Détection de fraude réelle et de dommages sur images complètes non validée indépendamment : évaluer sur un jeu annoté autorisé et distinct.
