# IBG — Rapport d'audit initial de l'archive 1.2

Date de l'audit : 25 novembre 2026

## Périmètre examiné
Archive ZIP remise : `IBG_MONGO_GROUP_v1_2 (1).zip`. Examen de l'inventaire, du backend `app/main.py`, de l'interface HTML/CSS/JavaScript, des tests, des scripts de démarrage, des dépendances et de la documentation.


## Inventaire technique
- Backend FastAPI/Python, API locale, SQLite.
- Interface web statique HTML/CSS/JavaScript.
- Scripts Windows et Linux.
- Test de fumée initial.
- Modèle CSV, documentation README et SECURITY.
- Ancienne interface sauvegardée dans `archive/09_INTERFACE_WEB/`.
- Répertoires `data/` et `evidence/` présents, mais vides dans l'archive fournie : aucun fichier de base SQLite ni pièce justificative n'a été inclus dans le ZIP examiné.


## Fonctionnalités identifiées dans le code initial
**Implémentées dans le backend** : registre CRUD des transactions, API recherche/filtre, import/export CSV, rapprochement indicatif pondéré, examen de transaction côté interface, décisions humaines sur candidats, journal d'audit, dépôt de justificatifs et calcul SHA-256, tableau de bord, vue de corridors.

**Présentes comme description/roadmap** : OSINT, SIEM/Sentinel, graphe relationnel, dossiers d'investigation. Les quatre modules spécialisés n'avaient pas d'API métier exploitable dans la version auditée.


## Anomalies et risques relevés
1. Version API indiquée `1.0.0`, alors que documentation et dossier de passation identifient le socle comme 1.2.
2. Déclaration SQL redondante de `reconciliation_decisions` dans le schéma.
3. Deux routes GET de décisions de rapprochement avec le même chemin (redondance).
4. Authentification par clé partagée; valeur de développement connue par défaut, impropre à la production.
5. Test initial ne couvre qu'une petite séquence santé/transaction/tableau de bord.
6. Import transaction CSV : détection de séparateur fragile en cas d'en-tête mal formé; contrôle de doublons de référence/UETR à renforcer.
7. Moteur de rapprochement limité; frais, paiements fractionnés, conversions datées, retours et intermédiaires ne sont pas modélisés comme des étapes détaillées.
8. Modules OSINT, SIEM, Network et Cases sans écrans spécialisés opérationnels au départ.
9. Les empreintes SHA-256 ne prouvent ni l'origine ni l'authenticité bancaire du document.
10. SQLite, stockage documentaire local et journal local exigent sauvegardes/restauration testées et contrôles renforcés avant usage multi-utilisateur.

## Résultat des tests de référence
- `python -m py_compile app/main.py` : réussi.
- `pytest -q` depuis l'environnement d'exécution : échoué à l'import (`ModuleNotFoundError: app`), lié à la résolution de chemin de test.
- `PYTHONPATH=. python -m pytest -q` : **1 test réussi** sur le socle initial.

Ces tests sont des vérifications automatisées de base, pas une validation complète de sécurité ni une recette fonctionnelle exhaustive.


## Recommandations prioritaires
1. Protéger les données et documenter une sauvegarde/restauration avant toute migration.
2. Ajouter des migrations SQLite versionnées et testées sur copie.
3. Renforcer les validations CSV et la détection des doublons.
4. Finaliser les API/modules d'investigation et leurs interfaces.
5. Ajouter comptes nominatifs, rôles et MFA avant un déploiement partagé.
6. Mettre en place contrôle des documents, antivirus, chiffrement, politique de conservation et protections audit append-only.
7. Développer et tester les cas transactionnels avancés; ne jamais déduire une fraude d'un score.

## Limite de cette livraison
La présente version 1.3.0 est une amélioration technique initiale et un socle API pour les modules spécialisés. Elle ne doit pas être qualifiée de production, de logiciel bancaire connecté, de SIEM complet, ni d'outil de conformité certifié. Les interfaces opérateur dédiées aux modules Cases/OSINT/SIEM/Network restent un développement restant.
