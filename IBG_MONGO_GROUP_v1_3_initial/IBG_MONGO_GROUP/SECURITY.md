# Sécurité et gouvernance des données IBG

## Classification et minimisation
- Traiter les relevés, identités, références et justificatifs comme des données financières confidentielles.
- Utiliser des jeux de test anonymisés; ne jamais déposer mots de passe bancaires, PIN, CVV ou OTP.
- Limiter les données personnelles aux champs nécessaires à l'analyse et définir une durée de conservation validée par MONGO GROUP.

## Avant toute mise en réseau
1. Remplacer la clé partagée par une authentification nominative, MFA et rôles (lecture, saisie, enquêteur, validateur, administrateur).
2. Migrer vers PostgreSQL avec migrations versionnées et sauvegardes chiffrées.
3. Mettre l'application derrière HTTPS, proxy inverse, pare-feu et gestion de secrets.
4. Chiffrer les pièces au repos, contrôler les types réels, analyser les fichiers et isoler le stockage.
5. Rendre le journal d'audit append-only et l'exporter vers un stockage indépendant protégé.
6. Tester restauration, contrôle d'accès, injections, fichiers malveillants, CSRF/XSS, limites de taille et charge.
7. Faire réaliser une revue de sécurité indépendante avant les données réelles.

## Modèle de preuve
Une empreinte SHA-256 permet de comparer l'intégrité binaire d'un fichier entre deux instants. Elle ne prouve ni l'origine, ni l'exactitude, ni l'authenticité bancaire du document. L'origine doit être corroborée par une source fiable et une chaîne de conservation documentée.

## Contrôle analytique
Les scores de rapprochement sont des indicateurs explicables, pas des décisions. Toute conclusion doit citer les sources, les limites, les éléments contradictoires et le nom du validateur.
