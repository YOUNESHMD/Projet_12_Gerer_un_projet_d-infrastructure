-- Suivre les activités déjà annoncées pour éviter de les renvoyer à chaque flow.
CREATE TABLE IF NOT EXISTS public.slack_envoyes (
    id_activite TEXT PRIMARY KEY REFERENCES silver.activites(id_activite),
    date_envoi TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Ajouter les notifications à envoyer seulement après la validation des données.
CREATE TABLE IF NOT EXISTS public.slack_a_envoyer (
    id_activite TEXT PRIMARY KEY REFERENCES silver.activites(id_activite),
    prenom TEXT NOT NULL, type TEXT NOT NULL, distance_m NUMERIC(12,2),
    date_debut TIMESTAMPTZ NOT NULL, date_fin TIMESTAMPTZ NOT NULL
);
