-- Suivre les activités déjà annoncées pour éviter de les renvoyer à chaque flow.
CREATE TABLE IF NOT EXISTS public.slack_envoyes (
    id_activite TEXT PRIMARY KEY REFERENCES silver.activites(id_activite),
    date_envoi TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
