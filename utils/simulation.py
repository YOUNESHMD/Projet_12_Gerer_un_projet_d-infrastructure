import random
import pandas as pd
from pathlib import Path

from utils.parametres import PARAMETRES_SIMULATION


def simuler_distance(type_activite, duree_minutes, generateur):
    """Produire une distance simple et cohérente avec la durée."""

    # Les multiplicateurs représentent des mètres par minute.
    if type_activite == "Course à pied":
        return duree_minutes * generateur.randint(100, 180)

    if type_activite == "Randonnée":
        return duree_minutes * generateur.randint(40, 80)

    if type_activite == "Natation":
        return duree_minutes * generateur.randint(20, 40)

    if type_activite == "Équitation":
        return duree_minutes * generateur.randint(70, 150)

    if type_activite in ("Voile", "Triathlon"):
        return duree_minutes * generateur.randint(200, 300)

    # Pour les autres sports présents dans notre fichier,
    # nous conservons uniquement les horaires de la séance.
    return None


def simuler_historique(df_salaries):
    """Créer un historique sportif basé sur la date de reference : 2026-11-27 ."""

    parametres = PARAMETRES_SIMULATION

    # La date de référence (date_reference": "2026-11-27") est exclue de la période générée. 
    fin_periode = pd.Timestamp(
        parametres["date_reference"]
    ).normalize()

    # OFFSET de moins de 12 mois :
    debut_periode = fin_periode - pd.DateOffset(
        months=parametres["nombre_mois"]
    )

    # Calcul du nombre exact de jours dans la période.
    jours_periode = (fin_periode - debut_periode).days

    if jours_periode <= 0:
        raise ValueError("La période de simulation doit être positive.")

    # Utiliser les salariés dont le sport est renseigné.
    salaries = (
        df_salaries
        .dropna(subset=["sport_declare"])
        .sort_values("id_salarie")
        .copy()
    )

    # Check de la presence et l'unisité des id salariés
    if (
        salaries["id_salarie"].isna().any()
        or salaries["id_salarie"].duplicated().any()
    ):
        raise ValueError("Les identifiants salariés doivent être uniques et renseignés.")

    # formater la date d'embauche des salariés
    salaries["date_embauche"] = pd.to_datetime(
        salaries["date_embauche"], errors="raise"
    )

    # Verifier qu'aucune date d'embauche n'est manquante 
    if salaries["date_embauche"].isna().any():
        raise ValueError("Une date d'embauche est manquante.")

    activites = []

    # parcourir le Dataframe ligne par ligne 
    for salarie in salaries.itertuples(index=False):
        id_salarie = int(salarie.id_salarie)
        sport = str(salarie.sport_declare).strip()

        if not sport:
            continue

        type_activite = (
            "Course à pied" if sport == "Running" else sport
        )

        # Creation du générateur random par salarié ajout de la graine et id_salarie pour
        # évite qu'un nouveau salarié change la simulation de tous les autres.
        generateur = random.Random(
            parametres["graine"] + id_salarie
        )

        # Ne jamais créer d'activité avant l'embauche.
        debut_salarie = max(
            debut_periode,
            salarie.date_embauche.normalize(),
        )

        jours_disponibles = (fin_periode - debut_salarie).days

        if jours_disponibles <= 0:
            continue

        # Nombre d’activités prévu pour une période complète de 12 mois pour le salarié.
        cible = generateur.randint(
            parametres["activites_min_par_salarie"],
            parametres["activites_max_par_salarie"],
        )

        # Ajuster la cible d'activités à la durée de présence du salarié.
        # Limiter le total au nombre de jours disponibles. 
        nombre_activites = min(
            jours_disponibles,
            # nombre proportionnel à sa présence du salarié :
            round(cible * jours_disponibles / jours_periode),
        )

        # Choisir au hasard des activités du salarié puis les classer dans l'ordre chronologique .
        jours = sorted(
            generateur.sample(
                range(jours_disponibles),
                nombre_activites,
            )
        )

        #determination des heure des activités en semaine de 18h à 20h et week end de 9h à 18h
        for numero, decalage in enumerate(jours, start=1):
            jour = debut_salarie + pd.Timedelta(days=decalage)

            # Hypothèse : activités après le travail en semaine.
            if jour.weekday() < 5:
                heure = generateur.randint(18, 20)
            else:
                heure = generateur.randint(9, 18)

            # Debut d'activité 
            debut = (
                jour
                + pd.Timedelta(
                    hours=heure,
                    minutes=generateur.randint(0, 59),
                )
            ).tz_localize("Europe/Paris")

            # durée de l'activité de 30 min à 120 min
            duree_minutes = generateur.randint(30, 120)

            # fin de l'activité heure de debut + durée de l'activité
            fin = debut + pd.Timedelta(minutes=duree_minutes)

            # Construire uniquement les sept champs demandés.
            activites.append({
                "id_activite": (
                    f"sim-{fin_periode:%Y%m%d}-"
                    f"{parametres['graine']}-{id_salarie}-{numero:03d}"
                ),
                "id_salarie": id_salarie,
                "date_debut": debut,
                "type": type_activite,
                "distance_m": simuler_distance(
                    type_activite, duree_minutes, generateur
                ),
                "date_fin": fin,
                "commentaire": generateur.choice([
                    None,
                    "Bonne séance !",
                    "Reprise du sport :)",
                ]),
            })

    colonnes = [
        "id_activite", "id_salarie", "date_debut", "type",
        "distance_m", "date_fin", "commentaire",
    ]

    resultat = pd.DataFrame(activites, columns=colonnes)

    # Conserver des mètres entiers tout en acceptant les valeurs absentes.
    resultat["distance_m"] = resultat["distance_m"].astype("Int64")

    return resultat.sort_values(
        ["date_debut", "id_activite"],
        ignore_index=True,
    )

def obtenir_fichier_historique(df_salaries):
    """Créer le fichier initial une fois en local, puis réutiliser ce fichier."""

    racine_projet = Path(__file__).resolve().parents[1]

    chemin = (
        racine_projet
        / "data"
        / "simulation"
        / "historique_initial.json"
    )

    # Réutiliser l'historique existant, même si les données RH évoluent.
    if chemin.exists():
        return chemin, False

    # Générer l'historique uniquement lors de sa création initiale.
    historique = simuler_historique(df_salaries)

    if historique.empty:
        raise ValueError(
            "Aucune activité générée : vérifier les données RH et sportives."
        )

    # Conserver les sept champs, les dates ISO et les valeurs absentes.
    contenu = historique.to_json(
        orient="records",
        date_format="iso",
        date_unit="s",
        force_ascii=False,
        indent=2,
    )

    chemin.parent.mkdir(parents=True, exist_ok=True)

    # Création du fichier et interdir l'écrasement d'un fichier existant.
    with chemin.open("x", encoding="utf-8", newline="\n") as fichier:
        fichier.write(contenu)

    return chemin, True