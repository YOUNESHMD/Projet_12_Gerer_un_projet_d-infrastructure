# utils/data_processing.py


def preparer_salaries(df_donnees_rh, df_donnees_sportives):
    """Rapprocher les informations RH et les sports déclarés."""

    # Vérifier la présence des identifiants dans les deux sources.
    for donnees in (df_donnees_rh, df_donnees_sportives):
        if donnees["ID salarié"].isna().any():
            raise ValueError("Un identifiant salarié est manquant.")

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
        .str.strip()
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

    # Renvoyer le référentiel préparé.
    return df_salaries