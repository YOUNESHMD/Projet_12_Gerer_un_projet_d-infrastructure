# Récompense sportive — POC de pipeline de données

Ce projet 12 du parcours Data Engineer OpenClassrooms est un **POC de traitement des données RH et sportives**. Il permet de contrôler la cohérence des trajets domicile–entreprise, de calculer les primes sportives et les journées bien-être, puis de restituer les résultats dans Power BI.

Le pipeline est exécuté par **Kestra**. Les données sont stockées dans **PostgreSQL** selon une organisation Bronze, Silver et Gold. Une application **Streamlit** permet de saisir de nouvelles activités sportives.

## Démarrer en local

Les commandes suivantes s’exécutent dans **PowerShell**, depuis la racine du projet, au même niveau que `compose.yaml` et `pipeline.py`.

### 1. Préparer l’environnement Python

La version utilisée pour le POC est **Python 3.11**.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

`requirements.txt` contient notamment les bibliothèques nécessaires pour lire les fichiers Excel, traiter les données, accéder à PostgreSQL et lancer Streamlit.

### 2. Configurer les paramètres

Créer un fichier `.env` à la racine du projet et renseigner les paramètres utilisés par `compose.yaml` :

```dotenv
POSTGRES_DB=recompense_sportive
POSTGRES_USER=poc_user
POSTGRES_PASSWORD=remplacer_par_un_mot_de_passe

PGADMIN_DEFAULT_EMAIL=remplacer_par_un_email
PGADMIN_DEFAULT_PASSWORD=remplacer_par_un_mot_de_passe
PGADMIN_PORT=8080

KESTRA_PORT=8082
SLACK_WEBHOOK_URL=
```

Le webhook Slack peut être renseigné pour tester l’envoi des messages. Garder `.env` en local : il ne doit pas être publié avec les données RH ou les clés API.

### 3. Démarrer PostgreSQL, pgAdmin et Kestra

```powershell
docker compose config --services
docker compose up -d --build
docker compose ps
```

La première commande vérifie la configuration Compose. La deuxième construit l’image Kestra et démarre les services. La troisième affiche l’état des conteneurs.

| Service | Accès local |
| --- | --- |
| PostgreSQL | `localhost:5433` |
| pgAdmin | `http://localhost:8080` si `PGADMIN_PORT=8080` |
| Kestra | `http://localhost:8082` si `KESTRA_PORT=8082` |

**Au premier démarrage avec un volume PostgreSQL vide**, les fichiers du dossier `sql` créent les schémas, les tables et la vue BI. Les données restent conservées dans le volume `postgres_data` lors des démarrages suivants. Les scripts d’initialisation SQL ne sont alors pas rejoués.

### 4. Importer et lancer le workflow Kestra

Le workflow est défini dans `flows/pipeline_sport.yaml`. L’importer dans l’interface Kestra, ou mettre à jour le flow existant après une modification du fichier local.

Le flow exécute trois tâches dans cet ordre :

1. Charger les sources et calculer les résultats Bronze, Silver et Gold avec `pipeline.py`.
2. Vérifier la cohérence des activités avec `utils.qualite`.
3. Annoncer les nouvelles activités avec `utils.slack`.

L’entrée `annee` vaut **2026** par défaut. Le déclencheur planifié lance le flow **toutes les 2 minutes**, dans le fuseau `Europe/Paris`, pour faciliter la démonstration. En cas d’échec, la configuration prévoit au maximum **3 tentatives au total**, espacées de 2 minutes.

Désactiver le déclencheur planifié dans Kestra après la démonstration si ces exécutions régulières ne sont plus nécessaires.

### 5. Saisir une nouvelle activité

Dans un autre terminal PowerShell, avec l’environnement virtuel activé :

```powershell
python -m streamlit run app_activites.py
```

L’application permet d’enregistrer une nouvelle déclaration. Le pipeline lit automatiquement les fichiers JSON du dossier `data/saisie` lors de sa prochaine exécution.

Pour observer le traitement sans attendre le déclenchement planifié, lancer le flow manuellement dans Kestra.

### 6. Actualiser le rapport Power BI

Le rapport utilise la vue PostgreSQL `gold.v_bilan_2026`. Après une nouvelle exécution du pipeline, ouvrir le rapport Power BI Desktop et cliquer sur **Accueil → Actualiser** pour recharger les données importées.

Le tableau de bord présente notamment les salariés, les activités, les journées bien-être, les primes sportives connues et les informations disponibles sur les trajets.

## Circulation des données

```mermaid
flowchart TD
    K["Kestra : orchestration"] --> P["Pipeline Python"]
    F["Fichiers RH et sportifs"] --> P
    A["Streamlit : nouvelles activités"] --> J["JSON dans data/saisie"]
    J --> P
    P --> B["Bronze : sources conservées"]
    B --> S["Silver : données préparées"]
    S --> G["Gold : primes et journées"]
    G --> BI["Power BI"]
    S --> Q["Contrôle de cohérence"]
    Q --> SL["Annonce des nouvelles activités sur Slack"]
```

- **Bronze** conserve les versions reçues des fichiers et des déclarations.
- **Silver** contient les salariés, les activités préparées et les contrôles de trajets.
- **Gold** contient les résultats calculés pour les indicateurs métier.
- **Kestra** lance les tâches, affiche leurs journaux et permet de suivre les échecs.

## Calculs métier

| Résultat | Règle utilisée |
| --- | --- |
| Prime sportive | 5 % du salaire brut annuel pour un trajet sportif déclaré et jugé cohérent. |
| Journées bien-être | 5 jours si le salarié compte au moins 15 activités dans l’année civile étudiée. |
| Contrôle d’un trajet à pied ou en course | Distance maximale de 15 km. |
| Contrôle d’un trajet à vélo, en trottinette ou autre mode sportif | Distance maximale de 25 km. |

Les paramètres métier sont regroupés dans `utils/parametres.py`.

L’historique sportif initial est simulé **une seule fois**, puis son fichier est réutilisé. Les nouvelles activités saisies dans Streamlit sont lues séparément : elles peuvent ainsi être ajoutées sans recréer l’historique à chaque lancement de Kestra.

Les appels à Google Maps ne sont **pas activés par le flow planifié**. Ils peuvent être demandés lors d’un lancement manuel du pipeline avec l’option `--appels-google`, lorsque la configuration API le permet.

## Fichiers principaux

| Fichier ou dossier | Rôle |
| --- | --- |
| `compose.yaml` | Démarrage de PostgreSQL, pgAdmin et Kestra. |
| `Dockerfile` | Construction de l’image utilisée par Kestra. |
| `flows/pipeline_sport.yaml` | Ordre des tâches, planification et relances du workflow. |
| `pipeline.py` | Collecte des sources, chargement des données et calcul des résultats. |
| `app_activites.py` | Formulaire Streamlit de déclaration d’une activité. |
| `utils/` | Préparation, simulation, accès à la base, contrôles et notifications. |
| `requetes/` | Requêtes SQL utilisées par les traitements Python. |
| `sql/00_schemas.sql` | Création des schémas Bronze, Silver et Gold. |
| `sql/01_bronze.sql` | Création des tables de conservation des sources. |
| `sql/02_silver.sql` | Création des tables des salariés, activités et trajets. |
| `sql/03_gold.sql` | Création des tables de résultats métier. |
| `sql/04_gold_bi.sql` | Création de la vue utilisée par Power BI. |
| `sql/05_slack.sql` | Création de la table liée au suivi des annonces Slack. |

## Vérifier une exécution

Dans Kestra, ouvrir une exécution du flow et vérifier que les trois tâches se terminent correctement. Les journaux du pipeline indiquent notamment :

- le nombre de nouvelles lignes chargées en Bronze et Silver ;
- si l’historique initial a été créé ou réutilisé ;
- les résultats des contrôles de trajets ;
- le nombre de salariés chargés dans Gold ;
- le nombre de salariés éligibles et de journées accordées.

Une seconde exécution avec les mêmes fichiers doit réutiliser l’historique initial et éviter de recharger les mêmes activités comme de nouvelles déclarations.

## Limites du POC

Certaines distances domicile–entreprise ne sont pas disponibles, notamment après des réponses de limitation de l’API Google Maps. **Une distance absente ne permet pas de conclure que le trajet respecte le seuil.**

Tant que certains contrôles de trajets restent à vérifier, le montant présenté dans Power BI correspond aux **primes sportives connues**. Il ne représente pas nécessairement le coût définitif de toutes les primes.

Le rapport Power BI utilise des données importées : une exécution de Kestra met à jour PostgreSQL, puis une **actualisation dans Power BI Desktop** est nécessaire pour voir les nouveaux résultats.