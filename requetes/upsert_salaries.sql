-- Insérer les informations transmises par Python.
INSERT INTO silver.salaries AS actuel (
    id_salarie, nom, prenom, date_naissance, bu, date_embauche,
    salaire_brut, type_contrat, nombre_jours_cp,
    adresse_domicile, moyen_deplacement, sport_declare
)
VALUES (
    %(id_salarie)s, %(nom)s, %(prenom)s, %(date_naissance)s,
    %(bu)s, %(date_embauche)s, %(salaire_brut)s, %(type_contrat)s,
    %(nombre_jours_cp)s, %(adresse_domicile)s,
    %(moyen_deplacement)s, %(sport_declare)s
)

-- Mettre à jour le salarié si son identifiant existe déjà.
ON CONFLICT (id_salarie) DO UPDATE SET
    nom = EXCLUDED.nom,
    prenom = EXCLUDED.prenom,
    date_naissance = EXCLUDED.date_naissance,
    bu = EXCLUDED.bu,
    date_embauche = EXCLUDED.date_embauche,
    salaire_brut = EXCLUDED.salaire_brut,
    type_contrat = EXCLUDED.type_contrat,
    nombre_jours_cp = EXCLUDED.nombre_jours_cp,
    adresse_domicile = EXCLUDED.adresse_domicile,
    moyen_deplacement = EXCLUDED.moyen_deplacement,
    sport_declare = EXCLUDED.sport_declare

-- Effectuer la mise à jour seulement si la ligne est différente.
WHERE ROW(actuel.*) IS DISTINCT FROM ROW(EXCLUDED.*);