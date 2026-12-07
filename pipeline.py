"""Charger le POC et publier les avantages d’une année après validation des activités."""

import argparse
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from time import perf_counter

import pandas as pd

from utils import bronze, database, data_processing, simulation, trajets
from utils.avantages import preparer_bilan
from utils.monitoring import enregistrer_controles, suivre_execution
from utils.parametres import PARAMETRES_METIER
from utils.qualite import verifier_qualite


def archiver_lot(chemin, source, suivi):
    """Archiver le fichier et compter séparément les lignes lues et nouvellement stockées."""
    fichier = Path(chemin).resolve()
    if not fichier.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {fichier}")
    lot = bronze.enregistrer_lot_bronze(bronze.archiver_source(fichier, source))
    suivi["lues"] += lot["nombre_lignes"]
    suivi["bronze"] += lot["lignes_inserees"]
    print(f"Bronze {source} : {lot['lignes_inserees']} nouvelle(s) ligne(s)", flush=True)
    return lot["id_lot"]


def charger_activites(salaries, chemin_activites, suivi):
    """Réutiliser l’historique initial et intégrer les déclarations supplémentaires."""
    historique, cree = simulation.obtenir_fichier_historique(salaries)
    print("Historique initial :", "créé" if cree else "réutilisé", flush=True)
    saisie = Path(__file__).resolve().parent / "data" / "saisie"
    source = Path(chemin_activites).resolve() if chemin_activites is not None else saisie
    if chemin_activites is not None and not source.exists():
        raise FileNotFoundError(f"Source d’activités introuvable : {source}")
    fichiers = [source] if source.is_file() else sorted(source.glob("*.json"))
    print("Déclarations supplémentaires :", len(fichiers), "fichier(s)", flush=True)
    lots = [(historique, "historique")]
    for fichier in fichiers:
        origine = "streamlit" if fichier.parent == saisie else "import"
        lots.append((fichier, origine))
    for fichier, origine in lots:
        id_lot = archiver_lot(fichier, "activites", suivi)
        nombre = database.charger_activites(id_lot, origine, suivi["id"])
        suivi["silver"] += nombre
        print(f"Silver activités : {nombre} insertion(s) ou modification(s)", flush=True)


def executer_pipeline(chemin_rh, chemin_sports, annee, chemin_activites=None, appels_google=False,
                      *, rejouer=False, taux_prime=None):
    """Traiter les sources courantes ou recalculer le bilan d’une année archivée."""
    depart = perf_counter()
    taux = Decimal(str(PARAMETRES_METIER["taux_prime_sportive"] if taux_prime is None else taux_prime))
    if not taux.is_finite() or not 0 <= taux <= 1 or taux != taux.quantize(Decimal("0.000001")):
        raise ValueError("Le taux doit être compris entre 0 et 1, avec six décimales au maximum.")
    if not 1 <= annee < 9999:
        raise ValueError("Année invalide.")
    if not rejouer and annee != PARAMETRES_METIER["annee_sources"]:
        raise ValueError("Pour une autre année, utiliser --rejouer avec les archives de cette période.")
    if rejouer and (appels_google or chemin_activites is not None):
        raise ValueError("Le rejeu utilise les activités Silver et les justificatifs de trajet de l’année.")
    if (chemin_rh is None) != (chemin_sports is None) or (chemin_rh is None and not rejouer):
        raise ValueError("Fournir ensemble les fichiers --rh et --sports de la période.")

    with suivre_execution(annee) as suivi:
        if appels_google and not os.getenv("GOOGLE_MAPS_API_KEY", "").strip():
            raise ValueError("Renseigner GOOGLE_MAPS_API_KEY pour utiliser --appels-google.")

        # 1. Relire les deux lots de l’année ou archiver les fichiers explicitement fournis.
        suivi["etape"] = "Sources RH et sports"
        if chemin_rh is None:
            lots = database.lire_sources_annuelles(annee)
        else:
            lots = {"rh": archiver_lot(chemin_rh, "rh", suivi),
                    "sports": archiver_lot(chemin_sports, "sports", suivi)}
        rh = bronze.lire_lot_bronze("rh", lots["rh"])
        sports = bronze.lire_lot_bronze("sports", lots["sports"])
        if chemin_rh is None:
            suivi["lues"] += len(rh) + len(sports)
        salaries = data_processing.preparer_salaries(rh, sports)
        if salaries.empty:
            raise ValueError("Le fichier RH ne contient aucun salarié.")

        # 2. Seul le cycle courant modifie Silver et lit les déclarations du formulaire.
        if not rejouer:
            suivi["etape"] = "Chargement Silver"
            nombre = database.charger_salaries(salaries)
            suivi["silver"] += nombre
            print(f"Silver salariés : {nombre} insertion(s) ou modification(s)", flush=True)
            charger_activites(salaries[["id_salarie", "date_embauche", "sport_declare"]], chemin_activites, suivi)

        # 3. Valider Silver avant tout calcul Gold et avant l’envoi des notifications.
        suivi["etape"] = "Contrôles qualité"
        salaries = salaries.copy()
        salaries["date_embauche"] = pd.to_datetime(salaries["date_embauche"], errors="raise").dt.date
        salaries = salaries.loc[salaries["date_embauche"] <= date(annee, 12, 31)]
        if salaries.empty:
            raise ValueError(f"Aucun salarié du lot RH en poste en {annee}.")
        identifiants = salaries.id_salarie.astype(int).tolist()
        if rejouer:
            verifier_qualite(suivi["id"], annee, identifiants)
        else:
            verifier_qualite(suivi["id"])
        activites = database.lire_activites_annuelles(annee, identifiants)
        dates = salaries[["id_salarie", "date_embauche"]].merge(activites, on="id_salarie")
        avec_activite = dates.dropna(subset=["premiere_activite"])
        incoherents = int((avec_activite.premiere_activite < avec_activite.date_embauche).sum())
        enregistrer_controles(suivi["id"], len(salaries), {"salariés avec activité avant embauche du lot RH": incoherents})
        if incoherents:
            raise ValueError("Une activité précède l’embauche indiquée par le lot RH de cette année.")

        # 4. En rejeu, prendre uniquement les distances justifiées pour l’année demandée.
        suivi["etape"] = "Trajets"
        if rejouer:
            controles = trajets.controles_historiques(salaries, annee)
        else:
            controles = trajets.controler_tous_les_trajets(salaries, autoriser_appels=appels_google)
            print("Trajets :", controles.origine_resultat.value_counts().to_dict(), flush=True)

        # 5. Publier ensemble primes, jours et références des sources.
        suivi["etape"] = "Publication Gold"
        bilan = preparer_bilan(salaries, controles, activites, annee, taux)
        database.publier_bilan(bilan, annee, lots, notifier=not rejouer)
        print(f"Gold {annee} : {len(bilan)} salarié(s), taux de prime {taux:.2%}", flush=True)
        print("Salariés éligibles aux jours :", int((bilan.jours_bien_etre > 0).sum()), flush=True)
        print("Jours accordés :", int(bilan.jours_bien_etre.sum()), flush=True)
    print(f"Pipeline terminé en {perf_counter() - depart:.1f} seconde(s)", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rh", type=Path, help="Fichier Excel RH de l’année")
    parser.add_argument("--sports", type=Path, help="Fichier Excel des sports déclarés de l’année")
    parser.add_argument("--annee", type=int, default=PARAMETRES_METIER["annee_sources"])
    parser.add_argument("--activites", type=Path, help="JSON ou dossier facultatif, par défaut data/saisie")
    parser.add_argument("--appels-google", action="store_true", help="Compléter les distances absentes")
    parser.add_argument("--rejouer", action="store_true", help="Utiliser les archives de la période")
    parser.add_argument("--taux-prime", type=Decimal, help="Taux appliqué à ce seul calcul, par exemple 0.07")
    options = parser.parse_args()
    executer_pipeline(options.rh, options.sports, options.annee, options.activites, options.appels_google,
                      rejouer=options.rejouer, taux_prime=options.taux_prime)
