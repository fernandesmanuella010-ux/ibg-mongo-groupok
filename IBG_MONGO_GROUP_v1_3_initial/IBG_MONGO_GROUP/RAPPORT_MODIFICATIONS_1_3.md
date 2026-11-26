# IBG 1.3.0 — Rapport des modifications


## Modifications réalisées
- Version FastAPI portée à `1.3.0` et affichage de version de l'interface actualisé.
- Déclaration redondante de table des décisions supprimée.
- API de gestion de dossiers (Cases) ajoutées : création/liste, détail, modification de champs, entrées de dossier (observation/hypothèse/vérification/note/conclusion), rattachement de transactions.
- API OSINT : registre manuel des sources, URL, sujet, auteur, date, résumé et classification; aucune collecte automatique ou scraping ajouté.
- API SIEM locale : import d'événements CSV/JSON/JSONL/NDJSON, conservation du JSON brut, source, date, type, message et niveau de gravité. Classification simple par règles textuelles lorsqu'un niveau n'est pas fourni. Limite d'import de 5 000 événements par fichier.
- API Network : graphe dérivé des acteurs et banques renseignés dans le registre local, avec libellés de provenance; aucune validation externe.
- Documentation de l'API 1.3 et limites actualisée.
- Tests smoke étendus aux nouvelles API.

## Non réalisé dans ce lot
- Interfaces graphiques spécialisées pour les modules 1.3.
- Migrations versionnées formelles / retour arrière automatique.
- Authentification nominative, RBAC, MFA, chiffrement au repos, audit append-only/WORM.
- Connecteurs bancaires ou SIEM distants.
- Moteur avancé de rapprochement pour paiements partiels, FX, frais multi-étapes, retours, annulations.
- Vérification automatique d'intégrité des documents après dépôt ou versionnement documentaire complet.

