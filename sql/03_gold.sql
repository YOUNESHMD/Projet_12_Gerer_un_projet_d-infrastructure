-- Retrouver les fichiers qui ont servi au dernier calcul réussi de chaque année.
CREATE TABLE IF NOT EXISTS gold.sources_annuelles (
    annee INTEGER PRIMARY KEY,
    id_lot_rh BIGINT NOT NULL REFERENCES bronze.lots_ingestion,
    id_lot_sports BIGINT NOT NULL REFERENCES bronze.lots_ingestion
);

-- Figer les données du calcul. Une modification de Silver ne change pas le bilan publié.
CREATE TABLE IF NOT EXISTS gold.primes_sportives (
    id_salarie INTEGER NOT NULL,
    annee INTEGER NOT NULL,
    salaire_brut NUMERIC(12,2) NOT NULL,
    taux_prime NUMERIC(7,6) CHECK (taux_prime BETWEEN 0 AND 1),
    statut_controle TEXT NOT NULL,
    prime_sportive NUMERIC(12,2),
    bu TEXT, sport_declare TEXT, moyen_deplacement TEXT,
    empreinte_entree TEXT, statut_api TEXT, seuil_m INTEGER, distance_m INTEGER,
    date_calcul TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_salarie, annee)
);

CREATE TABLE IF NOT EXISTS gold.jours_bien_etre (
    id_salarie INTEGER NOT NULL,
    annee INTEGER NOT NULL,
    nombre_activites INTEGER NOT NULL,
    jours_bien_etre INTEGER NOT NULL,
    jours_travailles_annuels INTEGER CHECK (jours_travailles_annuels > 0),
    PRIMARY KEY (id_salarie, annee)
);
