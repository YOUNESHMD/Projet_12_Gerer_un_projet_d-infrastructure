"""Appliquer les règles de prime et de jours bien-être aux salariés de la période."""

from decimal import Decimal, ROUND_HALF_UP

import pandas as pd

from utils.parametres import PARAMETRES_METIER


def calculer_prime(salaire, statut, distance, taux):
    """Calculer en euros, avec un arrondi au centime par salarié."""
    
    if statut == "MODE_NON_SPORTIF":
        return Decimal("0.00")
    if statut == "COHERENT" and pd.notna(distance):
        return (Decimal(str(salaire)) * taux).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return None


def preparer_bilan(salaries, controles, activites, annee, taux):
    """Réunir le salaire, le contrôle de trajet et les activités d’une même année."""

    bilan = salaries[["id_salarie", "salaire_brut", "bu", "sport_declare", "moyen_deplacement"]].merge(
        controles, on="id_salarie", validate="one_to_one", how="left"
    ).merge(activites, on="id_salarie", validate="one_to_one")

    bilan["statut_controle"] = bilan["statut_controle"].fillna("EN_ATTENTE")
    # activités sans distances
    sans_distance = bilan["distance_m"].isna() & bilan["statut_controle"].eq("COHERENT")
    bilan.loc[sans_distance, "statut_controle"] = "EN_ATTENTE"
    bilan["annee"] = annee
    bilan["taux_prime"] = taux
    bilan["prime_sportive"] = [calculer_prime(l.salaire_brut, l.statut_controle, l.distance_m, taux)
                               for l in bilan.itertuples()]
    bilan["jours_bien_etre"] = 0
    eligibles = bilan["nombre_activites"] >= PARAMETRES_METIER["minimum_activites_annuelles"]
    bilan.loc[eligibles, "jours_bien_etre"] = PARAMETRES_METIER["jours_bien_etre"]
    bilan["jours_travailles_annuels"] = PARAMETRES_METIER["jours_travailles_annuels"]
    return bilan
