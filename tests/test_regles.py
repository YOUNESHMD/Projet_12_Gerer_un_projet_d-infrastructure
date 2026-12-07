"""Vérifier les seuils et les avantages avec des données fictives."""

from decimal import Decimal

import pytest

from utils.avantages import calculer_prime
from utils.trajets import controler_distance


@pytest.mark.parametrize("statut,distance,attendu", [
    ("COHERENT", 15000, Decimal("2000.00")),
    ("COHERENT", None, None),
    ("EN_ATTENTE", None, None),
    ("A_VERIFIER", 25001, None),
    ("MODE_NON_SPORTIF", None, Decimal("0.00")),
])
def test_prime(statut, distance, attendu):
    assert calculer_prime(40000, statut, distance, Decimal("0.05")) == attendu


@pytest.mark.parametrize("mode,distance,attendu", [
    ("Marche/running", 15000, "COHERENT"),
    ("Marche/running", 15001, "A_VERIFIER"),
    ("Vélo/Trottinette/Autres", 25000, "COHERENT"),
    ("Vélo/Trottinette/Autres", 25001, "A_VERIFIER"),
])
def test_distance(mode, distance, attendu):
    code = "WALK" if mode == "Marche/running" else "BICYCLE"
    resultat = {"mode_google": code, "distance_m": distance, "statut_api": "OK"}
    assert controler_distance(mode, resultat)["statut_controle"] == attendu
