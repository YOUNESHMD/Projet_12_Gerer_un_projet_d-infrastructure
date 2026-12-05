WITH modifications AS (
    INSERT INTO silver.activites AS actuel (
        id_activite,
        id_salarie,
        date_debut,
        type,
        distance_m,
        date_fin,
        commentaire
    )
    SELECT
        BTRIM(a.donnees ->> 'id_activite'),
        (a.donnees ->> 'id_salarie')::INTEGER,
        (a.donnees ->> 'date_debut')::TIMESTAMPTZ,
        BTRIM(a.donnees ->> 'type'),
        NULLIF(
            BTRIM(a.donnees ->> 'distance_m'), ''
        )::NUMERIC(12, 2),
        (a.donnees ->> 'date_fin')::TIMESTAMPTZ,
        NULLIF(BTRIM(a.donnees ->> 'commentaire'), '')
    FROM bronze.activites_bruts AS a
    WHERE a.id_lot = %(id_lot)s

    ON CONFLICT (id_activite) DO UPDATE SET
        id_salarie = EXCLUDED.id_salarie,
        date_debut = EXCLUDED.date_debut,
        type = EXCLUDED.type,
        distance_m = EXCLUDED.distance_m,
        date_fin = EXCLUDED.date_fin,
        commentaire = EXCLUDED.commentaire

    WHERE ROW(actuel.*) IS DISTINCT FROM ROW(EXCLUDED.*)

    -- Renvoyer une ligne pour chaque activité réellement modifiée.
    RETURNING 1
)
SELECT COUNT(*) AS nombre_modifications
FROM modifications;