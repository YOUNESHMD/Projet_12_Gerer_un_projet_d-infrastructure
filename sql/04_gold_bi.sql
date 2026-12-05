-- La distance correspond à un trajet aller selon le mode de déplacement déclaré.
CREATE OR REPLACE VIEW gold.v_bilan_2026 AS
SELECT
    j.annee,
    j.id_salarie,
    s.bu,
    s.sport_declare,
    s.moyen_deplacement,
    j.nombre_activites,
    j.jours_bien_etre,
    p.statut_controle,
    p.prime_sportive,
    ROUND(c.distance_m::numeric / 1000, 2)
        AS distance_domicile_entreprise_km
FROM gold.jours_bien_etre AS j
JOIN silver.salaries AS s
    ON s.id_salarie = j.id_salarie
JOIN gold.primes_sportives AS p
    ON p.id_salarie = j.id_salarie
LEFT JOIN silver.controles_trajets AS c
    ON c.id_salarie = j.id_salarie
WHERE j.annee = 2026;