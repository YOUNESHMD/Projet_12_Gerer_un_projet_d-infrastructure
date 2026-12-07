-- Lire le lot brut avant l’UPSERT. Un champ mal formé doit laisser une trace dans le suivi.
WITH champs AS (
    SELECT NULLIF(BTRIM(donnees->>'id_activite'), '') AS id,
        NULLIF(BTRIM(donnees->>'type'), '') AS sport,
        donnees->>'id_salarie' AS salarie, donnees->>'date_debut' AS debut,
        donnees->>'date_fin' AS fin, NULLIF(BTRIM(donnees->>'distance_m'), '') AS distance
    FROM bronze.activites_bruts WHERE id_lot = %(id_lot)s
), valeurs AS (
    SELECT *,
        CASE WHEN pg_input_is_valid(salarie, 'integer') THEN salarie::integer END AS id_rh,
        CASE WHEN pg_input_is_valid(debut, 'timestamptz') THEN debut::timestamptz END AS d1,
        CASE WHEN pg_input_is_valid(fin, 'timestamptz') THEN fin::timestamptz END AS d2,
        CASE WHEN pg_input_is_valid(distance, 'numeric(12,2)') THEN distance::numeric END AS metres,
        COUNT(*) OVER (PARTITION BY id) AS occurrences
    FROM champs
), controles AS (
    SELECT id IS NULL OR sport IS NULL OR id_rh IS NULL OR d1 IS NULL OR d2 IS NULL AS champs_invalides,
        id IS NOT NULL AND occurrences > 1 AS doublons,
        distance IS NOT NULL AND (metres IS NULL OR metres < 0 OR metres::text IN ('NaN','Infinity','-Infinity')) AS distances_invalides,
        d2 <= d1 OR NOT isfinite(d1) OR NOT isfinite(d2) AS dates_incoherentes,
        d1 > NOW() OR d2 > NOW() AS activites_futures,
        (d1 AT TIME ZONE 'Europe/Paris')::date < s.date_embauche AS avant_embauche,
        s.id_salarie IS NULL AS salaries_inconnus
    FROM valeurs v LEFT JOIN silver.salaries s ON s.id_salarie = v.id_rh
)
SELECT COUNT(*) AS total,
    COUNT(*) FILTER (WHERE champs_invalides) AS champs_invalides,
    COUNT(*) FILTER (WHERE doublons) AS doublons,
    COUNT(*) FILTER (WHERE distances_invalides) AS distances_invalides,
    COUNT(*) FILTER (WHERE dates_incoherentes) AS dates_incoherentes,
    COUNT(*) FILTER (WHERE activites_futures) AS activites_futures,
    COUNT(*) FILTER (WHERE avant_embauche) AS avant_embauche,
    COUNT(*) FILTER (WHERE salaries_inconnus) AS salaries_inconnus,
    COUNT(*) FILTER (WHERE champs_invalides OR doublons OR distances_invalides OR dates_incoherentes
        OR activites_futures OR avant_embauche OR salaries_inconnus) AS lignes_en_anomalie
FROM controles;
