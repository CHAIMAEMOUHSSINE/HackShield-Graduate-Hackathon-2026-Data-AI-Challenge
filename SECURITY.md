# Données, sécurité et limites du prototype

- Exécution locale sur `127.0.0.1`. Ne pas exposer l’interface sur Internet ou traiter le dossier réel d’un assuré.
- Calcul du risque et remboursement proposés par un arbitre qui n’ouvre pas les pièces. Une proposition n’effectue aucun paiement.
- Ne pas publier `.env`, secrets, jeux bruts, poids, images de l’archive, fichiers audio, annotations nominatives ni notes de revue. `.demo-local/` est privé ; les sessions ordinaires et leurs revues ne constituent pas un registre durable.
- Les lecteurs natifs utilisés pour les médias sont isolés par processus avec échéance, mais ne constituent pas un bac à sable système. N’utiliser que des modèles locaux d’origine contrôlée. Les poids PyTorch sont des entrées de confiance, jamais des téléversements de l’interface.
- Le script `verify_publication.py` est un garde-fou pour les chemins, gros fichiers et formats courants de secrets. Un succès n’exclut pas tous les secrets ni toutes les données personnelles ; la revue humaine reste nécessaire.

Pour signaler une faiblesse incluant un dossier ou une pièce sensible, contacter l’équipe en privé ; ne pas joindre ces éléments à une issue publique.
