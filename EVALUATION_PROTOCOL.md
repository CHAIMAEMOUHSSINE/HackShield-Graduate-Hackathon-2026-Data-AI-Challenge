# Protocole de vérification du rendu

```powershell
py -3.12 -S -m unittest discover -s tests -v
py -3.12 -S verify_submission.py --out results/submission/evaluation.json
py -3.12 -S verify_publication.py
```

`verify_submission.py` compare les quatre cas visibles aux décisions, routages, niveaux de risque et clauses du kit ; le montant de 1 550 EUR du cas couvert est également vérifié. Sept variantes de développement sont mesurées séparément. Pour chaque groupe, la matrice donne **attendu en ligne, prédit en colonne** ; les précisions, rappels et F1 sont des métriques de *routage*, pas de fraude réelle. Une métrique dont le dénominateur est nul est représentée par `null`.

Le score publié est présent uniquement lorsque son calcul est interprétable. Le taux de revue inclut les routes humaine et fraude. Les nombres de rejets techniques distinguent forme, police, extraction et validation. Le p95 est le rang supérieur `ceil(0,95 × n)` ; à quatre exemples il représente le maximum et doit rester descriptif. Aucun modèle n’est chargé pendant ces mesures. Le rapport enregistre l’environnement et les durées de cette exécution.

- [Rapport du gate de rendu](results/submission/evaluation.json)
- [Sortie canonique](results/verified/example-decision.json)
- [Ablation de développement](results/verified/ablation.json)
- [Exécution OCR, image et audio](results/verified/tri-modal-smoke.json)
- [Limites, coûts et échecs conservés](DELIVERY_REPORT.md)

Les résultats automatiques testent l’ancrage et les règles, pas la justesse clinique ou juridique en population. Il manque notamment un jeu indépendant, une annotation humaine en double lecture, des exemples négatifs en vision et un corpus de parole naturelle. Aucun taux de fraude réelle ni intervalle généralisable ne peut être déduit.
