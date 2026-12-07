# Gestion d’un projet d’infrastructure – POC récompense sportive

## Contexte et objectif

Sport Data Solution développe des solutions de suivi et d'analyse de la performance sportive pour les sportifs amateurs et semi-professionnels. Ce projet teste un dispositif de récompense pour ses salariés.

Le POC doit intégrer les données RH et sportives, vérifier leur cohérence, calculer les avantages, suivre les exécutions du pipeline et présenter les résultats dans Power BI. Il permet aussi de déclarer une nouvelle activité dans Streamlit et de l'annoncer sur Slack.

## Architecture

```mermaid
flowchart TD
    F["Fichiers RH et sportifs"] --> B["Bronze : fichiers archivés et lots"]
    S["Streamlit : nouvelles activités"] --> B
    B --> SI["Silver : salariés, activités et trajets"]
    SI --> Q{"Contrôles qualité"}
    Q -- "Anomalie" --> M["Monitoring et échec Kestra"]
    Q -- "Valide" --> G["Gold : primes et journées par année"]
    G --> BI["Power BI"]
    G --> SL["File d'envoi Slack"]
```

Docker Compose démarre PostgreSQL 16, pgAdmin et Kestra. Kestra lance le traitement toutes les deux minutes : une tâche exécute `pipeline.py`, puis une tâche envoie les nouvelles annonces Slack. Le contrôle qualité se déroule **dans le pipeline, avant Gold**. Kestra affiche les statuts et les journaux ; PostgreSQL conserve également un historique des exécutions et des contrôles.

## Règles du POC

| Avantage ou contrôle | Règle |
| --- | --- |
| Prime sportive | 5 % du salaire brut annuel pour un trajet sportif déclaré et jugé cohérent. |
| Marche et course | Distance domicile–entreprise de 15 km au maximum. |
| Vélo, trottinette et autres | Distance domicile–entreprise de 25 km au maximum. |
| Journées bien-être | 5 jours à partir de 15 activités physiques dans l'année civile. |
| Trajet sans distance confirmée | Statut `EN_ATTENTE` et prime inconnue (`NULL`). |
| Journées valorisées | Salaire brut annuel ÷ 218 × nombre de jours accordés. |

Les **218 jours** sont une hypothèse illustrative pour estimer l'impact économique des journées bien-être. Leur valorisation ne correspond pas nécessairement à une dépense salariale supplémentaire. Les paramètres sont regroupés dans `utils/parametres.py`.

## Structure du projet

| Élément | Rôle |
| --- | --- |
| `compose.yaml`, `Dockerfile` | Démarrage de PostgreSQL, pgAdmin et Kestra. |
| `sql/00_schemas.sql` à `sql/06_monitoring.sql` | Création initiale des schémas, tables et vues. |
| `pipeline.py` | Collecte, préparation, contrôle et calcul des résultats. |
| `utils/` | Fonctions de traitement, simulation, trajets, qualité, monitoring et Slack. |
| `requetes/` | Requêtes SQL utilisées par les fonctions Python. |
| `flows/pipeline_sport.yaml` | Définition du workflow Kestra. |
| `app_activites.py` | Formulaire local de déclaration d'une activité. |
| `tests/` | Tests des principales règles avec des données fictives. |
| `sql/administration/lecture_bi.sql` | Rôle facultatif en lecture seule pour les vues Gold. |

Les fichiers RH, les activités générées et le `.env` restent locaux et sont exclus de Git. Le rapport Power BI et le support PDF sont des livrables transmis séparément.

## 1. Partir d'un projet neuf

Les commandes suivantes s'exécutent dans **PowerShell, à la racine du projet récupéré sur GitHub**. Aucune base PostgreSQL n'est à créer manuellement.

1. Installer Python 3.11, Docker Desktop et Docker Compose. Démarrer Docker Desktop.
2. Créer le dossier local `fichiers_source/` et y placer **les deux fichiers Excel RH et sportifs** remis pour le POC. Ils ne sont pas inclus dans le dépôt GitHub car le fichier RH contient des données personnelles.

   ```powershell
   New-Item -ItemType Directory -Force .\fichiers_source
   ```

   Le flow recherche un fichier `*RH.xlsx` et un fichier `*[sS]port*.xlsx`. Si les noms ne correspondent pas, adapter les motifs dans `flows/pipeline_sport.yaml`.

3. Créer le fichier `.env` à partir de l'exemple fourni :

   ```powershell
   Copy-Item .env.example .env
   ```

4. Dans `.env`, renseigner `POSTGRES_DB=recompense_sportive`, `POSTGRES_USER=poc_user`, un `POSTGRES_PASSWORD`, un `PGADMIN_DEFAULT_EMAIL` et un `PGADMIN_DEFAULT_PASSWORD`. Conserver `POSTGRES_HOST=127.0.0.1` et `POSTGRES_PORT=5433` pour les scripts exécutés sur Windows. Les variables `GOOGLE_MAPS_API_KEY` et `SLACK_WEBHOOK_URL` peuvent rester vides au démarrage.

Les ports sont **5433** pour PostgreSQL sur Windows, **8080** pour pgAdmin et **8082** pour Kestra. Le fichier `.env` ne doit pas être publié.

## 2. Créer automatiquement PostgreSQL et les tables

```powershell
docker compose config --services
docker compose up -d --build
docker compose ps
```

Ce **premier démarrage** crée un volume PostgreSQL neuf. L'image PostgreSQL crée automatiquement la base `recompense_sportive` et le compte `poc_user` à partir du `.env`. Elle exécute ensuite les fichiers SQL de `sql/` dans l'ordre `00` à `06` pour créer Bronze, Silver, Gold, les vues Power BI et les tables de monitoring. Aucune commande SQL manuelle n'est nécessaire pour cette installation neuve.

Vérifier que PostgreSQL est indiqué **healthy** dans `docker compose ps`. Les tables sont encore vides : Kestra les remplira lors du premier passage du pipeline.

Dans pgAdmin (`http://127.0.0.1:8080`), créer une connexion vers le serveur `postgres`, port `5432`, avec les identifiants PostgreSQL du `.env`. Depuis PowerShell et Power BI Desktop, PostgreSQL est accessible sur `127.0.0.1:5433`.

**Après ce premier démarrage**, le volume conserve la base et ses données. Un nouveau `docker compose up` ne recrée pas la base et ne rejoue pas les fichiers SQL. Ne pas utiliser `docker compose down -v` pour simplement redémarrer : cette option supprimerait les volumes du projet.

## 3. Lancer le workflow Kestra

1. Ouvrir `http://127.0.0.1:8082`.
2. Importer ou mettre à jour le flow contenu dans `flows/pipeline_sport.yaml`.
3. Lancer une exécution manuelle. La première tâche charge les fichiers Excel, crée l'historique simulé des 12 derniers mois si son fichier n'existe pas, puis peuple Bronze, Silver et Gold. La seconde tâche traite les annonces Slack. Vérifier que `charger_bronze_silver_gold` et `annoncer_nouvelles_activites` se terminent correctement.
4. Activer ensuite le déclencheur planifié pour la démonstration. Il est réglé à **une exécution toutes les deux minutes** ; la concurrence est limitée à une exécution du flow à la fois et une relance est configurée en cas d'échec.

Le flow n'utilise pas `--appels-google`. **Sur une installation neuve sans appels Google**, les trajets sportifs n'ont pas encore de distance vérifiée : ils restent `EN_ATTENTE` et leur prime est inconnue. Les trajets non sportifs ont une prime de 0. Pour compléter les distances, il faut une clé et un quota Google Maps disponibles, puis demander ponctuellement les appels avec l'option `--appels-google` lors d'une exécution manuelle du pipeline.

## 4. Déclarer une activité et vérifier son traitement

Créer l'environnement Python local si nécessaire, installer les dépendances, puis démarrer Streamlit :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app_activites.py
```

Ouvrir l'adresse locale affichée par Streamlit. Le formulaire doit proposer les salariés déjà chargés par le premier passage du pipeline. Une déclaration crée un fichier JSON dans `data/saisie/` avec les sept champs attendus : identifiant, salarié, début, type, distance éventuellement vide, fin et commentaire éventuellement vide.

Au passage suivant, Kestra archive ce fichier dans Bronze, l'intègre dans Silver, vérifie les activités, recalcule Gold et place l'annonce dans la file Slack. Si `SLACK_WEBHOOK_URL` est renseigné dans `.env` **et transmis au conteneur Kestra**, la deuxième tâche publie les messages, y compris le commentaire lorsqu'il existe. Elle traite jusqu'à dix annonces par passage. Les activités déjà envoyées sont mémorisées pour éviter leur renvoi lors des cycles suivants.

## 5. Consulter les résultats et le monitoring

Quelques requêtes à lancer dans pgAdmin sur la base `recompense_sportive` :

```sql
-- Dernières exécutions, y compris celles en échec.
SELECT date_debut, annee, statut, etape, lignes_lues, lignes_bronze, lignes_silver
FROM monitoring.executions
ORDER BY date_debut DESC
LIMIT 10;

-- Nombre d'anomalies par contrôle.
SELECT date_controle, nom_controle, lignes_controlees, nombre_anomalies, statut
FROM monitoring.controles_qualite
ORDER BY id_controle DESC
LIMIT 20;

-- Vue Gold utilisable par Power BI.
SELECT annee, COUNT(*) AS salaries, SUM(jours_bien_etre) AS jours,
       SUM(prime_sportive) AS primes_connues,
       SUM(cout_estime_jours_bien_etre) AS cout_estime_jours,
       SUM(impact_economique_connu) AS impact_economique_connu
FROM gold.v_bilan_annuel
GROUP BY annee ORDER BY annee;
```

Les vérifications portent notamment sur les dates, les distances négatives, les salariés inconnus et les activités avant l'embauche. Une anomalie enregistrée bloque la publication Gold. Les primes et les jours d'une année sont publiés ensemble dans une transaction : le bilan précédent reste visible si cette publication échoue.

## 6. Recalculer une année

Les lots RH et sportifs utilisés sont associés à l'année dans `gold.sources_annuelles`. Pour recalculer 2026 à partir de ses lots enregistrés :

```powershell
.\.venv\Scripts\python.exe .\pipeline.py --annee 2026 --rejouer
```

Une modification temporaire du taux peut être montrée, puis annulée :

```powershell
.\.venv\Scripts\python.exe .\pipeline.py --annee 2026 --rejouer --taux-prime 0.07
.\.venv\Scripts\python.exe .\pipeline.py --annee 2026 --rejouer --taux-prime 0.05
```

Pendant cette démonstration, suspendre le déclencheur Kestra : un cycle planifié peut recalculer 2026 au taux du fichier de paramètres (5 %). Le rejeu actualise l'année demandée sans effacer les autres années et n'envoie pas de nouvelles annonces Slack.

Pour calculer une **autre année**, il faut disposer des fichiers RH et sportifs correspondant à cette période et les fournir ensemble avec `--rejouer --rh <fichier> --sports <fichier> --annee <année>`. Sans données RH historiques ou distance vérifiée pour la période, le résultat ne peut pas être reconstitué fidèlement ; une prime sans justification de trajet reste en attente.

## 7. Actualiser Power BI

Les deux vues sont créées automatiquement au premier démarrage. `gold.v_bilan_2026` alimente la page « Synthèse 2026 ». `gold.v_bilan_annuel` permet de choisir l'année et contient le coût estimé des journées ainsi que l'impact économique connu. Une vue SQL organise les données ; elle n'accorde pas de droits d'accès. Le rôle facultatif de `sql/administration/lecture_bi.sql` ne s'applique que s'il est exécuté et attribué à un compte Power BI.

Vérifier la connexion PostgreSQL avec Power Bi(`127.0.0.1:5433`), cliquer sur **Accueil → Actualiser**, contrôler les chiffres puis enregistrer le rapport.
## 8. Lancer les tests automatisés

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

.\.venv\Scripts\python.exe -m pytest -v .\tests
```

Les tests emploient des salariés et des activités fictifs pour vérifier les seuils de trajet, le taux de 5 %, la limite de 15 activités et une prime inconnue lorsque la distance manque. Ils ne lancent ni Docker, ni Kestra, ni une publication Slack. Vérifier séparément le passage complet du flow pendant la démonstration.

## Limites du POC

- Les appels à Google Maps sont facultatifs. Une réponse HTTP 429 arrête les appels restants du cycle ; les trajets non vérifiés restent en attente. Un appel manuel peut être déclenché avec `--appels-google` si la clé et le quota le permettent.
- Le formulaire Streamlit local ne vérifie pas l'identité du salarié qui déclare une activité. Une utilisation réelle demanderait une authentification, des droits séparés et une protection renforcée des données RH.
- Un message Slack accepté mais non enregistré comme envoyé à cause d'une panne peut exceptionnellement être publié deux fois lors de la reprise.
- La date de simulation initiale est fixe pour rendre le jeu de données reproductible. Les nouvelles activités saisies ensuite sont intégrées séparément.
- L'archive des fichiers RH permet de choisir un lot annuel, mais ne reconstitue pas chaque changement d'adresse ou de salaire à une date passée. Une historisation RH plus détaillée serait nécessaire pour cela.
