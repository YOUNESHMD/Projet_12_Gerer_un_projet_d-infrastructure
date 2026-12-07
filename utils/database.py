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


def charger_activites(id_lot, origine="historique", id_execution=None):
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

            # Refuser le lot entier si une ligne est incohérente. Le détail reste dans le suivi.
            from utils.monitoring import enregistrer_controles

            verification = (RACINE_PROJET / "requetes" / "controle_lot_activites.sql").read_text(encoding="utf-8")
            with connexion.cursor(row_factory=dict_row) as lecture:
                lecture.execute(verification, {"id_lot": id_lot})
                anomalies = lecture.fetchone()
            total = anomalies.pop("total")
            anomalies["ecart_volume"] = abs(total - lot[1])
            enregistrer_controles(id_execution, total, anomalies, id_lot)
            erreurs = [f"{nom}={n}" for nom, n in anomalies.items() if n]
            if erreurs:
                raise ValueError(f"Lot {id_lot} refusé : " + ", ".join(erreurs))

            # La requête SQL renvoie le nombre réellement inséré ou modifié.
            curseur.execute(requete, {"id_lot": id_lot, "origine": origine})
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


def lire_activites_annuelles(annee, identifiants=None):
    """Compter les activités en heure de Paris, y compris zéro pour les salariés du lot RH."""
    with ouvrir_connexion() as connexion, connexion.cursor() as curseur:
        if identifiants is None:
            curseur.execute("SELECT id_salarie FROM silver.salaries")
            identifiants = [ligne[0] for ligne in curseur.fetchall()]
        curseur.execute("""
            SELECT s.id, COUNT(a.id_activite), MIN((a.date_debut AT TIME ZONE 'Europe/Paris')::date)
            FROM unnest(%(ids)s::integer[]) AS s(id)
            LEFT JOIN silver.activites a ON a.id_salarie=s.id
                AND a.date_debut >= (make_date(%(annee)s,1,1)::timestamp AT TIME ZONE 'Europe/Paris')
                AND a.date_debut < (make_date(%(annee)s+1,1,1)::timestamp AT TIME ZONE 'Europe/Paris')
            GROUP BY s.id ORDER BY s.id
        """, {"annee": annee, "ids": identifiants})
        return pd.DataFrame(curseur.fetchall(), columns=["id_salarie", "nombre_activites", "premiere_activite"])


def lire_sources_annuelles(annee):
    """Retrouver les lots RH et sports utilisés pour l’année demandée."""
    with ouvrir_connexion() as connexion:
        ligne = connexion.execute(
            "SELECT id_lot_rh, id_lot_sports FROM gold.sources_annuelles WHERE annee=%s", (annee,)
        ).fetchone()
    if ligne is None:
        raise ValueError(f"Aucun lot de référence pour {annee}. Fournir les deux fichiers de cette année.")
    return dict(zip(("rh", "sports"), ligne))


def lire_trajets_annuels(annee):
    """Lire les justificatifs du bilan de cette année pour un recalcul historique."""
    with ouvrir_connexion() as connexion, connexion.cursor(row_factory=dict_row) as curseur:
        curseur.execute("""
            SELECT id_salarie, empreinte_entree, statut_api, seuil_m, distance_m
            FROM gold.primes_sportives WHERE annee=%s
        """, (annee,))
        return {ligne["id_salarie"]: ligne for ligne in curseur.fetchall()}


def publier_bilan(bilan, annee, lots, notifier=False):
    """Publier les deux avantages et leur provenance dans une même transaction."""
    ids = bilan["id_salarie"].astype(int).tolist()
    lignes = bilan.astype(object).where(bilan.notna(), None).to_dict(orient="records")
    with ouvrir_connexion() as connexion, connexion.cursor() as curseur:
        curseur.execute("""
            INSERT INTO gold.sources_annuelles (annee, id_lot_rh, id_lot_sports)
            VALUES (%s,%s,%s) ON CONFLICT (annee) DO UPDATE SET
                id_lot_rh=EXCLUDED.id_lot_rh, id_lot_sports=EXCLUDED.id_lot_sports
        """, (annee, lots["rh"], lots["sports"]))

        # Retirer uniquement les salariés qui ont disparu du lot RH de cette année.
        curseur.execute("DELETE FROM gold.jours_bien_etre WHERE annee=%s AND NOT (id_salarie=ANY(%s::int[]))", (annee, ids))
        curseur.execute("DELETE FROM gold.primes_sportives WHERE annee=%s AND NOT (id_salarie=ANY(%s::int[]))", (annee, ids))
        for fichier in ("upsert_primes.sql", "upsert_jours.sql"):
            requete = (RACINE_PROJET / "requetes" / fichier).read_text(encoding="utf-8")
            curseur.executemany(requete, lignes)

        # Le message devient disponible seulement si Gold est validé.
        if notifier:
            curseur.execute("""
                INSERT INTO public.slack_a_envoyer (id_activite, prenom, type, distance_m, date_debut, date_fin)
                SELECT a.id_activite, s.prenom, a.type, a.distance_m, a.date_debut, a.date_fin
                FROM silver.activites a JOIN silver.salaries s USING (id_salarie)
                WHERE a.origine_activite IN ('streamlit', 'import')
                  AND NOT EXISTS (SELECT 1 FROM public.slack_envoyes e WHERE e.id_activite=a.id_activite)
                ON CONFLICT DO NOTHING
            """)
