"""Lire et enregistrer les données du POC dans PostgreSQL."""

import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

RACINE_PROJET = Path(__file__).resolve().parents[1]


def ouvrir_connexion():
    """Ouvrir PostgreSQL avec les paramètres du fichier .env."""

    load_dotenv(RACINE_PROJET / ".env")
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ["POSTGRES_PORT"]),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


def charger_salaries(df_salaries):
    """Insérer ou mettre à jour les salariés préparés. Renvoyer le compteur."""

    if df_salaries.empty:
        return 0

    requete = (RACINE_PROJET / "requetes" / "upsert_salaries.sql").read_text(
        encoding="utf-8-sig"
    )
    donnees = df_salaries.copy()

    # Préparer les dates et les valeurs absentes pour PostgreSQL.
    for colonne in ("date_naissance", "date_embauche"):
        donnees[colonne] = pd.to_datetime(donnees[colonne], errors="raise").dt.date
    donnees = donnees.astype(object).where(donnees.notna(), None)

    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.executemany(requete, donnees.to_dict(orient="records"))
            nombre = curseur.rowcount
    return nombre


def lire_salaries_pour_simulation():
    """Lire les salariés et leur sport déclaré pour simuler les activités."""

    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT id_salarie, date_embauche, sport_declare
                FROM silver.salaries ORDER BY id_salarie;
            """)
            lignes = curseur.fetchall()
    return pd.DataFrame(
        lignes, columns=["id_salarie", "date_embauche", "sport_declare"]
    )


def charger_activites(id_lot):
    """Contrôler un lot Bronze et charger ses activités dans Silver."""

    requete = (RACINE_PROJET / "requetes" / "upsert_activites.sql").read_text(
        encoding="utf-8-sig"
    )
    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            # Charger uniquement un lot provenant de la source activités.
            curseur.execute("""
                SELECT source, nombre_lignes
                FROM bronze.lots_ingestion WHERE id_lot = %s;
            """, (id_lot,))
            lot = curseur.fetchone()
            if lot is None or lot[0] != "activites":
                raise ValueError("Le lot doit provenir de la source activites.")

            # Vérifier le volume, les salariés et les dates du lot.
            curseur.execute("""
                SELECT COUNT(*), COUNT(*) FILTER (
                    WHERE s.id_salarie IS NULL
                    OR ((a.donnees ->> 'date_debut')::TIMESTAMPTZ
                        AT TIME ZONE 'Europe/Paris')::DATE < s.date_embauche
                    OR (a.donnees ->> 'date_fin')::TIMESTAMPTZ > CURRENT_TIMESTAMP
                )
                FROM bronze.activites_bruts AS a
                LEFT JOIN silver.salaries AS s
                    ON s.id_salarie = (a.donnees ->> 'id_salarie')::INTEGER
                WHERE a.id_lot = %s;
            """, (id_lot,))

            nombre_lignes, anomalies = curseur.fetchone()
            if nombre_lignes != lot[1]:
                raise ValueError("Le nombre de lignes ne correspond pas au lot.")
            if anomalies:
                raise ValueError(f"{anomalies} activité(s) avec un salarié ou une date à vérifier.")

            # La requête SQL renvoie le nombre réellement inséré ou modifié.
            curseur.execute(requete, {"id_lot": id_lot})
            nombre = curseur.fetchone()[0]
    return nombre


def lire_salaries_pour_trajets():
    """Lire les adresses et les modes de déplacement depuis Silver."""

    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT id_salarie, adresse_domicile, moyen_deplacement
                FROM silver.salaries ORDER BY id_salarie;
            """)
            lignes = curseur.fetchall()
    return pd.DataFrame(
        lignes, columns=["id_salarie", "adresse_domicile", "moyen_deplacement"]
    )


def lire_controles_trajets():
    """Retrouver les contrôles enregistrés, classés par identifiant salarié."""

    with ouvrir_connexion() as connexion:
        with connexion.cursor(row_factory=dict_row) as curseur:
            curseur.execute("SELECT * FROM silver.controles_trajets;")
            return {ligne["id_salarie"]: ligne for ligne in curseur.fetchall()}
        

def enregistrer_controle_trajet(controle):
    """Enregistrer le statut et la distance du trajet dans PostgreSQL."""

    # Un ancien contrôle peut ne pas contenir encore de distance.
    controle.setdefault("distance_m", None)

    with ouvrir_connexion() as connexion:
        with connexion.cursor(row_factory=dict_row) as curseur:
            curseur.execute("""
                INSERT INTO silver.controles_trajets (
                    id_salarie, empreinte_entree, mode_google, seuil_m,
                    statut_api, statut_controle, date_controle, distance_m
                ) VALUES (
                    %(id_salarie)s, %(empreinte_entree)s, %(mode_google)s,
                    %(seuil_m)s, %(statut_api)s, %(statut_controle)s,
                    %(date_controle)s, %(distance_m)s
                )
                ON CONFLICT (id_salarie) DO UPDATE SET
                    empreinte_entree = EXCLUDED.empreinte_entree,
                    mode_google = EXCLUDED.mode_google,
                    seuil_m = EXCLUDED.seuil_m,
                    statut_api = EXCLUDED.statut_api,
                    statut_controle = EXCLUDED.statut_controle,
                    date_controle = EXCLUDED.date_controle,
                    distance_m = EXCLUDED.distance_m
                RETURNING *;
            """, controle)
            resultat = curseur.fetchone()

    return resultat

#Gold



def charger_primes_sportives(df_primes):
    """Charger les primes préparées dans gold.primes_sportives."""
    if df_primes.empty:
        return 0

    # Convertir les NaN en None, enregistrés comme NULL dans PostgreSQL.
    donnees = df_primes.astype(object).where(df_primes.notna(), None)

    requete = """
        INSERT INTO gold.primes_sportives (
            id_salarie, salaire_brut, statut_controle, prime_sportive
        ) VALUES (
            %(id_salarie)s, %(salaire_brut)s,
            %(statut_controle)s, %(prime_sportive)s
        );
    """

    # Remplacer les données dans une seule transaction.
    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("DELETE FROM gold.primes_sportives;")
            curseur.executemany(requete, donnees.to_dict(orient="records"))
            nombre = curseur.rowcount

    return nombre

def lire_activites_annuelles(annee):
    """Compter les activités de chaque salarié sur l'année choisie."""
    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT
                    s.id_salarie,
                    COUNT(a.id_activite) AS nombre_activites
                FROM silver.salaries AS s
                LEFT JOIN silver.activites AS a
                    ON a.id_salarie = s.id_salarie
                    AND EXTRACT(
                        YEAR FROM a.date_debut AT TIME ZONE 'Europe/Paris'
                    ) = %(annee)s
                GROUP BY s.id_salarie
                ORDER BY s.id_salarie;
            """, {"annee": annee})

            lignes = curseur.fetchall()

    return pd.DataFrame(
        lignes, columns=["id_salarie", "nombre_activites"]
    )

def charger_jours_bien_etre(df_jours):
    """Enregistrer les activités et les jours accordés par année."""
    if df_jours.empty:
        return 0

    requete = """
        INSERT INTO gold.jours_bien_etre (
            id_salarie, annee, nombre_activites, jours_bien_etre
        ) VALUES (
            %(id_salarie)s, %(annee)s,
            %(nombre_activites)s, %(jours_bien_etre)s
        )
        ON CONFLICT (id_salarie, annee) DO UPDATE SET
            nombre_activites = EXCLUDED.nombre_activites,
            jours_bien_etre = EXCLUDED.jours_bien_etre;
    """

    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            # Insérer les nouveaux résultats et actualiser les existants.
            curseur.executemany(requete, df_jours.to_dict(orient="records"))
            nombre = curseur.rowcount

    return nombre


def lire_activites_annuelles(annee):
    """Compter les activités annuelles, y compris zéro pour les salariés sans activité."""
    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT
                    s.id_salarie,
                    COUNT(a.id_activite) AS nombre_activites
                FROM silver.salaries AS s
                LEFT JOIN silver.activites AS a
                    ON a.id_salarie = s.id_salarie
                    AND EXTRACT(
                        YEAR FROM a.date_debut AT TIME ZONE 'Europe/Paris'
                    ) = %(annee)s
                GROUP BY s.id_salarie
                ORDER BY s.id_salarie;
            """, {"annee": annee})

            lignes = curseur.fetchall()

    return pd.DataFrame(
        lignes, columns=["id_salarie", "nombre_activites"]
    )

