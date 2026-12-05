BEGIN;

-- Créer le schéma Bronze si nécessaire.
CREATE SCHEMA IF NOT EXISTS bronze;

-- Un lot correspond à une version d'un fichier source.
CREATE TABLE IF NOT EXISTS bronze.lots_ingestion (
    id_lot BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL,
    nom_fichier TEXT NOT NULL,
    empreinte_sha256 TEXT NOT NULL,
    chemin_archive TEXT NOT NULL,
    date_ingestion TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    nombre_lignes INTEGER NOT NULL CHECK (nombre_lignes >= 0),

    -- Une même version de fichier ne peut avoir deux lots.
    CONSTRAINT uq_lot_source_empreinte
        UNIQUE (source, empreinte_sha256)
);

-- Conserver séparément les lignes RH reçues.
CREATE TABLE IF NOT EXISTS bronze.rh_brut (
    id_lot BIGINT NOT NULL
        REFERENCES bronze.lots_ingestion(id_lot),
    numero_ligne INTEGER NOT NULL CHECK (numero_ligne > 0),
    donnees JSONB NOT NULL,

    -- Identifier chaque ligne dans sa version de fichier.
    PRIMARY KEY (id_lot, numero_ligne)
);

-- Conserver séparément les pratiques sportives reçues.
CREATE TABLE IF NOT EXISTS bronze.sports_bruts (
    id_lot BIGINT NOT NULL
        REFERENCES bronze.lots_ingestion(id_lot),
    numero_ligne INTEGER NOT NULL CHECK (numero_ligne > 0),
    donnees JSONB NOT NULL,

    -- Identifier chaque ligne dans sa version de fichier.
    PRIMARY KEY (id_lot, numero_ligne)
);

-- Conserver les déclarations d’activités reçues.
CREATE TABLE IF NOT EXISTS bronze.activites_bruts (
    id_lot BIGINT NOT NULL
        REFERENCES bronze.lots_ingestion(id_lot),
    numero_ligne INTEGER NOT NULL CHECK (numero_ligne > 0),
    donnees JSONB NOT NULL,

    -- Identifier chaque ligne dans sa version de fichier.
    PRIMARY KEY (id_lot, numero_ligne)
);

COMMIT;