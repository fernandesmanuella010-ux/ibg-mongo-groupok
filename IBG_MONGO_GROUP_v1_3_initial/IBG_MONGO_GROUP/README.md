# IBG — Intelligence Banking & Financial Tracking | MONGO GROUP

Version 1.3.0 — consolidation du socle transactionnel et premières API opérationnelles des modules Cases, OSINT, SIEM et Network. Socle local, sans connexion bancaire.

## Ce que cette version fait réellement
- Registre local des transactions avec création, recherche et filtres.
- Import CSV UTF-8 (séparateur virgule, point-virgule ou tabulation) avec rapport des lignes rejetées.
- Rapprochement indicatif pondéré : UETR (40), référence (25), parties (15), montant (10), devise (5), sens sortant/entrant (5). Un identifiant seul ne suffit plus à produire un candidat.
- Examen détaillé des deux transactions côte à côte depuis le bouton « Examiner ».
- Décision humaine (confirmer, rejeter ou maintenir à vérifier), avec motif et journalisation. La décision ne modifie pas automatiquement le statut bancaire.
- Chaque lancement crée un historique d’analyse distinct; les candidats ne sont pas validés automatiquement.
- Ajout de pièces justificatives avec horodatage et empreinte SHA-256.
- Journal d'audit des créations, modifications, imports, ajouts de preuves et analyses.
- Vue des corridors à partir des pays déclarés.
- Export/lecture via API JSON; les données sont conservées dans SQLite local.
- Interface initiale reçue archivée sans modification dans `archive/09_INTERFACE_WEB/`.

## Démarrage local
Prérequis : Python 3.10+.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Définir une clé longue avant démarrage :

```bash
# Windows PowerShell
$env:IBG_API_KEY="remplacer-par-une-cle-aleatoire-longue"
# macOS/Linux
export IBG_API_KEY="remplacer-par-une-cle-aleatoire-longue"
```

Puis :

```bash
uvicorn app.main:app --reload
```
Ouvrir http://127.0.0.1:8000 et saisir la même clé dans **Accès**.

Pour une première utilisation locale, la clé de repli est `local-dev-change-me`. Elle doit être remplacée avant tout usage sérieux. La base est créée dans `data/ibg.sqlite3`; les fichiers justificatifs sont stockés dans `evidence/`.

## Import CSV
Modèle fourni : `templates/transactions_import.csv`.
Colonnes acceptées (anglais ou certains libellés français) : `reference,uetr,direction,sender,beneficiary,source_bank,destination_bank,source_country,destination_country,amount,currency,received_amount,received_currency,fees,transaction_date,value_date,status,notes`.
Champs requis : émetteur, bénéficiaire, montant positif, devise à 3 lettres. Dates recommandées au format ISO `YYYY-MM-DD`.

## API
- `GET /api/health` — état technique sans authentification.
- `GET /api/dashboard`
- `GET /api/transactions`, `POST /api/transactions`, `GET/PATCH /api/transactions/{id}`
- `POST /api/import/csv`
- `POST /api/reconcile`, `GET /api/reconciliations`
- `POST /api/reconciliations/{run_id}/decision` — enregistrer une décision humaine motivée
- `GET /api/reconciliations/{run_id}/decisions` — consulter les décisions d’une analyse
- `POST /api/transactions/{id}/evidence`, `GET /api/evidence/{id}`
- `GET /api/audit`
- Documentation interactive : `/docs`.

Toutes les routes métier exigent l'en-tête `X-IBG-Key`.

## Notes de version 1.2
- Le score est indicatif et pondéré; il ne représente pas une probabilité statistique.
- L’examen affiche les champs des deux opérations et le nombre de pièces associées.
- Les décisions sont conservées dans `reconciliation_decisions` et dans le journal d’audit.
- Les bases déjà existantes sont conservées : les nouvelles tables sont créées automatiquement au démarrage.
- Les anciennes analyses ne sont pas recalculées rétroactivement. Relancer une analyse pour appliquer le nouveau moteur.

## Limites et mesures obligatoires avant production
Cette version est un socle fonctionnel local, pas une plateforme bancaire de production ni un dispositif de conformité certifié.
- SQLite est destiné au prototype local; migrer vers PostgreSQL pour le multi-utilisateur.
- La clé API partagée n'est pas une authentification nominative. Ajouter comptes individuels, MFA, RBAC et gestion des secrets.
- L'audit est applicatif et local; pour une preuve d'audit renforcée, prévoir stockage append-only/WORM, horodatage fiable, sauvegardes hors site et contrôle d'intégrité.
- Le stockage des preuves doit être chiffré, soumis à politique de conservation, antivirus et contrôle d'accès en production.
- Déployer uniquement derrière HTTPS, avec pare-feu, sauvegardes testées, journalisation centralisée et tests d'intrusion autorisés.
- Ajouter les cas complexes avant d'utiliser les rapprochements en contrôle réel : multi-jambes, paiements partiels, frais déduits à la source ou à destination, taux FX datés, retours, annulations, banques correspondantes et relevés multi-formats.
- Les modules OSINT, SIEM, graphe relationnel et dossiers d'enquête sont décrits dans l'interface comme évolutions, pas présentés comme déjà opérationnels.
- Pas d'accès automatique aux comptes, de collecte clandestine, ni de conclusion de fraude. Les UETR, SWIFT/MT103 et confirmations bancaires ne sont exploitables que si fournis par une source autorisée.

## Modèle de statut recommandé
`A_VERIFIER`, `INCOMPLET`, `CONFIRME`, `ANOMALIE`, `RETOUR`. Utiliser `CONFIRME` seulement après contrôle d'une preuve adéquate. « Non retrouvé dans les pièces reçues » ne signifie pas « non payé ».

## Répertoires
- `app/` : backend et interface
- `data/` : base SQLite locale (à sauvegarder et protéger)
- `evidence/` : justificatifs locaux
- `templates/` : modèle CSV
- `archive/` : sources originales fournies

## IBG 1.3 — API modules en première étape

Les API ci-dessous sont disponibles sous la clé `X-IBG-Key`. Les interfaces de saisie/visualisation spécialisées restent à compléter : elles ne sont donc pas présentées comme une expérience GUI finie.

- `GET/POST /api/cases` — création et liste de dossiers d’investigation.
- `GET/PATCH /api/cases/{case_id}` — détail et modification de dossier.
- `POST /api/cases/{case_id}/entries` — observations, hypothèses, vérifications, notes et conclusions.
- `POST /api/cases/{case_id}/transactions/{transaction_id}` — rattacher une opération à un dossier.
- `GET/POST /api/osint/sources` — enregistrer/lister des sources OSINT documentées manuellement (pas de scraping).
- `GET /api/siem/events`, `POST /api/siem/import` — consulter et importer des journaux CSV, JSON ou JSONL/NDJSON. Détection de gravité par règles simples; pas de connexion SIEM distante.
- `GET /api/network/graph` — graphe de relations dérivé des données transactionnelles locales, sans validation externe.

## Limites connues de 1.3.0

- Authentification encore basée sur une clé partagée; ne convient pas à une exposition réseau.
- Cases, OSINT, SIEM et Network disposent de premières API, mais leurs interfaces spécialisées ne sont pas encore finalisées.
- OSINT est un registre de sources et de notes saisies manuellement, pas un moteur de collecte.
- SIEM importe des événements et applique une classification textuelle simple, pas un SIEM complet ni un connecteur Microsoft Sentinel.
- Network représente les liens issus du registre, pas une vérité externe.
- Migration versionnée, rôles nominatifs/MFA, chiffrement au repos, anti-malware et sauvegarde/restauration automatisée restent des chantiers.

## Lancer les tests

Sous Windows/macOS/Linux, depuis la racine du projet : `python -m pytest -q` (si le package de tests est installé).
