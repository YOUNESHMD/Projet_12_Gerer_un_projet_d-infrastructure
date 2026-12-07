-- Les dix premières colonnes gardent leur type et leur nom pour le rapport existant.
CREATE OR REPLACE VIEW gold.v_bilan_annuel AS
SELECT
    j.annee, j.id_salarie, p.bu, p.sport_declare, p.moyen_deplacement,
    j.nombre_activites, j.jours_bien_etre, p.statut_controle, p.prime_sportive,
    ROUND(p.distance_m::numeric / 1000, 2) AS distance_domicile_entreprise_km,
    p.taux_prime, j.jours_travailles_annuels,
    CASE p.statut_controle
        WHEN 'COHERENT' THEN 'ELIGIBLE'
        WHEN 'MODE_NON_SPORTIF' THEN 'NON_ELIGIBLE'
        ELSE 'A_VERIFIER'
    END AS eligibilite_prime,
    cout.montant AS cout_estime_jours_bien_etre,
    -- Une prime inconnue est exclue de ce sous-total, mais reste NULL dans prime_sportive.
    cout.montant + COALESCE(p.prime_sportive, 0) AS impact_economique_connu
FROM gold.jours_bien_etre j
JOIN gold.primes_sportives p USING (id_salarie, annee)
CROSS JOIN LATERAL (
    SELECT ROUND(p.salaire_brut * j.jours_bien_etre / j.jours_travailles_annuels, 2) AS montant
) cout;

-- Conserver les visuels Power BI déjà connectés au bilan 2026.
CREATE OR REPLACE VIEW gold.v_bilan_2026 AS
SELECT * FROM gold.v_bilan_annuel WHERE annee = 2026;
