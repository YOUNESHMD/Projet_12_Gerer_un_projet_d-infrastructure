BEGIN;

CREATE SCHEMA IF NOT EXISTS gold;

-- Une ligne par salarié pour la restitution dans Power BI.
CREATE TABLE IF NOT EXISTS gold.primes_sportives (
    id_salarie INTEGER PRIMARY KEY
        REFERENCES silver.salaries(id_salarie),
    salaire_brut NUMERIC(12, 2) NOT NULL,
    statut_controle TEXT NOT NULL,

    -- NULL signifie que l'éligibilité reste à vérifier.
    prime_sportive NUMERIC(12, 2)
);

-- Conserver les résultats par salarié et par année.
CREATE TABLE IF NOT EXISTS gold.jours_bien_etre (
    id_salarie INTEGER REFERENCES silver.salaries(id_salarie),
    annee INTEGER NOT NULL,
    nombre_activites INTEGER NOT NULL,
    jours_bien_etre INTEGER NOT NULL,
    PRIMARY KEY (id_salarie, annee)
);

COMMIT;