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

-- Activités préparées, identifiées par leur identifiant source.
CREATE TABLE IF NOT EXISTS silver.activites (
    id_activite TEXT PRIMARY KEY
        CHECK (BTRIM(id_activite) <> ''),

    id_salarie INTEGER NOT NULL
        REFERENCES silver.salaries(id_salarie),

    date_debut TIMESTAMPTZ NOT NULL,

    type TEXT NOT NULL
        CHECK (BTRIM(type) <> ''),

    -- Une distance absente reste NULL.
    distance_m NUMERIC(12, 2)
        CHECK (distance_m >= 0),

    date_fin TIMESTAMPTZ NOT NULL,

    commentaire TEXT,
    -- Métadonnée interne : les fichiers source gardent leurs sept champs.
    origine_activite TEXT NOT NULL DEFAULT 'historique',

    CHECK (date_fin > date_debut)
);

-- Dernier contrôle du trajet de chaque salarié.
CREATE TABLE IF NOT EXISTS silver.controles_trajets (
    id_salarie INTEGER PRIMARY KEY
        REFERENCES silver.salaries(id_salarie),

    empreinte_entree TEXT NOT NULL
        CHECK (LENGTH(empreinte_entree) = 64),

    mode_google TEXT NOT NULL,
    seuil_m INTEGER CHECK (seuil_m >= 0),
    statut_api TEXT NOT NULL,
    -- Distance routière Google selon le mode déclaré ; NULL si indisponible.
    distance_m INTEGER CHECK (distance_m >= 0),

    statut_controle TEXT NOT NULL CHECK (
        statut_controle IN (
            'COHERENT',
            'A_VERIFIER',
            'MODE_NON_SPORTIF',
            'EN_ATTENTE'
        )
    ),

    date_controle TIMESTAMPTZ,

    CHECK (
        statut_controle = 'EN_ATTENTE'
        OR date_controle IS NOT NULL
    )
);
