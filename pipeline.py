"""Exécuter le POC depuis PowerShell ou, ensuite, depuis Kestra."""

import argparse
from datetime import date
from pathlib import Path
from time import perf_counter

from utils import bronze, database, data_processing, simulation, trajets
from utils.parametres import PARAMETRES_METIER


def executer_pipeline(chemin_rh, chemin_sports, annee, chemin_activites=None, appels_google=False):
    """Collecter les fichiers, charger Silver, puis actualiser Gold."""
    debut = perf_counter()

    # Vérifier les chemins avant de commencer les écritures.
    chemin_rh = Path(chemin_rh).resolve()
    chemin_sports = Path(chemin_sports).resolve()
    fichiers = [chemin_rh, chemin_sports]
    if chemin_activites is not None:
        chemin_activites = Path(chemin_activites).resolve()
        if not chemin_activites.exists():
            raise FileNotFoundError(f"Source d’activités introuvable : {chemin_activites}")
    for fichier in fichiers:
        if not fichier.is_file():
            raise FileNotFoundError(f"Fichier introuvable : {fichier}")

    # 1. Archiver les deux sources et retrouver leur lot Bronze.
    lots = {}
    for source, chemin in (("rh", chemin_rh), ("sports", chemin_sports)):
        metadata = bronze.archiver_source(chemin, source)
        lot = bronze.enregistrer_lot_bronze(metadata)
        lots[source] = lot["id_lot"]
        print(f"Bronze {source} : {lot['lignes_inserees']} nouvelle(s) ligne(s)", flush=True)

    # 2. Relire les lots archivés et rapprocher les informations RH et sportives.
    rh = bronze.lire_lot_bronze("rh", lots["rh"])
    sports = bronze.lire_lot_bronze("sports", lots["sports"])
    salaries = data_processing.preparer_salaries(rh, sports)
    if salaries.empty:
        raise ValueError("Aucun salarié préparé : traitement arrêté avant Gold.")
    nombre = database.charger_salaries(salaries)
    print(f"Silver salariés : {nombre} insertion(s) ou modification(s)", flush=True)

    # 3. Réutiliser le JSON initial ; ne le simuler que s'il n'existe pas encore.
    reference = database.lire_salaries_pour_simulation()
    historique, cree = simulation.obtenir_fichier_historique(reference)
    print("Historique initial :", "créé" if cree else "réutilisé", flush=True)
    fichiers_activites = [historique]
    # Sans option, récupérer automatiquement les déclarations du formulaire.
    source_activites = chemin_activites or Path(__file__).resolve().parent / "data" / "saisie"
    if source_activites.is_dir():
        fichiers_activites.extend(sorted(source_activites.glob("*.json")))
    elif chemin_activites is not None:
        fichiers_activites.append(source_activites)
    print(f"Déclarations supplémentaires : {len(fichiers_activites) - 1} fichier(s)", flush=True)

    # Rejouer aussi un lot existant : cela permet de reprendre après un échec Silver.
    for fichier in fichiers_activites:
        metadata = bronze.archiver_source(fichier, "activites")
        lot = bronze.enregistrer_lot_bronze(metadata)
        nombre = database.charger_activites(lot["id_lot"])
        print(f"Silver activités : {nombre} insertion(s) ou modification(s)", flush=True)

    # 4. Réutiliser les contrôles, puis appeler Google seulement si demandé.
    entrees = database.lire_salaries_pour_trajets()
    controles = trajets.controler_tous_les_trajets(entrees, autoriser_appels=appels_google)
    print("Trajets :", controles["origine_resultat"].value_counts().to_dict(), flush=True)

    # 5. Refaire le calcul des primes avec le taux centralisé dans parametres.py.
    primes = salaries[["id_salarie", "salaire_brut"]].merge(
        controles[["id_salarie", "statut_controle"]],
        on="id_salarie", how="left", validate="one_to_one",
    )
    coherents = primes["statut_controle"] == "COHERENT"
    primes["prime_sportive"] = (
        primes["salaire_brut"] * PARAMETRES_METIER["taux_prime_sportive"]
    ).round(2).where(coherents)
    primes.loc[primes["statut_controle"] == "MODE_NON_SPORTIF", "prime_sportive"] = 0
    nombre = database.charger_primes_sportives(primes)
    print(f"Gold primes : {nombre} salarié(s) chargé(s)", flush=True)

    # 6. Calculer les jours pour l'année civile demandée, puis les enregistrer.
    jours = database.lire_activites_annuelles(annee)
    jours["annee"] = annee
    jours["jours_bien_etre"] = 0
    eligibles = jours["nombre_activites"] >= PARAMETRES_METIER["minimum_activites_annuelles"]
    jours.loc[eligibles, "jours_bien_etre"] = PARAMETRES_METIER["jours_bien_etre"]
    nombre = database.charger_jours_bien_etre(jours)
    print(f"Gold bien-être : {nombre} salarié(s) chargé(s) pour {annee}", flush=True)
    print("Salariés éligibles :", int(eligibles.sum()), flush=True)
    print("Jours accordés :", int(jours["jours_bien_etre"].sum()), flush=True)
    print(f"Pipeline terminé en {perf_counter() - debut:.1f} seconde(s)", flush=True)


if __name__ == "__main__":
    # argparse transforme les options de la commande en paramètres Python.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rh", required=True, type=Path, help="Fichier Excel RH")
    parser.add_argument("--sports", required=True, type=Path, help="Fichier Excel des sports déclarés")
    parser.add_argument("--annee", type=int, default=date.today().year, help="Année civile des jours bien-être")
    parser.add_argument("--activites", type=Path, help="JSON ou dossier facultatif ; par défaut : data/saisie")
    parser.add_argument("--appels-google", action="store_true", help="Compléter les distances absentes via Google Maps")
    options = parser.parse_args()
    executer_pipeline(options.rh, options.sports, options.annee, options.activites, options.appels_google)
