"""Contrôler les trajets : lire Google, comparer au seuil, sauvegarder le statut."""

import hashlib
import json
import os
from pathlib import Path
from time import sleep

import pandas as pd
import requests
from dotenv import load_dotenv

from utils import database
from utils.parametres import MODES_GOOGLE_MAPS, PARAMETRES_METIER


def calculer_distance(adresse_domicile, moyen_deplacement):
    """Demander à Google la distance entre un domicile et l'entreprise."""

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    cle_api = os.getenv("GOOGLE_MAPS_API_KEY")
    if not cle_api:
        raise ValueError("Renseigne GOOGLE_MAPS_API_KEY dans .env.")

    mode = MODES_GOOGLE_MAPS.get(moyen_deplacement.strip())
    if mode is None:
        raise ValueError(f"Mode de déplacement inconnu : {moyen_deplacement}")

    # Un appel à Google. Une erreur HTTP est remontée au traitement principal.
    reponse = requests.post(
        "https://routes.googleapis.com/directions/v2:computeRoutes",
        headers={
            "X-Goog-Api-Key": cle_api,
            "X-Goog-FieldMask": "routes.distanceMeters,geocodingResults",
        },
        json={
            "origin": {"address": adresse_domicile},
            "destination": {"address": PARAMETRES_METIER["adresse_entreprise"]},
            "travelMode": mode,
            "regionCode": "FR",
        },
        timeout=20,
    )
    reponse.raise_for_status()
    contenu = reponse.json()
    resultat = {
        "mode_google": mode,
        "distance_m": None,
        "statut_api": "AUCUN_ITINERAIRE",
    }
    #verification de la validité de la distance
    routes = contenu.get("routes", [])
    if not routes:
        return resultat
    distance = routes[0].get("distanceMeters")
    if distance is None:
        resultat["statut_api"] = "DISTANCE_ABSENTE"
        return resultat
    if not isinstance(distance, int) or distance < 0:
        raise ValueError("La distance renvoyée est invalide.")

    # Une adresse reconnue partiellement doit être vérifiée.
    geocodage = contenu.get("geocodingResults", {})
    incertain = not geocodage
    for extremite in ("origin", "destination"):
        point = geocodage.get(extremite, {})
        if not point or point.get("partialMatch") or point.get("geocoderStatus", {}).get("code", 0) != 0:
            incertain = True

    resultat["distance_m"] = distance
    resultat["statut_api"] = "ADRESSE_A_VERIFIER" if incertain else "OK"
    return resultat


def controler_distance(moyen_deplacement, resultat_api):
    """Comparer la distance reçue au seuil du mode déclaré dans les données RH."""

    mode = moyen_deplacement.strip()
    if mode not in MODES_GOOGLE_MAPS:
        raise ValueError(f"Mode de déplacement inconnu : {mode}")

    # Determination des seuil {"Marche/running" = 15Km} et {"Vélo/Trottinette/Autres" = 25Km}
    seuils = {
        "Marche/running": PARAMETRES_METIER["distance_max_marche_running_m"],
        "Vélo/Trottinette/Autres": PARAMETRES_METIER["distance_max_velo_trottinette_autres_m"],
    }
    seuil = seuils.get(mode)
    controle = {**resultat_api, "seuil_m": seuil, "statut_controle": "A_VERIFIER"}
    distance = controle.get("distance_m")

    # Si le moyen de deplacement est autre que {"Marche/running"} et {"Vélo/Trottinette/Autres"}
    if seuil is None:
        controle["statut_controle"] = "MODE_NON_SPORTIF"
        return controle
    # controle de la distance du trajet domicile-entreprise n'est pas encore calculée
    if distance is None:
        controle["statut_controle"] = "EN_ATTENTE"
        return controle
    if (
        controle.get("statut_api") != "OK"
        or controle.get("mode_google") != MODES_GOOGLE_MAPS[mode]
        or distance is None
        or distance < 0
    ):
        return controle
    if distance <= seuil:
        controle["statut_controle"] = "COHERENT"
    return controle


def empreinte_trajet(adresse, mode_google, seuil_m):
    """Repérer un changement d'adresse, de mode ou de seuil pour ce contrôle."""

    # Garder ces champs pour préserver les empreintes déjà enregistrées.
    entrees = {
        "domicile": " ".join(str(adresse).casefold().split()),
        "entreprise": " ".join(PARAMETRES_METIER["adresse_entreprise"].casefold().split()),
        "mode_google": mode_google,
        "seuil_m": seuil_m,
        "version_controle": 1,
    }
    texte = json.dumps(entrees, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def seuil_du_mode(mode_google):
    """Donner la distance maximale pour les deux modes sportifs."""
    return {
        "WALK": PARAMETRES_METIER["distance_max_marche_running_m"],
        "BICYCLE": PARAMETRES_METIER["distance_max_velo_trottinette_autres_m"],
    }.get(mode_google)


def controler_tous_les_trajets(df_salaries, autoriser_appels=False):

    """Réutiliser les contrôles enregistrés et traiter les autres si autorisé."""
    
    if df_salaries.empty:
        raise ValueError("Aucun salarié à contrôler.")
    suivis = database.lire_controles_trajets()
    resultats = []
    appels = 0
    for salarie in df_salaries.itertuples(index=False):
        identifiant = int(salarie.id_salarie)
        mode = MODES_GOOGLE_MAPS[salarie.moyen_deplacement.strip()]
        seuil = seuil_du_mode(mode)
        empreinte = empreinte_trajet(salarie.adresse_domicile, mode, seuil)
        suivi = suivis.get(identifiant)

        meme_trajet = suivi is not None and suivi["empreinte_entree"] == empreinte
        if meme_trajet and (
            (seuil is None and suivi["statut_controle"] == "MODE_NON_SPORTIF")
            or (seuil is not None and suivi["distance_m"] is not None
                and suivi["statut_controle"] in ("COHERENT", "A_VERIFIER"))
        ):
            resultats.append({**suivi, "origine_resultat": "REUTILISE"})
            continue

        # Un mode non sportif ne donne pas droit à la prime, même sans distance.
        # Un trajet sportif modifié perd son ancienne distance et reste à contrôler.
        if not meme_trajet or suivi["statut_controle"] != "EN_ATTENTE" or seuil is None:
            suivi = database.enregistrer_controle_trajet({
                "id_salarie": identifiant, "empreinte_entree": empreinte,
                "mode_google": mode, "seuil_m": seuil,
                "statut_api": "NON_REQUIS" if seuil is None else "NON_APPELE",
                "statut_controle": "MODE_NON_SPORTIF" if seuil is None else "EN_ATTENTE",
                "date_controle": pd.Timestamp.now(tz="UTC").to_pydatetime() if seuil is None else None,
                "distance_m": suivi["distance_m"] if meme_trajet and seuil is None else None,
            })
        if seuil is None:
            resultats.append({**suivi, "origine_resultat": "NON_SPORTIF"})
            continue

        origine = "EN_ATTENTE"
        if autoriser_appels:
            try:

                # Espacer les demandes envoyées à Google.
                if appels > 0:
                    sleep(3)
                appels += 1
                api = calculer_distance(salarie.adresse_domicile, salarie.moyen_deplacement)
            except requests.RequestException as erreur:
                # Suspendre les appels suivants ; conserver les autres en attente.
                code = erreur.response.status_code if erreur.response is not None else "réseau"
                print(f"Appels Google suspendus ({code}).")
                autoriser_appels = False
            else:
                # 3. Contrôler et sauvegarder immédiatement ce résultat.
                controle = controler_distance(salarie.moyen_deplacement, api)
                suivi.update(
                    statut_api=controle["statut_api"],
                    statut_controle=controle["statut_controle"],
                    date_controle=pd.Timestamp.now(tz="UTC").to_pydatetime(),
                    distance_m=controle["distance_m"],
                )
                suivi = database.enregistrer_controle_trajet(suivi)
                origine = "NOUVEAU"

        suivis[identifiant] = suivi
        resultats.append({**suivi, "origine_resultat": origine})

    print("Appels Google effectués :", appels)
    return pd.DataFrame(resultats)



def controles_historiques(salaries, annee):
    """Réévaluer les distances de l’année. Une nouvelle adresse attend son propre justificatif."""
    historiques = database.lire_trajets_annuels(annee)
    resultats = []
    for salarie in salaries.itertuples(index=False):
        moyen = salarie.moyen_deplacement.strip()
        mode = MODES_GOOGLE_MAPS[moyen]
        seuil = seuil_du_mode(mode)
        ancien = historiques.get(int(salarie.id_salarie))
        api = dict(mode_google=mode, distance_m=None, statut_api="NON_APPELE")
        if ancien:
            # Comparer avec l’ancien seuil pour réutiliser la distance si seul le seuil change.
            empreinte = empreinte_trajet(salarie.adresse_domicile, mode, ancien["seuil_m"])
            if ancien["empreinte_entree"] == empreinte:
                api.update(distance_m=ancien["distance_m"], statut_api=ancien["statut_api"])
        controle = controler_distance(moyen, api)
        controle.update(id_salarie=int(salarie.id_salarie),
                        empreinte_entree=empreinte_trajet(salarie.adresse_domicile, mode, seuil))
        resultats.append(controle)
    return pd.DataFrame(resultats)
