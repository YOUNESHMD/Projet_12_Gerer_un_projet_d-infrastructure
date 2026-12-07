CREATE SCHEMA IF NOT EXISTS monitoring;

-- Une ligne par passage du pipeline, y compris lors d’une relance Kestra.
CREATE TABLE IF NOT EXISTS monitoring.executions (
    id_execution UUID PRIMARY KEY,
    execution_kestra TEXT,
    annee INTEGER NOT NULL,
    date_debut TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    date_fin TIMESTAMPTZ,
    statut TEXT NOT NULL DEFAULT 'EN_COURS',
    lignes_lues BIGINT NOT NULL DEFAULT 0,
    lignes_bronze BIGINT NOT NULL DEFAULT 0,
    lignes_silver BIGINT NOT NULL DEFAULT 0,
    etape TEXT, message_erreur TEXT
);

-- Les contrôles sont validés meme si le les transaction ne se sont pas realisé
CREATE TABLE IF NOT EXISTS monitoring.controles_qualite (
    id_controle BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_execution UUID NOT NULL REFERENCES monitoring.executions,
    date_controle TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    id_lot BIGINT, nom_controle TEXT NOT NULL, lignes_controlees BIGINT NOT NULL,
    nombre_anomalies BIGINT NOT NULL, statut TEXT NOT NULL
);

-- Une ligne par lot d’activités contrôlé. Une même ligne peut enfreindre plusieurs règles.
CREATE OR REPLACE VIEW monitoring.v_qualite_lots AS
SELECT id_execution, id_lot, lignes_controlees, nombre_anomalies AS lignes_en_anomalie,
    ROUND(100.0 * nombre_anomalies / NULLIF(lignes_controlees, 0), 2) AS taux_anomalies_pct,
    CASE WHEN nombre_anomalies > 0 THEN lignes_controlees ELSE 0 END AS lignes_du_lot_refusees
FROM monitoring.controles_qualite WHERE nom_controle='lignes_en_anomalie';
