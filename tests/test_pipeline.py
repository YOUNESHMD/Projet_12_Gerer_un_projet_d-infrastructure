"""Tester le bilan calculé par le pipeline avec un salarié fictif."""

from decimal import Decimal

import pandas as pd

from utils.avantages import preparer_bilan


def test_prime_et_jours_bien_etre():
    # Un salarié fictif gagne 40 000 € par an.
    salaries = pd.DataFrame([{
        "id_salarie": 1,
        "salaire_brut": 40000,
        "bu": "Support",
        "sport_declare": "Course à pied",
        "moyen_deplacement": "Marche/running",
    }])
    # Son trajet de 1 200 mètres a été vérifié.
    trajets = pd.DataFrame([{
        "id_salarie": 1,
        "statut_controle": "COHERENT",
        "distance_m": 1200,
    }])
    # Il a effectué 14 activités sportives pendant l'année.
    activites = pd.DataFrame([{"id_salarie": 1, "nombre_activites": 14}])

    # Le résultat attendu est une prime de 2 000 € et aucun jour bien-être.
    bilan = preparer_bilan(salaries, trajets, activites, 2026, Decimal("0.05"))
    assert bilan.loc[0, "prime_sportive"] == Decimal("2000.00")
    assert bilan.loc[0, "jours_bien_etre"] == 0

    # Avec une activité de plus, il atteint le seuil de 15 activités.
    activites.loc[0, "nombre_activites"] = 15
    bilan = preparer_bilan(salaries, trajets, activites, 2026, Decimal("0.05"))
    assert bilan.loc[0, "jours_bien_etre"] == 5


def test_prime_si_distance_inconnue():
    # Ce salarié a déclaré un trajet sportif, mais sa distance est inconnue.
    salaries = pd.DataFrame([{
        "id_salarie": 2,
        "salaire_brut": 40000,
        "bu": "Support",
        "sport_declare": None,
        "moyen_deplacement": "Marche/running",
    }])
    trajets = pd.DataFrame([{
        "id_salarie": 2,
        "statut_controle": "EN_ATTENTE",
        "distance_m": None,
    }])
    activites = pd.DataFrame([{"id_salarie": 2, "nombre_activites": 0}])

    bilan = preparer_bilan(salaries, trajets, activites, 2026, Decimal("0.05"))
    # Une prime inconnue reste vide, car le trajet doit encore être vérifié.
    assert bilan.loc[0, "prime_sportive"] is None
    assert bilan.loc[0, "jours_bien_etre"] == 0
