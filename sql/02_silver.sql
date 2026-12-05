-- creation de la table salariés :
CREATE TABLE IF NOT EXISTS silver.salaries (

    -- Identifiant du salarié sert de clés primaire
    id_salarie INTEGER PRIMARY KEY,

    -- Informations personnelles et administratives.
    nom TEXT NOT NULL,
    prenom TEXT NOT NULL,
    date_naissance DATE NOT NULL,
    bu TEXT NOT NULL,
    date_embauche DATE NOT NULL,

    -- Données permettants les calculs de récompence
    salaire_brut NUMERIC(12, 2) NOT NULL CHECK (salaire_brut >= 0),

    type_contrat TEXT NOT NULL,
    nombre_jours_cp INTEGER NOT NULL CHECK (nombre_jours_cp >= 0),

    -- colonnes permettants de calculer le trajet 
    adresse_domicile TEXT NOT NULL,
    moyen_deplacement TEXT NOT NULL,

    -- le sport peut ne pas etre declaré 
    sport_declare TEXT 
);
