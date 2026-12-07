# Règles des avantages : elles pourront évoluer sans modifier
# fonctions qui réalisent les calculs.
PARAMETRES_METIER = {
    "taux_prime_sportive": 0.05,
    # Hypothèse de valorisation du POC, en jours travaillés par an.
    "jours_travailles_annuels": 218,
    # Année des fichiers RH et sport utilisés par le cycle planifié.
    "annee_sources": 2026,
    "minimum_activites_annuelles": 15,
    "jours_bien_etre": 5,
    "distance_max_marche_running_m": 15_000,
    "distance_max_velo_trottinette_autres_m": 25_000,
    "adresse_entreprise": "1362 Av. des Platanes, 34970 Lattes",
}


# Simulation, distinctes des règles d'attribution.
PARAMETRES_SIMULATION = {
    # Référence fixe pour pouvoir reproduire le même historique.
    "date_reference": "2026-11-27",
    "nombre_mois": 12,

    # Initialiser le générateur aléatoire de façon reproductible.
    "graine": 42,

    #determination des activités en dessous du seuil minimal de 15 activités
    "activites_min_par_salarie": 5,
    "activites_max_par_salarie": 100,
}

# Correspondance avec les quatre libellés présents dans le fichier RH.
MODES_GOOGLE_MAPS = {
    "véhicule thermique/électrique": "DRIVE",
    "Vélo/Trottinette/Autres": "BICYCLE",
    "Transports en commun": "TRANSIT",
    "Marche/running": "WALK",
}