"""Préparer les sources RH et sportives du POC."""

import pandas as pd


def preparer_salaries(df_donnees_rh, df_donnees_sportives):
    """Rapprocher les informations RH et les sports déclarés."""

    # Refuser un lot incomplet avant de publier les avantages.
    for tableau in (df_donnees_rh, df_donnees_sportives):
        if "ID salarié" not in tableau or tableau["ID salarié"].replace("", None).isna().any():
            raise ValueError("Un identifiant salarié est manquant.")
        if tableau["ID salarié"].duplicated().any():
            raise ValueError("Un identifiant salarié apparaît plusieurs fois dans le fichier.")

    # Conserver tous les salariés RH et ajouter leur sport déclaré.
    # La validation bloque la jointure si un identifiant est dupliqué.
    df_salaries = df_donnees_rh.merge(
        df_donnees_sportives,
        on="ID salarié",
        how="left",
        validate="one_to_one",
    )

    # Nettoyer les libellés et convertir les cellules vides en valeurs manquantes.
    df_salaries["Pratique d'un sport"] = (
        df_salaries["Pratique d'un sport"]
        .astype("string").str.strip()
        .replace({"": None, "Runing": "Running"})
    )

    # Donner aux colonnes des noms simples et stables pour PostgreSQL
    df_salaries = df_salaries.rename(
        columns={
            "ID salarié": "id_salarie",
            "Nom": "nom",
            "Prénom": "prenom",
            "Date de naissance": "date_naissance",
            "BU": "bu",
            "Date d'embauche": "date_embauche",
            "Salaire brut": "salaire_brut",
            "Type de contrat": "type_contrat",
            "Nombre de jours de CP": "nombre_jours_cp",
            "Adresse du domicile": "adresse_domicile",
            "Moyen de déplacement": "moyen_deplacement",
            "Pratique d'un sport": "sport_declare",
        },
        errors="raise",
    )

    obligatoires = df_salaries.drop(columns="sport_declare")
    if obligatoires.replace(r"^\s*$", None, regex=True).isna().any().any():
        raise ValueError("Une information RH obligatoire est manquante.")
    df_salaries["salaire_brut"] = pd.to_numeric(df_salaries["salaire_brut"], errors="raise")
    if not df_salaries["salaire_brut"].between(0, 9_999_999_999.99).all():
        raise ValueError("Salaire brut invalide dans le fichier RH.")
    # Renvoyer le référentiel préparé.
    return df_salaries