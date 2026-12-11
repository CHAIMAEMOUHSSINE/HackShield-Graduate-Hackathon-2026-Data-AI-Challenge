# Photos réelles et pièces de démonstration

Un dossier de démonstration est fictif. Les photos tirées du lot de validation VehiDE dans `Téléchargements\archive (1)` sont des exemples externes, **pas des pièces qui authentifient le sinistre fictif**. Le dépôt n’inclut ni les photos, ni les annotations distribuées avec elles, ni les dossiers locaux. Les copies de travail et PDF dérivés restent dans `.demo-local/`.

| Type | Origine | Ce que la pièce montre |
|---|---|---|
| JPEG réels | `archive (1)/validation/` sur la machine de l’opérateur | Une image automobile du jeu de validation, sans rattachement à une déclaration |
| Rapport PDF photo | Image locale + polygones de `0Val_via_annos.json` | Dimensions, empreinte SHA-256, libellés source, régions et résultat séparé du modèle d’objets |
| Devis PDF | Généré et marqué synthétique | Des champs utilisés pour les contrôles de date, montant et rattachement |
| Audio WAV | Voix de synthèse Windows | Une entrée réelle du transcripteur, pas le témoignage d’un assuré |

YOLOv8 COCO n’attribue pas les classes de dommage de l’archive. L’absence de détection COCO ne signifie pas qu’il n’y a pas de dommage. Les rapports ne sont ni des rapports d’expert mandaté, ni des estimations de réparation.

Avec les dépendances et modèles optionnels configurés dans [SOLUTION.md](SOLUTION.md) :

```powershell
python prepare_demo.py --photos "$HOME\Downloads\archive (1)"
python -m pip install -r requirements-reports.txt
python report_archive_images.py --archive "$HOME\Downloads\archive (1)"
```

Les PDF sont accessibles dans les onglets **Synthèse** et **Image**. Les photographies originales peuvent contenir des identifiants incrustés : n’exporter ni ne transmettre ces PDF sans autorisation, contrôle et occultation adaptée.
